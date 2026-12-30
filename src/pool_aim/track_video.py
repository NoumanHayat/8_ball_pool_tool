"""Track every ball in a screen recording and log predicted vs real angle and speed.

    PYTHONPATH=src python3 -m pool_aim.track_video myvideo.mp4
    PYTHONPATH=src python3 -m pool_aim.track_video myvideo.mp4 --colour    (no AI model: faster, less exact)

Results go to pool_aim/tracking/:
    shot_log.csv            every ball, every straight stretch (grows with each video)
    summary.md              average and worst errors over the whole log
    <video>/frames.csv      every ball in every frame, direction from its last positions
    <video>/tracked.mp4     the video with names, directions and the expected contact drawn on it
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import cv2
import numpy as np

from . import ball_tracker as bt
from . import power, table_finder, table_shape, vision
from .record_video import power_used

CODE_VERSION = "1.5"  # raise this with every change and describe the change in CHANGES.md
OUT = Path(__file__).resolve().parent / "tracking"
STILL_END = 1.0  # seconds without movement that end a shot


def felt_hue(rgb, rect):
    l, t, r, b = (int(v) for v in rect)
    hsv = cv2.cvtColor(np.ascontiguousarray(rgb[t:b:4, l:r:4]), cv2.COLOR_RGB2HSV)
    return float(np.median(hsv[..., 0]))


def is_sticker(rgb, cx, cy, radius, hue):
    """True when the "ball" is only a darker or lighter patch of the cloth's own colour, like the logo
    printed on the practice table. A real ball is white, black or a clearly different colour."""
    k = max(2, int(radius * 0.75))
    x, y = int(round(cx)), int(round(cy))
    patch = np.ascontiguousarray(rgb[max(0, y - k): y + k + 1, max(0, x - k): x + k + 1])
    if patch.size == 0:
        return True
    hsv = cv2.cvtColor(patch, cv2.COLOR_RGB2HSV).astype(np.float32)
    yy, xx = np.ogrid[:patch.shape[0], :patch.shape[1]]
    disc = (xx - (x - max(0, x - k))) ** 2 + (yy - (y - max(0, y - k))) ** 2 <= k * k
    h, s, v = (hsv[..., i][disc] for i in range(3))
    cloth = (np.abs(h - hue) <= 9) & (s > 60) & (v > 90)
    return float(cloth.mean()) > 0.7


def is_long(rgb, cx, cy, radius, hue):
    """True when the blob carries on on two opposite sides: the cue stick, not a ball."""
    h, w = rgb.shape[:2]

    def cloth(angle, far):
        x, y = int(cx + math.cos(angle) * far * radius), int(cy + math.sin(angle) * far * radius)
        if not (0 <= x < w and 0 <= y < h):
            return True
        hh, ss, vv = cv2.cvtColor(rgb[y:y + 1, x:x + 1].copy(), cv2.COLOR_RGB2HSV)[0, 0]
        return abs(float(hh) - hue) <= 9 and vv > 90

    return any(not any(cloth(a + side, far) for side in (0.0, math.pi) for far in (1.7, 2.5))
               for a in (math.pi * k / 16 for k in range(16)))


def find_all(rgb, rect, radius, hue, use_ai):
    """Every ball as (x px, y px, kind)."""
    l, t, r, b = rect
    out = []
    if use_ai:
        for d in vision.detect_objects(rgb, conf=0.3, imgsz=1280):
            name = d.name.replace("_", " ")
            if name in vision.BALL_CLASSES:
                out.append((d.conf, d.cx, d.cy, "ball" if name == "target ball" else name.replace(" ball", "")))
    else:
        pockets = table_shape.pockets(rect)
        for cx, cy, strength in vision.find_balls(rgb, radius, exclude=pockets, bounds=rect):
            if is_long(rgb, cx, cy, radius, hue):
                continue
            white = _white(rgb, cx, cy, radius)
            out.append((strength, cx, cy, "cue" if white > 0.6 else "ball"))
    kept = []
    for _, cx, cy, kind in sorted(out, reverse=True):
        if not (l <= cx <= r and t <= cy <= b) or is_sticker(rgb, cx, cy, radius, hue):
            continue
        if all(math.hypot(cx - x, cy - y) > 1.4 * radius for x, y, _ in kept):
            kept.append((cx, cy, kind))
    return kept


def _white(rgb, cx, cy, radius):
    k = max(2, int(radius * 0.6))
    x, y = int(cx), int(cy)
    hsv = cv2.cvtColor(np.ascontiguousarray(rgb[y - k:y + k + 1, x - k:x + k + 1]), cv2.COLOR_RGB2HSV)
    return float(((hsv[..., 1] < 60) & (hsv[..., 2] > 170)).mean()) if hsv.size else 0.0


def aim_angle(rgb, rect, cue_px, radius):
    """Angle from the cue ball to the game's aim ring (needs the AI model), or None."""
    ghosts = [d for d in vision.detect_objects(rgb, conf=0.3, imgsz=1280) if "ghost" in d.name]
    if not ghosts:
        return None
    g = max(ghosts, key=lambda d: d.conf)
    v = (g.cx - cue_px[0], g.cy - cue_px[1])
    return bt.angle(v) if math.hypot(*v) > 3 * radius else None


