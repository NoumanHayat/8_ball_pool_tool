"""Box2D table built from table_shape, so physics and overlay always agree.

Needs:  pip install Box2D

Inputs and outputs are in overlay pixels. Inside Box2D the table is WORLD_W units wide
(1 unit = about 10 cm), because Box2D is inaccurate with very small or very large shapes.
Restitution, friction and damping are starting guesses: tune them against the game.
"""

from __future__ import annotations

from Box2D import b2ChainShape, b2CircleShape, b2ContactListener, b2World

from . import table_shape

WORLD_W = 25.4
CUSHION_RESTITUTION = 0.8
BALL_RESTITUTION = 0.95
BALL_FRICTION = 0.05
LINEAR_DAMPING = 0.6  # simple rolling slow-down
STOP_SPEED = 0.05  # world units / s


class _RailBounce(b2ContactListener):
    """Ball-rail contacts get their own restitution (Box2D would otherwise use the ball's value)."""

    def PreSolve(self, contact, old_manifold):
        if "rail" in (contact.fixtureA.userData, contact.fixtureB.userData):
            contact.restitution = CUSHION_RESTITUTION


class Table:
    def __init__(self, cushion):
        """cushion = (left, top, right, bottom) in pixels, e.g. overlay._cushion_rect()."""
        self.cushion = cushion
        self.k = WORLD_W / (cushion[2] - cushion[0])  # world units per pixel
        self.world = b2World(gravity=(0, 0), doSleep=True)
        self._listener = _RailBounce()  # keep a reference, Box2D does not
        self.world.contactListener = self._listener
        self.balls = {}
        self.potted = {}  # ball name -> pocket index
        rails = self.world.CreateStaticBody()
        for chain in table_shape.cushions(cushion):
            shape = b2ChainShape(vertices_chain=[self._to_world(p) for p in chain])
            # restitution for rail contacts is set by _RailBounce
            rails.CreateFixture(shape=shape, friction=0.0, restitution=0.0, userData="rail")

    def _to_world(self, p):
        return ((p[0] - self.cushion[0]) * self.k, (p[1] - self.cushion[1]) * self.k)

    def _to_px(self, p):
        return (p[0] / self.k + self.cushion[0], p[1] / self.k + self.cushion[1])

    def add_ball(self, name, pos, velocity=(0.0, 0.0)):
        """pos in pixels, velocity in pixels per second."""
        body = self.world.CreateDynamicBody(
            position=self._to_world(pos), bullet=True, fixedRotation=True, linearDamping=LINEAR_DAMPING
        )
        radius = table_shape.BALL_R * table_shape.scale_of(self.cushion) * self.k
        body.CreateFixture(
            shape=b2CircleShape(radius=radius), density=1.0,
            friction=BALL_FRICTION, restitution=BALL_RESTITUTION,
        )
        body.linearVelocity = (velocity[0] * self.k, velocity[1] * self.k)
        self.balls[name] = body

    def step(self, dt=1 / 240):
        self.world.Step(dt, 8, 3)
        for name, body in list(self.balls.items()):
            pocket = table_shape.pocket_at(self._to_px(body.position), self.cushion)
            if pocket is not None:
                self.potted[name] = pocket
                self.world.DestroyBody(body)
                del self.balls[name]
            elif body.linearVelocity.length < STOP_SPEED:
                body.linearVelocity = (0, 0)

    def run(self, max_seconds=12.0, dt=1 / 240):
        """Simulate until everything stops. Returns {name: [(x, y), ...]} pixel paths."""
        paths = {n: [self._to_px(b.position)] for n, b in self.balls.items()}
        for _ in range(int(max_seconds / dt)):
            self.step(dt)
            for n, b in self.balls.items():
                paths[n].append(self._to_px(b.position))
            if all(b.linearVelocity.length < STOP_SPEED for b in self.balls.values()):
                break
        return paths
