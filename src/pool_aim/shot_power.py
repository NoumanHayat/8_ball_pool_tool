"""Ball path for the 5-bar cue: power -> speed -> curved, cushion-by-cushion path.

Fitted to your straight-shot table, the earlier video data and 5 new recordings, then refitted (cushions and
speeds above 50 %) against the game's line in the 24 Dec 2026 4:15 PM recording (one aim direction).

Units: 32 = the width of the cushion rectangle (your ruler).
Speed ``v`` is stored so that a freely ROLLING ball travels v*v units before stopping.
Real speed in units per second is  v * SPEED_TO_UNITS_PER_S.

How the ball moves:
  * The ball has a velocity and a "roll" (the velocity its spin is trying to give it).
  * While the two differ it is sliding: it slows faster and its path CURVES.
  * Once they match it rolls straight and slows steadily.
  * A cushion changes the speed, the roll and the side spin, so the next leg can curve.
"""
from __future__ import annotations

import bisect
import json
import logging
import math
from pathlib import Path

from . import table_shape

RULER = 32.0
ROLL_DECEL = 1.39  # units / s^2, measured from your screen recordings
SPEED_TO_UNITS_PER_S = math.sqrt(2 * ROLL_DECEL)

E0 = 1.15919
E1 = 0.01334
E2 = 0.15848
GRIP = 0.06769
GRIP1 = 0.24
SPIN_N = 1.02900
SPIN_T = 1.00806
START_ROLL = 0.05719
SLIDE = 15.23903
SIDE = 0.46273
SIDE_KEEP = 0.99991
ROLL_FROM_N = -0.52759
ROLL_FROM_T = -0.01414
KICK_N = 0.16227
KICK_T = -0.05980
KICK1 = 0.02857
RAIL_L = 0.0
RAIL_R = 0.0
RAIL_T = 0.0
RAIL_B = 0.0
BOUNCE = 0.738
BALL_RADIUS = 0.5  # table units: the ball is 1 unit across

# (power %, speed v). Above 100 = cue pulled past the 100 mark.
# Refitted 26 Dec 2026 to 111 recorded training shots. No shots below 10 %: those rows are scaled, not measured.
SPEEDS = [
    (0, 0.0000), (5, 1.9237), (7, 2.1589), (10, 3.5207), (12.5, 4.1302),
    (15, 5.1539), (18, 6.1896), (22, 7.6087), (26, 9.1391), (30, 10.5637),
    (35, 12.4057), (40, 14.5397), (45, 16.8029), (50, 19.3086), (55, 21.4405),
    (60, 23.4008), (65, 25.4560), (70, 27.8430), (75, 30.0006), (80, 32.3244),
    (84, 34.9348), (87, 37.1400), (90, 39.9131), (92, 43.0199), (94, 46.2558),
    (96, 48.2829), (97, 51.6807), (98, 52.3779), (99, 54.7995), (100, 57.7756),
    (101.3, 63.2606),
]
_P = [p for p, _ in SPEEDS]
_V = [v for _, v in SPEEDS]


def speed(percent: float) -> float:
    """Speed ``v`` for a cue power of 0 to 101.3 % (straight lines between the fitted points)."""
    p = min(max(percent, 0.0), _P[-1])
    i = min(max(bisect.bisect_right(_P, p), 1), len(_P) - 1)
    t = (p - _P[i - 1]) / (_P[i] - _P[i - 1])
    return _V[i - 1] + (_V[i] - _V[i - 1]) * t


def distance(percent: float) -> float:
    """Free rolling distance in table units (v squared)."""
    return speed(percent) ** 2


def cloth(v, q, dt):
    """One time step on the cloth. Returns (new velocity, new roll)."""
    slide_a = 0.5 * SLIDE
    sx, sy = v[0] - q[0], v[1] - q[1]
    slip = math.hypot(sx, sy)
    if slip > 1e-6:  # sliding: friction pushes against the slip, so the path curves
        t = min(dt, slip / (3.5 * slide_a))
        ux, uy = sx / slip, sy / slip
        v = (v[0] - slide_a * t * ux, v[1] - slide_a * t * uy)
        q = (q[0] + 2.5 * slide_a * t * ux, q[1] + 2.5 * slide_a * t * uy)
        if t == dt:
            return v, q
        q, dt = v, dt - t  # started rolling during this step
    speed = math.hypot(*v)
    if speed <= 0.5 * dt:
        return (0.0, 0.0), (0.0, 0.0)
    k = (speed - 0.5 * dt) / speed
    v = (v[0] * k, v[1] * k)
    return v, v


def bounce_off(v, q, side, nx, ny):
    """Fitted cushion response. (nx, ny) points into the rail or jaw. Returns (velocity, roll, side)."""
    vx, vy = v
    qx, qy = q
    tx, ty = -ny, nx
    vn, vt = vx * nx + vy * ny, vx * tx + vy * ty
    qn, qt = qx * nx + qy * ny, qx * tx + qy * ty
    rest = max(0.2, min(1.0, E0 - E1 * abs(vn) + E2 * vn * vn * 1e-3))
    rub = vt + side
    new_vn = min(-rest * vn + (KICK_N + KICK1 * (abs(vn) - 15) / 100) * qn, -1e-3)
    new_vt = vt - max(0.0, GRIP + GRIP1 * (abs(vn) - 15) / 100) * rub + KICK_T * qt
    side = side * SIDE_KEEP - SIDE * rub
    new_qn = SPIN_N * qn + ROLL_FROM_N * vn
    new_qt = SPIN_T * qt + ROLL_FROM_T * vt
    return (
        (new_vn * nx + new_vt * tx, new_vn * ny + new_vt * ty),
        (new_qn * nx + new_qt * tx, new_qn * ny + new_qt * ty),
        side,
    )


