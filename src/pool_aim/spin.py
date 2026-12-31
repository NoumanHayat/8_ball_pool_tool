"""Read the spin from the game's spin window (big white ball with a red ring).

x, y are the ring centre as a fraction of the big ball's radius.
x: + = right side spin, y: + = top spin, - = back spin.
"""
from __future__ import annotations

import time

import numpy as np

HOLD = 0.5  # seconds the window still counts as open (closing animation, a missed picture)

CENTRE = 0.02  # this close to the middle (part of the radius) counts as no spin


def read_spin(rgb):
    """(x, y) if the spin window is in this picture of the table, else None."""
    found = find_spin(rgb)
    return None if found is None else found[0]


def find_spin(rgb):
    """((x, y), (centre_x, centre_y, radius), (ring_x, ring_y)) in picture pixels, else None."""
    import cv2

    k = min(1.0, 600 / rgb.shape[1])
    img = cv2.resize(np.ascontiguousarray(rgb), None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    a = img.astype(np.int16)

    # 1. a very large round white ball
    white = ((a.min(axis=2) > 110) & (a.max(axis=2) - a.min(axis=2) < 70)).astype(np.uint8)
    # our own green guide lines count as white, so they don't cut the ball into pieces
    r_, g_, b_ = a[..., 0], a[..., 1], a[..., 2]
    white |= ((g_ > 150) & (g_ - r_ > 30) & (g_ >= b_)).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(white)
    big = [s for s in stats[1:n] if s[2] > 0.25 * img.shape[1] and 0.8 < s[3] / s[2] < 1.15]
    if not big:
        return None
    left, top, w = (int(v) for v in max(big, key=lambda s: s[4])[:3])
    radius = w / 2
    cx, cy = left + radius, top + radius  # the bottom is shaded, so measure from the top

    # 2. a red ring inside it
    red = ((a[..., 0] > 150) & (a[..., 1] < 110) & (a[..., 2] < 110)).astype(np.uint8)
    # join the ring again if a guide line crosses it while you drag it
    red = cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(red)
    for x, y, rw, rh, area in stats[1:n]:
        rx, ry = x + rw / 2, y + rh / 2
        if not (0.08 * radius < rw < 0.5 * radius and 0.75 < rw / rh < 1.33):
            continue
        if area > 0.7 * rw * rh or red[int(ry), int(rx)]:  # must have a hole
            continue
        sx, sy = (rx - cx) / radius, (cy - ry) / radius
        if sx * sx + sy * sy <= 1:
            value = (round(float(sx), 3), round(float(sy), 3))
            if sx * sx + sy * sy < CENTRE ** 2:  # a pixel or so off is still the centre
                value = (0.0, 0.0)
            return value, (cx / k, cy / k, radius / k), (float(rx) / k, float(ry) / k)
    return None


class SpinWatch:
    """Remembers the last spin chosen since the previous shot."""

    def __init__(self):
        self.value, self.until = None, 0.0

    def feed(self, rgb, now=None):
        """True while the spin window is open: the caller must not treat this as a shot."""
        now = time.perf_counter() if now is None else now
        found = read_spin(rgb)
        if found is not None:
            self.value, self.until = found, now + HOLD
        return now < self.until

    def take(self):
        """Spin of the shot just played. The game goes back to centre afterwards."""
        v, self.value = self.value, None
        x, y = v or (0.0, 0.0)
        return {"x": x, "y": y, "seen": v is not None}