"""Pool Aim 2.0 upgrade. Run:  python upgrade_v2.py path/to/pool_aim"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
src = next((f for f in root.glob("*.py") if f.name != Path(__file__).name
            and "class Overlay(" in f.read_text(encoding="utf-8")), None)
if src is None:
    sys.exit("Overlay file not found: pass the pool_aim folder")
s = original = src.read_text(encoding="utf-8")
if "shot_power" in s:
    sys.exit("Already upgraded")

SHOT_POWER = '"""Cue power (%) -> roll distance in ruler divisions, and path trimming. No Qt."""\nimport math\n\nRULER = 32  # x: divisions across the table\n# (power %, distance). Below 10 % is assumed to scale down to zero.\nTABLE = [(0, 0), (10, 6.6), (15, 15.4), (18, 23.5), (20, 27.4), (25, 36.1), (30, 41.0), (33, 43.5),\n         (35, 47.1), (40, 54.1), (45, 62.8), (50, 66.2), (52, 67.2), (55, 68.5), (60, 71.5),\n         (65, 74.5), (70, 78.1), (73, 80.8), (75, 82.6), (80, 95.5), (85, 102.8), (88, 107.3),\n         (90, 110.5), (95, 120.9), (97, 127.0), (99, 129.2)]\n\n\ndef distance(power):\n    if power >= 100:\n        return 160.6  # fixed point\n    for (p0, d0), (p1, d1) in zip(TABLE, TABLE[1:]):\n        if power <= p1:\n            return d0 + (max(power, p0) - p0) * (d1 - d0) / (p1 - p0)\n    return TABLE[-1][1]\n\n\ndef trim(segs, length, slack=0.0):\n    """Cut [((x, y), (x, y)), ...] to `length`. Returns (segments, stop point or None)."""\n    total = sum(math.dist(a, b) for a, b in segs)\n    if length >= total - slack:\n        return list(segs), None\n    out = []\n    for a, b in segs:\n        d = math.dist(a, b)\n        if length <= d:\n            f = max(length, 0) / d if d else 0\n            end = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)\n            return out + [(a, end)], end\n        out.append((a, b))\n        length -= d\n    return out, None\n'

def rep(old, new, n=1):
    global s
    assert s.count(old) == n, (old, s.count(old))
    s = s.replace(old, new)

rep("power, vision\n", "power, shot_power, vision\n")
rep('    "impact_circle_scale": 1.0,\n', '    "impact_circle_scale": 1.0,\n    # True = a thin cut passes less distance to the target ball (times cos^2 of the cut angle)\n    "cut_power_loss": False,\n')
rep('("W", "React shot: re-lock C onto the white ball")', '("W", "Snap W (or C in React shot) onto the white ball")')
# W circle state
rep("        self.marker = QtCore.QPointF(r.center())\n", "        self.marker = QtCore.QPointF(r.center())\n        self.white = QtCore.QPointF(self.p1)  # W: the cue ball\n")
rep("        self.p3 = self._clamp_point_to_table(self.p3)\n", "        self.p3 = self._clamp_point_to_table(self.p3)\n        self.white = self._clamp_point_to_table(self.white)\n")
rep("                self.p3 += dp\n", "                self.p3 += dp\n                self.white += dp\n")
rep('            "p3": [self.p3.x(), self.p3.y()],\n', '            "p3": [self.p3.x(), self.p3.y()],\n            "white": [self.white.x(), self.white.y()],\n')
rep('("p1", "p2", "p3", "marker"):\n', '("p1", "p2", "p3", "marker", "white"):\n')
rep('        self.last_target = cfg.get(', '        if "white" not in cfg:\n            self.white = QtCore.QPointF(self.p1)\n        self.last_target = cfg.get(')
rep('else ("p1", "p2")\n', 'else ("white", "p1", "p2")\n            if not self.flags["react_shot"] and dist(self.white, self.p1) < self.ball_radius:\n                names = ("p1", "p2", "white")\n')
rep('                    self.last_target = name\n', '                    if name != "white":\n                        self.last_target = name\n')
# redraw when power changes
rep("        if self.power.meter.update_from(rgb) or recolor:\n", "        changed = self.power.meter.update_from(rgb)\n        if changed:\n            self.update()\n        if changed or recolor:\n")
# helpers
rep("    # ---------------- React shot -----------------\n", '''    # ---------------- Power-limited paths -----------------
    def _travel_px(self):
        """Roll distance in px for the current cue power, or None (power zero: full path)."""
        p = self.power.meter.percent if self.flags["power_box"] else None
        if p is None or p < 2:
            return None
        cl, _, cr, _ = self._cushion_rect()
        return shot_power.distance(p) * (cr - cl) / shot_power.RULER

    def _trim(self, segs, length):
        out, stop = shot_power.trim([(_xy(a), _xy(b)) for a, b in segs], length, self.pocket_radius)
        return [(_pt(a), _pt(b)) for a, b in out], None if stop is None else _pt(stop)

    def _stop_at_pocket(self, segs):
        for i, (a, b) in enumerate(segs):
            pk = self._pocket_for(a, b, max_end_dist=self._rail_reach())
            if pk is not None:
                ux, uy = geometry.unit(_xy(a), _xy(b))
                along = (pk.x() - a.x()) * ux + (pk.y() - a.y()) * uy
                return segs[:i] + [(a, QtCore.QPointF(a.x() + ux * along, a.y() + uy * along))]
        return segs

    def _paint_stop(self, painter, pt):
        if pt is not None:
            self._ring(painter, pt, self.ball_radius, color=QtGui.QColor(255, 210, 0), width=3)

    def _cue_to_target(self, painter, limit):
        """Draw W -> contact with C. Returns the distance left for C (None = full path)."""
        r = self.ball_radius
        if dist(self.white, self.p1) <= 1.5 * r:
            return limit  # W is on C: C is the cue ball itself
        ux, uy = geometry.unit(_xy(self.p1), _xy(self.p2))
        ghost = QtCore.QPointF(self.p1.x() - ux * 2 * r, self.p1.y() - uy * 2 * r)
        vx, vy = geometry.unit(_xy(self.white), _xy(ghost))
        cos = vx * ux + vy * uy
        segs, stop = [(self.white, ghost)], None
        if limit is not None:
            segs, stop = shot_power.trim([(_xy(self.white), _xy(ghost))], limit)
            segs = [(_pt(a), _pt(b)) for a, b in segs]
            stop = None if stop is None else _pt(stop)
        painter.setPen(QtGui.QPen(self._rgba(230), 2, QtCore.Qt.DashLine))
        for a, b in segs:
            painter.drawLine(a, b)
        self._paint_stop(painter, stop)
        if stop is not None or cos <= 0:  # falls short, or W cannot make this cut
            return 0.0
        if limit is None:
            return None
        left = max(0.0, limit - dist(self.white, ghost))
        return left * cos * cos if SIZING["cut_power_loss"] else left

    # ---------------- React shot -----------------
''')
# bank / double bank
a = s.index("            segments = self._bank_path(vx, vy, max_banks)")
b = s.index("            # Does the last leg really drop into a pocket?", a)
s = s[:a] + '''            limit = self._travel_px()
            roll = self._cue_to_target(painter, limit)
            segments = self._stop_at_pocket(self._bank_path(vx, vy, max_banks if roll is None else 8))
            stop = None
            if roll is not None:
                segments, stop = self._trim(segments, roll) if roll > 0 else ([], None)
            self._paint_stop(painter, stop)

''' + s[b:]
rep("                pk = self._pocket_for(*segments[-1], max_end_dist=self._rail_reach())\n                band", "                pk = None if stop else self._pocket_for(*segments[-1], max_end_dist=self._rail_reach())\n                band")
rep("                if glow_on:\n                    pk = self._pocket_for(self.p1, end)", "                if glow_on and self._travel_px() is None:\n                    pk = self._pocket_for(self.p1, end)")
# react shot
rep('raw = geometry.bank_segments(start, v, rect, SIZING["react_max_banks"])', 'full = self._travel_px() is None\n        raw = geometry.bank_segments(start, v, rect, SIZING["react_max_banks"] if full else 8)')
rep('u, rect, SIZING["react_target_banks"])', 'u, rect, SIZING["react_target_banks"] if self._travel_px() is None else 8)')
rep("            # does the last leg run into a pocket (after a rail bounce)?\n", "            out = self._stop_at_pocket(out)\n")
rep("self._react_geometry()\n        if self._red_on():", '''self._react_geometry()
        limit = self._travel_px()
        if limit is not None:
            used = sum(dist(a, b) for a, b in cue_segs)
            cue_segs, stop = self._trim(cue_segs, limit)
            if stop is not None:
                impact, tgt_segs, pocket = None, [], None
            elif impact is not None and tgt_segs:
                left = max(0.0, limit - used)
                if SIZING["cut_power_loss"]:
                    a, b = cue_segs[-1]
                    c = geometry.unit(_xy(a), _xy(b))
                    t = geometry.unit(impact, _xy(self.p3))
                    left *= max(0.0, c[0] * t[0] + c[1] * t[1]) ** 2
                tgt_segs, stop = self._trim(tgt_segs, left)
                if stop is not None:
                    pocket = None
            self._paint_stop(painter, stop)
        if self._red_on():''')
# draw W
rep("        if react:\n            # third circle", "        if not react:\n            self._circle(painter, self.white, self.ball_radius, self.ball_radius)\n        if react:\n            # third circle")
rep("        # Grips\n", '''        if not react and dist(self.white, self.p1) > self.ball_radius:
            painter.drawText(QtCore.QRectF(self.white.x() - 12, self.white.y() - 12, 24, 24), QtCore.Qt.AlignCenter, "W")

        # Grips
''')
# keep W on the cue ball whenever the screen is read
rep('''        if not self.flags["react_shot"]:
            self.toast("Turn on React shot (E) first")
            return
''', "")
rep("exclude_xy=to_crop(self.p3))\n", 'exclude_xy=to_crop(self.p3) if self.flags["react_shot"] else None)\n')
rep('            self.toast("Could not find the white ball, drag C onto it")\n            return\n', '''            self.toast("Could not find the white ball, drag the circle onto it")
            return
        if not self.flags["react_shot"]:
            self.white = self._clamp_point_to_table(QtCore.QPointF(cue[0] / dpr + ox, cue[1] / dpr + oy))
            self.toast("W on white ball")
            self.update()
            return
''')
rep("            self.p1 = self._clamp_point_to_table(QtCore.QPointF(cue[0] / dpr + ox, cue[1] / dpr + oy))\n\n        # The game", "            self.p1 = self._clamp_point_to_table(QtCore.QPointF(cue[0] / dpr + ox, cue[1] / dpr + oy))\n            self.white = QtCore.QPointF(self.p1)\n\n        # The game")
rep('            self.toast("Could not find the cue ball")\n            return\n', '            self.toast("Could not find the cue ball")\n            return\n        self.white = self._clamp_point_to_table(QtCore.QPointF(cue[0] / dpr + ox, cue[1] / dpr + oy))\n')

compile(s, str(src), "exec")
src.with_suffix(".py.v1bak").write_text(original, encoding="utf-8")
(src.parent / "shot_power.py").write_text(SHOT_POWER, encoding="utf-8")
src.write_text(s, encoding="utf-8")
init = src.parent / "__init__.py"
if init.exists():
    import re
    init.write_text(re.sub(r'(__version__\s*=\s*)["\'][^"\']*["\']', r'\1"2.0.0"', init.read_text(encoding="utf-8")), encoding="utf-8")
print("Upgraded to 2.0. Backup:", src.with_suffix(".py.v1bak"))
