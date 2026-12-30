"""Track EVERY ball in the pictures the shot recorder took (press R as usual).

Each shot gets a folder in recordings/all_balls/:
    paths.jpg     the table with every ball's path drawn on it   <- look at this first
    tracked.mp4   the shot with a name on every ball
    balls.json    every ball's positions (table units, 32 = table width)
and recordings/all_balls/shot_log.csv collects predicted vs real angle and speed for every ball.
"""
from __future__ import annotations

import csv
import json
import logging
import math
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from . import ball_tracker as bt
from . import table_shape, vision

log = logging.getLogger("pool_aim")

FOLDER = Path(__file__).resolve().parent / "recordings" / "all_balls"
COLOURS = [(255, 255, 255), (0, 230, 255), (0, 128, 255), (60, 255, 60), (255, 80, 255), (60, 60, 255),
           (255, 200, 0), (0, 0, 0)]
FIELDS = ["shot", "time", "ball", "event", "other_ball", "x", "y", "real_angle", "real_speed",
          "pred_angle", "pred_speed", "angle_error", "speed_error", "frames", "quality"]


def _hsv(rgb, cx, cy, k):
    x, y = int(round(cx)), int(round(cy))
    patch = np.ascontiguousarray(rgb[max(0, y - k): y + k + 1, max(0, x - k): x + k + 1])
    return cv2.cvtColor(patch, cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(float) if patch.size else None


def white_share(rgb, cx, cy, radius):
    hsv = _hsv(rgb, cx, cy, max(2, int(radius * 0.6)))
    return 0.0 if hsv is None else float(((hsv[:, 1] < 60) & (hsv[:, 2] > 170)).mean())


def is_sticker(rgb, cx, cy, radius, hue):
    """True when the "ball" is only cloth-coloured, like the logo printed on the practice table."""
    hsv = _hsv(rgb, cx, cy, max(2, int(radius * 0.55)))
    if hsv is None:
        return True
    return float(((np.abs(hsv[:, 0] - hue) <= 9) & (hsv[:, 1] > 60) & (hsv[:, 2] > 90)).mean()) > 0.7


def is_long(rgb, cx, cy, radius, hue):
    """True when the blob carries on on two opposite sides: the cue stick, not a ball."""
    h, w = rgb.shape[:2]

    def cloth(a, far):
        x, y = int(cx + math.cos(a) * far * radius), int(cy + math.sin(a) * far * radius)
        if not (0 <= x < w and 0 <= y < h):
            return True
        p = _hsv(rgb, x, y, 0)[0]
        return abs(p[0] - hue) <= 9 and p[2] > 90

    return any(not any(cloth(a + side, far) for side in (0.0, math.pi) for far in (1.7, 2.5))
               for a in (math.pi * k / 16 for k in range(16)))


def find_all(rgb, rect, radius, hue, use_ai, near=()):
    """Every ball as (x px, y px, kind). ``near``: places balls were just seen (used if the model misses)."""
    l, t, r, b = rect
    found = []
    if use_ai:
        for d in vision.detect_objects(rgb, conf=0.15, imgsz=1280):
            name = d.name.replace("_", " ")
            white = white_share(rgb, d.cx, d.cy, radius)
            if white > 0.75 and name in ("cue ball", "stripe", "stripe ball", "solid", "ghost ball"):
                found.append((d.conf + 1, d.cx, d.cy, "cue"))
            elif name in vision.BALL_CLASSES:
                kind = "ball" if name in ("target ball", "cue ball") else name.replace(" ball", "")
                found.append((d.conf + 1, d.cx, d.cy, kind))
    # colour search: everything when there is no model, otherwise only where a ball has gone missing
    for cx, cy, _ in vision.find_balls(rgb, radius, exclude=table_shape.pockets(rect), bounds=rect):
        if use_ai and not any(math.hypot(cx - x, cy - y) < 4 * radius for x, y in near):
            continue
        if not is_long(rgb, cx, cy, radius, hue):
            found.append((0.0, cx, cy, "cue" if white_share(rgb, cx, cy, radius) > 0.6 else "ball"))
    kept = []
    for _, cx, cy, kind in sorted(found, reverse=True):
        if l <= cx <= r and t <= cy <= b and not is_sticker(rgb, cx, cy, radius, hue) \
                and all(math.hypot(cx - x, cy - y) > 1.4 * radius for x, y, _ in kept):
            kept.append((cx, cy, kind))
    return kept


def _wanted(shots):
    """Drop repeated pictures (game slower than the recorder), but keep the last one before a change."""
    data = [jpg.tobytes() for _, jpg in shots]
    out = []
    for i in range(len(shots)):
        if i == 0 or data[i] != data[i - 1] or (i + 1 < len(shots) and data[i + 1] != data[i] and i - out[-1] >= 4):
            out.append(i)
    return out


def process(shots, rect, radius, power=None, use_ai=True, stop=None, progress=None, folder=FOLDER):
    """shots: [(time, jpg)]; rect and radius in picture pixels; power in % or None. Returns a message."""
    scale = (rect[2] - rect[0]) / bt.WIDTH
    wanted = _wanted(shots)
    tracker, hue, begin = bt.Tracker(), None, shots[0][0]
    for n, i in enumerate(wanted):
        if stop is not None and stop.is_set():
            return ""
        if progress and n % 10 == 0:
            progress(n, len(wanted))
        at, jpg = shots[i]
        rgb = np.ascontiguousarray(cv2.imdecode(jpg, cv2.IMREAD_COLOR)[:, :, ::-1])
        if hue is None:
            l, t, r, b = (int(v) for v in rect)
            hue = float(np.median(cv2.cvtColor(np.ascontiguousarray(rgb[t:b:4, l:r:4]), cv2.COLOR_RGB2HSV)[..., 0]))
        near = [(rect[0] + x * scale, rect[1] + y * scale)
                for tr in tracker.tracks if tr.lost_at is None for _, x, y in tr.samples[-1:]]
        found = find_all(rgb, rect, radius, hue, use_ai, near)
        tracker.update(at - begin, [((x - rect[0]) / scale, (y - rect[1]) / scale, k) for x, y, k in found])

    # a "ball" seen in only a few pictures is a flash or a mistake
    balls = [tr for tr in tracker.tracks if len(tr.samples) >= max(3, len(wanted) * 0.15)]
    for number, tr in enumerate(balls, 1):
        tr.number = number
    tracks = {tr.name: tr.samples for tr in balls}
    moved = [name for name, s in tracks.items() if max(math.dist(s[0][1:], q[1:]) for q in s) > 0.6]

    shot_id = f"shot_{datetime.now():%Y%m%d_%H%M%S}"
    out = Path(folder) / shot_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "balls.json").write_text(json.dumps(
        {"power": power, "balls": {n: [[round(v, 3) for v in q] for q in s] for n, s in tracks.items()}}))
    _pictures(shots, wanted, rect, scale, tracks, out)
    rows = bt.analyse_shot({n: tracks[n] for n in tracks}, None, power)
    _append(Path(folder) / "shot_log.csv", [{"shot": shot_id, **row} for row in rows if row["ball"] in moved])
    return f"all balls: {len(tracks)} found, {len(moved)} moved (recordings/all_balls/{shot_id})"


