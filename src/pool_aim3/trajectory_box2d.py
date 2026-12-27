"""Box2D shot simulation: direct, bank, double bank, react (ball-to-ball) and curving balls.

Needs:  pip install Box2D

Box2D moves the balls and finds the contacts. The pool-specific behaviour comes from shot_power.py:
sliding and rolling (which makes the path curve) and the fitted cushion response.
Ball-to-ball restitution (BALL_E) is a starting guess: it has NOT been fitted to your shots yet.

Distances are table units (32 = table width). Speed is the same "v" as in shot_power.py.
"""
from __future__ import annotations

import math
from functools import lru_cache
import json
from pathlib import Path

from Box2D import b2CircleShape, b2ContactListener, b2EdgeShape, b2World

from . import shot_power as sp

SCALE = 0.8  # Box2D units per table unit
BALL_RADIUS = 0.481  # table units, measured in your recordings
BALL_E = 0.95  # ball-to-ball restitution: not fitted yet
ROLL_A = 0.5  # rolling slow-down in shot_power's time unit
STOP_V = 0.05
MAX_HITS = 30
SKIN = 0.01  # Box2D's own contact margin (Box2D units)

# When a ball drops, fitted to recorded pocket shots. "off" is how far the ball's line passes
# from the pocket centre (table units); "angle" is measured from straight into the pocket.
SIDE_OFF = 0.55  # middle pocket
SIDE_ANGLE = 20.0  # degrees
CORNER_OFF = 0.45  # corner pocket
CORNER_SPEED = 26.0  # faster than this rattles out of a corner
_AXES = ((-1, -1), (0, -1), (1, -1), (-1, 1), (0, 1), (1, 1))


def _load_box2d_calibration():
    """Load values saved by calibrate_box2d.py after shot_power has loaded."""
    global ROLL_A, BALL_E
    path = Path(__file__).with_name("box2d_calibration.json")
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text())
        ROLL_A = float(data.get("ROLL_A", ROLL_A))
        BALL_E = float(data.get("BALL_E", BALL_E))
        # Cushion and sliding parameters are shared with shot_power, but this file
        # takes precedence so Box2D uses exactly the values it was calibrated with.
        for name in ("SLIDE", "E0", "E1", "E2", "GRIP", "GRIP1"):
            if name in data:
                setattr(sp, name, float(data[name]))
    except (OSError, ValueError, TypeError) as exc:
        import logging
        logging.getLogger("pool_aim").warning("Box2D calibration ignored: %s", exc)


_load_box2d_calibration()


class _Ball:
    def __init__(self, name, body, v, roll):
        self.name, self.body = name, body
        self.v = v
        self.q = (roll * v[0], roll * v[1])  # "roll": the velocity the spin is trying to give
        self.side = 0.0
        self.path = []  # (x, y, speed, hit)
        self.hits = 0
        self.pocket = None
        self.alive = True
        self.near = {}  # pocket index -> will it drop, decided as the ball arrives
        self.start = (body.position[0] / SCALE, body.position[1] / SCALE)

    @property
    def pos(self):
        return (self.body.position[0] / SCALE, self.body.position[1] / SCALE)


class _Contacts(b2ContactListener):
    """Only notes what touched: bodies must not be changed inside a Box2D callback."""

    def __init__(self):
        super().__init__()
        self.rails, self.balls = [], []

    def BeginContact(self, contact):
        a, b = contact.fixtureA.userData, contact.fixtureB.userData
        if a[0] == "rail":
            self.rails.append((b[1], a[1]))
        elif b[0] == "rail":
            self.rails.append((a[1], b[1]))
        else:
            self.balls.append((a[1], b[1]))


