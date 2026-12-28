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
SIDE_MOUTH = 45.0  # straight cushion stops this far from the table centre line
SIDE_BACK = 38.0  # back end of the middle jaw: distance from the centre line
SIDE_DEPTH = 34.0  # back end of the middle jaw: distance behind the cushion line

NOSE_R = 8.0  # roundness of the jaw noses, where a straight cushion turns into a pocket (0 = sharp)

# Yellow line only (the drawing). These two do not change the predicted ball path.
HIT_SHARP = 1.0  # corner of the yellow line: 0 = round, 1 = fully pointed
HIT_LENGTH = 0.0  # in ball radii: 0 = ends at the pocket, 1 = longer, -1 = shorter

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


def _round(chain, radius, steps=8):
    """Replace each inner corner of a polyline with a circular arc of ``radius``."""
    if radius <= 0:
        return chain
    out = [chain[0]]
    for a, b, c in zip(chain, chain[1:], chain[2:]):
        ux, uy, wx, wy = b[0] - a[0], b[1] - a[1], c[0] - b[0], c[1] - b[1]
        la, lc = math.hypot(ux, uy), math.hypot(wx, wy)
        ux, uy, wx, wy = ux / la, uy / la, wx / lc, wy / lc
        turn = math.atan2(ux * wy - uy * wx, ux * wx + uy * wy)
        # how far from the corner the arc starts; never more than half of either piece
        t = min(radius * math.tan(abs(turn) / 2), la / 2, lc / 2)
        if t <= 1e-9:
            out.append(b)
            continue
        rad, sign = t / math.tan(abs(turn) / 2), math.copysign(1, turn)
        sx, sy = b[0] - ux * t, b[1] - uy * t
        ox, oy = sx - uy * rad * sign, sy + ux * rad * sign  # arc centre
        a0 = math.atan2(sy - oy, sx - ox)
        out += [(ox + rad * math.cos(a0 + turn * k / steps), oy + rad * math.sin(a0 + turn * k / steps))
                for k in range(steps + 1)]
    out.append(chain[-1])
    return out


def cushions(cushion, nose=None):
    """Six open polylines: jaw end -> round nose -> straight rail -> round nose -> jaw end."""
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
    return [_round(chain, (NOSE_R if nose is None else nose) * s) for chain in chains]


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


def walls(cushion):
    """Every straight piece of cushion and jaw as (start, end)."""
    return tuple((p, q) for chain in cushions(cushion) for p, q in zip(chain, chain[1:]))


def rail_hit(x, y, vx, vy, segments, r):
    """Unit vector from the ball into the cushion or jaw it is touching AND moving towards, else None.

    A pocket mouth has no segment across it, so a ball only turns there if it really clips a jaw.
    """
    best, normal = r, None
    for (ax, ay), (bx, by) in segments:
        dx, dy = bx - ax, by - ay
        u = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        nx, ny = ax + u * dx - x, ay + u * dy - y
        d = math.hypot(nx, ny)
        if 1e-9 < d <= best and vx * nx + vy * ny > 1e-9 * d:
            best, normal = d, (nx / d, ny / d)
    return normal


def _resize(line, extra):
    """Lengthen (``extra`` > 0) or shorten (< 0) both ends of a polyline."""
    for _ in range(2):
        line = line[::-1]
        if extra > 0:
            (ax, ay), (bx, by) = line[-2], line[-1]
            d = math.hypot(bx - ax, by - ay) or 1.0
            line = line + [(bx + (bx - ax) / d * extra, by + (by - ay) / d * extra)]
        else:
            cut = -extra
            while len(line) > 2 and math.dist(line[-2], line[-1]) <= cut:
                cut -= math.dist(line[-2], line[-1])
                line = line[:-1]
            (ax, ay), (bx, by) = line[-2], line[-1]
            d = math.hypot(bx - ax, by - ay) or 1.0
            t = max(0.0, 1 - cut / d)
            line = line[:-1] + [(ax + (bx - ax) * t, ay + (by - ay) * t)]
    return line


def hit_lines(cushion, r, steps=40):
    """Where the CENTRE of a ball of radius ``r`` is when it touches a cushion or jaw.

    Returns polylines ``r`` inside each cushion: tilted along the jaws, rounded at the jaw noses,
    and cut off where they reach a pocket.
    """
    mx, my = (cushion[0] + cushion[2]) / 2, (cushion[1] + cushion[3]) / 2
    lines = []
    # a pointed line needs the two straight pieces of each corner, without the rounding
    for chain in cushions(cushion, 0 if HIT_SHARP > 0 else None):
        normals = []
        for (ax, ay), (bx, by) in zip(chain, chain[1:]):
            d = math.hypot(bx - ax, by - ay)
            normals.append((-(by - ay) / d, (bx - ax) / d))
        # the longest piece is the straight rail: its normal must point into the table
        j = max(range(len(normals)), key=lambda k: math.dist(chain[k], chain[k + 1]))
        a, b = chain[j], chain[j + 1]
        if normals[j][0] * (mx - (a[0] + b[0]) / 2) + normals[j][1] * (my - (a[1] + b[1]) / 2) < 0:
            normals = [(-x, -y) for x, y in normals]
        pts = []
        for i, ((ax, ay), (bx, by)) in enumerate(zip(chain, chain[1:])):
            nx, ny = normals[i]
            if i:  # round the nose between the previous piece and this one
                a0 = math.atan2(normals[i - 1][1], normals[i - 1][0])
                turn = (math.atan2(ny, nx) - a0 + math.pi) % (2 * math.pi) - math.pi
                px, py = normals[i - 1]
                m = r / (1 + px * nx + py * ny)
                tip = (ax + (px + nx) * m, ay + (py + ny) * m)  # where the two straight lines meet
                ends = ((ax + px * r, ay + py * r), (ax + nx * r, ay + ny * r))
                for k in range(1, 8):
                    arc = (ax + r * math.cos(a0 + turn * k / 8), ay + r * math.sin(a0 + turn * k / 8))
                    p, q, u = (ends[0], tip, k / 4) if k <= 4 else (tip, ends[1], k / 4 - 1)
                    pts.append(tuple(c + HIT_SHARP * (p[j] + (q[j] - p[j]) * u - c) for j, c in enumerate(arc)))
            pts += [(ax + (bx - ax) * k / steps + nx * r, ay + (by - ay) * k / steps + ny * r)
                    for k in range(steps + 1)]
        run = []
        for p in pts + [None]:
            if p is not None and pocket_at(p, cushion) is None:
                run.append(p)
            elif run:
                lines.append(_resize(run, HIT_LENGTH * r))
                run = []
    return lines