"""How far the ball rolls for a given cue power (5-bar cue), including cushion losses.

Units: 32 = one table length, measured where the ball CENTRE bounces (cushion to cushion).

    free roll distance   D = K * power ** 2          (power in %, no cushions)
    at each cushion      speed across the cushion  x BOUNCE
                         speed along the cushion   unchanged
    so the distance left is multiplied by   1 - (1 - BOUNCE**2) * sin(angle) ** 2
    where angle is between the incoming path and the cushion (90 = straight in).
"""
from __future__ import annotations

import math

RULER = 32.0
K = 0.056  # 5-bar cue
KEEP_HEAD_ON = 0.29  # share of the remaining distance left after a straight-in hit
BOUNCE = math.sqrt(KEEP_HEAD_ON)  # 0.539


def distance(percent: float) -> float:
    """Free roll distance in table units (cushion losses are applied by trim)."""
    return K * percent * percent


def bounce_keep(a, b, c) -> float:
    """Share of the remaining distance kept when the path goes a -> b -> c (1.0 = no bounce)."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    wx, wy = c[0] - b[0], c[1] - b[1]
    n = math.hypot(ux, uy)
    if n < 1e-9:
        return 1.0
    ux, uy = ux / n, uy / n
    flip_x, flip_y = ux * wx < -1e-9, uy * wy < -1e-9
    if flip_x and flip_y:  # corner
        sin2 = 1.0
    elif flip_x:  # left / right cushion
        sin2 = ux * ux
    elif flip_y:  # top / bottom cushion
        sin2 = uy * uy
    else:
        return 1.0
    return 1.0 - (1.0 - KEEP_HEAD_ON) * sin2


def _walk(segments, length):
    """Returns (segments travelled, stop point or None, distance left, index of last segment)."""
    out = []
    left = max(0.0, length)
    for i, (a, b) in enumerate(segments):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if left < seg:
            t = left / seg
            stop = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            out.append((a, stop))
            return out, stop, 0.0, i
        out.append((a, b))
        left -= seg
        if i + 1 < len(segments):
            left *= bounce_keep(a, b, segments[i + 1][1])
    return out, None, left, len(segments) - 1


def trim(segments, length, pocket_radius=0.0):
    """Cut a path where the ball stops. Returns (segments, stop_point_or_None).

    A ball that would stop within ``pocket_radius`` of the end of the LAST segment counts as reaching it.
    """
    out, stop, _, i = _walk(segments, length)
    if stop is not None and i == len(segments) - 1:
        end = segments[-1][1]
        if math.hypot(end[0] - stop[0], end[1] - stop[1]) <= pocket_radius:
            return list(segments), None
    return out, stop


def remaining(segments, length) -> float:
    """Free roll distance still left at the end of ``segments``."""
    return _walk(segments, length)[2]