"""Cue power (%) -> roll distance in ruler divisions, and path trimming. No Qt."""
import math

RULER = 32  # x: divisions across the table
# (power %, distance). Below 10 % is assumed to scale down to zero.
TABLE = [(0, 0), (10, 6.6), (15, 15.4), (18, 23.5), (20, 27.4), (25, 36.1), (30, 41.0), (33, 43.5),
         (35, 47.1), (40, 54.1), (45, 62.8), (50, 66.2), (52, 67.2), (55, 68.5), (60, 71.5),
         (65, 74.5), (70, 78.1), (73, 80.8), (75, 82.6), (80, 95.5), (85, 102.8), (88, 107.3),
         (90, 110.5), (95, 120.9), (97, 127.0), (99, 129.2)]
# (from %, to %, start distance, per 1%)
ROWS = [(10,15,6.6,1.78), (15,18,15.4,2.69), (18,20,23.5,1.93), (20,25,27.4,1.74),
        (25,30,36.1,.99), (30,33,41.0,.83), (33,35,43.5,1.80), (35,40,47.1,1.39),
        (40,45,54.1,1.74), (45,50,62.8,.69), (50,52,66.2,.49), (52,55,67.2,.43),
        (55,60,68.5,.59), (60,65,71.5,.62), (65,70,74.5,.72), (70,73,78.1,.88),
        (73,75,80.8,.91), (75,80,82.6,2.59), (80,85,95.5,1.45), (85,88,102.8,1.52),
        (88,90,107.3,1.62), (90,95,110.5,2.07), (95,97,120.9,3.05), (97,99,127.0,1.08)]


def distance(power):
    if power >= 100:
        return 160.6
    if power < 10:
        return power * 0.66
    for p0, p1, start, rate in ROWS:
        if power <= p1:
            return start + (power - p0) * rate
    return 129.2


def trim(segs, length, slack=0.0):
    """Cut [((x, y), (x, y)), ...] to `length`. Returns (segments, stop point or None)."""
    total = sum(math.dist(a, b) for a, b in segs)
    if length >= total - slack:
        return list(segs), None
    out = []
    for a, b in segs:
        d = math.dist(a, b)
        if length <= d:
            f = max(length, 0) / d if d else 0
            end = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            return out + [(a, end)], end
        out.append((a, b))
        length -= d
    return out, None
