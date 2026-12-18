"""Put this next to overlay.py and vision.py, then run:  python apply_update.py"""
from pathlib import Path

VISION_ADD = '''

def detect_game_line(rgb, cue_xy, r_px):
    """Follow the game's thin white guide from the cue ball.

    Returns ((x, y), (ux, uy)): a start point lying on the line and its direction, or None.
    """
    h, w = rgb.shape[:2]
    top = cv2.morphologyEx(rgb.min(axis=2), cv2.MORPH_TOPHAT, _ellipse(int(r_px * 0.6) | 1))
    thin = (top > 30).astype(np.uint8)
    mask = cv2.dilate(thin, _ellipse(3))
    c = np.array(cue_xy, np.float64)

    def sample(img, x, y):
        xi, yi = np.rint(x).astype(int), np.rint(y).astype(int)
        ok = (xi >= 0) & (yi >= 0) & (xi < w) & (yi < h)
        return np.where(ok, img[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)], 0)

    ang = np.radians(np.arange(0, 360, 0.25))
    s = np.arange(r_px * 1.5, math.hypot(w, h), 1.0)
    hit = sample(mask, c[0] + np.cos(ang)[:, None] * s, c[1] + np.sin(ang)[:, None] * s) > 0
    last = np.full(len(ang), s[0])
    alive = np.ones(len(ang), bool)
    for j, d in enumerate(s):
        last[alive & hit[:, j]] = d
        alive &= (d - last) <= r_px * 1.2

    picks = []
    for i in np.argsort(-last):
        if last[i] < r_px * 3 or len(picks) == 6:
            break
        if all(abs(math.remainder(ang[i] - ang[k], math.tau)) > 0.06 for k in picks):
            picks.append(i)
    if not picks:
        return None

    # the guide ends in a small ring; the cue stick does not
    t = np.linspace(0, math.tau, 36, endpoint=False)

    def has_ring(i):
        u = np.array([math.cos(ang[i]), math.sin(ang[i])])
        for k in np.linspace(0, 1.4, 12):
            x, y = c + u * (last[i] + k * r_px)
            for f in (0.75, 0.85, 0.95, 1.05):
                if (sample(mask, x + np.cos(t) * r_px * f, y + np.sin(t) * r_px * f) > 0).mean() > 0.6:
                    return True
        return False

    best = next((i for i in picks if has_ring(i)), picks[0])

    # fine fit: find the middle of the line all along its length
    u = np.array([math.cos(ang[best]), math.sin(ang[best])])
    n = np.array([-u[1], u[0]])
    along = np.arange(r_px * 1.5, last[best], 2.0)
    off = np.arange(-r_px * 0.5, r_px * 0.5 + 0.5, 0.5)
    pts = c + u * along[:, None, None] + n * off[None, :, None]
    val = sample(thin, pts[..., 0], pts[..., 1]).astype(float)
    total = val.sum(axis=1)
    good = total > 0
    if good.sum() < 10:
        return (float(c[0]), float(c[1])), (float(u[0]), float(u[1]))
    xs, ys = along[good], (val[good] * off).sum(axis=1) / total[good]
    b, a = np.polyfit(xs, ys, 1)
    keep = np.abs(ys - (a + b * xs)) < 2.0
    if keep.sum() >= 10:
        b, a = np.polyfit(xs[keep], ys[keep], 1)
    start = c + n * a
    d = (u + n * b) / math.hypot(1.0, b)
    return (float(start[0]), float(start[1])), (float(d[0]), float(d[1]))
'''