def _cloth(v, q, dt):
    """One time step on the cloth. Returns (new velocity, new roll)."""
    # Read SLIDE dynamically: calibration may update sp.SLIDE after this module loads.
    slide_a = 0.5 * sp.SLIDE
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
    if speed <= ROLL_A * dt:
        return (0.0, 0.0), (0.0, 0.0)
    k = (speed - ROLL_A * dt) / speed
    v = (v[0] * k, v[1] * k)
    return v, v


def _cushion(ball, nx, ny):
    """Fitted cushion response, same formulas as shot_power.simulate. (nx, ny) points into the rail."""
    vx, vy = ball.v
    qx, qy = ball.q
    tx, ty = -ny, nx
    vn, vt = vx * nx + vy * ny, vx * tx + vy * ty
    if vn <= 0:  # already moving away
        return False
    qn, qt = qx * nx + qy * ny, qx * tx + qy * ty
    rest = max(0.2, min(1.0, sp.E0 - sp.E1 * vn + sp.E2 * vn * vn * 1e-3))
    rub = vt + ball.side
    new_vn = min(-rest * vn + (sp.KICK_N + sp.KICK1 * (vn - 15) / 100) * qn, -1e-3)
    new_vt = vt - max(0.0, sp.GRIP + sp.GRIP1 * (vn - 15) / 100) * rub + sp.KICK_T * qt
    ball.side = ball.side * sp.SIDE_KEEP - sp.SIDE * rub
    new_qn = sp.SPIN_N * qn + sp.ROLL_FROM_N * vn
    new_qt = sp.SPIN_T * qt + sp.ROLL_FROM_T * vt
    ball.v = (new_vn * nx + new_vt * tx, new_vn * ny + new_vt * ty)
    ball.q = (new_qn * nx + new_qt * tx, new_qn * ny + new_qt * ty)
    return True


def simulate(balls, width, height, pockets=(), capture=0.0, radius=BALL_RADIUS):
    """Run until every ball stops or is potted.

    balls    {name: (position, velocity, roll, side)} in table units, origin at the top-left
    width, height   box in which shot_power lets the ball CENTRE bounce (before its fitted rail offsets)
    pockets  pocket centres in the same units; order as geometry.pocket_centers
    Returns (balls by name, collisions). A collision is (name_a, name_b, position_a, position_b).
    """
    world = b2World(gravity=(0, 0), doSleep=False)
    contacts = _Contacts()
    world.contactListener = contacts

    # walls stand one ball radius outside the line where the centre bounces
    gap = radius + SKIN / SCALE
    left, right = sp.RAIL_L - gap, width + sp.RAIL_R + gap
    top, bottom = sp.RAIL_T - gap, height + sp.RAIL_B + gap
    walls = (
        ((left, top - 2), (left, bottom + 2), (-1.0, 0.0)),
        ((right, top - 2), (right, bottom + 2), (1.0, 0.0)),
        ((left - 2, top), (right + 2, top), (0.0, -1.0)),
        ((left - 2, bottom), (right + 2, bottom), (0.0, 1.0)),
    )
    rails = world.CreateStaticBody()
    for a, b, normal in walls:
        shape = b2EdgeShape(vertices=[(a[0] * SCALE, a[1] * SCALE), (b[0] * SCALE, b[1] * SCALE)])
        rails.CreateFixture(shape=shape, friction=0.0, restitution=0.0, userData=("rail", normal))

    state = {}
    for name, (pos, vel, roll, side) in balls.items():
        body = world.CreateDynamicBody(
            position=(pos[0] * SCALE, pos[1] * SCALE), bullet=True, fixedRotation=True
        )
        body.CreateFixture(
            shape=b2CircleShape(radius=radius * SCALE), density=1.0,
            friction=0.0, restitution=BALL_E, userData=("ball", name),
        )
        ball = _Ball(name, body, (float(vel[0]), float(vel[1])), roll)
        ball.side = side
        ball.path.append((*ball.pos, math.hypot(*ball.v), False))
        state[name] = ball

    collisions = []
    for _ in range(20000):
        live = [b for b in state.values() if b.alive]
        fastest = max((math.hypot(*b.v) for b in live), default=0.0)
        if fastest < STOP_V:
            break
        dt = min(0.05, 0.2 / fastest)  # never move more than 0.2 units in one step

        new = {}
        for ball in live:
            v, q = _cloth(ball.v, ball.q, dt)
            new[ball.name] = (v, q)
            # move with the average speed of this step
            ball.body.linearVelocity = (
                (ball.v[0] + v[0]) / 2 * SCALE, (ball.v[1] + v[1]) / 2 * SCALE)
        contacts.rails.clear()
        contacts.balls.clear()
        world.Step(dt, 8, 3)

        struck = {n for pair in contacts.balls for n in pair}
        for ball in live:
            ball.v, ball.q = new[ball.name]
            if ball.name in struck:  # Box2D solved the impact; the spin (q) carries on
                ball.v = (ball.body.linearVelocity[0] / SCALE, ball.body.linearVelocity[1] / SCALE)

        hit = set()
        for name, (nx, ny) in contacts.rails:
            ball = state[name]
            if ball.hits < MAX_HITS and _cushion(ball, nx, ny):
                ball.hits += 1
                hit.add(name)

        for a, b in contacts.balls:
            collisions.append((a, b, state[a].pos, state[b].pos))

        for ball in live:
            x, y = ball.pos
            speed = math.hypot(*ball.v)
            ball.path.append((x, y, speed, ball.name in hit))
            for k, p in enumerate(pockets):
                d = math.dist(p, (x, y))
                if d > 1.8 or capture <= 0:
                    ball.near.pop(k, None)
                    continue
                if math.dist(p, ball.start) <= capture or speed < 1e-6:
                    continue  # starting beside this pocket
                ux, uy = ball.v[0] / speed, ball.v[1] / speed
                if k not in ball.near:
                    ball.near[k] = _drops(k, p, x, y, ux, uy, speed)
                # potted once it is close, or as it passes the centre
                if ball.near[k] and (d <= 0.9 or (p[0] - x) * ux + (p[1] - y) * uy <= 0):
                    ball.pocket, ball.alive = k, False
                    ball.body.active = False
                    break
    return state, collisions


