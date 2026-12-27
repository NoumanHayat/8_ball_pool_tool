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

RULER = 32.0
ROLL_DECEL = 1.39  # units / s^2, measured from your screen recordings
SPEED_TO_UNITS_PER_S = math.sqrt(2 * ROLL_DECEL)

# cushion and cloth (fitted together on 26 Dec 2026 to the recorded paths: do not change one on its own)
E0 = 1.14616  # bounce = E0 - E1*n + E2*n*n/1000 (n = speed into the cushion)
E1 = 0.01334
GRIP = 0.07038 # along-cushion slip removed at a hit
SPIN_N = 1.07144
SPIN_T = 1.02165
START_ROLL = 0.08132  # roll right after the cue strike
SLIDE = 15.33684  # sliding slows this much harder than rolling
SIDE = 0.3522  # side spin picked up at a cushion
ROLL_FROM_N = -0.59446
ROLL_FROM_T = -0.03335
KICK_N = 0.15691
KICK_T = -0.04900
GRIP1 = 0.24 # along-cushion slip removed at a hit, scaled by (speed - 15) / 100
E2 = 0.15848
KICK1 = -0.03559
SIDE_KEEP = 0.99991  # side spin left over from earlier hits
RAIL_L = 0.0  # where the ball really bounces, in units from the box edges
RAIL_R = -0.0
RAIL_T = 0.00
RAIL_B = 0.00   # was -0.39081
BOUNCE = 0.738  # only used to draw lines when no power is being read


E0 = 1.15936
GRIP = 0.07512
SPIN_N = 1.02405
SPIN_T = 0.97214
SLIDE = 15.01821
SIDE = 0.39280
ROLL_FROM_N = -0.54516
ROLL_FROM_T = -0.02169
KICK_N = 0.16227
KICK_T = -0.05170
GRIP1 = 0.25295
KICK1 = -0.00160




E0 = 1.15919
GRIP = 0.06769
GRIP1 = 0.25337
SPIN_N = 1.02900
SPIN_T = 1.00806
ROLL_FROM_N = -0.52759
ROLL_FROM_T = -0.01414
KICK_N = 0.16227
KICK_T = -0.05980
KICK1 = 0.02857
SIDE = 0.46273
SLIDE = 15.23903
START_ROLL = 0.05719
# Side (middle) pockets take the ball only when its centre passes this close, in table units.
SIDE_CAPTURE = 0.93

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


def simulate(start, direction, v0, width, height, start_roll=START_ROLL, curve_steps=10, max_hits=30):
    """Path inside a box of ``width`` x ``height`` table units, origin at its top-left corner.

    Returns a list of (x, y, speed, hit) points. ``hit`` is True where the ball meets a cushion.
    """
    slide_a = 0.5 * SLIDE
    x, y = start
    dx, dy = direction
    n = math.hypot(dx, dy)
    if n < 1e-9 or v0 <= 0:
        return [(x, y, 0.0, False)]
    vx, vy = dx / n * v0, dy / n * v0
    qx, qy = start_roll * vx, start_roll * vy  # roll
    side = 0.0  # side spin
    path = [(x, y, v0, False)]
    hits = 0
    for _ in range(4 * max_hits):
        sx, sy = vx - qx, vy - qy
        slip = math.hypot(sx, sy)
        sliding = slip > 1e-6
        if sliding:
            duration = slip / (3.5 * slide_a)
            ax, ay = -slide_a * sx / slip, -slide_a * sy / slip
        else:
            v = math.hypot(vx, vy)
            if v < 1e-6:
                break
            duration = v / 0.5
            ax, ay = -0.5 * vx / v, -0.5 * vy / v

        t, wall = duration, None
        for axis, pos, vel, acc, size in (("x", x, vx, ax, (RAIL_L, width + RAIL_R)), ("y", y, vy, ay, (RAIL_T, height + RAIL_B))):
            for side_i, edge in enumerate(size):
                a, c = 0.5 * acc, pos - edge
                if abs(a) < 1e-12:
                    roots = (-c / vel,) if vel else ()
                else:
                    disc = vel * vel - 4 * a * c
                    if disc < 0:
                        continue
                    r = math.sqrt(disc)
                    roots = ((-vel - r) / (2 * a), (-vel + r) / (2 * a))
                for root in roots:
                    if 1e-9 < root < t:
                        v_then = vel + acc * root
                        if (v_then < 0) if side_i == 0 else (v_then > 0):
                            t, wall = root, axis

        steps = curve_steps if sliding else 1
        for i in range(1, steps + 1):
            u = t * i / steps
            px = min(max(x + vx * u + 0.5 * ax * u * u, min(RAIL_L, x)), max(width + RAIL_R, x))
            py = min(max(y + vy * u + 0.5 * ay * u * u, min(RAIL_T, y)), max(height + RAIL_B, y))
            path.append((px, py, math.hypot(vx + ax * u, vy + ay * u), wall is not None and i == steps))
        x, y = path[-1][0], path[-1][1]
        vx += ax * t
        vy += ay * t
        if sliding:
            qx -= 2.5 * ax * t
            qy -= 2.5 * ay * t
            if wall is None:
                qx, qy = vx, vy
        else:
            qx, qy = vx, vy
            if wall is None:
                break
        if wall is None:
            continue

        hits += 1
        if hits >= max_hits:
            break
        if wall == "x":
            nx, ny = (-1.0 if x < width / 2 else 1.0), 0.0
        else:
            nx, ny = 0.0, (-1.0 if y < height / 2 else 1.0)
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
        vx, vy = new_vn * nx + new_vt * tx, new_vn * ny + new_vt * ty
        qx, qy = new_qn * nx + new_qt * tx, new_qn * ny + new_qt * ty
    return path


