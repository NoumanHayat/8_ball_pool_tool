"""Optional ball finder for Pool Aim.

Used only when you click to drop a circle with "Auto-centre on ball" switched on, when
you press P (auto-target), or when you use React shot (E / W / U). It looks at one small
screenshot, finds the ball(s) there, and returns the centre. Nothing is saved, sent
anywhere, or kept afterwards (except a debug picture if you set the environment variable
POOL_AIM_DEBUG=1).

Needs:  pip install opencv-python-headless numpy
Optional (much better ball finding): pip install ultralytics   and put your trained best.pt in
        pool_aim/models/best.pt   (or set POOL_AIM_MODEL=/path/to/best.pt)
"""

from __future__ import annotations

import importlib.util
import math
import os
import tempfile
from pathlib import Path
from typing import NamedTuple

try:
    import cv2
    import numpy as np
except ImportError:  # feature simply stays unavailable
    cv2 = None
    np = None


def available() -> bool:
    return cv2 is not None


def qimage_to_rgb(img):
    """QImage -> HxWx3 uint8 RGB array."""
    from PyQt5 import QtGui

    img = img.convertToFormat(QtGui.QImage.Format_RGB888)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    ptr = img.constBits()
    ptr.setsize(h * bpl)
    arr = np.frombuffer(ptr, np.uint8).reshape(h, bpl)[:, : w * 3].reshape(h, w, 3)
    return arr.copy()


# ---------------------------------------------------------------------------
#  Single ball under a click (used by "Auto-centre on ball")
# ---------------------------------------------------------------------------
def find_ball(rgb, click, r_px):
    """Return (cx, cy, r) in crop pixels of the ball under `click`, or None.

    1) Hough circle search sized around the expected ball radius.
    2) Fallback: segment whatever differs from the felt around the click.
    """
    cx0, cy0 = click
    gray = cv2.medianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), 5)
    circles = cv2.HoughCircles(
        gray,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(4.0, r_px * 0.8),
        param1=100,
        param2=16,
        minRadius=max(3, int(r_px * 0.6)),
        maxRadius=max(5, int(r_px * 1.6)),
    )
    if circles is not None:
        best = None
        for x, y, r in circles[0]:
            d = math.hypot(x - cx0, y - cy0)
            if d <= r * 1.05 and (best is None or d < best[3]):
                best = (float(x), float(y), float(r), d)
        if best:
            return best[:3]
    return _by_colour(rgb, click, r_px)


def _by_colour(rgb, click, r_px):
    h, w = rgb.shape[:2]
    x, y = int(round(click[0])), int(round(click[1]))
    if not (0 <= x < w and 0 <= y < h):
        return None
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, axis=0)
    diff = np.linalg.norm(rgb.astype(np.float32) - bg, axis=2)
    mask = (diff > 45).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    _, labels, _, _ = cv2.connectedComponentsWithStats(mask)
    lab = labels[y, x]
    if lab == 0:
        return None
    comp = (labels == lab).astype(np.uint8)
    cnts, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    (ex, ey), er = cv2.minEnclosingCircle(max(cnts, key=cv2.contourArea))
    if not (0.5 * r_px <= er <= 1.7 * r_px):
        return None
    return float(ex), float(ey), float(er)


