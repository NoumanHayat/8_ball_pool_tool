"""One table shape for both the overlay and the physics (no Qt, no Box2D).

Everything is derived from the CUSHION rectangle (left, top, right, bottom): the edge the
balls bounce on. Sizes were measured on a game screenshot whose playfield was 1562 x 782 px,
and they scale with the playfield width.

Only the inside of a pocket circle is a pocket. The rest is cushion (straight rails + jaws).
Pocket order: 0 top-left, 1 top-middle, 2 top-right, 3 bottom-left, 4 bottom-middle, 5 bottom-right.
"""

from __future__ import annotations

import math

REF_W = 1562.0  # playfield width the numbers below were measured at

CORNER_R = 50.0  # corner pocket radius
CORNER_OUT = 23.0  # corner pocket centre: this far outside both cushion lines
CORNER_MOUTH = 60.0  # straight cushion starts this far from the corner (jaws are 45 degrees)

SIDE_R = 39.0  # middle pocket radius
SIDE_OUT = 42.0  # middle pocket centre: this far outside the cushion line
SIDE_MOUTH = 47.0  # straight cushion stops this far from the table centre line
SIDE_BACK = 38.0  # back end of the middle jaw: distance from the centre line
SIDE_DEPTH = 34.0  # back end of the middle jaw: distance behind the cushion line

BALL_R = 23.5  # ball radius measured on the same screenshot


def scale_of(cushion):
    return (cushion[2] - cushion[0]) / REF_W


def pockets(cushion):
    """[(cx, cy, radius)] for the six pockets."""
    l, t, r, b = cushion
    s = scale_of(cushion)
    mid = (l + r) / 2
    o, so = CORNER_OUT * s, SIDE_OUT * s
    cr, sr = CORNER_R * s, SIDE_R * s
    return [
        (l - o, t - o, cr), (mid, t - so, sr), (r + o, t - o, cr),
        (l - o, b + o, cr), (mid, b + so, sr), (r + o, b + o, cr),
    ]


def _corner_jaw_run():
    """Distance along x (and y) from where a corner jaw starts to where it meets the pocket circle."""
    a, o = CORNER_MOUTH + CORNER_OUT, CORNER_OUT
    half = (a + o) / 2
    return half - math.sqrt(half * half - (a * a + o * o - CORNER_R**2) / 2)


def cushions(cushion):
    """Six open polylines: jaw end -> nose -> nose -> jaw end. Each one touches two pockets."""
    l, t, r, b = cushion
    s = scale_of(cushion)
    mid = (l + r) / 2
    m, run = CORNER_MOUTH * s, _corner_jaw_run() * s
    sm, sb, sd = SIDE_MOUTH * s, SIDE_BACK * s, SIDE_DEPTH * s
    chains = []
    for y, out in ((t, -1), (b, 1)):  # top and bottom rails, two halves each
        chains.append([(l + m - run, y + out * run), (l + m, y), (mid - sm, y), (mid - sb, y + out * sd)])
        chains.append([(mid + sb, y + out * sd), (mid + sm, y), (r - m, y), (r - m + run, y + out * run)])
    for x, out in ((l, -1), (r, 1)):  # left and right rails
        chains.append([(x + out * run, t + m - run), (x, t + m), (x, b - m), (x + out * run, b - m + run)])
    return chains


def pocket_at(point, cushion):
    """Index of the pocket whose circle contains `point` (a ball centre), else None."""
    x, y = point
    for i, (cx, cy, rad) in enumerate(pockets(cushion)):
        if math.hypot(x - cx, y - cy) <= rad:
            return i
    return None


def _seg_dist(p, a, b):
    ax, ay, dx, dy = a[0], a[1], b[0] - a[0], b[1] - a[1]
    u = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - u * dx, p[1] - ay - u * dy)


def clean_drop(a, b, cushion, ball_r):
    """Pocket index if a ball of radius ``ball_r`` rolling from a towards b (and on) drops in with its
    WHOLE width, touching no cushion or jaw on the way. Otherwise None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 1e-9:
        return None
    step = ball_r / 8
    ux, uy = dx / length * step, dy / length * step
    walls = [(p, q) for chain in cushions(cushion) for p, q in zip(chain, chain[1:])]
    before = [_seg_dist(a, p, q) for p, q in walls]
    x, y = a
    for _ in range(int(2 * (cushion[2] - cushion[0]) / step)):
        x, y = x + ux, y + uy
        pocket = pocket_at((x, y), cushion)
        if pocket is not None:
            return pocket
        now = [_seg_dist((x, y), p, q) for p, q in walls]
        # touching counts only while getting closer (a ball leaving a rail is fine)
        if any(n < 0.97 * ball_r and n < m - 1e-9 for n, m in zip(now, before)):
            return None
        before = now
    return None
