"""Follow every ball through a video and compare predictions with what really happened.

Pure maths (no video, no model), so it can be tested on its own.

Units: table units, 32 = cushion to cushion. (0, 0) = top-left cushion corner, a ball is 1 unit wide.
Angles: degrees, 0 = to the right, 90 = up the screen. Speeds: table units per second of video.
"""
from __future__ import annotations

import math

from . import shot_power as sp
from . import table_shape

WIDTH, HEIGHT = 32.0, 32.0 * 782.0 / table_shape.REF_W  # playfield measured at 1562 x 782
R = 0.5               # ball radius
K = sp.SPEED_TO_UNITS_PER_S  # shot_power speed v x K = table units per second
BALL_E = 0.95         # ball-to-ball bounciness used for predictions (not fitted yet)
MOVED = 0.25          # further than this from its resting place = the ball is moving
MIN_SPEED = 0.8       # slower than this is treated as stopped
TOL = 0.13            # how far a point may sit off a straight stretch before a new one starts
WALLS = [(a, b) for chain in table_shape.cushions((0.0, 0.0, WIDTH, HEIGHT)) for a, b in zip(chain, chain[1:])]


def rail_hit(x, y, vx, vy, segments, r):
    """Unit vector into the cushion or jaw the ball is touching and moving towards, else None."""
    best, normal = r, None
    for (ax, ay), (bx, by) in segments:
        dx, dy = bx - ax, by - ay
        u = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        nx, ny = ax + u * dx - x, ay + u * dy - y
        d = math.hypot(nx, ny)
        if 1e-9 < d <= best and vx * nx + vy * ny > 1e-9 * d:
            best, normal = d, (nx / d, ny / d)
    return normal


def angle(v):
    return math.degrees(math.atan2(-v[1], v[0]))


