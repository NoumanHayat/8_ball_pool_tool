"""Every ball on the table: rolling, sliding, cushions, pockets and ball-to-ball hits (no Qt).

Cloth and cushion behaviour are the fitted ones in shot_power.py, so a lone cue ball follows the
same path as before. Positions and speeds use shot_power's table units (origin where the ball
CENTRE bounces at the top-left corner).
"""
from __future__ import annotations

import math

from . import shot_power as sp
from . import table_shape

BALL_E = 0.95  # ball-to-ball bounciness
BALL_MU = 0.0  # ball-to-ball friction: off, because the black lines in 36 screenshots show no visible throw at moderate hits
DIAMETER = 2 * sp.BALL_RADIUS
# forward roll the cue ball keeps after its first hit: 1.0 = all of it, 0.0 = none. Try 0.7, 0.5, 0.3
CUE_ROLL_KEEP = 1


def _contact_time(a, b, dt):
    """Seconds (0..dt) until balls ``a`` and ``b`` touch while closing in, else None."""
    px, py = b["x"] - a["x"], b["y"] - a["y"]
    vx, vy = b["v"][0] - a["v"][0], b["v"][1] - a["v"][1]
    closing = px * vx + py * vy
    if closing >= -1e-9:
        return None
    gap = px * px + py * py - DIAMETER ** 2
    if gap <= 0:
        return 0.0
    vv = vx * vx + vy * vy
    disc = closing * closing - vv * gap
    if disc < 0:
        return None
    t = (-closing - math.sqrt(disc)) / vv
    return t if t <= dt else None


def _collide(a, b):
    """Equal balls: speed is passed along the line of centres. The spin (roll) of each ball stays,
    so the cue ball curves after the hit and a struck ball slides before it rolls."""
    nx, ny = b["x"] - a["x"], b["y"] - a["y"]
    d = math.hypot(nx, ny) or 1.0
    nx, ny = nx / d, ny / d
    closing = (a["v"][0] - b["v"][0]) * nx + (a["v"][1] - b["v"][1]) * ny
    j = closing * (1 + BALL_E) / 2
    a["v"] = (a["v"][0] - j * nx, a["v"][1] - j * ny)
    b["v"] = (b["v"][0] + j * nx, b["v"][1] + j * ny)
    if closing > 0 and BALL_MU > 0:
        # friction at the touch point, against the sideways slip between the two surfaces
        # (same side-spin sign as shot_power.bounce_off)
        tx, ty = -ny, nx
        slip = (a["v"][0] - b["v"][0]) * tx + (a["v"][1] - b["v"][1]) * ty + a["side"] + b["side"]
        jt = math.copysign(min(BALL_MU * j, abs(slip) / 7), slip)
        a["v"] = (a["v"][0] - jt * tx, a["v"][1] - jt * ty)
        b["v"] = (b["v"][0] + jt * tx, b["v"][1] + jt * ty)
        a["side"] -= 2.5 * jt
        b["side"] -= 2.5 * jt


def simulate(starts, cue, direction, v0, width, height, guide=None, marks=None):
    """Play one shot.

    starts     [(x, y)] for every ball
    cue        index of the cue ball
    guide      optional {"target": (ux, uy), "deflect": (ux, uy)} from the game's own lines,
               used for the directions of the cue ball's first hit
    Returns (paths, potted, hits): a list of (x, y) points per ball, {ball: pocket index}, and
    [(ball_i, ball_j)] in the order the balls touched.
    """
    balls = [{"x": x, "y": y, "v": (0.0, 0.0), "q": (0.0, 0.0), "side": 0.0} for x, y in starts]
    n = math.hypot(*direction) or 1.0
    c = balls[cue]
    c["v"] = (direction[0] / n * v0, direction[1] / n * v0)
    c["q"] = (sp.START_ROLL * c["v"][0], sp.START_ROLL * c["v"][1])
    paths = [[(x, y)] for x, y in starts]
    potted, hits = {}, []
    cushion, walls = sp.table_for(width, height)
    last_dir = [None] * len(balls)

    for _ in range(40000):
        moving = [i for i, b in enumerate(balls)
                  if i not in potted and (math.hypot(*b["v"]) >= 0.05 or math.hypot(*b["q"]) >= 0.05)]
        if not moving:
            break
        fastest = max(math.hypot(*balls[i]["v"]) for i in moving)
        dt = min(0.02, 0.1 / max(fastest, 1e-9))  # same step as shot_power.simulate

        # the first pair to touch inside this step
        first, pair, seen = dt, None, set()
        for i in moving:
            a = balls[i]
            reach = DIAMETER + 2 * fastest * dt
            for j, b in enumerate(balls):
                if i == j or j in potted or (j, i) in seen:
                    continue
                if abs(a["x"] - b["x"]) > reach or abs(a["y"] - b["y"]) > reach:
                    continue
                seen.add((i, j))
                t = _contact_time(a, b, dt)
                if t is not None and t <= first:
                    first, pair = t, (i, j)
        step = first

        if step > 0:
            for i in moving:
                b = balls[i]
                v, q = sp.cloth(b["v"], b["q"], step)
                b["x"] += (b["v"][0] + v[0]) / 2 * step
                b["y"] += (b["v"][1] + v[1]) / 2 * step
                b["v"], b["q"] = v, q
                x, y = b["x"], b["y"]
                if not (0.05 < x < width - 0.05 and 0.05 < y < height - 0.05):
                    normal = table_shape.rail_hit(x, y, v[0], v[1], walls, sp.BALL_RADIUS)
                    if normal is not None:
                        b["v"], b["q"], b["side"] = sp.bounce_off(v, q, b["side"], *normal)
                        paths[i].append((x, y))
                    pocket = table_shape.pocket_at((x, y), cushion)
                    if pocket is not None:
                        potted[i] = pocket
                        b["v"] = b["q"] = (0.0, 0.0)
                        paths[i].append((x, y))
                        continue
                # keep points where the path bends (sliding balls curve)
                speed = math.hypot(*b["v"])
                if speed > 0:
                    d = (b["v"][0] / speed, b["v"][1] / speed)
                    if last_dir[i] is None or d[0] * last_dir[i][0] + d[1] * last_dir[i][1] < 0.9997:
                        paths[i].append((b["x"], b["y"]))
                        last_dir[i] = d

        if pair is not None:
            i, j = pair
            if i in potted or j in potted:
                continue
            first_cue_hit = cue in pair and not any(cue in h for h in hits)
            _collide(balls[i], balls[j])
            if first_cue_hit:
                balls[cue]["q"] = tuple(CUE_ROLL_KEEP * u for u in balls[cue]["q"])
            hits.append(pair)
            if first_cue_hit and marks is not None:
                marks["cue_hit"] = len(paths[cue])  # the contact point is added just below
            if first_cue_hit and guide:
                _apply_guide(balls, cue, j if i == cue else i, guide)
            for k in pair:
                paths[k].append((balls[k]["x"], balls[k]["y"]))
                last_dir[k] = None

    for i, b in enumerate(balls):
        paths[i].append((b["x"], b["y"]))
    return paths, potted, hits


def _apply_guide(balls, cue, other, guide):
    """Turn the velocities to the game's guide lines, but only if they roughly agree with the
    physics (a badly detected line must not send a ball the wrong way)."""
    for k, key in ((other, "target"), (cue, "deflect")):
        g = guide.get(key)
        v = balls[k]["v"]
        s = math.hypot(*v)
        if g and s > 0 and (v[0] * g[0] + v[1] * g[1]) / s > math.cos(math.radians(20)):
            balls[k]["v"] = (g[0] * s, g[1] * s)