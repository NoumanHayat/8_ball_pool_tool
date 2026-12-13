"""Optional ball finder for Pool Aim.

Used only when you click to drop a circle with "Auto-centre on ball" switched on.
It looks at one small screenshot crop around that click, finds the ball there, and returns
its centre. Nothing is saved, sent anywhere, or kept after the click.

Needs:  pip install opencv-python-headless numpy
"""

from __future__ import annotations

import math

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