def angle_diff(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def velocity(samples):
    """Least-squares velocity of [(t, x, y), ...]."""
    n = len(samples)
    if n < 2:
        return (0.0, 0.0)
    mt = sum(s[0] for s in samples) / n
    var = sum((s[0] - mt) ** 2 for s in samples) or 1e-12
    return tuple(sum((s[0] - mt) * s[i] for s in samples) / var for i in (1, 2))


def last_five(samples, hit_at=0, min_travel=1.0):
    """Velocity from the newest positions since the last hit: at least five, and more for a slow ball
    until they cover ``min_travel`` units (five frames of a slow ball are mostly detection noise)."""
    use = samples[hit_at:]
    n = 5
    while n < len(use) and math.dist(use[-n][1:], use[-1][1:]) < min_travel and n < 20:
        n += 1
    return velocity(use[-n:])


# ---------------------------------------------------------------- joining detections into balls
class Track:
    def __init__(self, number, t, x, y, kind):
        self.number, self.samples, self.kinds = number, [(t, x, y)], {kind: 1}
        self.lost_at = None

    @property
    def kind(self):
        return max(self.kinds, key=self.kinds.get)

    @property
    def name(self):
        return f"{self.kind.replace(' ', '_')}_{self.number}"

    def expected(self, t):
        t0, x, y = self.samples[-1]
        vx, vy = velocity(self.samples[-4:])
        if math.hypot(vx, vy) < MIN_SPEED:
            return (x, y)
        return (x + vx * (t - t0), y + vy * (t - t0))


class Tracker:
    """Gives each detection to the ball that was heading there."""

    def __init__(self):
        self.tracks: list[Track] = []

    def update(self, t, detections):
        """detections: [(x, y, kind)]. A ball not seen is kept for one second."""
        live = [tr for tr in self.tracks if tr.lost_at is None or t - tr.lost_at < 1.0]
        pairs = []
        for i, tr in enumerate(live):
            ex, ey = tr.expected(t)
            speed = math.hypot(*velocity(tr.samples[-4:]))
            gap = t - tr.samples[-1][0]
            gate = max(3.0 if speed >= MIN_SPEED else 6.0, speed * gap * 1.2 + 1.0)  # wide enough for a ball that is suddenly struck
            for j, (x, y, kind) in enumerate(detections):
                d = math.hypot(x - ex, y - ey)
                if d <= gate:
                    # prefer the same kind of ball: stops two close balls swapping names
                    pairs.append((d + (0.0 if kind == tr.kind else 0.6), i, j))
        used_t, used_d = set(), set()
        for _, i, j in sorted(pairs):
            if i in used_t or j in used_d:
                continue
            used_t.add(i)
            used_d.add(j)
            x, y, kind = detections[j]
            live[i].samples.append((t, x, y))
            live[i].kinds[kind] = live[i].kinds.get(kind, 0) + 1
            live[i].lost_at = None
        for i, tr in enumerate(live):
            if i not in used_t and tr.lost_at is None:
                tr.lost_at = t
        for j, (x, y, kind) in enumerate(detections):
            if j not in used_d:
                self.tracks.append(Track(len(self.tracks) + 1, t, x, y, kind))


# ---------------------------------------------------------------- cutting a path into straight stretches
def _off_line(points, p):
    """Distance of point p from the straight line fitted through ``points``."""
    n = len(points)
    mx, my = sum(q[1] for q in points) / n, sum(q[2] for q in points) / n
    sxx = sum((q[1] - mx) ** 2 for q in points)
    syy = sum((q[2] - my) ** 2 for q in points)
    sxy = sum((q[1] - mx) * (q[2] - my) for q in points)
    a = 0.5 * math.atan2(2 * sxy, sxx - syy)
    return abs(-math.sin(a) * (p[1] - mx) + math.cos(a) * (p[2] - my))


def _turned(piece, p):
    """True when p is off the piece's line, or behind its last point (a ball bouncing straight back)."""
    if _off_line(piece, p) > TOL:
        return True
    ax, ay = piece[-1][1] - piece[0][1], piece[-1][2] - piece[0][2]
    bx, by = p[1] - piece[-1][1], p[2] - piece[-1][2]
    n = math.hypot(ax, ay)
    return n > MOVED and (ax * bx + ay * by) / n < -0.05


def stretches(samples):
    """Split a ball's positions into [start index, end index) pieces, one per straight run."""
    start = next((i for i in range(1, len(samples)) if math.dist(samples[0][1:], samples[i][1:]) > MOVED), None)
    if start is None:
        return []
    begin = start - 1
    out, a, i = [], begin, begin + 2
    while i < len(samples):
        piece = samples[a:i]
        bad = len(piece) >= 3 and _turned(piece, samples[i])
        if bad and (i + 1 >= len(samples) or _turned(piece, samples[i + 1])):
            out.append((a, i))
            a = i
        i += 1
    out.append((a, len(samples)))
    return out


def cushion_near(p, margin=0.9):
    """(normal into the cushion, distance) of the nearest cushion or jaw, or None."""
    best = None
    for (ax, ay), (bx, by) in WALLS:
        dx, dy = bx - ax, by - ay
        u = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
        nx, ny = ax + u * dx - p[0], ay + u * dy - p[1]
        d = math.hypot(nx, ny)
        if 1e-9 < d <= margin and (best is None or d < best[1]):
            best = ((nx / d, ny / d), d)
    return best


# ---------------------------------------------------------------- predictions (incoming motion only)
def predict_cushion(v_in, normal):
    """Velocity after a cushion for a rolling ball without side spin, using the values in shot_power.py."""
    nx, ny = normal
    tx, ty = -ny, nx
    vn = (v_in[0] * nx + v_in[1] * ny) / K  # the formula was fitted in shot_power's speed v
    vt = (v_in[0] * tx + v_in[1] * ty) / K
    rest = max(0.2, min(1.0, sp.E0 - sp.E1 * abs(vn) + sp.E2 * vn * vn * 1e-3))
    new_vn = min(-rest * vn + (sp.KICK_N + sp.KICK1 * (abs(vn) - 15) / 100) * vn, -1e-3)
    new_vt = vt - max(0.0, sp.GRIP + sp.GRIP1 * (abs(vn) - 15) / 100) * vt + sp.KICK_T * vt
    return ((new_vn * nx + new_vt * tx) * K, (new_vn * ny + new_vt * ty) * K)


def contact_point(start, direction, other):
    """Where the moving ball's centre is when it first touches a ball at ``other``, or None."""
    n = math.hypot(*direction)
    if n < 1e-9:
        return None
    ux, uy = direction[0] / n, direction[1] / n
    wx, wy = _sub(other, start)
    along = wx * ux + wy * uy
    miss2 = wx * wx + wy * wy - along * along
    if along <= 0 or miss2 > (2 * R) ** 2:
        return None
    s = along - math.sqrt((2 * R) ** 2 - miss2)
    return (start[0] + ux * s, start[1] + uy * s)


def predict_ball_hit(v_in, contact, other):
    """(velocity of the moving ball, velocity of the struck ball) just after they touch."""
    nx, ny = _sub(other, contact)
    d = math.hypot(nx, ny) or 1.0
    nx, ny = nx / d, ny / d
    push = (1 + BALL_E) / 2 * (v_in[0] * nx + v_in[1] * ny)
    return (v_in[0] - push * nx, v_in[1] - push * ny), (push * nx, push * ny)


def next_event(pos, v, others):
    """What a ball at ``pos`` moving at ``v`` should reach first: ('ball', name, contact point),
    ('cushion', None, point), ('pocket', index, point) or ('none', None, None)."""
    speed = math.hypot(*v)
    if speed < MIN_SPEED:
        return ("none", None, None)
    ux, uy = v[0] / speed, v[1] / speed
    hits = []
    for name, p in others.items():
        c = contact_point(pos, v, p)
        if c is not None:
            hits.append((math.dist(pos, c), "ball", name, c))
    x, y = pos
    for k in range(1, 700):
        x, y = pos[0] + ux * 0.1 * k, pos[1] + uy * 0.1 * k
        pocket = table_shape.pocket_at((x, y), (0.0, 0.0, WIDTH, HEIGHT))
        if pocket is not None:
            hits.append((0.1 * k, "pocket", pocket, (x, y)))
            break
        if rail_hit(x, y, ux, uy, WALLS, R) is not None:
            hits.append((0.1 * k, "cushion", None, (x, y)))
            break
    if not hits:
        return ("none", None, None)
    return min(hits, key=lambda h: h[0])[1:]


# ---------------------------------------------------------------- one shot -> log rows
def analyse_shot(tracks, aim=None, power=None):
    """tracks: {name: [(t, x, y)]} for one shot. aim: predicted cue ball angle from the game's aim
    ring, if seen. power: cue power in percent, if the bar was read. Returns log rows."""
    pieces = {name: stretches(s) for name, s in tracks.items()}

    def position(name, t):
        s = tracks[name]
        return min(s, key=lambda q: abs(q[0] - t))[1:]

    def speed_in(name, a, b):  # the last points may already be past the hit, so they are left out
        piece = tracks[name][a:b]
        return velocity((piece[:-2] if len(piece) > 5 else piece)[-10:])

    def clear_of(points, p):
        """Leave out positions right next to another ball: two close outlines blur into each other."""
        far = [q for q in points if math.dist(q[1:], p) > 1.8]
        return far if len(far) >= 3 else points

    def speed_out(name, a, b):
        piece = tracks[name][a:b]
        return velocity((piece[1:] if len(piece) > 4 else piece)[:8])

    order = sorted((tracks[n][a][0], n, k) for n, ps in pieces.items() for k, (a, _) in enumerate(ps))
    rows, expected = [], {}  # expected: (ball, stretch number) -> predicted velocity
    for t, name, k in order:
        a, b = pieces[name][k]
        s = tracks[name]
        if b - a < 3:
            continue
        real = speed_out(name, a, b)
        if math.hypot(*real) < MIN_SPEED:
            continue
        here = s[a][1:]
        event, other, pred, contact_at = "unknown", "", None, here
        if k:  # this ball was already moving: find what turned it
            pa, pb = pieces[name][k - 1]
            v_in = speed_in(name, pa, pb)
            near_ball = min(((math.dist(here, position(n, t)), n) for n in tracks if n != name), default=(9, ""))
            # the turn is noticed a little late, so look at the positions around it
            around = [(w, q) for q in s[max(0, a - 4):a + 2] if (w := cushion_near(q[1:]))]
            wall, touch = min(around, key=lambda z: z[0][1]) if around else (None, None)
            if near_ball[0] <= 2 * R + 0.6 and (wall is None or near_ball[0] - 2 * R < wall[1] - R):
                event, other = "ball", near_ball[1]
                first = tracks[other][0]
                target = first[1:] if math.dist(first[1:], position(other, t - 0.1)) < MOVED else position(other, t - 0.1)
                use = clear_of(s[pa:pb], target)[-12:]
                for qa, qb in reversed(pieces[name][:k]):  # a short blurred run near contact is skipped
                    far = [q for q in s[qa:qb] if math.dist(q[1:], target) > 1.8]
                    if len(far) >= 5:
                        use = far[-12:]
                        break
                v_in = velocity(use)
                mean = tuple(sum(q[i] for q in use) / len(use) for i in (1, 2))
                c = contact_point(mean, v_in, target) or here
                pred, contact_at = predict_ball_hit(v_in, c, target)[0], c
            elif wall:
                event, pred, contact_at = "cushion", predict_cushion(v_in, wall[0]), touch[1:]
            else:
                event, pred = "curve", v_in
        else:  # this ball has just started
            here = contact_at = s[0][1:]  # where it was resting
            hitters = []
            for n, ps in pieces.items():
                if n == name:
                    continue
                # the newest straight run of that ball with enough points clear of this one
                for a2, b2 in reversed(ps):
                    before = [q for q in tracks[n][a2:b2] if q[0] <= t - 0.02 and math.dist(q[1:], here) > 1.8]
                    if len(before) >= 5 and before[-1][0] > t - 0.5:
                        use = before[-12:]
                        v_in = velocity(use)
                        mean = tuple(sum(q[i] for q in use) / len(use) for i in (1, 2))
                        c = contact_point(mean, v_in, here)
                        if c is not None and math.dist(c, position(n, t)) < 4.0:
                            hitters.append((math.dist(c, position(n, t)), n, v_in, c))
                        break
            if hitters:
                _, other, v_in, c = min(hitters)
                event, pred, contact_at = "struck_by_ball", predict_ball_hit(v_in, c, here)[1], c
            else:
                event = "cue_strike"
                if aim is not None or power is not None:
                    a_deg = aim if aim is not None else angle(real)
                    mag = sp.speed(power) * K if power is not None else math.hypot(*real)
                    pred = (mag * math.cos(math.radians(a_deg)), -mag * math.sin(math.radians(a_deg)))
        row = {
            "time": round(t, 3), "ball": name, "event": event, "other_ball": other,
            "x": round(contact_at[0], 2), "y": round(contact_at[1], 2),
            "real_angle": round(angle(real), 2), "real_speed": round(math.hypot(*real), 2),
            "pred_angle": "", "pred_speed": "", "angle_error": "", "speed_error": "",
            "frames": b - a, "quality": "ok" if b - a >= 5 and math.hypot(*real) >= 2.5 else "weak",
        }
        if pred is not None and math.hypot(*pred) > 1e-6:
            have_angle = not (event == "cue_strike" and aim is None)
            have_speed = not (event == "cue_strike" and power is None)
            if have_angle:
                row["pred_angle"] = round(angle(pred), 2)
                row["angle_error"] = round(angle_diff(angle(real), angle(pred)), 2)
            if have_speed:
                row["pred_speed"] = round(math.hypot(*pred), 2)
                row["speed_error"] = round(math.hypot(*real) - math.hypot(*pred), 2)
        rows.append(row)
    return rows