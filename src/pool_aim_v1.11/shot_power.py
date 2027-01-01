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

E0 = 1.16838
E1 = 0.0128
E2 = 0.15074
GRIP = 0.03544
GRIP1 = 0.21701
SPIN_N = 1.08479
SPIN_T = 0.89103
START_ROLL = 0.01266
SLIDE = 19.40234
SIDE = 0.97166
SIDE_KEEP = 0.98976
ROLL_FROM_N = -0.59196
ROLL_FROM_T = 0.06989
KICK_N = 0.16422
KICK_T = -0.09611
KICK1 = -0.09897
RAIL_L = 0.0
RAIL_R = 0.0
RAIL_T = 0.0
RAIL_B = 0.0
# Spin at the strike, fitted 1 Jan 2027 on one aim direction. Spin is (x, y): right and top positive, -1 to 1.
ROLL_Y = 0.94621
ROLL_Y2 = -0.34217
SIDE_X = -0.64870
SIDE_X2 = -0.05595
SPEED_LOSS = -0.03325
BOUNCE = 0.738
BALL_RADIUS = 0.5  # table units: the ball is 1 unit across

# (power %, speed v). Above 100 = cue pulled past the 100 mark.
# Refitted 26 Dec 2026 to 111 recorded training shots. No shots below 10 %: those rows are scaled, not measured.
SPEEDS = [
    (0, 0.0000), (5, 1.9406), (7, 2.1779), (10, 3.5517), (12.5, 4.1973),
    (15, 5.2761), (18, 6.3922), (22, 7.9496), (26, 9.6595), (30, 11.2943),
    (35, 13.4542), (40, 15.6727), (45, 18.0018), (50, 20.5596), (55, 22.6896),
    (60, 24.6116), (65, 27.1191), (70, 30.0427), (75, 32.7838), (80, 35.7708),
    (84, 39.0487), (87, 40.9523), (90, 42.9487), (92, 45.5369), (94, 48.1571),
    (96, 49.4343), (97, 52.4699), (98, 52.7304), (99, 54.7023), (100, 57.1839),
    (101.3, 61.9197),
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


def strike(v0, start_roll, spin):
    """(speed, roll, side spin) right after the cue hits with spin (x, y)."""
    sx, sy = spin
    v0 *= 1.0 - SPEED_LOSS * (sx * sx + sy * sy)
    return v0, start_roll + ROLL_Y * sy + ROLL_Y2 * sy * sy, (SIDE_X * sx + SIDE_X2 * sx * abs(sx)) * v0


def simulate(start, direction, v0, width, height, start_roll=START_ROLL, max_hits=30, potted=None, spin=(0.0, 0.0)):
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
    v0, start_roll, side0 = strike(v0, start_roll, spin)
    v = (dx / n * v0, dy / n * v0)
    q = (start_roll * v[0], start_roll * v[1])  # roll
    side = side0  # side spin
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


def predict(start, direction, length_px, rect, unit_px, pockets=(), capture=0.0, start_roll=START_ROLL, spin=(0.0, 0.0)):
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
        direction, v0, (right - left) / unit_px, (bottom - top) / unit_px, start_roll, potted=potted, spin=spin,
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