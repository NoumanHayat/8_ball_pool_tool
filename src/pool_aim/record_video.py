"""Turn a screen recording of practice shots into shot_*.json files.

    PYTHONPATH=src python3 -m pool_aim.record_video myvideo.mp4

A shot starts when the power bar disappears and ends when it comes back.
Results go to pool_aim/recordings_video/ with one preview picture per shot.
"""
from __future__ import annotations

import math
import sys
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from . import power, table_finder
from .potted import mark_potted
from .spin import SpinWatch
from .shot_recorder import BAR_BACK, BAR_GONE, build_record, find_white_ball, save_record

OUT = Path(__file__).resolve().parent / "recordings_video"


def power_used(values):
    """Last power the cue was HELD at, ignoring the spring back."""
    for i in range(len(values) - 1, 1, -1):
        a = values[i - 2:i + 1]
        if None not in a and min(a) >= 1 and max(a) - min(a) < 0.5:
            return a[-1]
    return None


class Splitter:
    """Cuts a stream of pictures into shots: bar gone = shot running, bar back = shot over."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.before, self.readings = deque(maxlen=60), deque(maxlen=240)  # about 1 s and 4 s
        self.pending, self.shot, self.gone_at, self.back_at = [], None, None, None

    def pause(self):
        """Spin window open: forget that the bar went away, keep the readings."""
        if self.shot is None:
            self.gone_at, self.pending = None, []

    def feed(self, now, item, percent):
        """percent None = bar not visible. Returns (frames, power) when a shot has just ended."""
        if self.shot is None:
            if percent is not None:
                self.gone_at = None
                self.readings.append(round(percent, 2))
                self.before.append(item)
                return None
            if self.gone_at is None:
                self.gone_at, self.pending = now, []
            self.pending.append(item)
            if now - self.gone_at >= BAR_GONE:
                self.shot, self.back_at = [*self.before, *self.pending], None
            return None
        self.shot.append(item)
        self.back_at = None if percent is None else (self.back_at or now)
        if self.back_at and now - self.back_at >= BAR_BACK:
            recent = list(self.readings)
            raw = power_used(recent)
            if raw is None:  # quick pull: take the last pull seen
                raw = next((v for v in reversed(recent) if v >= 1), None)
            done = (self.shot, raw)
            self.reset()
            return done
        if now - self.shot[0][0] > 45:  # the bar never came back: not a shot
            self.reset()
        return None


def setup(cap):
    """Find the table and the power bar in the first frames that show both."""
    table = bar = None
    for i in range(3600):
        ok, frame = cap.read()
        if not ok:
            break
        if i % 15:
            continue
        rgb = frame[:, :, ::-1].copy()
        table = table or table_finder.find_table(rgb)
        bar = bar or power.find_bar(rgb)
        if table and bar:
            return table, bar
    raise SystemExit(f"Not found: table={table} power bar={bar}")


def analyse(frames, rect, r, raw, folder=OUT, source="video", find=None, spin=None):
    """frames: [(time, jpg of the table area)]. Saves one shot, returns a message."""
    points, prev, missed, start = [], None, 0, None
    for at, jpg in frames:
        rgb = cv2.imdecode(jpg, cv2.IMREAD_COLOR)[:, :, ::-1]
        if find is None:  # colour search only
            p = (prev and find_white_ball(rgb, r, prev, 6 * r)) or find_white_ball(rgb, r)  # search everywhere if it jumped
        else:
            p = find(rgb, r, prev)
        if p is None:
            missed += 1
            continue
        missed, prev = 0, p
        start = start or p
        points.append((at, p[0], p[1]))
    if start is None:
        return "skipped: white ball not found"
    moved = [math.dist(q[1:], start) > 0.5 * r for q in points]
    first = next((i for i in range(1, len(points) - 2) if all(moved[i:i + 3])), None)
    if first is None:
        return "skipped: ball did not move"
    samples = points[first - 1:]
    rec = build_record(samples, rect, r, {
        "power": None if raw is None else round(power.shown(raw), 2),
        "power_raw": raw,
        "spin": spin,
        "ball_lost": missed > 30,
        "table_width_px": round(rect[2] - rect[0], 1),
        "ball_radius_px": round(r, 2),
        "source": source,
        "video_time": round(samples[0][0], 2),
    })
    mark_potted(rec)
    save_record(rec, folder)
    picture = cv2.imdecode(frames[-1][1], cv2.IMREAD_COLOR)
    line = np.array([q[1:] for q in samples], np.int32)
    cv2.polylines(picture, [line], False, (0, 0, 255), 2)
    cv2.circle(picture, tuple(line[0]), int(r), (0, 255, 0), 2)
    (folder / "previews").mkdir(exist_ok=True)
    cv2.imwrite(str(folder / "previews" / f"{rec['id']}.jpg"), picture)
    return (f"saved ({rec['set']}): power {rec['power']}, {len(rec['bounces'])} hit(s)"
            f"{', ball lost' if rec['ball_lost'] else ''}")


def main(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {path}")
    (l, t, rt, b), (bx, by, bw, bh) = setup(cap)
    bx, by, bw, bh = (int(round(v)) for v in (bx, by, bw, bh))
    r = (rt - l) / 64  # ball diameter = 1/32 of the table width
    pad = int(2 * r)
    x0, y0 = max(0, int(l) - pad), max(0, int(t) - pad)
    x1, y1 = int(rt) + pad, int(b) + pad
    rect = (l - x0, t - y0, rt - x0, b - y0)
    OUT.mkdir(exist_ok=True)
    print(f"Table {int(rt - l)}x{int(b - t)} px, power bar at x={bx}")

    cap.release()
    cap = cv2.VideoCapture(path)
    splitter, watch = Splitter(), SpinWatch()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        now = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if splitter.shot is None and watch.feed(frame[y0:y1, x0:x1, ::-1], now):
            splitter.pause()
            continue
        item = (now, cv2.imencode(".jpg", frame[y0:y1, x0:x1], [cv2.IMWRITE_JPEG_QUALITY, 92])[1])
        tip = power.find_tip(frame[by:by + bh, bx:bx + bw, ::-1])
        done = splitter.feed(now, item, None if tip is None else power.to_percent(tip, power.DEFAULT_MARKS))
        if done is None:
            continue
        frames, raw = done
        print(f"at {frames[0][0]:6.1f}s: {analyse(frames, rect, r, raw, spin=watch.take())}", flush=True)
    print("Done. Check the pictures in", OUT)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])