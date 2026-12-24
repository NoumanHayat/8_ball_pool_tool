
"""Ball path for the 5-bar cue: power -> speed -> curved, cushion-by-cushion path.

Fitted to your straight-shot table, the earlier video data and 5 new recordings (24 Dec 2026).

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
import math

RULER = 32.0
ROLL_DECEL = 1.39  # units / s^2, measured from your screen recordings
SPEED_TO_UNITS_PER_S = math.sqrt(2 * ROLL_DECEL)

# cushion and cloth (fitted together: do not change one on its own)
E0 = 1.40971  # bounce = E0 - E1*n + E2*n*n/1000 (n = speed into the cushion)
E1 = 0.04097
GRIP = 0.22386  # along-cushion slip removed at a hit
SPIN_N = -0.01412
SPIN_T = 0.30867
START_ROLL = -0.37651  # roll right after the cue strike
SLIDE = 34.59445  # sliding slows this much harder than rolling
SIDE = 0.34575  # side spin picked up at a cushion
ROLL_FROM_N = 0.60435
ROLL_FROM_T = 0.25560
KICK_N = 0.13114
KICK_T = 0.26983
GRIP1 = -0.09980
E2 = 0.97762
KICK1 = -0.12883
SIDE_KEEP = 0.07743  # side spin left over from earlier hits
RAIL_L = 0.16010  # where the ball really bounces, in units from the box edges
RAIL_R = -0.32464
RAIL_T = 0.16883
RAIL_B = -0.09778
SLIDE_HIT = 33.50604  # sliding after a cushion: smaller = longer, more visible curve
BOUNCE_BOOST = 1.00  # YOUR KNOB: above 1 = ball travels further after a cushion (try 1.05)
BOUNCE = 0.738  # only used to draw lines when no power is being read

# (power %, speed v). Above 100 = cue pulled past the 100 mark.
SPEEDS = [
    (0, 0.0000), (5, 2.2424), (7, 2.3504), (10, 3.9296), (12.5, 4.5730),
    (15, 5.6555), (18, 6.7782), (22, 8.3909), (26, 10.1889), (30, 11.8284),
    (35, 14.1130), (40, 16.4094), (45, 18.8725), (50, 21.7164), (55, 24.1147),
    (60, 26.7112), (65, 29.5282), (70, 32.1952), (75, 34.3459), (80, 36.6199),
    (84, 40.7813), (87, 45.7464), (90, 48.4113), (92, 48.5189), (94, 49.8828),
    (96, 50.8822), (97, 51.8543), (98, 51.8877), (99, 52.4185), (100, 54.1392),
    (101.3, 97.5040),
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
        slide_a = 0.5 * (SLIDE if hits == 0 else SLIDE_HIT)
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
        new_vn = min(-rest * BOUNCE_BOOST * vn + (KICK_N + KICK1 * (abs(vn) - 15) / 100) * qn, -1e-3)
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
            if math.hypot(p[0] - near[0], p[1] - near[1]) <= capture:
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
