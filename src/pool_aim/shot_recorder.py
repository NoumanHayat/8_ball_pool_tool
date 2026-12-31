"""Shot recorder: tracks the cue ball and every detected object ball in one shot.

Menu -> "Shot recorder" ON, press R, shoot. During the shot it only takes pictures. After the
shot it detects all balls in each picture with best.pt and links detections into per-ball paths.
Debug pictures with ball IDs are kept in recordings/debug_frames. Each shot is saved as JSON;
the legacy top-level cue-ball path remains available to calibrate.py.

Angles are measured from the line PERPENDICULAR to the cushion: 0 = straight in,
80 = almost sliding along it.  Speeds are in ruler units per second (32 units = table width).
"""
from __future__ import annotations

import csv
import json
import logging
import math
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
from PyQt5 import QtCore, QtGui

from . import power, table_shape, vision
from .spin import SpinWatch, read_spin

log = logging.getLogger("pool_aim")

FOLDER = Path(__file__).resolve().parent / "recordings"
UNITS = 32.0          # table width in ruler units (same as shot_power.RULER)
START_MOVE = 0.5      # ball radii the ball must move before the shot counts as started
STILL_MOVE = 0.12     # ball radii: less movement than this = standing still
STILL_TIME = 0.8      # seconds still before recording stops
LOST_TIME = 0.6       # seconds not found before recording stops (potted)
ARM_TIMEOUT = 90.0    # seconds to wait for the shot
MAX_SHOT = 40.0
BAR_GONE = 0.5        # seconds without the power bar = the shot is in progress
BAR_BACK = 0.4        # seconds it must be visible again = the shot is over
PRE_SHOT = 3.0        # seconds of pictures kept from before the shot is noticed
CAPTURE_FPS = 60.0

# name -> (axis, side): axis 0 = x, 1 = y; side +1 = low edge, -1 = high edge
RAILS = {"left": (0, 1), "right": (0, -1), "top": (1, 1), "bottom": (1, -1)}


# ---------------- finding the ball (OpenCV) ----------------
def find_white_ball(rgb, r, near=None, reach=None):
    """Centre (x, y) of the white ball in an RGB image, or None.

    Thin white things (guide lines, aim ring, cue) are removed before looking for a round blob.
    With `near`, only blobs within `reach` pixels of it are accepted.
    """
    import cv2

    ox = oy = 0
    if near is not None:  # search a small window only: much faster
        pad = int(reach + 2 * r)
        ox, oy = max(0, int(near[0]) - pad), max(0, int(near[1]) - pad)
        rgb = rgb[oy:int(near[1]) + pad, ox:int(near[0]) + pad]
    if rgb.size == 0:
        return None
    low = rgb.min(axis=2).astype(np.int16)
    bluish = rgb[:, :, 2].astype(np.int16) - rgb[:, :, 0]  # light felt is much bluer than red; the ball is not
    mask = ((low > 140) & (rgb.max(axis=2).astype(np.int16) - low < 90) & (bluish < 35)).astype(np.uint8)

    def disk(k):
        k = max(3, int(k) | 1)
        return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))

    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, disk(r * 0.6))  # fill the red dots on the ball
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, disk(r * 0.8))  # remove lines
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask)
    best = None
    for i in range(1, n):
        _, _, w, h, area = stats[i]
        # a ball fills most of its bounding box; a slanted piece of cue or guide line does not
        if area < 0.6 * w * h or max(w, h) > 2.0 * min(w, h):
            continue
        fill = area / (math.pi * r * r)
        # a fast ball is blurred into a longer shape, so allow that
        if not (0.3 < fill < 2.2 and max(w, h) < 4.5 * r and min(w, h) > 0.9 * r):
            continue
        p = (float(cents[i][0]) + ox, float(cents[i][1]) + oy)
        if near is not None:
            score = math.dist(p, near)
            if score > reach:
                continue
        else:
            score = abs(1.0 - fill) + abs(w - h) / r
        if best is None or score < best[0]:
            best = (score, p)
    return None if best is None else best[1]


def white_share(rgb, centre, r):
    """Part (0..1) of the middle of a ball that is white. Cue ball: nearly all. Other balls: much less."""
    x, y, k = int(centre[0]), int(centre[1]), max(2, int(r * 0.65))
    a = rgb[max(y - k, 0):y + k + 1, max(x - k, 0):x + k + 1].astype(np.int16)
    if a.size == 0:
        return 0.0
    low = a.min(axis=2)
    white = (low > 140) & (a.max(axis=2) - low < 90) & (a[..., 2] - a[..., 0] < 35)
    return float(white.mean())


