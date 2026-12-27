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


def mark_potted(rec):
    """Change ``rec`` in place if the ball was potted. Returns True if it was."""
    path = rec.get("path") or []
    if len(path) < 3 or "pocket" in rec or math.dist(path[-1][1:3], CENTRE) > 0.8:
        return False
    for j in range(len(path) - 2, -1, -1):
        a, b = path[j][1:3], path[j + 1][1:3]
        if math.dist(a, b) > 3 and math.dist(b, CENTRE) < 0.8:
            break
    else:
        return False  # it rolled to the centre normally
    pocket = min(range(6), key=lambda k: math.dist(a, POCKETS[k]))
    cut = j
    while cut > 1 and math.dist(path[cut][1:3], POCKETS[pocket]) < 1.2:
        cut -= 1  # drop the animation inside the pocket
    cut = min(cut + 1, j)
    rec["path"] = path[:cut + 1]
    rec["bounces"] = [h for h in rec.get("bounces", []) if h.get("time", 0) <= path[cut][0]]
    rec["pocket"], rec["ball_lost"] = pocket, True
    return True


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
            print(f"{file.name}: potted in pocket {rec['pocket'] + 1}")
    print(f"{found} potted shot(s) marked")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
