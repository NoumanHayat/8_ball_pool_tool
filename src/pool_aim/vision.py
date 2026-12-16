"""Optional ball finder for Pool Aim.

Used only when you click to drop a circle with "Auto-centre on ball" switched on, or when
you press P (auto-target). It looks at one small screenshot, finds the ball(s) there, and
returns the centre. Nothing is saved, sent anywhere, or kept afterwards
(except a debug picture if you set the environment variable POOL_AIM_DEBUG=1).

Needs:  pip install opencv-python-headless numpy
"""

from __future__ import annotations

import math
import os
import tempfile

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
#  All balls on the table (used by P / auto-target)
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


def detect_aim_direction(rgb, start, r_px, max_start_distance=None):
    """Detect the game's bright, low-saturation aiming line near the cue-ball centre.

    Returns a unit direction (ux, uy), oriented away from `start`, or None.
    The overlay's own line must be hidden during capture so this detects the game guide.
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
    for item in lines[:, 0, :]:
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
        candidates.append((score, ux, uy))

    if not candidates:
        return None
    _, ux, uy = max(candidates, key=lambda v: v[0])
    return (float(ux), float(uy))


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