# ---------------- analysing the path ----------------
def _fit(t, p, at):
    """(velocity vector) of the points p(t), evaluated at time `at` (straight direction, slowing speed)."""
    centred = p - p.mean(axis=0)
    u = np.linalg.svd(centred, full_matrices=False)[2][0]
    if np.dot(p[-1] - p[0], u) < 0:
        u = -u
    s = centred @ u
    deg = 2 if len(t) >= 5 and t[-1] - t[0] > 0.12 else 1
    c = np.polyfit(t - at, s, deg)
    speed = c[-2]
    if deg == 2:  # do not let noise make the ball speed up
        line = np.polyfit(t - at, s, 1)[0]
        if not 0.6 * line < speed < 1.6 * line:
            speed = line
    return u * max(speed, 0.0)


def find_bounces(t, p, rect, r):
    """t: seconds (N,), p: pixel centres (N,2), rect: cushion (l, t, r, b). Returns a list of hits."""
    t, p = np.asarray(t, float), np.asarray(p, float)
    if len(t) < 4:
        return []
    step = np.diff(p, axis=0)
    found = []
    for name, (axis, side) in RAILS.items():
        edge = rect[axis] if side > 0 else rect[axis + 2]
        inward = step[:, axis] * side  # >0 = moving away from this cushion
        moving = np.flatnonzero(np.abs(inward) > 0.08 * r)
        for a, b in zip(moving[:-1], moving[1:]):
            if not (inward[a] < 0 < inward[b]):
                continue
            k = int(a) + 1  # turning point
            gap = (p[a:b + 2, axis] - edge) * side
            travel = max(np.linalg.norm(step[a]), np.linalg.norm(step[b]))
            if gap.min() - r < max(1.2 * r, travel):
                found.append((k, name))
    found.sort()

    hits = []
    for i, (k, name) in enumerate(found):
        axis, side = RAILS[name]
        first = found[i - 1][0] + 1 if i else 0
        last = found[i + 1][0] - 1 if i + 1 < len(found) else len(t) - 1
        # point k is left out: it can be on either side of the hit
        before = slice(max(first, k - 8), k)
        after = slice(k + 1, min(last + 1, k + 9))
        if len(t[before]) < 2 or len(t[after]) < 2:
            continue
        contact = (rect[axis] + r) if side > 0 else (rect[axis + 2] - r)
        # time and place of the hit, from the incoming movement
        v = _fit(t[before], p[before], t[k - 1])
        hit_t = t[k]
        if abs(v[axis]) > 1e-6:
            hit_t = float(np.clip(t[k - 1] + (contact - p[k - 1, axis]) / v[axis], t[k - 1], t[k + 1]))
        v_in, v_out = _fit(t[before], p[before], hit_t), _fit(t[after], p[after], hit_t)
        point = p[k - 1] + v * (hit_t - t[k - 1])
        point[axis] = contact
        n_in, n_out = -v_in[axis] * side, v_out[axis] * side
        if n_in <= 0 or n_out <= 0:
            continue
        other = 1 - axis
        unit = UNITS / (rect[2] - rect[0])
        s_in, s_out = float(np.linalg.norm(v_in)), float(np.linalg.norm(v_out))
        near_pocket = any(math.dist(point, (x, y)) < rad + 2.5 * r for x, y, rad in table_shape.pockets(rect))
        hits.append({
            "rail": name,
            "time": round(float(hit_t), 4),
            "hit_x": round(float((point[0] - rect[0]) * unit), 3),
            "hit_y": round(float((point[1] - rect[1]) * unit), 3),
            "speed_in": round(s_in * unit, 3),
            "speed_out": round(s_out * unit, 3),
            "speed_ratio": round(s_out / s_in, 3),
            "angle_in": round(math.degrees(math.atan2(abs(v_in[other]), n_in)), 2),
            # negative angle_out = the ball came back towards the side it came from
            "angle_out": round(math.degrees(math.atan2(v_out[other] * np.sign(v_in[other] or 1), n_out)), 2),
            "points_in": len(t[before]),
            "points_out": len(t[after]),
            "near_pocket": near_pocket,
        })
    return hits