def table_for(width, height):
    """(cushion rect, wall segments) for a box in which the ball CENTRE bounces."""
    r = BALL_RADIUS
    cushion = (RAIL_L - r, RAIL_T - r, width + RAIL_R + r, height + RAIL_B + r)
    return cushion, table_shape.walls(cushion)


def simulate(start, direction, v0, width, height, start_roll=START_ROLL, max_hits=30, potted=None):
    """Path inside a box of ``width`` x ``height`` table units, origin at its top-left corner.

    The box is where the ball centre meets the straight rails; at the pockets the mouths are open
    and the angled jaws are solid. Returns a list of (x, y, speed, hit) points. ``hit`` is True
    where the ball meets a cushion or jaw. If the ball drops, its pocket index is added to ``potted``.
    """
    x, y = start
    dx, dy = direction
    n = math.hypot(dx, dy)
    if n < 1e-9 or v0 <= 0:
        return [(x, y, 0.0, False)]
    v = (dx / n * v0, dy / n * v0)
    q = (start_roll * v[0], start_roll * v[1])  # roll
    side = 0.0  # side spin
    cushion, walls = table_for(width, height)
    path = [(x, y, v0, False)]
    hits = 0
    for _ in range(20000):
        fast = math.hypot(*v)
        if fast < 0.05:
            break
        dt = min(0.02, 0.1 / fast)  # never move more than 0.1 units in one step
        new_v, new_q = cloth(v, q, dt)
        x += (v[0] + new_v[0]) / 2 * dt
        y += (v[1] + new_v[1]) / 2 * dt
        v, q = new_v, new_q
        # away from every rail there is nothing to touch: skip the checks (much faster)
        near = not (RAIL_L + 0.05 < x < width + RAIL_R - 0.05 and RAIL_T + 0.05 < y < height + RAIL_B - 0.05)
        normal = table_shape.rail_hit(x, y, v[0], v[1], walls, BALL_RADIUS) if near else None
        if normal is not None:
            v, q, side = bounce_off(v, q, side, *normal)
            hits += 1
        path.append((x, y, math.hypot(*v), normal is not None))
        pocket = table_shape.pocket_at((x, y), cushion) if near else None
        if pocket is not None:
            if potted is not None:
                potted.append(pocket)
            break
        if hits >= max_hits:
            break
    return path


def thin(path, tol=0.02):
    """Drop points on straight stretches; keep curves, cushion hits and both ends."""
    out, anchor, skipped = [path[0]], path[0], []
    for i in range(1, len(path) - 1):
        nxt = path[i + 1]
        skipped.append(path[i])
        dx, dy = nxt[0] - anchor[0], nxt[1] - anchor[1]
        length = math.hypot(dx, dy) or 1e-9
        off = max(abs(dx * (p[1] - anchor[1]) - dy * (p[0] - anchor[0])) / length for p in skipped)
        if path[i][3] or off > tol or len(skipped) > 40:
            anchor, skipped = path[i], []
            out.append(anchor)
    if len(path) > 1:
        out.append(path[-1])
    return out


def predict(start, direction, length_px, rect, unit_px, pockets=(), capture=0.0, start_roll=START_ROLL):
    """Path in screen pixels for a ball whose free rolling distance is ``length_px``.

    rect     (left, top, right, bottom) where the ball CENTRE bounces
    unit_px  pixels per table unit (cushion width / 32)
    pockets, capture  unused: pockets now come from the table shape (table_shape.py)

    Returns (segments, speeds, bounce_indices, pocket_index_or_None). ``speeds[i]`` is (at start, at end)
    of segment i, and ``bounce_indices`` holds the segments that end on a cushion.
    """
    left, top, right, bottom = rect
    v0 = math.sqrt(max(0.0, length_px) / unit_px)
    potted: list[int] = []
    raw = thin(simulate(
        ((start[0] - left) / unit_px, (start[1] - top) / unit_px),
        direction, v0, (right - left) / unit_px, (bottom - top) / unit_px, start_roll, potted=potted,
    ))
    pts = [(left + x * unit_px, top + y * unit_px) for x, y, _, _ in raw]
    segments, speeds, bounces = [], [], set()
    for i in range(1, len(raw)):
        a, b = pts[i - 1], pts[i]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-3:
            continue
        segments.append((a, b))
        speeds.append((raw[i - 1][2], raw[i][2]))
        if raw[i][3]:
            bounces.add(len(segments) - 1)
    return segments, speeds, bounces, potted[0] if potted else None


def trim(segments, length, pocket_radius=0.0):
    """Cut straight segments at ``length`` pixels (used for cue ball -> ghost ball, no cushions)."""
    out, left = [], max(0.0, length)
    for a, b in segments:
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if left < seg:
            t = left / seg
            stop = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            out.append((a, stop))
            return out, stop
        out.append((a, b))
        left -= seg
    return out, None


def _load_calibration():
    """Values saved by calibrate.py (calibration.json next to this file) replace the ones above."""
    global _P, _V
    path = Path(__file__).with_name("calibration.json")
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text())
        speeds = [(float(p), float(v)) for p, v in data.pop("SPEEDS")]
        values = {k: float(v) for k, v in data.items() if k.isupper() and k in globals() and not k.startswith("RAIL_")}
    except (OSError, ValueError, KeyError, TypeError) as ex:
        logging.getLogger("pool_aim").warning("calibration.json ignored: %s", ex)
        return
    globals().update(values, SPEEDS=speeds)
    _P = [p for p, _ in speeds]
    _V = [v for _, v in speeds]


_load_calibration()