# ---------------------------------------------------------------------------
#  All balls on the table (used by P / auto-target and React shot)
# ---------------------------------------------------------------------------
def _ellipse(k):
    k = max(1, int(k))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def find_balls(rgb, r_px, exclude=(), bounds=None, threshold=38.0):
    """Find every ball-sized disc that differs from the felt.

    rgb        HxWx3 screenshot of the table
    r_px       expected ball radius in pixels
    exclude    iterable of (x, y, radius) areas to ignore (pockets)
    bounds     (left, top, right, bottom) in pixels; only keep balls inside
    threshold  how different from the local felt colour a pixel must be (0-441)

    Returns a list of (cx, cy, strength) where strength is the disc radius found.

    How it works: estimate the felt colour locally (a big median filter on a shrunken
    copy ignores balls but follows shading), mark pixels that differ, then take peaks of
    the distance transform. A ball is a blob whose widest point is about one ball radius,
    so touching balls, highlights and stripes still give one clean peak each.
    """
    h, w = rgb.shape[:2]
    img = cv2.GaussianBlur(rgb, (3, 3), 0)

    scale = 4
    small = cv2.resize(img, (max(1, w // scale), max(1, h // scale)), interpolation=cv2.INTER_AREA)
    k = max(5, int(r_px * 6 / scale))
    if k % 2 == 0:
        k += 1
    bg_small = cv2.medianBlur(small, k)
    bg = cv2.resize(bg_small, (w, h), interpolation=cv2.INTER_LINEAR)

    diff = np.linalg.norm(img.astype(np.float32) - bg.astype(np.float32), axis=2)
    mask = (diff > threshold).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _ellipse(3))
    # Drop anything thinner than ~a ball: the game's white aim line, its small ring,
    # cue-stick studs. Balls are wide discs, so they survive.
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, _ellipse(r_px * 0.9))

    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    local_max = cv2.dilate(dist, _ellipse(int(r_px * 1.2) * 2 + 1))
    # upper limit is generous because dark ball shadows make blobs wider than the ball
    peaks = (dist >= local_max - 1e-3) & (dist >= 0.7 * r_px) & (dist <= 1.8 * r_px)
    peaks = peaks.astype(np.uint8)

    n, _, _, cents = cv2.connectedComponentsWithStats(peaks)
    balls = []
    for i in range(1, n):
        cx, cy = float(cents[i][0]), float(cents[i][1])
        if bounds is not None:
            l, t, r, b = bounds
            if not (l <= cx <= r and t <= cy <= b):
                continue
        if any(math.hypot(cx - ex, cy - ey) <= er for ex, ey, er in exclude):
            continue
        strength = float(dist[int(round(cy)), int(round(cx))])
        balls.append((cx, cy, strength))

    # merge duplicates closer than one ball radius, keep the stronger one
    balls.sort(key=lambda b: -b[2])
    kept = []
    for b in balls:
        if all(math.hypot(b[0] - k_[0], b[1] - k_[1]) > r_px for k_ in kept):
            kept.append(b)
    return kept


# ---------------------------------------------------------------------------
#  AI ball finder (YOLOv8 model trained on 8 Ball Pool screenshots)
# ---------------------------------------------------------------------------
# Class names exactly as they are in the trained model (compared lower-case).
BALL_CLASSES = {"black ball", "solid ball", "stripe ball", "cue ball", "target ball", "solid", "stripe"}

_MODEL = None
_MODEL_PATH = None
_MODEL_BROKEN = False
_DEVICE = None


class Detection(NamedTuple):
    name: str  # lower-case class name
    cx: float
    cy: float
    w: float
    h: float
    conf: float


class Scene(NamedTuple):
    balls: list  # [(cx, cy, strength)] every ball found, same format as find_balls()
    cue: tuple | None  # (cx, cy, strength) the white ball
    target: tuple | None  # (cx, cy, strength) the ball the game marks as the target
    source: str  # "ai" or "classic"
    target_lines: tuple = ()  # [(cx, cy, w, h)] boxes of the game's "Target line", most confident first
    target_dir: tuple | None = None  # unit vector the target ball will travel


def model_path():
    """Where best.pt is, or None. POOL_AIM_MODEL wins, then pool_aim/models, pool_aim/, the working folder."""
    here = Path(__file__).resolve().parent
    cands = []
    env = os.environ.get("POOL_AIM_MODEL")
    if env:
        cands.append(Path(env).expanduser())
    cands += [here / "models" / "best.pt", here / "best.pt", Path.cwd() / "models" / "best.pt", Path.cwd() / "best.pt"]
    for c in cands:
        if c.is_file():
            return str(c)
    return None


def yolo_available() -> bool:
    """True when opencv, ultralytics and a best.pt are all present (and the model did not fail to load)."""
    return (
        cv2 is not None
        and not _MODEL_BROKEN
        and importlib.util.find_spec("ultralytics") is not None
        and model_path() is not None
    )


def model_loaded() -> bool:
    return _MODEL is not None


def _pick_device():
    try:
        import torch

        if torch.backends.mps.is_available():
            return "mps"  # Apple GPU
        if torch.cuda.is_available():
            return 0
    except Exception:  # noqa: BLE001  any torch problem just means "use the CPU"
        pass
    return "cpu"


def _load_model():
    """Load best.pt once (about a second); returns the model or None."""
    global _MODEL, _MODEL_PATH, _MODEL_BROKEN, _DEVICE
    path = model_path()
    if path is None or _MODEL_BROKEN:
        return None
    if _MODEL is not None and _MODEL_PATH == path:
        return _MODEL
    try:
        from ultralytics import YOLO

        _MODEL = YOLO(path)
        _MODEL_PATH = path
        _DEVICE = _pick_device()
    except Exception:  # noqa: BLE001
        _MODEL, _MODEL_BROKEN = None, True
        return None
    return _MODEL


def detect_objects(rgb, conf=0.35, imgsz=960):
    """Run the model on an RGB array. Returns a list of Detection (centre + size in pixels of `rgb`)."""
    global _DEVICE
    model = _load_model()
    if model is None:
        return []
    bgr = np.ascontiguousarray(rgb[:, :, ::-1])  # ultralytics treats numpy images as BGR (OpenCV style)
    res = None
    for dev in (_DEVICE, "cpu"):
        try:
            res = model.predict(bgr, conf=conf, imgsz=imgsz, device=dev, verbose=False)[0]
            _DEVICE = dev
            break
        except Exception:  # noqa: BLE001  e.g. an MPS operator is missing: retry once on the CPU
            if dev == "cpu":
                return []
    if res is None or res.boxes is None:
        return []
    names = res.names
    out = []
    for box in res.boxes:
        x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
        name = str(names[int(box.cls[0])]).lower()
        out.append(Detection(name, (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1, float(box.conf[0])))
    return out


def add_guide(scene, dets, r_px):
    """Target ball position + travel direction from the ghost ball and target line start/end."""

    def best(test):
        found = [d for d in dets if test(d.name.replace("_", " "))]
        d = max(found, key=lambda d: d.conf, default=None)
        return None if d is None else (d.cx, d.cy)

    ghost = best(lambda n: "ghost" in n)
    start = best(lambda n: "line start" in n and "deflect" not in n)
    end = best(lambda n: "line end" in n and "deflect" not in n)
    centre = scene.target[:2] if scene.target else start
    if centre is None:
        return scene

    def unit(a, b, min_len):
        if a is None or b is None:
            return None
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        return None if d < min_len else ((b[0] - a[0]) / d, (b[1] - a[1]) / d)

    contact = unit(ghost, centre, r_px)  # line of centres: rough, but never backwards
    direction = None
    for tail in (start, centre):  # best: start -> end, then target ball -> end
        u = unit(tail, end, r_px)
        if u and (contact is None or u[0] * contact[0] + u[1] * contact[1] > 0):
            direction = u
            break
    direction = direction or contact
    if direction is None:
        return scene
    target = scene.target or (centre[0], centre[1], r_px)
    return scene._replace(target=target, target_dir=direction)


def scene_from_detections(dets, r_px, exclude=(), bounds=None):
    """Turn raw detections into a Scene (pure function, no model needed).

    * keeps only ball classes of a believable size, inside `bounds`, not sitting in a pocket
    * the "Target ball" detection is the same physical ball as whichever colour box overlaps it,
      so the overlapping box is dropped and the target wins
    * the cue ball is the most confident "cue ball" detection
    """
    keep = []
    for d in dets:
        if d.name not in BALL_CLASSES:
            continue
        if not (r_px * 1.0 <= max(d.w, d.h) <= r_px * 4.4):  # a ball is ~2 radii wide
            continue
        if bounds is not None:
            l, t, r, b = bounds
            if not (l <= d.cx <= r and t <= d.cy <= b):
                continue
        if any(math.hypot(d.cx - ex, d.cy - ey) <= er for ex, ey, er in exclude):
            continue
        keep.append(d)

    targets = sorted((d for d in keep if d.name == "target ball"), key=lambda d: -d.conf)
    target = targets[0] if targets else None
    if target is not None:
        keep = [
            d
            for d in keep
            if d is target or d.name == "target ball" or math.hypot(d.cx - target.cx, d.cy - target.cy) > r_px
        ]

    # one ball = one detection: merge overlaps, keep the most confident (target ball always survives)
    keep.sort(key=lambda d: (d is not target, -d.conf))
    kept = []
    for d in keep:
        if all(math.hypot(d.cx - k.cx, d.cy - k.cy) > r_px for k in kept):
            kept.append(d)

    def tup(d):
        return (d.cx, d.cy, max(d.w, d.h) / 2.0)

    cues = sorted((d for d in kept if d.name == "cue ball"), key=lambda d: -d.conf)
    lines = sorted((d for d in dets if d.name == "target line"), key=lambda d: -d.conf)
    scene = Scene(
        balls=[tup(d) for d in kept],
        cue=tup(cues[0]) if cues else None,
        target=tup(target) if target is not None and target in kept else None,
        source="ai",
        target_lines=tuple((d.cx, d.cy, d.w, d.h) for d in lines),
    )
    return add_guide(scene, dets, r_px)


def locate_scene(rgb, r_px, exclude=(), bounds=None, threshold=38.0, use_ai=True, conf=0.35, imgsz=960):
    """Find the balls, the cue ball and the target ball in one go.

    Uses the AI model when it is available and finds something; otherwise falls back to the colour-based
    finder (find_balls + find_cue_ball), so the overlay keeps working without best.pt.
    """
    if use_ai and yolo_available():
        scene = scene_from_detections(detect_objects(rgb, conf=conf, imgsz=imgsz), r_px, exclude, bounds)
        if scene.balls:
            if os.environ.get("POOL_AIM_DEBUG"):
                debug_dump_ai(rgb, scene)
            return scene
    balls = find_balls(rgb, r_px, exclude=exclude, bounds=bounds, threshold=threshold)
    return Scene(balls=balls, cue=find_cue_ball(rgb, balls, r_px), target=None, source="classic")


def target_line_direction(rgb, line_box, target_xy, cue_xy, r_px):
    """Direction the target ball will travel, read from the game's "Target line" (the line crossing the ball).

    line_box   (cx, cy, w, h) box the AI drew around the Target line
    target_xy  centre of the target ball
    cue_xy     centre of the cue ball (the line is oriented AWAY from it), or None when there is no
               usable cue ball (for example C is already sitting on the target ball)

    The AI box only says where the line is. The exact angle comes from the white pixels inside the box: the
    box diagonal that holds more white pixels is the line's axis, and a robust line fit on those pixels gives the
    precise direction. Returns a unit vector (ux, uy) in crop pixels, or None when the box does not hold a line
    that passes through the target ball.
    """
    cx, cy, w, h = (float(v) for v in line_box)
    H, W = rgb.shape[:2]
    pad = r_px
    x0, x1 = max(0, int(cx - w / 2 - pad)), min(W, int(cx + w / 2 + pad) + 1)
    y0, y1 = max(0, int(cy - h / 2 - pad)), min(H, int(cy + h / 2 + pad) + 1)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return None
    roi = rgb[y0:y1, x0:x1]
    hsv = cv2.cvtColor(roi, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
    ys, xs = np.nonzero((gray >= 175) & (hsv[:, :, 1] <= 105))
    if len(xs) < 8:
        return None
    pts = np.column_stack([xs + x0, ys + y0]).astype(np.float32)

    best = None
    band = max(2.0, r_px * 0.5)
    for sx in (1.0, -1.0):  # the two diagonals of the box
        n = math.hypot(w * sx, h)
        if n < 1e-6:
            return None
        ux, uy = w * sx / n, h / n
        side = np.abs((pts[:, 0] - cx) * uy - (pts[:, 1] - cy) * ux)
        near = side <= band
        if best is None or int(near.sum()) > best[0]:
            best = (int(near.sum()), near)
    near_pts = pts[best[1]]
    if len(near_pts) < 8:
        return None
    vx, vy, px, py = (float(v) for v in cv2.fitLine(near_pts, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel())

    tx, ty = float(target_xy[0]), float(target_xy[1])
    # the real Target line goes through the ball CENTRE; the arriving cue line misses it by 2r*sin(cut)
    if abs((tx - px) * vy - (ty - py) * vx) > r_px * 0.5:
        return None
    extent = near_pts @ np.array([vx, vy], np.float32)
    if float(extent.max() - extent.min()) < r_px * 1.5:
        return None  # too short to trust

    cue_ok = (
        cue_xy is not None
        and math.hypot(tx - float(cue_xy[0]), ty - float(cue_xy[1])) > r_px * 2.5
    )
    if cue_ok:
        # point away from the cue ball
        if vx * (tx - float(cue_xy[0])) + vy * (ty - float(cue_xy[1])) < 0:
            vx, vy = -vx, -vy
    else:
        # no usable cue ball (C is already on the target): the ball travels toward the LONG side
        # of the line (the stub); the short side is just the ring where the cue ball touches
        rel = (near_pts - np.array([tx, ty], np.float32)) @ np.array([vx, vy], np.float32)
        if float(rel.max()) < float(-rel.min()):
            vx, vy = -vx, -vy
    return (vx, vy)


def debug_dump_ai(rgb, scene):
    """Save what the AI saw to <temp>/pool_aim_debug_ai.png (target = green, cue = white, others = red)."""
    img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR).copy()
    for x, y, r in scene.balls:
        colour = (0, 0, 255)
        if scene.cue is not None and (x, y) == scene.cue[:2]:
            colour = (255, 255, 255)
        if scene.target is not None and (x, y) == scene.target[:2]:
            colour = (0, 255, 0)
        cv2.circle(img, (int(x), int(y)), int(max(r, 4)), colour, 2)
    path = os.path.join(tempfile.gettempdir(), "pool_aim_debug_ai.png")
    cv2.imwrite(path, img)
    return path


def detect_aim_direction(rgb, start, r_px, max_start_distance=None, balls=None, ignore_balls=False):
    """Detect the game's bright, low-saturation aiming line near the cue-ball centre.

    Returns a unit direction (ux, uy), oriented away from `start`, or None.
    The overlay's own line must be hidden during capture so this detects the game guide.

    ignore_balls=False (bank shot / auto-target): lines that run into another ball are
        dropped, because they are the line ARRIVING at a target ball.
    ignore_balls=True (React shot): keep them. There the line leaving the cue ball is
        exactly what we want, whether it runs straight into a ball or off a rail first.
    """
    h, w = rgb.shape[:2]
    if h < 2 or w < 2:
        return None

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    mask = ((gray >= 175) & (hsv[:, :, 1] <= 105)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _ellipse(3))

    min_len = max(int(r_px * 3.0), int(min(h, w) * 0.06))
    max_gap = max(5, int(r_px * 1.5))
    lines = cv2.HoughLinesP(
        mask, 1, np.pi / 180.0,
        threshold=max(18, int(r_px * 1.5)),
        minLineLength=min_len,
        maxLineGap=max_gap,
    )
    if lines is None:
        return None

    sx, sy = float(start[0]), float(start[1])
    max_near = max_start_distance if max_start_distance is not None else r_px * 3.5
    candidates = []
    for item in lines.reshape(-1, 4):
        x1, y1, x2, y2 = map(float, item)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < min_len:
            continue
        ux, uy = dx / length, dy / length
        side = abs((sx - x1) * uy - (sy - y1) * ux)
        if side > r_px * 1.7:
            continue
        t1 = (x1 - sx) * ux + (y1 - sy) * uy
        t2 = (x2 - sx) * ux + (y2 - sy) * uy
        if (t1 + t2) < 0:
            ux, uy = -ux, -uy
            t1, t2 = -t1, -t2
        nearest_along = min(abs(t1), abs(t2))
        if nearest_along > max_near or max(t1, t2) <= 0:
            continue
        score = length - side * 2.0 - nearest_along * 1.5
        candidates.append((score, ux, uy, nearest_along, max(t1, t2)))

    if not candidates:
        return None

    if ignore_balls:
        clean = candidates
    else:
        # The game draws TWO white lines around the target ball: a long one ARRIVING from the
        # cue ball and a short one LEAVING the ball. The arriving line, followed in the direction
        # we picked, runs back into the cue ball (and the cue stick's studs). The outgoing line
        # runs into empty felt. So drop any candidate that has another ball sitting along it.
        others = list(balls) if balls else []
        if others:
            nearest_b = min(others, key=lambda b: math.hypot(b[0] - sx, b[1] - sy))
            if math.hypot(nearest_b[0] - sx, nearest_b[1] - sy) <= r_px * 2.5:
                others.remove(nearest_b)

        def runs_into_ball(ux, uy, far):
            for bx, by, _s in others:
                along = (bx - sx) * ux + (by - sy) * uy
                side = abs((bx - sx) * uy - (by - sy) * ux)
                if r_px * 1.5 < along <= far + r_px * 2 and side <= r_px * 1.2:
                    return True
            return False

        clean = [c for c in candidates if not runs_into_ball(c[1], c[2], c[4])]
        if not clean:
            return None  # only the arriving line was seen; better to say so than aim backwards
    close = [c for c in clean if c[3] <= r_px * 1.6]
    pool = close if close else clean
    _, ux, uy, _, _ = max(pool, key=lambda v: v[0])
    return (float(ux), float(uy))


def detect_target_and_path(rgb, cue_xy, r_px, balls, target_hint=None):
    """Find the ball the game's guide hits, and the direction that ball will travel.

    The game draws a long line from the cue ball to the target ball (plus a small ring),
    and a SHORT line starting at the target ball's centre showing where that ball will go.
    This looks for that short line: a white segment with one end on a ball (not the cue ball)
    that points away from the cue ball.

    `target_hint` (cx, cy, ...) is the ball the AI marked as the target; when given, only that ball is considered.

    Returns ((ball_cx, ball_cy), (ux, uy)) in crop pixels, or None.
    """
    h, w = rgb.shape[:2]
    if target_hint is not None:
        balls = [tuple(target_hint[:2]) + (r_px,)]
    if h < 2 or w < 2 or not balls:
        return None

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    mask = ((gray >= 175) & (hsv[:, :, 1] <= 105)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _ellipse(3))

    min_len = max(int(r_px * 2.2), 12)
    lines = cv2.HoughLinesP(
        mask, 1, np.pi / 180.0,
        threshold=max(14, int(r_px * 1.2)),
        minLineLength=min_len,
        maxLineGap=max(5, int(r_px * 1.0)),
    )
    if lines is None:
        return None

    cx0, cy0 = float(cue_xy[0]), float(cue_xy[1])
    # drop the cue ball itself from the candidate target balls
    targets = [b for b in balls if math.hypot(b[0] - cx0, b[1] - cy0) > r_px * 1.5]
    if not targets:
        return None

    def seg_dist(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-9:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

    best = None  # (score, ball, (ux, uy))
    for item in lines.reshape(-1, 4):
        x1, y1, x2, y2 = map(float, item)
        length = math.hypot(x2 - x1, y2 - y1)
        if length < min_len:
            continue
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        for bx, by, _s in targets:
            # which way would the ball travel? away from the cue ball
            away_x, away_y = bx - cx0, by - cy0
            # Hough often merges the arriving line and the short outgoing line into ONE long
            # segment running through the ball centre. Then the ball sits inside the segment
            # and the outgoing part is the piece beyond it.
            side = abs((bx - x1) * uy - (by - y1) * ux)
            along = (bx - x1) * ux + (by - y1) * uy
            ends = [(x1, y1, x2, y2), (x2, y2, x1, y1)]
            if side <= r_px * 0.6 and r_px * 1.4 < along < length - r_px * 1.4:
                ends = [(bx, by, x2, y2), (bx, by, x1, y1)]
            for (px, py, qx, qy) in ends:
                d_end = math.hypot(px - bx, py - by)
                if d_end > r_px * 1.4:
                    continue
                dirx, diry = qx - px, qy - py
                dl = math.hypot(dirx, diry)
                if dl < r_px * 3.0:
                    continue
                dirx, diry = dirx / dl, diry / dl
                if dirx * away_x + diry * away_y <= 0:
                    continue  # points back towards the cue ball
                if math.hypot(qx - cx0, qy - cy0) <= math.hypot(px - cx0, py - cy0) + r_px:
                    continue  # runs back to the cue ball: this is the arriving line
                if seg_dist(cx0, cy0, px, py, qx, qy) < r_px * 1.2:
                    continue  # passes through the cue ball
                score = dl - d_end * 2.0
                if best is None or score > best[0]:
                    best = (score, (bx, by), (dirx, diry))
    if best is None:
        return None
    return best[1], best[2]


def find_cue_ball(rgb, balls, r_px, exclude_xy=None):
    """Pick the cue ball: the brightest, least coloured ball (cream white).

    `exclude_xy` is a ball centre to skip (the target ball). Returns (cx, cy, strength) or None.
    """
    best = None
    h, w = rgb.shape[:2]
    rr = max(2, int(r_px * 0.6))
    for b in balls:
        if exclude_xy is not None and math.hypot(b[0] - exclude_xy[0], b[1] - exclude_xy[1]) <= r_px * 1.5:
            continue
        x, y = int(round(b[0])), int(round(b[1]))
        patch = rgb[max(0, y - rr): min(h, y + rr + 1), max(0, x - rr): min(w, x + rr + 1)]
        if patch.size == 0:
            continue
        mean = patch.reshape(-1, 3).mean(axis=0)
        score = float(mean.min())  # white = all channels high; coloured / black balls score low
        if score >= 150 and (best is None or score > best[0]):
            best = (score, b)
    return best[1] if best else None


def first_ball_on_line(balls, start, direction, r_px, corridor=None):
    """Pick the first ball hit when travelling from `start` along unit vector `direction`.

    The ball nearest to `start` (within 2.5 radii) is taken to be the cue ball and skipped.
    A ball counts if its centre is within `corridor` pixels of the line.
    Returns (cx, cy, strength) or None.
    """
    corridor = corridor if corridor is not None else r_px * 1.8
    ux, uy = direction
    balls = list(balls)
    if balls:
        nearest = min(balls, key=lambda b: math.hypot(b[0] - start[0], b[1] - start[1]))
        if math.hypot(nearest[0] - start[0], nearest[1] - start[1]) <= r_px * 2.5:
            balls.remove(nearest)

    best = None
    for b in balls:
        along = (b[0] - start[0]) * ux + (b[1] - start[1]) * uy
        side = abs((b[0] - start[0]) * uy - (b[1] - start[1]) * ux)
        if along <= 0 or side > corridor:
            continue
        if best is None or along < best[0]:
            best = (along, b)
    return best[1] if best else None


def nearest_ball(balls, point, max_dist):
    """Return the ball closest to `point` if it is within `max_dist`, else None."""
    best = None
    for b in balls:
        d = math.hypot(b[0] - point[0], b[1] - point[1])
        if d <= max_dist and (best is None or d < best[0]):
            best = (d, b)
    return best[1] if best else None


def debug_dump(rgb, balls, start=None, direction=None, r_px=10.0):
    """Save a picture of what was seen to <temp>/pool_aim_debug.png and return the path."""
    img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR).copy()
    for x, y, _ in balls:
        cv2.circle(img, (int(x), int(y)), int(r_px), (0, 0, 255), 2)
    if start is not None and direction is not None:
        a = (int(start[0]), int(start[1]))
        b = (int(start[0] + direction[0] * 2000), int(start[1] + direction[1] * 2000))
        cv2.line(img, a, b, (0, 255, 0), 1)
    path = os.path.join(tempfile.gettempdir(), "pool_aim_debug.png")
    cv2.imwrite(path, img)
    return path


def detect_game_line(rgb, cue_xy, r_px):
    """Follow the game's thin white guide from the cue ball.

    Returns ((x, y), (ux, uy)): a start point lying on the line and its direction, or None.
    """
    h, w = rgb.shape[:2]
    top = cv2.morphologyEx(rgb.min(axis=2), cv2.MORPH_TOPHAT, _ellipse(int(r_px * 0.6) | 1))
    # the game's guide is pure white; the cue stick is brown / black with a few bright studs
    thin = ((top > 30) & (rgb.min(axis=2) >= 200)).astype(np.uint8)
    mask = cv2.dilate(thin, _ellipse(3))
    c = np.array(cue_xy, np.float64)

    def sample(img, x, y):
        xi, yi = np.rint(x).astype(int), np.rint(y).astype(int)
        ok = (xi >= 0) & (yi >= 0) & (xi < w) & (yi < h)
        return np.where(ok, img[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)], 0)

    ang = np.radians(np.arange(0, 360, 0.25))
    s = np.arange(r_px * 1.5, math.hypot(w, h), 1.0)
    hit = sample(mask, c[0] + np.cos(ang)[:, None] * s, c[1] + np.sin(ang)[:, None] * s) > 0
    last = np.full(len(ang), s[0])
    alive = np.ones(len(ang), bool)
    for j, d in enumerate(s):
        last[alive & hit[:, j]] = d
        alive &= (d - last) <= r_px * 0.8

    picks = []
    for i in np.argsort(-last):
        if last[i] < r_px * 3 or len(picks) == 6:
            break
        if all(abs(math.remainder(ang[i] - ang[k], math.tau)) > 0.06 for k in picks):
            picks.append(i)
    if not picks:
        return None

    # the guide ends in a small ring; the cue stick does not
    t = np.linspace(0, math.tau, 36, endpoint=False)

    def has_ring(i):
        u = np.array([math.cos(ang[i]), math.sin(ang[i])])
        for k in np.linspace(-2.0, 1.4, 18):
            x, y = c + u * (last[i] + k * r_px)
            for f in (0.75, 0.85, 0.95, 1.05):
                if (sample(mask, x + np.cos(t) * r_px * f, y + np.sin(t) * r_px * f) > 0).mean() > 0.6:
                    return True
        return False

    best = next((i for i in picks if has_ring(i)), picks[0])

    # fine fit: find the middle of the line all along its length
    u = np.array([math.cos(ang[best]), math.sin(ang[best])])
    n = np.array([-u[1], u[0]])
    along = np.arange(r_px * 1.5, last[best], 2.0)
    off = np.arange(-r_px * 0.5, r_px * 0.5 + 0.5, 0.5)
    pts = c + u * along[:, None, None] + n * off[None, :, None]
    val = sample(thin, pts[..., 0], pts[..., 1]).astype(float)
    total = val.sum(axis=1)
    good = total > 0
    if good.sum() < 10:
        return (float(c[0]), float(c[1])), (float(u[0]), float(u[1]))
    xs, ys = along[good], (val[good] * off).sum(axis=1) / total[good]
    b, a = np.polyfit(xs, ys, 1)
    keep = np.abs(ys - (a + b * xs)) < 2.0
    if keep.sum() >= 10:
        b, a = np.polyfit(xs[keep], ys[keep], 1)
    start = c + n * a
    d = (u + n * b) / math.hypot(1.0, b)
    return (float(start[0]), float(start[1])), (float(d[0]), float(d[1]))