def build_record(samples, rect, r, extra):
    """samples: [(t, x, y)] from just before the ball moved. Returns a JSON-ready dict."""
    a = np.asarray(samples, float)
    # the screen can be grabbed faster than the game redraws: drop repeated pictures
    keep = [0]
    for i in range(1, len(a)):
        if math.dist(a[i, 1:], a[keep[-1], 1:]) > 0.3:
            keep.append(i)
    a = a[keep]
    t, p = a[:, 0] - a[0, 0], a[:, 1:]
    unit = UNITS / (rect[2] - rect[0])
    units = (p - rect[:2]) * unit
    start_speed, direction = None, None
    if len(t) >= 3:
        hits_all = find_bounces(t, p, rect, r)
        # only the first straight piece: stop where the direction changes (even if that hit was not listed)
        end, first = 2, p[1] - p[0]
        while end < len(p):
            step = p[end] - p[end - 1]
            cos = float(np.dot(step, first) / (np.linalg.norm(step) * np.linalg.norm(first) + 1e-9))
            if cos < math.cos(math.radians(8)):
                break
            end += 1
        end = min(end, 9)
        direction = round(math.degrees(math.atan2(-first[1], first[0])), 2)
        # point 0 was taken before the shot, so its time is not the start time
        if end >= 3:
            v = _fit(t[1:end], p[1:end], t[1])
            start_speed = round(float(np.linalg.norm(v)) * unit, 3)
            direction = round(math.degrees(math.atan2(-v[1], v[0])), 2)
    else:
        hits_all = []
    moved = np.linalg.norm(np.diff(units, axis=0), axis=1).sum()
    return {
        **extra,
        "start": [round(float(v), 3) for v in units[0]],
        "end": [round(float(v), 3) for v in units[-1]],
        "start_speed": start_speed,
        "direction_deg": direction,  # 0 = right, 90 = up
        "distance": round(float(moved), 3),
        "duration": round(float(t[-1]), 3),
        "fps": round((len(t) - 1) / float(t[-1]), 1) if t[-1] > 0 else 0,
        "bounces": hits_all,
        "path": [[round(float(tt), 4), round(float(x), 3), round(float(y), 3)] for tt, (x, y) in zip(t, units)],
    }


def count_records(folder=FOLDER):
    return len(list(folder.glob("shot_*.json")))


def save_record(rec, folder=FOLDER):
    folder.mkdir(parents=True, exist_ok=True)
    name = f"shot_{datetime.now():%Y%m%d_%H%M%S_%f}"
    rec["id"] = name
    rec["set"] = "validation" if (count_records(folder) + 1) % 5 == 0 else "training"
    (folder / f"{name}.json").write_text(json.dumps(rec, indent=1))
    path = folder / "bounces.csv"
    head = ["id", "set", "power", "power_raw", "hit_no", "rail", "hit_x", "hit_y", "speed_in", "speed_out",
            "speed_ratio", "angle_in", "angle_out", "points_in", "points_out", "near_pocket"]
    new = not path.exists()
    with path.open("a", newline="") as fh:
        w = csv.DictWriter(fh, head, extrasaction="ignore")
        if new:
            w.writeheader()
        for i, hit in enumerate(rec["bounces"], 1):
            w.writerow({**hit, "id": name, "set": rec["set"], "power": rec.get("power"),
                        "power_raw": rec.get("power_raw"), "hit_no": i})