def setup(cap):
    table = bar = None
    for i in range(1800):
        ok, frame = cap.read()
        if not ok:
            break
        if i % 15:
            continue
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        table = table or table_finder.find_table(rgb)
        bar = bar or power.find_bar(rgb)
        if table and (bar or i > 600):
            break
    if not table:
        raise SystemExit("Table not found in the video")
    return table, bar


class Shots:
    """Collects ball positions and cuts them into shots: something moves ... everything rests."""

    def __init__(self):
        self.tracker = bt.Tracker()
        self.rest, self.moving_until, self.start = {}, None, None
        self.aim = self.pull = None
        self.aims, self.pulls = [], []
        self.hit_at = {}  # ball -> index where its current straight stretch began

    def feed(self, t, balls):
        """balls: [(x, y, kind)] in table units. Returns (tracks, aim, power) when a shot has ended."""
        self.tracker.update(t, balls)
        moved = False
        for tr in self.tracker.tracks:
            at, x, y = tr.samples[-1]
            if at != t:
                continue
            home = self.rest.setdefault(tr.number, (x, y))
            recent = tr.samples[-6:]
            if math.dist(home, (x, y)) > bt.MOVED and math.dist(recent[0][1:], (x, y)) > 0.08:
                moved = True
        if moved:
            if self.start is None:
                self.start = t
                self.aim = self.aims[-1] if self.aims else None
                self.pull = power_used(self.pulls)
            self.moving_until = t
            return None
        if self.start is None or t - self.moving_until < STILL_END:
            return None
        return self.finish()

    def finish(self):
        if self.start is None:
            return None
        tracks = {}
        for tr in self.tracker.tracks:
            s = [q for q in tr.samples if self.start - 0.5 <= q[0] <= self.moving_until + 0.2]
            resting = [q for q in tr.samples if q[0] < self.start - 0.5]
            if resting and s and s[0][0] >= self.start:  # keep where it rested before this shot
                s = [(self.start - 0.02, *resting[-1][1:])] + s
            if len(s) >= 3:
                tracks[tr.name] = s
        shot = (tracks, self.aim, self.pull, self.start)
        keep = [tr for tr in self.tracker.tracks if tr.lost_at is None]
        self.tracker.tracks = keep
        for tr in keep:
            tr.samples = tr.samples[-1:]
        for i, tr in enumerate(keep):
            tr.number = i + 1
        self.rest = {tr.number: tr.samples[-1][1:] for tr in keep}
        self.start, self.hit_at, self.aims, self.pulls = None, {}, [], []
        return shot