def _drops(k, pocket, x, y, ux, uy, speed):
    """Would a ball at (x, y) heading (ux, uy) go into pocket k?"""
    ax, ay = _AXES[k]
    n = math.hypot(ax, ay)
    cos = (ux * ax + uy * ay) / n
    if cos <= 0:  # not heading in
        return False
    off = abs(ux * (pocket[1] - y) - uy * (pocket[0] - x))
    if k in (1, 4):
        return off <= SIDE_OFF and math.degrees(math.acos(min(1.0, cos))) <= SIDE_ANGLE
    return off <= CORNER_OFF and speed <= CORNER_SPEED


def _simplify(path, tol=0.02):
    """Drop points on straight stretches; keep curves, cushion hits and both ends."""
    out, anchor, skipped = [path[0]], path[0], []
    for i in range(1, len(path) - 1):
        nxt = path[i + 1]
        skipped.append(path[i])
        dx, dy = nxt[0] - anchor[0], nxt[1] - anchor[1]
        length = math.hypot(dx, dy) or 1e-9
        off = max(abs(dx * (p[1] - anchor[1]) - dy * (p[0] - anchor[0])) / length for p in skipped)
        if path[i][3] or off > tol:
            anchor, skipped = path[i], []
            out.append(anchor)
    if len(path) > 1:
        out.append(path[-1])
    return out


def to_segments(path, rect, unit_px):
    """Table-unit path -> (screen segments, (speed at start, at end), indices ending on a cushion)."""
    left, top = rect[0], rect[1]
    pts = _simplify(path)
    segments, speeds, bounces = [], [], set()
    for a, b in zip(pts, pts[1:]):
        if math.dist(a[:2], b[:2]) < 1e-6:
            continue
        segments.append(((left + a[0] * unit_px, top + a[1] * unit_px),
                         (left + b[0] * unit_px, top + b[1] * unit_px)))
        speeds.append((a[2], b[2]))
        if b[3]:
            bounces.add(len(segments) - 1)
    return segments, speeds, bounces