# ---------------- the live recorder ----------------
class ShotRecorder(QtCore.QObject):
    """States: ready -> arming -> armed -> moving -> ready."""

    toggle = QtCore.pyqtSignal()  # R pressed (safe to emit from the hotkey thread)
    _moving = QtCore.pyqtSignal()
    _progress = QtCore.pyqtSignal(int, int)
    _done = QtCore.pyqtSignal(object, str)

    def __init__(self, overlay):
        super().__init__(overlay)
        self.o = overlay
        self.state = "ready"
        self.last = ""
        self.total = count_records()
        self._stop = threading.Event()
        self._thread = None
        self._warm = None  # background loading of best.pt
        self._powers = []
        self._bar_used = False  # power box on for this shot
        self._bar_gone = threading.Event()
        self._bar_back = threading.Event()
        self._bar_since = (True, 0.0)  # (visible, since when)
        self._pressed = 0.0
        self._spin = SpinWatch()
        self.toggle.connect(self.press_r)
        self._moving.connect(self._on_moving)
        self._progress.connect(self._on_progress)
        self._done_count = (0, 0)
        self._model_hits = 0
        self._done.connect(self._on_done)
        self._power_timer = QtCore.QTimer(self)
        self._power_timer.setInterval(40)
        self._power_timer.timeout.connect(self._watch_power)

    @property
    def busy(self):
        return self.state != "ready"

    def set_enabled(self, on):
        """The global R key lives in the overlay's one keyboard listener (see _setup_global_hotkey)."""
        if not on:
            self.cancel()
        elif self._warm is None and vision.yolo_available():
            # load best.pt now and run it once, so pressing R does not have to wait for it
            blank = np.zeros((540, 960, 3), np.uint8)
            self._warm = threading.Thread(target=vision.detect_objects, args=(blank,), daemon=True)
            self._warm.start()

    def press_r(self):
        if not self.o.flags["recorder"]:
            return
        # one key press can arrive twice (overlay + global key)
        now = time.monotonic()
        if now - self._pressed < 0.4:
            return
        self._pressed = now
        if self.busy:
            self.cancel()
            return
        if not vision.available():
            self.o.toast("Install opencv-python-headless + numpy first")
            return
        self.state = "arming"
        self.o.panel.hide()
        self.o.repaint()  # remove our lines so they are not in the pictures
        QtCore.QTimer.singleShot(200, self._arm)

    def cancel(self):
        if not self.busy:
            return
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._finish("cancelled")

    def _arm(self):
        if self.state != "arming":
            return
        o = self.o
        l, t, r, b = o._cushion_rect()
        radius = table_shape.BALL_R * table_shape.scale_of((l, t, r, b))
        m = radius
        origin = o.mapToGlobal(QtCore.QPoint(0, 0))
        area = QtCore.QRect(int(origin.x() + l - m), int(origin.y() + t - m),
                            int(r - l + 2 * m), int(b - t + 2 * m))
        screen = QtGui.QGuiApplication.screenAt(area.center()) or o.screen()
        dpr = 1.0 if sys.platform == "darwin" else screen.devicePixelRatio()
        region = {"left": int(round(area.x() * dpr)), "top": int(round(area.y() * dpr)),
                  "width": int(round(area.width() * dpr)), "height": int(round(area.height() * dpr))}
        # cushion rectangle in "overlay pixels" measured from the captured area's corner
        rect = (origin.x() + l - area.x(), origin.y() + t - area.y(),
                origin.x() + r - area.x(), origin.y() + b - area.y())
        try:
            import mss

            with mss.mss() as sct:
                first, scale = self._grab(sct, region, area.width())
        except Exception as ex:  # noqa: BLE001
            log.error("Recorder cannot read the screen: %s", ex)
            self._finish("cannot read the screen (pip install mss)")
            return
        if not (o.flags["yolo_detect"] and vision.yolo_available()):
            self._finish("best.pt is not running: turn AI ball finder on (Q) and pip install ultralytics")
            return
        if self._warm is not None:
            self._warm.join()  # still loading: wait, never use the model from two places at once
        if read_spin(first) is not None:
            self._finish("close the spin window, press R, then set the spin")
            return
        self._spin = SpinWatch()
        ball = self._lock_ball(first, radius * scale)
        if not vision.model_loaded():
            self._finish("best.pt could not be loaded (check ultralytics / torch)")
            return
        self._save_lock_picture(first, ball, radius * scale)
        if ball is None:
            self._finish("white ball not found (press F to fit the table)")
            return
        self.state = "armed"
        self._powers = []
        self._stop = threading.Event()
        self._bar_gone, self._bar_back = threading.Event(), threading.Event()
        self._bar_since = (True, time.monotonic())
        # only rely on the bar if it can be read right now
        self._bar_used = bool(o.flags["power_box"]) and o.power.meter.percent is not None
        self._thread = threading.Thread(
            target=self._capture, args=(region, area.width(), rect, radius, ball, self._stop), daemon=True)
        self._thread.start()
        self._power_timer.start()
        o.update()

    @staticmethod
    def _save_lock_picture(rgb, ball, r_px):
        """recordings/debug_lock.png: what the recorder saw, with a red circle on the ball it chose."""
        try:
            import cv2

            img = np.ascontiguousarray(rgb[:, :, ::-1])
            if ball is not None:
                cv2.circle(img, (int(ball[0]), int(ball[1])), int(r_px * 1.6), (0, 0, 255), 3)
            FOLDER.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(FOLDER / "debug_lock.png"), img)
        except Exception as ex:  # noqa: BLE001
            log.warning("Could not save debug picture: %s", ex)

    @staticmethod
    def _grab(sct, region, logical_width):
        shot = sct.grab(region)
        rgb = np.frombuffer(shot.bgra, np.uint8).reshape(shot.height, shot.width, 4)[:, :, 2::-1]
        return rgb, shot.width / logical_width  # image pixels per overlay pixel

    def _lock_ball(self, rgb, r_px):
        """Your best.pt model first, colour search as backup."""
        if self.o.flags["yolo_detect"]:
            dets = vision.detect_objects(rgb, conf=0.35, imgsz=1280)
            # with the game's aim ring round it, the model often calls the cue ball "ghost_ball"
            cues = [d for d in dets if d.name == "cue ball"] or [
                d for d in dets if d.name == "ghost_ball" and white_share(rgb, (d.cx, d.cy), r_px) > 0.35]
            if cues:
                d = max(cues, key=lambda d: d.conf)
                # measure with the same method used for the moving frames
                return find_white_ball(rgb, r_px, (d.cx, d.cy), r_px) or (d.cx, d.cy)
        return find_white_ball(rgb, r_px)

    def _capture(self, region, width, rect, radius, ball, stop):
        """Worker thread: first take pictures of the whole shot, then find the ball in them."""
        try:
            import cv2
            import mss

            shots = deque()  # (time, jpg)
            scale, started, still_since, last_small, gone = 1.0, False, None, None, 0
            with mss.mss() as sct:
                began = shot_at = time.perf_counter()
                while not stop.is_set():
                    t0 = time.perf_counter()
                    rgb, scale = self._grab(sct, region, width)
                    now = (t0 + time.perf_counter()) / 2
                    if not started and self._spin.feed(rgb, now):  # choosing spin is not a shot
                        shots.clear()
                        gone = 0
                        self._bar_gone.clear()
                        time.sleep(1 / CAPTURE_FPS)
                        continue
                    shots.append((now, cv2.imencode(".jpg", rgb[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])[1]))
                    if not started:
                        while now - shots[0][0] > PRE_SHOT:
                            shots.popleft()
                        if self._bar_used:
                            started = self._bar_gone.is_set()
                        else:  # no power box: the ball has left its place
                            away = find_white_ball(rgb, radius * scale, ball, radius * scale) is None
                            gone = gone + 1 if away else 0
                            started = gone >= 3
                        if started:
                            shot_at = now
                            self._moving.emit()
                        elif now - began > ARM_TIMEOUT:
                            self._done.emit(None, "no shot seen")
                            return
                    else:
                        if self._bar_used:
                            if self._bar_back.is_set():
                                break
                        else:
                            small = rgb[::4, ::4].astype(np.int16)
                            changed = last_small is None or (np.abs(small - last_small).max(2) > 40).sum() > 12
                            last_small = small
                            still_since = None if changed else (still_since or now)
                            if still_since and now - still_since > 1.0:
                                break
                        if now - shot_at > MAX_SHOT:
                            break
                    time.sleep(max(0.0, 1 / CAPTURE_FPS - (time.perf_counter() - t0)))
            if stop.is_set():
                return
            found = self._analyse(list(shots), radius * scale, ball, stop)
            if stop.is_set():
                return
            if found is None:
                self._done.emit(None, "ball movement not found, see recordings/debug_frames")
                return
            samples, lost, ball_tracks = found
            samples = [(t, x / scale, y / scale) for t, x, y in samples]
            for track in ball_tracks:
                track["samples"] = [(t, x / scale, y / scale) for t, x, y in track["samples"]]
            self._done.emit((samples, rect, radius, lost, ball_tracks), "")
        except Exception as ex:  # noqa: BLE001
            log.exception("Recorder failed")
            self._done.emit(None, str(ex))

    def _analyse(self, shots, r_px, ball, stop):
        """Track the cue ball AND every detected object ball through the shot."""
        import cv2

        folder = FOLDER / "debug_frames"
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.jpg"):
            old.unlink()

        use_ai = bool(self.o.flags["yolo_detect"]) and vision.yolo_available()
        cue_points, cue_prev, cue_last_jpg, cue_missed = [], ball, None, 0
        self._model_hits = 0
        # Each track is one physical ball. Greedy motion-predicted matching keeps IDs
        # stable across frames, including brief detector misses and ball collisions.
        tracks = []
        next_id = 1
        allowed = set(getattr(vision, "BALL_CLASSES", ()))
        allowed.update({"cue ball", "solid ball", "stripe ball", "black ball", "solid", "stripe"})

        for i, (at, jpg) in enumerate(shots):
            if stop.is_set():
                return None
            if i % 10 == 0:
                self._progress.emit(i, len(shots))
            data = jpg.tobytes()
            img = cv2.imdecode(jpg, cv2.IMREAD_COLOR)
            rgb = np.ascontiguousarray(img[:, :, ::-1])
            dets = vision.detect_objects(rgb, conf=0.1, imgsz=1280) if use_ai and data != cue_last_jpg else []
            if data != cue_last_jpg:
                cue_last_jpg = data
                p = self._find_one(rgb, r_px, cue_prev, use_ai, dets=dets)
            else:
                p = cue_points[-1][1:] if cue_points else None

            if p is None:
                cue_missed += 1
            else:
                cue_missed = 0
                cue_prev = p
                cue_points.append((at, p[0], p[1]))

            # Keep all genuine ball detections, not just the white cue ball.
            found = []
            if use_ai:
                for d in dets:
                    name = d.name.replace("_", " ").lower()
                    if name not in allowed:
                        continue
                    if not (r_px <= max(d.w, d.h) <= 4.4 * r_px):
                        continue
                    if not (0 <= d.cx < rgb.shape[1] and 0 <= d.cy < rgb.shape[0]):
                        continue
                    # The model can label the cue ball as a stripe/solid. White pixels
                    # in the centre are a useful cue-ball hint, but do not discard it.
                    found.append({"name": name, "x": float(d.cx), "y": float(d.cy),
                                  "conf": float(d.conf), "cue": name == "cue ball" or
                                  (name in ("stripe", "solid", "stripe ball", "solid ball") and
                                   white_share(rgb, (d.cx, d.cy), r_px) > 0.78)})

            # Merge duplicate/overlapping model boxes for the same physical ball.
            found.sort(key=lambda q: -q["conf"])
            unique = []
            for d in found:
                if all(math.dist((d["x"], d["y"]), (q["x"], q["y"])) > 1.15 * r_px for q in unique):
                    unique.append(d)

            # Match detections to recent tracks using predicted positions.
            pairs = []
            for ti, tr in enumerate(tracks):
                dt = at - tr["last_t"]
                vx = vy = 0.0
                if dt < 0.25 and len(tr["samples"]) >= 2:
                    a, b = tr["samples"][-2:]
                    span = max(1e-4, b[0] - a[0])
                    vx, vy = (b[1] - a[1]) / span, (b[2] - a[2]) / span
                pred = (tr["last_x"] + vx * dt, tr["last_y"] + vy * dt)
                limit = min(12 * r_px, 4 * r_px + math.hypot(vx, vy) * max(dt, 0.0) * 1.5)
                for di, d in enumerate(unique):
                    dist = math.dist(pred, (d["x"], d["y"]))
                    if dist <= limit:
                        # A cue-class match is a small preference, not a hard identity rule.
                        penalty = 0.0 if tr["is_cue"] == d["cue"] else 0.35 * r_px
                        pairs.append((dist + penalty, ti, di))
            pairs.sort()
            used_t, used_d = set(), set()
            for _, ti, di in pairs:
                if ti in used_t or di in used_d:
                    continue
                tr, d = tracks[ti], unique[di]
                tr["samples"].append((at, d["x"], d["y"]))
                tr["last_t"], tr["last_x"], tr["last_y"] = at, d["x"], d["y"]
                tr["conf_sum"] += d["conf"]
                if d["cue"]:
                    tr["is_cue"] = True
                if tr["class"] in ("ball", "unknown"):
                    tr["class"] = d["name"]
                used_t.add(ti); used_d.add(di)
            for di, d in enumerate(unique):
                if di in used_d:
                    continue
                tracks.append({"id": next_id, "class": d["name"], "is_cue": d["cue"],
                               "samples": [(at, d["x"], d["y"])], "last_t": at,
                               "last_x": d["x"], "last_y": d["y"], "conf_sum": d["conf"]})
                next_id += 1

            # Debug frames: cue red; other detected balls green; labels show track IDs.
            for tr in tracks:
                if at - tr["last_t"] > 0.05:
                    continue
                colour = (0, 0, 255) if tr["is_cue"] else (0, 220, 0)
                cv2.circle(img, (int(tr["last_x"]), int(tr["last_y"])), int(r_px * 1.3), colour, 2)
                cv2.putText(img, ("C" if tr["is_cue"] else "B") + str(tr["id"]),
                            (int(tr["last_x"] + r_px), int(tr["last_y"])),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, colour, 1, cv2.LINE_AA)
            cv2.imwrite(str(folder / f"{i:04d}_{int((at - shots[0][0]) * 1000):05d}ms.jpg"), img)

        # Remove isolated one-frame tracks and one-frame jumps.
        ball_tracks = []
        for tr in tracks:
            samples = tr["samples"]
            if not samples:
                continue
            clean = [samples[0]]
            for j in range(1, len(samples) - 1):
                q = samples[j]
                if min(math.dist(q[1:], samples[j - 1][1:]),
                       math.dist(q[1:], samples[j + 1][1:])) > 8 * r_px and \
                        math.dist(samples[j - 1][1:], samples[j + 1][1:]) < 8 * r_px:
                    continue
                clean.append(q)
            clean.append(samples[-1])
            distance = sum(math.dist(a[1:], b[1:]) for a, b in zip(clean, clean[1:]))
            ball_tracks.append({"ball_id": tr["id"], "class": tr["class"],
                                "is_cue_ball": bool(tr["is_cue"]), "samples": clean,
                                "moving": distance > 0.5 * r_px,
                                "detections": len(clean)})

        # Preserve the original cue-ball path as the top-level record for calibrate.py.
        keep = [q for i, q in enumerate(cue_points)
                if not (0 < i < len(cue_points) - 1
                        and min(math.dist(q[1:], cue_points[i - 1][1:]),
                                math.dist(q[1:], cue_points[i + 1][1:])) > 8 * r_px
                        and math.dist(cue_points[i - 1][1:], cue_points[i + 1][1:]) < 8 * r_px)]
        away = [math.dist(q[1:], ball) > START_MOVE * r_px for q in keep]
        home = away.index(False) if False in away else 0
        first = next((j for j in range(home + 1, len(keep)) if all(away[j:j + 3])), None)
        if first is None:
            return None
        cue_samples = keep[max(first - 1, 0):]
        # Ensure the cue track is explicitly represented even if the model's class label varied.
        if not any(t["is_cue_ball"] for t in ball_tracks):
            ball_tracks.append({"ball_id": 0, "class": "cue ball", "is_cue_ball": True,
                                "samples": cue_samples, "moving": True, "detections": len(cue_samples)})
        return cue_samples, cue_missed > 30, ball_tracks

    def _find_one(self, rgb, r_px, prev, use_ai, dets=None):
        if use_ai:
            dets = vision.detect_objects(rgb, conf=0.1, imgsz=1280) if dets is None else dets
            found = [d for d in dets if d.name == "cue ball"] or [
                d for d in dets
                if d.name in ("stripe", "solid", "ghost_ball", "stripe ball", "solid ball")
                and white_share(rgb, (d.cx, d.cy), r_px) > 0.75]
            if found:
                self._model_hits += 1
                d = max(found, key=lambda d: d.conf - 0.0002 * math.dist((d.cx, d.cy), prev))
                return find_white_ball(rgb, r_px, (d.cx, d.cy), r_px) or (d.cx, d.cy)
            return find_white_ball(rgb, r_px, prev, 3 * r_px)
        return find_white_ball(rgb, r_px, prev, 6 * r_px) or find_white_ball(rgb, r_px)

    def _watch_power(self):
        if time.perf_counter() < self._spin.until:  # spin window: ignore the bar
            self._bar_since = (True, time.monotonic())
            self._bar_gone.clear()
            return
        p = self.o.power.meter.percent if self.o.flags["power_box"] else None
        if self.state == "armed":
            self._powers = [*self._powers[-200:], p]
        self._follow_bar(p is not None, time.monotonic())

    def _follow_bar(self, visible, now):
        """The bar disappears while the shot is running and comes back when it is over."""
        if visible != self._bar_since[0]:
            self._bar_since = (visible, now)
        held = now - self._bar_since[1]
        if not visible and held >= BAR_GONE:
            self._bar_gone.set()
        elif visible and held >= BAR_BACK and self._bar_gone.is_set():
            self._bar_back.set()

    def _power_used(self):
        """Last power the cue was HELD at (ignores values seen while the cue springs back)."""
        v = self._powers
        for i in range(len(v) - 1, 1, -1):
            a = v[i - 2:i + 1]
            if None not in a and min(a) >= 2 and max(a) - min(a) < 0.5:
                return a[-1]
        return next((x for x in reversed(v) if x is not None and x >= 2), None)

    def _on_moving(self):
        if self.state == "armed":
            self.state = "moving"  # the power timer keeps running: it watches for the bar
            self.o.update()

    def _on_done(self, data, error):
        if not self.busy:  # cancelled meanwhile
            return
        if data is None:
            self._finish(error)
            return
        samples, rect, radius, lost, ball_tracks = data
        raw = self._power_used()
        try:
            rec = build_record(samples, rect, radius, {
                "power": None if raw is None else round(power.shown(raw), 2),
                "power_raw": raw,
                "spin": self._spin.take(),
                "pictures": self._done_count[1],
                "bar_used": self._bar_used,
                "found_by_model": self._model_hits,  # 0 = best.pt did not help, colour search only
                "ball_lost": lost,  # True = probably potted
                "table_width_px": round(rect[2] - rect[0], 1),
                "ball_radius_px": round(radius, 2),
                "time": datetime.now().isoformat(timespec="seconds"),
            })
            # Add an independently measured path for every detected ball.
            rec["balls"] = []
            for track in ball_tracks:
                ball_rec = build_record(track["samples"], rect, radius, {
                    "ball_id": track["ball_id"], "class": track["class"],
                    "is_cue_ball": track["is_cue_ball"], "moving": track["moving"],
                    "detections": track["detections"],
                })
                rec["balls"].append(ball_rec)
            rec["ball_count"] = len(rec["balls"])
            rec["moving_ball_count"] = sum(1 for b in rec["balls"] if b["moving"])
            save_record(rec)
        except Exception as ex:  # noqa: BLE001
            log.exception("Could not save the shot")
            self._finish(f"not saved: {ex}")
            return
        self.total = count_records()
        hits = rec["bounces"]
        text = f"saved: {rec['ball_count']} balls ({rec['moving_ball_count']} moved), " \
               f"power {rec['power'] if raw is not None else '?'}%, speed {rec['start_speed']}, " \
               f"{len(hits)} cue-rail hit(s), {rec['fps']} fps"
        if hits:
            h = hits[0]
            text += f" | 1st {h['rail']}: in {h['angle_in']}° out {h['angle_out']}°, " \
                    f"speed {h['speed_in']} → {h['speed_out']}"
        self._finish(text)

    def _on_progress(self, done, total):
        if self.busy:
            self.state = "processing"
            self._done_count = (done, total)
            self._power_timer.stop()
            self.o.update()

    def _finish(self, message):
        self.state = "ready"
        self.last = message
        self._power_timer.stop()
        self.o.update()

    # ---------------- status at the bottom of the overlay ----------------
    def status(self):
        head = {"ready": "Ready to record (press R)", "arming": "Getting ready...",
                "armed": "● Recording: shoot now (R = cancel)", "moving": "● Taking pictures of the shot...",
                "processing": "Finding the ball: {} of {} pictures (R = cancel)".format(*self._done_count)}[self.state]
        return f"{head}  --  total records = {self.total}"

    def paint(self, painter):
        font = QtGui.QFont(self.o.font())
        font.setPointSizeF(10.0)
        painter.setFont(font)
        fm = QtGui.QFontMetricsF(font)
        lines = [self.status()]
        if self.last and not self.busy:
            lines.insert(0, self.last)
        # keep the text below the table when there is room, so it is never in the pictures
        y = min(self.o.table_rect.bottom() + 10, self.o.height() - 30 * len(lines))
        for text in lines:
            w = fm.horizontalAdvance(text) + 34
            self.o._pill(painter, QtCore.QRectF((self.o.width() - w) / 2, y, w, 26), text, accent=True)
            y += 30