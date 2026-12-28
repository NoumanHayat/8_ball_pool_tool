
"""Potted cue ball: in practice mode it reappears at the table centre, which looks like a jump.

The path is cut where the ball entered the pocket, and the shot gets ball_lost=True and pocket=0..5,
so the calibrators leave it out. New recordings are checked automatically. For old files:

    PYTHONPATH=src python3 -m pool_aim.potted src/pool_aim/recordings
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

CENTRE = (16.0, 8.02)  # table units, where the cue ball reappears
POCKETS = [(0, 0), (16, 0), (32, 0), (0, 16.04), (16, 16.04), (32, 16.04)]


def _in_pocket(p):
    """Ball centre beyond a cushion line, next to a pocket: it has dropped."""
    x, y = p
    off = x < 0.25 or x > 31.75 or y < 0.2 or y > 15.84
    return off and min(math.dist(p, q) for q in POCKETS) < 1.5


def _despike(path):
    """Remove 1-3 sample tracking errors: an impossible jump away and straight back."""
    i, removed = 1, 0
    while i < len(path) - 1:
        a, b = path[i - 1], path[i]
        if math.dist(a[1:3], b[1:3]) > 3 and math.dist(a[1:3], b[1:3]) > 150 * (b[0] - a[0]):
            back = next((j for j in range(i + 1, min(i + 4, len(path))) if math.dist(path[j][1:3], a[1:3]) < 1.5), None)
            if back:
                removed += back - i
                del path[i:back]
                continue
        i += 1
    return removed


def mark_potted(rec):
    """Clean ``rec`` in place. Returns True if anything was removed."""
    path = rec.get("path") or []
    if len(path) < 3:
        return False
    cut = pocket = None
    for i in range(1, len(path)):
        if _in_pocket(path[i][1:3]):
            rest = path[i:]
            jumps = any(math.dist(a[1:3], b[1:3]) > 3 for a, b in zip(rest, rest[1:]))
            if jumps or len(rest) <= 12 or math.dist(rest[-1][1:3], CENTRE) < 0.8 or all(_in_pocket(q[1:3]) for q in rest):
                cut = i
                break
    if cut is None and math.dist(path[-1][1:3], CENTRE) < 0.8:  # reappeared at the centre
        for j in range(len(path) - 2, -1, -1):
            a, b = path[j][1:3], path[j + 1][1:3]
            if math.dist(a, b) > 3 and math.dist(b, CENTRE) < 0.8:
                if min(math.dist(a, q) for q in POCKETS) < 3:
                    cut = j
                break
    changed = False
    if cut is not None:
        pocket = min(range(6), key=lambda k: math.dist(path[cut][1:3], POCKETS[k]))
        changed = cut + 1 < len(path) or "pocket" not in rec or rec["pocket"] is None
        path = path[:cut + 1]
        rec["pocket"], rec["ball_lost"] = pocket, True
    changed = bool(_despike(path)) or changed
    if changed:
        rec["path"] = path
        rec["bounces"] = [h for h in rec.get("bounces", []) if h.get("time", 0) <= path[-1][0]]
        rec["end"] = path[-1][1:3]
        rec["duration"] = round(path[-1][0], 3)
        rec["distance"] = round(sum(math.dist(a[1:3], b[1:3]) for a, b in zip(path, path[1:])), 3)
    return changed


def main(folder):
    found = 0
    for file in sorted(Path(folder).glob("shot_*.json")):
        rec = json.loads(file.read_text())
        original = file.read_text()
        if mark_potted(rec):
            backup = file.parent / "before_potted_fix"
            backup.mkdir(exist_ok=True)
            (backup / file.name).write_text(original)
            file.write_text(json.dumps(rec))
            found += 1
            print(f"{file.name}: cleaned (pocket {rec.get('pocket')})")
    print(f"{found} shot(s) cleaned")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1]) 
