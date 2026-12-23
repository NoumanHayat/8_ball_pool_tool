"""Aim the target ball from ghost ball + target line. Run: python upgrade_guide.py path/to/pool_aim"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
vis = root / "vision.py"
ui = next((f for f in root.glob("*.py") if f.name != Path(__file__).name
           and "class Overlay(" in f.read_text(encoding="utf-8")), None)
if ui is None or not vis.exists():
    sys.exit("Pass the pool_aim folder (vision.py and the overlay file)")
v, o = vis.read_text(encoding="utf-8"), ui.read_text(encoding="utf-8")
old_v, old_o = v, o
if "add_guide" in v:
    sys.exit("Already upgraded")

def rep(s, old, new):
    assert s.count(old) == 1, f"Could not patch near: {old!r}"
    return s.replace(old, new)

GUIDE = 'def add_guide(scene, dets, r_px):\n    """Target ball position + travel direction from the ghost ball and target line start/end."""\n\n    def best(test):\n        found = [d for d in dets if test(d.name.replace("_", " "))]\n        d = max(found, key=lambda d: d.conf, default=None)\n        return None if d is None else (d.cx, d.cy)\n\n    ghost = best(lambda n: "ghost" in n)\n    start = best(lambda n: "line start" in n and "deflect" not in n)\n    end = best(lambda n: "line end" in n and "deflect" not in n)\n    centre = scene.target[:2] if scene.target else start\n    if centre is None:\n        return scene\n\n    def unit(a, b, min_len):\n        if a is None or b is None:\n            return None\n        d = math.hypot(b[0] - a[0], b[1] - a[1])\n        return None if d < min_len else ((b[0] - a[0]) / d, (b[1] - a[1]) / d)\n\n    contact = unit(ghost, centre, r_px)  # line of centres: rough, but never backwards\n    direction = None\n    for tail in (start, centre):  # best: start -> end, then target ball -> end\n        u = unit(tail, end, r_px)\n        if u and (contact is None or u[0] * contact[0] + u[1] * contact[1] > 0):\n            direction = u\n            break\n    direction = direction or contact\n    if direction is None:\n        return scene\n    target = scene.target or (centre[0], centre[1], r_px)\n    return scene._replace(target=target, target_dir=direction)\n\n\n'
v = rep(v, '"target ball"}', '"target ball", "solid", "stripe"}')
v = rep(v, "def scene_from_detections(", GUIDE + "def scene_from_detections(")
v = rep(v, "of the game's \"Target line\", most confident first\n",
        "of the game's \"Target line\", most confident first\n    target_dir: tuple | None = None  # unit vector the target ball will travel\n")
v = rep(v, "    return Scene(\n        balls=[tup(d) for d in kept],", "    scene = Scene(\n        balls=[tup(d) for d in kept],")
line = "        target_lines=tuple((d.cx, d.cy, d.w, d.h) for d in lines),\n    )\n"
v = rep(v, line, line + "    return add_guide(scene, dets, r_px)\n")
mark = "        if target_xy is not None:\n            # a \"cue\" that is really"
o = rep(o, mark, "        if target_xy is not None and scene.target_dir is not None:\n"
                 "            return (float(target_xy[0]), float(target_xy[1])), scene.target_dir\n" + mark)

for path, new, old in ((vis, v, old_v), (ui, o, old_o)):
    compile(new, str(path), "exec")
for path, new, old in ((vis, v, old_v), (ui, o, old_o)):
    path.with_suffix(".py.bak_guide").write_text(old, encoding="utf-8")
    path.write_text(new, encoding="utf-8")
print("Done. Press P to test.")
