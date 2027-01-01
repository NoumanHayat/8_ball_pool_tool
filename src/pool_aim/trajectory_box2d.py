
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

from Box2D import b2CircleShape, b2ContactListener, b2World

from . import shot_power as sp

SCALE = 0.8  # Box2D units per table unit
BALL_RADIUS = 0.5  # table units: the ball is 1 unit across
BALL_E = 0.95  # ball-to-ball restitution: not fitted yet
ROLL_A = 0.5  # rolling slow-down in shot_power's time unit
STOP_V = 0.05
MAX_HITS = 30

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

    @property
    def pos(self):
        return (self.body.position[0] / SCALE, self.body.position[1] / SCALE)


class _Contacts(b2ContactListener):
    """Only notes which balls touched: bodies must not be changed inside a Box2D callback."""

    def __init__(self):
        super().__init__()
        self.balls = []

    def BeginContact(self, contact):
        self.balls.append((contact.fixtureA.userData[1], contact.fixtureB.userData[1]))


def simulate(balls, width, height, radius=BALL_RADIUS):
    """Run until every ball stops or is potted.

    balls    {name: (position, velocity, roll, side)} in table units, origin at the top-left
    width, height   box in which shot_power lets the ball CENTRE bounce (before its fitted rail offsets)
    Returns (balls by name, collisions). A collision is (name_a, name_b, position_a, position_b).
    """
    world = b2World(gravity=(0, 0), doSleep=False)
    contacts = _Contacts()
    world.contactListener = contacts

    cushion, walls = sp.table_for(width, height)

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
        dt = min(0.02, 0.1 / fastest)  # never move more than 0.1 units in one step

        new = {}
        for ball in live:
            v, q = sp.cloth(ball.v, ball.q, dt)
            new[ball.name] = (v, q)
            # move with the average speed of this step
            ball.body.linearVelocity = (
                (ball.v[0] + v[0]) / 2 * SCALE, (ball.v[1] + v[1]) / 2 * SCALE)
        contacts.balls.clear()
        world.Step(dt, 8, 3)

        struck = {n for pair in contacts.balls for n in pair}
        for ball in live:
            ball.v, ball.q = new[ball.name]
            if ball.name in struck:  # Box2D solved the impact; the spin (q) carries on
                ball.v = (ball.body.linearVelocity[0] / SCALE, ball.body.linearVelocity[1] / SCALE)

        for a, b in contacts.balls:
            collisions.append((a, b, state[a].pos, state[b].pos))

        for ball in live:
            x, y = ball.pos
            normal = sp.table_shape.rail_hit(x, y, ball.v[0], ball.v[1], walls, radius)
            if normal is not None and ball.hits < MAX_HITS:
                ball.v, ball.q, ball.side = sp.bounce_off(ball.v, ball.q, ball.side, *normal)
                ball.hits += 1
            ball.path.append((x, y, math.hypot(*ball.v), normal is not None))
            pocket = sp.table_shape.pocket_at((x, y), cushion)
            if pocket is not None:
                ball.pocket, ball.alive = pocket, False
                ball.body.active = False
    return state, collisions


def to_segments(path, rect, unit_px):
    """Table-unit path -> (screen segments, (speed at start, at end), indices ending on a cushion)."""
    left, top = rect[0], rect[1]
    pts = sp.thin(path)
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
def _run(balls, width, height):
    state, collisions = simulate({n: (p, v, r, s) for n, p, v, r, s in balls}, width, height)
    return {n: (b.path, b.pocket) for n, b in state.items()}, collisions


def predict(start, direction, length_px, rect, unit_px, pockets=(), capture=0.0, start_roll=None, side=0.0, spin=(0.0, 0.0)):
    """One ball (direct, bank, double bank). Same inputs and outputs as shot_power.predict.

    start_roll  roll right after the cue strike: below 0 = draw, 1 or more = follow
    side        side spin (table speed units); changes the angle off cushions
    """
    d = math.hypot(*direction)
    v0 = math.sqrt(max(0.0, length_px) / unit_px)
    if d < 1e-9 or v0 <= 0:
        return [], [], set(), None
    v0, roll, spin_side = sp.strike(v0, sp.START_ROLL if start_roll is None else start_roll, spin)
    side += spin_side
    vel = (direction[0] / d * v0, direction[1] / d * v0)
    result, _ = _run(
        (("cue", _local(start, rect, unit_px), vel, roll, side),),
        (rect[2] - rect[0]) / unit_px, (rect[3] - rect[1]) / unit_px,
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