def _local(p, rect, unit_px):
    return ((p[0] - rect[0]) / unit_px, (p[1] - rect[1]) / unit_px)


@lru_cache(maxsize=64)  # the overlay repaints often with the same inputs
def _run(balls, width, height, pockets, capture):
    state, collisions = simulate({n: (p, v, r, s) for n, p, v, r, s in balls}, width, height, pockets, capture)
    return {n: (b.path, b.pocket) for n, b in state.items()}, collisions


def predict(start, direction, length_px, rect, unit_px, pockets=(), capture=0.0, start_roll=None, side=0.0):
    """One ball (direct, bank, double bank). Same inputs and outputs as shot_power.predict.

    start_roll  roll right after the cue strike: below 0 = draw, 1 or more = follow
    side        side spin (table speed units); changes the angle off cushions
    """
    d = math.hypot(*direction)
    v0 = math.sqrt(max(0.0, length_px) / unit_px)
    if d < 1e-9 or v0 <= 0:
        return [], [], set(), None
    vel = (direction[0] / d * v0, direction[1] / d * v0)
    roll = sp.START_ROLL if start_roll is None else start_roll
    result, _ = _run(
        (("cue", _local(start, rect, unit_px), vel, roll, side),),
        (rect[2] - rect[0]) / unit_px, (rect[3] - rect[1]) / unit_px,
        tuple(_local(p, rect, unit_px) for p in pockets), capture / unit_px,
    )
    path, pocket = result["cue"]
    return (*to_segments(path, rect, unit_px), pocket)


def predict_react(cue, direction, length_px, target, rect, unit_px, pockets=(), capture=0.0,
                  start_roll=None, side=0.0):
    """Cue ball and one object ball together. Returns a dict with both paths."""
    d = math.hypot(*direction)
    v0 = math.sqrt(max(0.0, length_px) / unit_px)
    if d < 1e-9 or v0 <= 0:
        return None
    vel = (direction[0] / d * v0, direction[1] / d * v0)
    roll = sp.START_ROLL if start_roll is None else start_roll
    result, collisions = _run(
        (("cue", _local(cue, rect, unit_px), vel, roll, side),
         ("target", _local(target, rect, unit_px), (0.0, 0.0), 0.0, 0.0)),
        (rect[2] - rect[0]) / unit_px, (rect[3] - rect[1]) / unit_px,
        tuple(_local(p, rect, unit_px) for p in pockets), capture / unit_px,
    )
    out = {"impact": None, "cue_before_impact": None}
    if collisions:
        x, y = collisions[0][2] if collisions[0][0] == "cue" else collisions[0][3]
        out["impact"] = (rect[0] + x * unit_px, rect[1] + y * unit_px)
        path = result["cue"][0]
        k = min(range(len(path)), key=lambda i: math.dist(path[i][:2], (x, y)))
        out["cue_before_impact"] = len(to_segments(path[:k + 1], rect, unit_px)[0])
        for name, part in (("cue", path[:k + 1]), ("after", path[k:])):
            out[name] = to_segments(part, rect, unit_px)
    else:
        out["cue"] = to_segments(result["cue"][0], rect, unit_px)
        out["after"] = ([], [], set())
    out["target"] = to_segments(result["target"][0], rect, unit_px)
    out["cue_pocket"], out["target_pocket"] = result["cue"][1], result["target"][1]
    return out


def shot_kind(bounces):
    """Name of the shot from the number of cushion hits."""
    n = len(bounces)
    return ("direct", "bank", "double bank")[n] if n < 3 else f"{n}-cushion"