"""Auto prediction (key A) and cue-ball-only prediction (key D). Both off: nothing here runs.
D shows just the white ball, whether A is on or off.

full    bank, double bank and React all off: the paths of every ball the shot moves
assist  one of those on: their own lines are left alone, and ONLY the white ball's path after it
        hits the target ball is added
"""
import math

from PyQt5 import QtCore, QtGui

from . import ball_physics, geometry, shot_power, vision

AFTER_COLOR = (255, 140, 0)  # assist mode: white ball after the hit


class AllPredict:
    def __init__(self, app):
        self.app = app
        self.balls = []  # [{"name", "x", "y"}] in overlay coordinates
        self.guide = {}  # the game's ghost ball and guide lines
        self.seen_aim = None  # aim circles when the balls were read
        self._cache = {}

    def mode(self):
        flags = self.app.flags
        if not (flags["all_balls"] or flags["cue_only"]):
            return "off"
        return "assist" if flags["react_shot"] or flags["bank"] or flags["double_bank"] else "full"

    # ---- reading the balls ----
    def _detect(self, rgb, dpr, ox, oy):
        a, r = self.app, self.app.ball_radius
        dets = vision.detect_objects(rgb, conf=0.35) or []
        pts = sorted(((d.name.replace("_", " "), d.cx / dpr + ox, d.cy / dpr + oy, d.conf) for d in dets),
                     key=lambda p: -p[3])
        ghosts = [(x, y) for n, x, y, _ in pts if "ghost" in n]
        left, top, right, bottom = a._cushion_rect()
        edge = 0.5 * r  # a ball centre cannot be nearer the cushion than this (skips balls in pockets)
        balls = []
        for name, x, y, _ in pts:
            if name not in vision.BALL_CLASSES or not (left + edge < x < right - edge and top + edge < y < bottom - edge):
                continue
            if name != "cue ball" and any(math.hypot(x - gx, y - gy) <= 1.2 * r for gx, gy in ghosts):
                continue  # the game's ghost circle is not a ball
            if all(math.hypot(x - b["x"], y - b["y"]) > 1.3 * r for b in balls):
                balls.append({"name": name, "x": x, "y": y})

        def best(key):
            return next(((x, y) for n, x, y, _ in pts if key in n), None)

        guide = {"ghost": best("ghost")}
        for key, prefix in (("target", "targeet line"), ("deflect", "deflection line")):  # names used by best.pt
            s, e = best(prefix + " start"), best(prefix + " end")
            if s and e and math.dist(s, e) > r:
                guide[key] = geometry.unit(s, e)
        return balls, guide

    def capture(self):
        grabbed = self.app._grab_table_crop()
        if grabbed is None or not vision.yolo_available():
            self.app.toast("Auto prediction: check screen capture, ultralytics and best.pt")
            return
        rgb, dpr, (ox, oy) = grabbed
        self.balls, self.guide = self._detect(rgb, dpr, ox, oy)
        self.seen_aim = self._aim_circles()
        if self.mode() == "full" and not any(b["name"] == "cue ball" for b in self.balls):
            self.app.toast("Cue ball not found: no ball prediction")
        self.app.update()

    # ---- physics (see ball_physics.py) ----
    def _aim_circles(self):
        a = self.app
        return (a.p1.x(), a.p1.y(), a.p2.x(), a.p2.y())

    def _play(self, starts, cue, direction, travel, guide=None):
        """ball_physics in screen pixels. Returns (paths, potted, index where the cue path meets a ball)."""
        a = self.app
        left, top, right, bottom = a._path_rect()
        cl, _, cr, _ = a._cushion_rect()
        unit = (cr - cl) / shot_power.RULER
        width, height = (right - left) / unit, (bottom - top) / unit
        v0 = math.sqrt(travel / unit if travel else 2 * width)
        key = (tuple(starts), cue, direction, v0, width, height, left, top, str(guide))
        if key not in self._cache:
            marks = {}
            paths, potted, _ = ball_physics.simulate(
                [((x - left) / unit, (y - top) / unit) for x, y in starts],
                cue, direction, v0, width, height, guide, marks)
            if len(self._cache) > 32:
                self._cache.clear()
            self._cache[key] = ([[(left + x * unit, top + y * unit) for x, y in p] for p in paths],
                                potted, marks.get("cue_hit"))
        return self._cache[key]

    # ---- full mode ----
    def simulate(self):
        """[{"name", "path": [(x, y)...], "potted": bool}] for every detected ball."""
        a, r = self.app, self.app.ball_radius
        cue = next((i for i, b in enumerate(self.balls) if b["name"] == "cue ball"), None)
        if cue is None:
            return []
        start = (self.balls[cue]["x"], self.balls[cue]["y"])
        p1, p2 = (a.p1.x(), a.p1.y()), (a.p2.x(), a.p2.y())
        u = geometry.unit(p1, p2)
        # the game's ghost ball is only trusted until you move the aim circles
        moved = self.seen_aim is None or math.dist(self._aim_circles(), self.seen_aim) > 0.5
        aim = None if moved else self.guide.get("ghost")
        if aim is None:
            if math.dist(start, p1) < 2 * r:  # C is on the white ball
                aim = (start[0] + u[0], start[1] + u[1])
            else:  # C is on the target ball: aim at the ghost position behind it
                aim = (p1[0] - 2 * r * u[0], p1[1] - 2 * r * u[1])
        paths, potted, _ = self._play([(b["x"], b["y"]) for b in self.balls], cue, geometry.unit(start, aim),
                                      a._travel_px(), None if moved else self.guide)
        return [{"name": b["name"], "path": paths[i], "potted": i in potted} for i, b in enumerate(self.balls)]

    # ---- assist mode ----
    def _shot(self):
        """(white ball, aim direction, target ball) for the bank / React lines on screen, or None."""
        a, r = self.app, self.app.ball_radius
        p1, p2, white = (a.p1.x(), a.p1.y()), (a.p2.x(), a.p2.y()), (a.white.x(), a.white.y())
        u = geometry.unit(p1, p2)
        if u == (0.0, 0.0):
            return None
        if a.flags["react_shot"]:  # C = white ball, A = aim, T = target ball
            return p1, u, (a.p3.x(), a.p3.y())
        if math.dist(white, p1) > 1.5 * r:  # bank: W = white ball, C = target ball, 8 = where the target goes
            aim = geometry.unit(white, (p1[0] - 2 * r * u[0], p1[1] - 2 * r * u[1]))
            if aim[0] * u[0] + aim[1] * u[1] <= 0:
                return None  # W cannot make this cut
            return white, aim, p1
        # W is on C, so C is the white ball: the target is the first detected ball on the line
        hits = []
        for b in self.balls:
            along = (b["x"] - p1[0]) * u[0] + (b["y"] - p1[1]) * u[1]
            miss = abs((b["x"] - p1[0]) * u[1] - (b["y"] - p1[1]) * u[0])
            if b["name"] != "cue ball" and along > r and miss < 2 * r:
                hits.append((along - math.sqrt(4 * r * r - miss * miss), (b["x"], b["y"])))
        return (p1, u, min(hits)[1]) if hits else None

    def white_after_hit(self):
        """Path (screen points) of the white ball after it hits the target ball, or []."""
        a, r = self.app, self.app.ball_radius
        shot = self._shot()
        if shot is None:
            return []
        white, aim, target = shot
        travel = a._travel_px()
        if travel is not None:  # power known: curved path with spin and cushions
            if travel <= 0:
                return []
            paths, _, mark = self._play([white, target], 0, aim, travel)
            return [] if mark is None else paths[0][mark:]
        # no power reading: straight line at right angles to the target's direction, up to the cushion
        dx, dy = target[0] - white[0], target[1] - white[1]
        along = dx * aim[0] + dy * aim[1]
        miss2 = dx * dx + dy * dy - along * along
        if along <= 0 or miss2 >= 4 * r * r:
            return []
        back = along - math.sqrt(4 * r * r - miss2)
        hit = (white[0] + aim[0] * back, white[1] + aim[1] * back)
        n = geometry.unit(hit, target)
        dot = aim[0] * n[0] + aim[1] * n[1]
        tx, ty = aim[0] - dot * n[0], aim[1] - dot * n[1]
        if math.hypot(tx, ty) < 0.05:
            return []  # full hit: the white ball stops
        left, top, right, bottom = a._path_rect()
        reach = [(lim - p) / d for p, d, lo, hi in ((hit[0], tx, left, right), (hit[1], ty, top, bottom))
                 if abs(d) > 1e-9 for lim in [hi if d > 0 else lo]]
        k = max(0.0, min(reach))
        return [hit, (hit[0] + tx * k, hit[1] + ty * k)]

    # ---- drawing ----
    def _line(self, painter, path, color):
        a = self.app
        painter.setBrush(QtCore.Qt.NoBrush)
        pts = [QtCore.QPointF(*q) for q in path]
        band = QtGui.QColor(color)
        band.setAlpha(80)  # see-through, so the balls under it stay visible
        painter.setPen(QtGui.QPen(band, 2 * a.ball_radius, QtCore.Qt.SolidLine,
                                  QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))  # one ball wide
        if a.flags["three_line"]:  # the wide colour only with key T
            painter.drawPolyline(QtGui.QPolygonF(pts))
        painter.setPen(QtGui.QPen(color, 2))  # where the centre of the ball travels
        painter.drawPolyline(QtGui.QPolygonF(pts))
        a._circle(painter, pts[-1], a.ball_radius, a.ball_radius)

    def paint(self, painter):
        mode = self.mode()
        if mode == "assist":
            # with Box2D and a power reading, React already draws the white ball after the hit
            a = self.app
            from .app import trajectory_box2d
            if (a.flags["react_shot"] and not a.flags["cue_only"] and trajectory_box2d is not None
                    and a._travel_px() is not None):
                return
            path = self.white_after_hit()
            if len(path) > 1:
                self._line(painter, path, QtGui.QColor(*AFTER_COLOR))
        elif mode == "full":
            for p in self.simulate():
                if self.app.flags["cue_only"] and p["name"] != "cue ball":
                    continue  # the other balls are still simulated, just not drawn
                if any(math.dist(p["path"][0], q) > 2 for q in p["path"]):
                    white = p["name"] == "cue ball"
                    self._line(painter, p["path"], QtGui.QColor(255, 255, 255) if white else QtGui.QColor(0, 220, 255))