def draw(frame, shots, t, rect, scale, frame_rows):
    l, top = rect[0], rect[1]

    def px(p):
        return (int(l + p[0] * scale), int(top + p[1] * scale))

    live = {tr.name: tr for tr in shots.tracker.tracks if tr.samples[-1][0] == t}
    for name, tr in live.items():
        here = tr.samples[-1][1:]
        hit = shots.hit_at.get(name, 0)
        v = bt.last_five(tr.samples, hit)
        # a sharp turn means a hit: start measuring again from there
        if len(tr.samples) - hit > 5:
            old = bt.velocity(tr.samples[-9:-2][-(len(tr.samples) - hit - 2):])
            new = bt.velocity(tr.samples[-3:])
            if min(math.hypot(*old), math.hypot(*new)) > bt.MIN_SPEED and \
                    abs(bt.angle_diff(bt.angle(new), bt.angle(old))) > 10:
                hit = shots.hit_at[name] = len(tr.samples) - 3
                v = bt.velocity(tr.samples[hit:])
        speed = math.hypot(*v)
        cv2.circle(frame, px(here), int(0.5 * scale), (0, 255, 0), 1)
        cv2.putText(frame, name, px((here[0] + 0.5, here[1] - 0.5)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        event = ""
        if speed >= bt.MIN_SPEED and shots.start is not None:
            others = {n: o.samples[-1][1:] for n, o in live.items() if n != name}
            event, other, point = bt.next_event(here, v, others)
            if point is not None:
                cv2.line(frame, px(here), px(point), (0, 255, 255), 1, cv2.LINE_AA)
                cv2.circle(frame, px(point), int(0.5 * scale), (0, 255, 255), 1)
            if event == "ball":
                _, hit_v = bt.predict_ball_hit(v, point, others[other])
                n = math.hypot(*hit_v) or 1.0
                o = others[other]
                cv2.arrowedLine(frame, px(o), px((o[0] + 3 * hit_v[0] / n, o[1] + 3 * hit_v[1] / n)), (0, 128, 255), 2)
                event = f"ball {other}"
        frame_rows.append([round(t, 3), name, round(here[0], 3), round(here[1], 3),
                           round(bt.angle(v), 2) if speed >= bt.MIN_SPEED else "", round(speed, 2), event])


def write_summary(log):
    rows = list(csv.DictReader(open(log, newline="")))
    lines = ["# Prediction errors (all videos in shot_log.csv)", "",
             "Only rows with quality = ok. Angle in degrees, speed in table units per second.", "",
             "| Version | Event | Rows | Typical angle error | Typical speed error |", "|---|---|---|---|---|"]
    good = [r for r in rows if r["quality"] == "ok"]
    for key in sorted({(r["version"], r["event"]) for r in good}):
        group = [r for r in good if (r["version"], r["event"]) == key]
        values = []
        for column in ("angle_error", "speed_error"):
            v = sorted(abs(float(r[column])) for r in group if r[column] != "")
            values.append(f"{v[len(v) // 2]:.2f}" if v else "-")
        lines.append(f"| {key[0]} | {key[1]} | {len(group)} | {values[0]} | {values[1]} |")
    lines += ["", "## Worst 10 angle errors", ""]
    worst = sorted((r for r in good if r["angle_error"] != ""), key=lambda r: -abs(float(r["angle_error"])))[:10]
    lines += [f"- {r['video']} shot {r['shot']}, {r['time']} s, {r['ball']}, {r['event']}: {r['angle_error']}°"
              for r in worst]
    log.with_name("summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(path, use_ai=True, out=OUT):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {path}")
    if use_ai and not vision.yolo_available():
        print("AI model not available (needs ultralytics and best.pt): using colour detection")
        use_ai = False
    rect, bar = setup(cap)
    cap.release()
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    scale = (rect[2] - rect[0]) / bt.WIDTH
    radius = scale * bt.R
    name = Path(path).stem
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    shots, hue, writer, previous = Shots(), None, None, None
    frame_rows, log_rows, count, index, repeated = [], [], 0, -1, 0

    def close(shot):
        nonlocal count
        if not shot:
            return
        tracks, aim, pull, start = shot
        rows = bt.analyse_shot(tracks, aim, None if pull is None else power.shown(pull))
        if rows:
            count += 1
            log_rows.extend({"version": CODE_VERSION, "video": name, "shot": count, **r} for r in rows)
            print(f"shot {count} at {start:.1f}s: {len(tracks)} balls, {len(rows)} log rows", flush=True)

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        index += 1
        t = index / fps
        if writer is None:
            writer = cv2.VideoWriter(str(folder / "tracked.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps,
                                     (frame.shape[1], frame.shape[0]))
        if bar and shots.start is None:
            bx, by, bw, bh = (int(round(v)) for v in bar)
            tip = power.find_tip(np.ascontiguousarray(frame[by:by + bh, bx:bx + bw, ::-1]))
            if tip is not None:
                shots.pulls = (shots.pulls + [round(power.to_percent(tip, power.DEFAULT_MARKS), 2)])[-240:]
        small = cv2.resize(frame[int(rect[1]):int(rect[3]), int(rect[0]):int(rect[2])], (320, 160),
                           interpolation=cv2.INTER_AREA).astype(np.int16)
        # a screen recording repeats pictures when the game is slower than the recorder
        if previous is not None and np.count_nonzero(np.abs(small - previous).max(axis=2) > 25) < 2:
            repeated += 1
            writer.write(frame)
            if shots.start is not None and t - shots.moving_until >= STILL_END:
                close(shots.finish())  # nothing on the table has changed: the shot is over
            continue
        previous = small
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        hue = felt_hue(rgb, rect) if hue is None else hue
        found = find_all(rgb, rect, radius, hue, use_ai)
        if shots.start is None and index % 10 == 0:  # at rest: remember the aim and the power
            cue = next(((x, y) for x, y, kind in found if kind == "cue"), None)
            a = aim_angle(rgb, rect, cue, radius) if use_ai and cue else None
            if a is not None:
                shots.aims.append(a)
        balls = [((x - rect[0]) / scale, (y - rect[1]) / scale, kind) for x, y, kind in found]
        ended = shots.feed(t, balls)
        close(ended)
        if not ended:
            draw(frame, shots, t, rect, scale, frame_rows)
        writer.write(frame)
    close(shots.finish())
    if writer:
        writer.release()

    with open(folder / "frames.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "ball", "x", "y", "angle", "speed", "next"])
        w.writerows(frame_rows)
    log = out / "shot_log.csv"
    fields = ["version", "video", "shot", "time", "ball", "event", "other_ball", "x", "y", "real_angle",
              "real_speed", "pred_angle", "pred_speed", "angle_error", "speed_error", "frames", "quality"]
    old = list(csv.DictReader(open(log, newline=""))) if log.exists() else []
    old = [r for r in old if not (r["video"] == name and r["version"] == CODE_VERSION)]  # rerun replaces
    with open(log, "w", newline="") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(old + log_rows)
    write_summary(log)
    print(f"{count} shot(s), {repeated} repeated frames skipped. Results in {out}")
    return log_rows


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--colour"]
    if len(args) != 1:
        raise SystemExit(__doc__)
    run(args[0], use_ai="--colour" not in sys.argv)s