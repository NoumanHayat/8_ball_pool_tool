"""Find the game table in a screenshot (used by key F). Needs numpy + opencv.

1. Look for a large, bright, one-colour rectangle about twice as wide as high (felt + cushions).
2. On each side, move inwards to the cushion edge: the bright line followed by the dark shadow on the felt.
"""
from __future__ import annotations

import cv2
import numpy as np


def _candidates(rgb):
    """Boxes (x0, y0, x1, y1) of big one-colour areas, biggest first."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hue, sat, val = hsv[..., 0].astype(np.int16), hsv[..., 1], hsv[..., 2]
    solid = (sat > 60) & (val > 60)
    hist = np.bincount(hue[solid], minlength=180).astype(float)
    h_img, w_img = hue.shape
    out, used = [], []
    for _ in range(5):  # the five most common colours
        peak = int(np.argmax(np.convolve(np.r_[hist[-5:], hist, hist[:5]], np.ones(11), "valid")))
        if hist.sum() == 0 or any(min(abs(peak - u), 180 - abs(peak - u)) < 8 for u in used):
            break
        used.append(peak)
        near = np.minimum(np.abs(hue - peak), 180 - np.abs(hue - peak))
        mask = ((near <= 9) & solid).astype(np.uint8)
        hist[np.arange(peak - 9, peak + 10) % 180] = 0
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        for k in range(1, n):
            x, y, w, h, area = stats[k]
            if w < max(200, w_img * 0.15) or h < 100 or not 1.6 < w / h < 2.3 or area < 0.6 * w * h:
                continue
            out.append((area, (int(x), int(y), int(x + w), int(y + h))))
    return [box for _, box in sorted(out, reverse=True)]


def _edge(profile, outer, sign, width):
    """Cushion edge near ``outer``: the biggest drop in brightness going inwards (``sign`` = +1 or -1)."""
    best, best_drop = None, 12.0  # weaker than this is not an edge
    for d in range(int(width * 0.010), int(width * 0.034) + 1):
        a, b = outer + sign * (d - 2), outer + sign * (d + 3)
        if not (0 <= a < len(profile) and 0 <= b < len(profile)):
            continue
        drop = float(profile[a] - profile[b])
        if drop > best_drop:
            best, best_drop = outer + sign * d, drop
    return None if best is None else best + 0.5


def find_table(rgb):
    """Cushion rectangle (left, top, right, bottom) in image pixels, or None."""
    val = rgb.max(axis=2).astype(np.float32)
    for x0, y0, x1, y1 in _candidates(rgb):
        w, h = x1 - x0, y1 - y0
        # median over long stretches, so balls and lines do not matter; middle pockets are skipped
        cols = np.r_[x0 + int(w * 0.12) : x0 + int(w * 0.40), x0 + int(w * 0.60) : x0 + int(w * 0.88)]
        rows = np.r_[y0 + int(h * 0.20) : y0 + int(h * 0.80)]
        down = np.median(val[:, cols], axis=1)
        across = np.median(val[rows, :], axis=0)
        left, right = _edge(across, x0, 1, w), _edge(across, x1 - 1, -1, w)
        top, bottom = _edge(down, y0, 1, w), _edge(down, y1 - 1, -1, w)
        if None in (left, top, right, bottom):
            continue
        if 1.85 < (right - left) / (bottom - top) < 2.15:  # the playing area is 2 : 1
            return (left, top, right, bottom)
    return None