def _pictures(shots, wanted, rect, scale, tracks, out):
    def px(x, y):
        return int(rect[0] + x * scale), int(rect[1] + y * scale)

    order = {name: COLOURS[i % len(COLOURS)] for i, name in enumerate(tracks)}
    first = cv2.imdecode(shots[0][1], cv2.IMREAD_COLOR)
    for name, s in tracks.items():
        cv2.polylines(first, [np.array([px(x, y) for _, x, y in s], np.int32)], False, order[name], 2, cv2.LINE_AA)
        cv2.circle(first, px(*s[0][1:]), int(0.5 * scale), order[name], 2, cv2.LINE_AA)
        cv2.putText(first, name, px(s[0][1] + 0.5, s[0][2] - 0.5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, order[name], 1)
    cv2.imwrite(str(out / "paths.jpg"), first)

    begin = shots[0][0]
    span = shots[wanted[-1]][0] - shots[wanted[0]][0]
    fps = min(60.0, max(5.0, (len(shots) - 1) / span)) if span > 0 else 30.0
    video = cv2.VideoWriter(str(out / "tracked.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps,
                            (first.shape[1], first.shape[0]))
    for at, jpg in shots:
        img = cv2.imdecode(jpg, cv2.IMREAD_COLOR)
        for name, s in tracks.items():
            past = [q for q in s if q[0] <= at - begin + 1e-6]
            if not past:
                continue
            cv2.polylines(img, [np.array([px(x, y) for _, x, y in past], np.int32)], False, order[name], 1)
            cv2.circle(img, px(*past[-1][1:]), int(0.5 * scale), order[name], 2)
            cv2.putText(img, name, px(past[-1][1] + 0.5, past[-1][2] - 0.5), cv2.FONT_HERSHEY_SIMPLEX,
                        0.45, order[name], 1)
        video.write(img)
    video.release()


def _append(path, rows):
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)
