"""Pure geometry helpers (no Qt) so the maths can be unit-tested."""

from __future__ import annotations

import math
from collections.abc import Sequence

from . import table_shape

Point = tuple[float, float]
# (left, top, right, bottom)
Rect = tuple[float, float, float, float]

_EPS = 1e-3


def dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def pocket_centers(rect: Rect) -> list[Point]:
    left, top, right, bottom = rect
    mid = (left + right) / 2
    return [(left, top), (mid, top), (right, top), (left, bottom), (mid, bottom), (right, bottom)]


def nearest_pocket(pt: Point, rect: Rect) -> tuple[Point, float]:
    """Return the closest pocket centre and its distance from ``pt``."""
    best = min(pocket_centers(rect), key=lambda c: dist(pt, c))
    return best, dist(pt, best)


def clamp_to_rect(pt: Point, rect: Rect) -> Point:
    left, top, right, bottom = rect
    return (min(max(pt[0], left), right), min(max(pt[1], top), bottom))


def bank_segments(
    start: Point, direction: Point, rect: Rect, max_banks: int = 2, bounce: float = 1.0
) -> list[tuple[Point, Point]]:
    """Trace a ball from ``start`` off the cushions and pocket jaws.

    ``rect`` is where the ball CENTRE meets the straight rails (31 table units wide). ``direction``
    need not be normalised but must be finite and non-zero. Returns one ``(from, to)`` segment per
    hit; the last one ends in a pocket if the ball drops. ``bounce`` is the share of the speed ACROSS
    the rail that survives a hit (1.0 = mirror reflection).
    """
    vx, vy = direction
    if not (math.isfinite(vx) and math.isfinite(vy)) or (vx == 0 and vy == 0):
        return []
    left, top, right, bottom = rect
    radius = (right - left) / 62
    if radius <= 0 or bottom <= top:
        return []
    cushion = (left - radius, top - radius, right + radius, bottom + radius)
    walls = table_shape.walls(cushion)
    step = radius / 5
    norm = math.hypot(vx, vy)
    vx, vy = vx / norm, vy / norm
    x, y = start
    anchor = (x, y)
    segments: list[tuple[Point, Point]] = []
    hits = 0
    for _ in range(int(400 * (right - left) / step) // 10):
        if hits >= max(0, max_banks):
            break
        normal = table_shape.rail_hit(x, y, vx, vy, walls, radius)
        if normal is not None:
            nx, ny = normal
            if dist(anchor, (x, y)) > _EPS:
                segments.append((anchor, (x, y)))
                anchor = (x, y)
                hits += 1
                if hits >= max_banks:
                    break
            vn = vx * nx + vy * ny
            vx, vy = vx - (1 + bounce) * vn * nx, vy - (1 + bounce) * vn * ny
            norm = math.hypot(vx, vy) or 1.0
            vx, vy = vx / norm, vy / norm
        x, y = x + vx * step, y + vy * step
        if table_shape.pocket_at((x, y), cushion) is not None:
            segments.append((anchor, (x, y)))
            break
    return segments


def points_finite(points: Sequence[Sequence[float]]) -> bool:
    return all(math.isfinite(v) for p in points for v in p)


def unit(a: Point, b: Point) -> Point:
    """Unit vector pointing from ``a`` to ``b`` (``(0, 0)`` if they coincide)."""
    d = dist(a, b)
    return (0.0, 0.0) if d < 1e-9 else ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def ghost_ball(obj: Point, pocket: Point, ball_radius: float) -> Point:
    """Where the cue ball must be at impact to send ``obj`` towards ``pocket``.

    It sits exactly two ball radii behind the object ball, on the line from the pocket through the object ball.
    """
    ux, uy = unit(obj, pocket)
    return (obj[0] - ux * 2 * ball_radius, obj[1] - uy * 2 * ball_radius)


def angle_between(a: Point, b: Point) -> float:
    """Unsigned angle in degrees (0-180) between two vectors."""
    na, nb = math.hypot(*a), math.hypot(*b)
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    cos = max(-1.0, min(1.0, (a[0] * b[0] + a[1] * b[1]) / (na * nb)))
    return math.degrees(math.acos(cos))


def cut_angle(cue: Point, obj: Point, pocket: Point) -> float:
    """Cut angle in degrees: 0 is a straight-in shot, 90 is an (impossible) full-thickness miss."""
    return angle_between((obj[0] - cue[0], obj[1] - cue[1]), (pocket[0] - obj[0], pocket[1] - obj[1]))


def best_pocket(
    cue: Point, obj: Point, rect: Rect, ball_radius: float, max_cut: float = 80.0
) -> tuple[int, float] | None:
    """Pick the pocket with the easiest (smallest) cut angle for the object ball.

    Returns ``(pocket_index, cut_angle_degrees)`` or ``None`` when no pocket is makeable. Pockets the object ball is
    already sitting in, and pockets that would need the cue ball behind the ghost position, are skipped.
    """
    best: tuple[int, float] | None = None
    for i, pocket in enumerate(pocket_centers(rect)):
        if dist(obj, pocket) <= 2 * ball_radius:
            continue
        angle = cut_angle(cue, obj, pocket)
        if angle > max_cut:
            continue
        if best is None or angle < best[1]:
            best = (i, angle)
    return best


def path_length(segments: Sequence[tuple[Point, Point]]) -> float:
    return sum(dist(a, b) for a, b in segments)


def difficulty(angle: float, length: float, table_width: float) -> str:
    """Rough shot difficulty label from cut angle and travel distance (relative to table width)."""
    score = angle / 90 * 0.7 + min(length / max(table_width, 1.0), 1.5) / 1.5 * 0.3
    if score < 0.22:
        return "Easy"
    if score < 0.45:
        return "Medium"
    if score < 0.7:
        return "Hard"
    return "Very hard"

# ---------------------------------------------------------------------------
#  Pocket entry tests (used by the red ball-width path + pocket glow)
# ---------------------------------------------------------------------------
def pocket_inward(idx: int, rect: Rect) -> Point:
    """Unit vector at pocket ``idx`` pointing INTO the table.

    Corner pockets are cut at 45 degrees (whatever the table's shape), side pockets open straight across.
    ``rect`` is kept in the signature so every pocket helper takes the same arguments.
    """
    del rect
    h = math.sqrt(0.5)
    return {
        0: (h, h),
        1: (0.0, 1.0),
        2: (-h, h),
        3: (h, -h),
        4: (0.0, -1.0),
        5: (-h, -h),
    }[idx]


def entry_angle(direction: Point, idx: int, rect: Rect) -> float:
    """Degrees between a travel direction and the straight-in direction of pocket ``idx`` (0 = dead centre)."""
    ix, iy = pocket_inward(idx, rect)
    return angle_between(direction, (-ix, -iy))


def pocket_on_line(
    a: Point,
    b: Point,
    rect: Rect,
    tol: float,
    max_entry_deg: float = 62.0,
    max_end_dist: float | None = None,
) -> int | None:
    """Index of the pocket a ball enters when it travels from ``a`` towards ``b`` (and beyond), else ``None``.

    The line must pass within ``tol`` pixels of the pocket centre, the pocket must be ahead of ``a``, and the ball
    must arrive from a direction the pocket can actually take (``max_entry_deg`` off straight-in), otherwise it
    would hit the jaw. If ``max_end_dist`` is given, the end of the segment ``b`` must also lie within that distance
    of the pocket (used for segments that stop at a rail instead of at the pocket).
    """
    ux, uy = unit(a, b)
    if ux == 0.0 and uy == 0.0:
        return None
    best: tuple[float, int] | None = None
    for i, pk in enumerate(pocket_centers(rect)):
        wx, wy = pk[0] - a[0], pk[1] - a[1]
        along = wx * ux + wy * uy
        if along <= 0:
            continue
        if abs(wx * uy - wy * ux) > tol:
            continue
        if max_end_dist is not None and dist(b, pk) > max_end_dist:
            continue
        if entry_angle((ux, uy), i, rect) > max_entry_deg:
            continue
        if best is None or along < best[0]:
            best = (along, i)
    return best[1] if best else None


def makeable_pockets(origin: Point, rect: Rect, min_dist: float, max_entry_deg: float = 62.0) -> list[int]:
    """Pockets a ball at ``origin`` could drop into with a straight shot (it arrives at a takeable angle)."""
    out = []
    for i, pk in enumerate(pocket_centers(rect)):
        if dist(origin, pk) <= min_dist:
            continue
        if entry_angle(unit(origin, pk), i, rect) <= max_entry_deg:
            out.append(i)
    return out