METHOD = '''    def _react_follow_game_line(self):
        """Key U in React shot: lay the C -> A line on top of the game's guide line."""
        grabbed = self._grab_table_crop()
        if grabbed is None:
            self.toast("Could not read the screen")
            return
        rgb, dpr, (ox, oy) = grabbed
        r_px = self.ball_radius * dpr
        start = ((self.p1.x() - ox) * dpr, (self.p1.y() - oy) * dpr)
        ball = vision.find_ball(rgb, start, r_px)
        found = vision.detect_game_line(rgb, ball[:2] if ball else start, r_px)
        if found is None:
            self.toast("No game line found. Press W to put C on the white ball")
            return
        (sx, sy), (ux, uy) = found
        self.p1 = self._clamp_point_to_table(QtCore.QPointF(sx / dpr + ox, sy / dpr + oy))
        cl, ct, cr, cb = self._cushion_rect()
        d = 12 * self.ball_radius
        while d >= 2:
            a = QtCore.QPointF(self.p1.x() + ux * d, self.p1.y() + uy * d)
            if cl <= a.x() <= cr and ct <= a.y() <= cb:
                self.p2 = a
                self.last_target = "p2"
                self.toast("Line matched to the game line")
                break
            d *= 0.9
        self.update()

'''

CIRCLE = '''    def _circle(self, painter, *args):
        if not self.flags["hide_circles"]:
            painter.drawEllipse(*args)

'''


def after(anchor, extra):
    return anchor, anchor + extra


EDITS = [
    after('("E", "React shot: C on cue ball, A sets angle, T on target ball"),',
          '\n    ("Y", "Hide / show all circles"),\n    ("U (React shot)", "Match line to the game line"),'),
    after('"react_shot": False,', '\n    "hide_circles": False,'),
    after('("react_shot", "React shot (hides bank / double bank)"),', '\n    ("hide_circles", "Hide all circles"),'),
    after('QtCore.Qt.Key_W: self.lock_cue_ball,',
          '\n            QtCore.Qt.Key_Y: lambda: self.set_flag("hide_circles", not self.flags["hide_circles"], notify=True),'),
    after('re-read the game\'s ball-path line and re-point 8 along it."""\n',
          '        if self.flags["react_shot"] and vision.available():\n'
          '            self._react_follow_game_line()\n            return\n'),
    # auto-centre for every circle, whatever mode is on
    ('''        want = self.flags["ball_detect"] and (
            self.flags["bank"] or self.flags["double_bank"] or self.flags["react_shot"]
        )
        if want:
''', '        if self.flags["ball_detect"]:\n'),
    ('''    def mouseReleaseEvent(self, e: QtGui.QMouseEvent):
        self.dragging_handle = None
''', '''    def mouseReleaseEvent(self, e: QtGui.QMouseEvent):
        was_marker = self.dragging_handle == "marker"
        self.dragging_handle = None
        if was_marker and self.flags["ball_detect"]:
            centre = self._detect_ball_centre(self.marker)
            if centre is not None:
                self._place("marker", centre, snap=False)
                self.update()
'''),
    # T circle white like the others
    ('painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0), 3))', 'painter.setPen(QtGui.QPen(QtCore.Qt.white, 2))'),
    # hide the C / A / 8 / T letters too
    ('painter.setPen(QtGui.QColor(255, 255, 255, 230))',
     'painter.setPen(QtGui.QColor(255, 255, 255, 0 if self.flags["hide_circles"] else 230))'),
]


def main():
    here = Path(__file__).parent
    o, v = here / "overlay.py", here / "vision.py"
    ot, vt = o.read_text(encoding="utf-8"), v.read_text(encoding="utf-8")
    if "def detect_game_line" in vt:
        raise SystemExit("Already updated.")
    for old, new in EDITS:
        if ot.count(old) != 1:
            raise SystemExit(f"Nothing changed. Could not match:\n{old}")
        ot = ot.replace(old, new)
    ot = ot.replace("painter.drawEllipse(", "self._circle(painter, ")
    ot = ot.replace("    def _ring(", CIRCLE + "    def _ring(", 1)
    ot = ot.replace("    def _drop_carried(", METHOD + "    def _drop_carried(", 1)
    for path, text in ((o, ot), (v, vt.rstrip() + "\n" + VISION_ADD)):
        compile(text, path.name, "exec")
        path.with_suffix(".py.bak").write_bytes(path.read_bytes())
        path.write_text(text, encoding="utf-8")
    print("Updated overlay.py and vision.py (backups: *.py.bak)")


if __name__ == "__main__":
    main()