def predict(start, direction, length_px, rect, unit_px, pockets=(), capture=0.0, start_roll=START_ROLL):
    """Path in screen pixels for a ball whose free rolling distance is ``length_px``.

    rect     (left, top, right, bottom) where the ball CENTRE bounces
    unit_px  pixels per table unit (cushion width / 32)
    pockets  pocket centres; the path ends where it comes within ``capture`` px of one

    Returns (segments, speeds, bounce_indices, pocket_index_or_None). ``speeds[i]`` is (at start, at end)
    of segment i, and ``bounce_indices`` holds the segments that end on a cushion.
    """
    left, top, right, bottom = rect
    v0 = math.sqrt(max(0.0, length_px) / unit_px)
    raw = simulate(
        ((start[0] - left) / unit_px, (start[1] - top) / unit_px),
        direction, v0, (right - left) / unit_px, (bottom - top) / unit_px, start_roll,
    )
    pts = [(left + x * unit_px, top + y * unit_px) for x, y, _, _ in raw]
    segments, speeds, bounces = [], [], set()
    for i in range(1, len(raw)):
        a, b = pts[i - 1], pts[i]
        abx, aby = b[0] - a[0], b[1] - a[1]
        l2 = abx * abx + aby * aby
        if l2 < 1e-9:
            continue
        for k, p in enumerate(pockets):
            if math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) <= capture:
                continue  # starting beside this pocket
            u = max(0.0, min(1.0, ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / l2))
            near = (a[0] + abx * u, a[1] + aby * u)
            reach = min(capture, SIDE_CAPTURE * unit_px) if k in (1, 4) else capture
            if math.hypot(p[0] - near[0], p[1] - near[1]) <= reach:
                segments.append((a, near))
                speeds.append((raw[i - 1][2], raw[i][2]))
                return segments, speeds, bounces, k
        segments.append((a, b))
        speeds.append((raw[i - 1][2], raw[i][2]))
        if raw[i][3]:
            bounces.add(len(segments) - 1)
    return segments, speeds, bounces, None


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
        values = {k: float(v) for k, v in data.items() if k.isupper() and k in globals()}
    except (OSError, ValueError, KeyError, TypeError) as ex:
        logging.getLogger("pool_aim").warning("calibration.json ignored: %s", ex)
        return
    globals().update(values, SPEEDS=speeds)
    _P = [p for p, _ in speeds]
    _V = [v for _, v in speeds]


_load_calibration()