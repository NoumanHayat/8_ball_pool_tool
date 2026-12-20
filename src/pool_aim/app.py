"""Qt overlay UI for Pool Aim.

A transparent always-on-top overlay: it draws guides on screen and never injects into
or modifies any other process. Only if you switch on "Auto-centre on ball" (or press P for
auto-target, or use React shot) does it take a small screenshot at that moment to find a
ball's centre (see vision.py).
"""

from __future__ import annotations

import argparse
import logging
import math
import sys
import time

from PyQt5 import QtCore, QtGui, QtWidgets

from . import __version__, config, geometry, vision
from .themes import THEMES, next_theme

log = logging.getLogger("pool_aim")

# =====================================================================
#  ALL SIZING VARIABLES LIVE HERE  (change them in this one place)
# =====================================================================
SIZING = {
    # Default outer table box (x, y, w, h). It must cover the playable area AND the pockets.
    "default_table": (34, 171, 1133, 569),
    "min_width": 120,
    "min_height": 80,
    # Pockets (bigger = drawn bigger + more forgiving tolerances)
    "pocket_radius": 20.0,
    # Distance from the outer box to the cushion (inner playable edge). Pocket centres sit
    # on the cushion rectangle. Kept at 14 so the cushion rectangle and bank maths do not change
    # when the pockets grow; set it equal to pocket_radius if you want the outer box to wrap the pockets.
    "cushion_inset": 14.0,
    # Ball radius as a fraction of the outer table width.
    # Measured from your screenshots: the old 0.0125 made the overlay ball ~15% smaller than the game ball.
    # Live tuning: press . to grow / , to shrink (Shift = bigger step).
    "ball_radius_ratio": 0.0135,
    # Bank shots: the ball bounces this far AWAY from the table edge (the drawn border),
    # as a fraction of table width. 0.0075 = 0.75 % of the table width.
    "bounce_gap_table": 0.016,
    # Bank "stick to pocket": the line only locks onto a pocket when the shot really goes in,
    # i.e. the line passes within (pocket_radius * bank_snap_tol) of the pocket centre.
    # Smaller = stricter (0.5 very strict, 1.0 = anywhere inside the pocket circle).
    "bank_snap_tol": 0.8,
    # 3-line mode: side lines are this many ball-radii from the centre line (1.0 = ball edges).
    "side_line_balls": 1.0,
    # Red "ball path" (key T): ONE line along the main bank line, as wide as the ball,
    # so you can see exactly where the ball will travel.
    "three_line_color": (255, 40, 40),
    "three_line_alpha": 120,  # 0-255, lower = more see-through
    "three_line_ball_scale": 1.0,  # 1.0 = exactly the ball's width, 0.8 = a bit narrower
    # Size of the aim circles (C, A / 8 and T) in pixels. Smaller number = smaller circle.
    "circle_radius": 13.0,
    # Auto-target (key P): how far off the aim line (in ball radii) a ball may be and still
    # count as "being targeted", and how different it must look from the felt (0-441).
    "auto_target_corridor_balls": 2.1,
    "auto_target_min_contrast": 38.0,
    # React shot (key E)
    "react_max_banks": 3,  # max rail hits for the cue-ball line
    "react_target_banks": 2,  # max rail hits for the target-ball line
    "react_pocket_tol": 1.0,  # target line "goes in" if it misses pocket centre by < radius * this
    "react_target_color": (0, 0, 0),
    # Pocket glow (shown with the red ball-width path, key T): the glow lights up when the path really
    # drops into a pocket. The line must pass within (pocket_radius * pocket_glow_tol) of the pocket centre
    # and arrive at no more than pocket_entry_max_deg off straight-in (more than that hits the pocket jaw).
    "pocket_glow_tol": 0.9,
    "pocket_entry_max_deg": 62.0,
    "pocket_glow_color": (76, 217, 100),
    "pocket_glow_scale": 2.6,  # glow radius = pocket_radius * this
    # AI ball finder (vision.py + your trained best.pt). conf = how sure the model must be (0-1),
    # imgsz = the size the screenshot is shrunk to before the model looks at it (bigger = finds small balls, slower).
    "yolo_conf": 0.35,
    "yolo_imgsz": 960,
    # Dotted circle at T (the cue ball at the moment it touches T). 1.0 = real ball size.
    # Bigger values draw a larger circle that is slid back along the cue line so it still just
    # touches the T ball. Only the drawing changes: the shot maths always uses the real contact point.
    "impact_circle_scale": 1.0,
    # Drawing / interaction
    "corner_radius": 22.0,
    "border_width": 3,
    "line_thickness": 3,
    "handle_radius": 12.0,
    "grip_size": 10,
    "snap_thresh": 24.0,
    # Auto-size keyboard steps in pixels per side (+ / -, Shift = big step)
    "auto_step": 4.0,
    "auto_step_big": 16.0,
}

DEFAULT_FLAGS = {
    "lines": False,
    "single": True,
    "bank": True,
    "double_bank": False,
    "three_line": False,
    "ghost": False,
    "hud": False,
    "animate": False,
    "snap": False,
    "bank_snap": False,
    "auto_size": False,
    "ball_detect": True,
    "yolo_detect": True,
    "react_shot": False,
    "hide_circles": False,
}
FLAG_LABELS = [
    ("lines", "Pocket lines"),
    ("single", "Single aim line"),
    ("bank", "Bank shot"),
    ("double_bank", "Double bank shot"),
    ("three_line", "Red ball-width path + pocket glow (all lines)"),
    ("ghost", "Ghost ball + cut angle"),
    ("hud", "Shot info HUD"),
    ("animate", "Animations"),
    ("snap", "Snap balls to pockets"),
    ("bank_snap", "Bank line sticks to pocket"),
    ("auto_size", "Auto size (all sides together)"),
    ("ball_detect", "Auto-centre on ball (reads screen)"),
    ("yolo_detect", "AI ball finder (best.pt)"),
    ("react_shot", "React shot (hides bank / double bank)"),
    ("hide_circles", "Hide all circles"),
]
SHORTCUTS = [
    ("Enter", "Lock / unlock the table"),
    ("Click ball", "Pick up, move, click again to drop"),
    ("1 - 6", "Send last-moved ball to a pocket"),
    ("I / J / K / L, then 1-6", "Bank off top / left / bottom / right rail"),
    ("7", "Bank: right rail → top-left pocket"),
    ("X", "Swap cue and object ball"),
    ("O / P", "Auto-target: C on the ball the game line hits, 8 along the direction that ball will travel"),
    ("U", "Re-aim: keep C, point 8 along the game's new ball-path line"),
    ("E", "React shot: C on cue ball, A sets angle, T on target ball"),
    ("Y", "Hide / show all circles"),
    ("U (React shot)", "Match line to the game line"),
    ("Left / Right", "React shot: turn T ball path (angle 1), Shift = bigger step"),
    ("Up / Down", "React shot: turn T ball after rail bounce (angle 2)"),
    ("0", "Reset both T ball angles to 0"),
    (", / .", "Make the overlay balls smaller / bigger (Shift = bigger step)"),
    ("W", "React shot: re-lock C onto the white ball"),
    ("G", "Toggle ghost ball + cut angle"),
    ("T", "Red ball-width path + pocket glow on every line (single, pocket, bank, React)"),
    ("Q", "AI ball finder (best.pt) on / off"),
    ("S", "Bank line sticks to pocket on / off"),
    ("M", "Auto size / manual size"),
    ("B", "Auto-centre circle on clicked ball"),
    ("+  /  -", "Auto size: grow / shrink all sides"),
    ("C", "Cycle colour theme"),
    ("A", "Toggle animations"),
    ("H", "Toggle shot info HUD"),
    ("F2", "Open / close settings"),
    ("R", "Reset table and balls"),
    ("F11", "Cover the whole screen"),
    ("Ctrl+S / Ctrl+L", "Save / load settings"),
    ("F1  or  ?", "Show / hide this help"),
    ("Esc", "Cancel carry, then quit"),
    ("[  /  ]", "Nudge aim (Shift = bigger steps)"),
]

PANEL_QSS = """
QFrame#panel { background: rgba(24,26,33,235); border: 1px solid rgba(255,255,255,40); border-radius: 14px; }
QLabel { color: #e8eaf0; font-size: 12px; }
QLabel#title { font-size: 15px; font-weight: 600; }
QLabel#muted { color: #8a90a2; font-size: 11px; }
QPushButton { background: rgba(255,255,255,18); color: #e8eaf0; border: 1px solid rgba(255,255,255,30);
              border-radius: 8px; padding: 6px 10px; }
QPushButton:hover { background: rgba(255,255,255,34); }
QSlider::groove:horizontal { height: 4px; background: rgba(255,255,255,40); border-radius: 2px; }
QSlider::handle:horizontal { background: #fff; width: 14px; margin: -6px 0; border-radius: 7px; }
QSlider::sub-page:horizontal { background: #4cd964; border-radius: 2px; }
"""

# I / J / K / L pick the rail to bank off; then 1-6 picks the pocket.
RAIL_KEYS = {
    QtCore.Qt.Key_I: ("top", "Top rail"),
    QtCore.Qt.Key_J: ("left", "Left rail"),
    QtCore.Qt.Key_K: ("bottom", "Bottom rail"),
    QtCore.Qt.Key_L: ("right", "Right rail"),
}
RAIL_TIMEOUT = 3.0  # seconds a chosen rail stays armed


def dist(a: QtCore.QPointF, b: QtCore.QPointF) -> float:
    return math.hypot(a.x() - b.x(), a.y() - b.y())


def _pt(p: geometry.Point) -> QtCore.QPointF:
    return QtCore.QPointF(*p)


def _xy(p: QtCore.QPointF) -> geometry.Point:
    return (p.x(), p.y())


class Grip:
    def __init__(self, pos_getter, pos_setter):
        self.pos_getter = pos_getter
        self.pos_setter = pos_setter


class IOSSwitch(QtWidgets.QAbstractButton):
    toggledImmediately = QtCore.pyqtSignal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self._w, self._h = 40, 22
        self.setFixedSize(self._w, self._h)
        self.toggled.connect(self.toggledImmediately.emit)

    def sizeHint(self):
        return QtCore.QSize(self._w, self._h)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        r = QtCore.QRectF(0, 0, self.width(), self.height())
        radius = r.height() / 2
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor(76, 217, 100) if self.isChecked() else QtGui.QColor(90, 94, 108))
        p.drawRoundedRect(r, radius, radius)
        m = 2
        d = r.height() - m * 2
        x = r.width() - m - d if self.isChecked() else m
        p.setBrush(QtGui.QColor("white"))
        p.drawEllipse(QtCore.QRectF(x, m, d, d))


class Overlay(QtWidgets.QWidget):
    def __init__(self, animate: bool | None = None):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint | QtCore.Qt.Tool)
        self.setWindowTitle("Pool Aim")

        self.corner_radius = SIZING["corner_radius"]
        self.border_pen = QtGui.QPen(
            QtCore.Qt.white, SIZING["border_width"], cap=QtCore.Qt.RoundCap, join=QtCore.Qt.RoundJoin
        )
        self.pocket_radius = SIZING["pocket_radius"]
        self.circle_radius = SIZING["circle_radius"]
        self.handle_radius = SIZING["handle_radius"]
        self.grip_size = SIZING["grip_size"]
        self.snap_thresh = SIZING["snap_thresh"]
        self.flags = dict(DEFAULT_FLAGS)
        self.locked = False
        self.show_help = False
        self.line_thickness = SIZING["line_thickness"]
        # Two tuning angles for the T ball path in React shot (degrees, + = clockwise on screen)
        self.ball_ratio = SIZING["ball_radius_ratio"]  # ball radius / table width, tune live with , and .
        self.angle_t = 0.0  # turns the direction T leaves with, right after the hit
        self.angle_bank = 0.0  # extra turn applied every time the T ball bounces off a rail
        self.window_opacity = 0.95
        self.color_universal = QtGui.QColor(255, 255, 255)
        self.setWindowOpacity(self.window_opacity)
        self.carrying = None
        self.carry_offset = QtCore.QPointF(0, 0)
        self.dragging_handle = None
        self._snap_endpoint = None
        self._snap_active = False
        self._fullscreen = False
        self._saved_geometry = None
        self._pending_rail = None  # rail chosen with I/J/K/L, waiting for a pocket number
        self._pending_rail_time = 0.0
        self._toasts: list[tuple[str, float]] = []
        self._t0 = time.monotonic()

        self.reset_layout()
        self._build_grips()

        self.menu_button = QtWidgets.QPushButton("☰", self)
        self.menu_button.setFixedSize(44, 44)
        self.menu_button.setToolTip("Settings (F2)")
        self.menu_button.setStyleSheet(
            "QPushButton{border-radius:22px;background:rgba(24,26,33,235);color:white;"
            "border:1px solid rgba(255,255,255,90);font-size:18px;}"
            "QPushButton:hover{background:rgba(60,64,80,240);}"
        )
        self.menu_button.move(40, 40)
        self.menu_button.clicked.connect(self._toggle_panel)

        self.load_config()
        if animate is not None:
            self.flags["animate"] = animate
        self._build_panel()

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.update)
        self._sync_timer()
        self.resize(1200, 800)

    # ---------------- State helpers -----------------
    @property
    def t(self) -> float:
        """Seconds since start (drives all animations)."""
        return time.monotonic() - self._t0

    @property
    def ball_radius(self) -> float:
        return self.table_rect.width() * self.ball_ratio

    def reset_layout(self):
        self.table_rect = QtCore.QRectF(*SIZING["default_table"])
        self._place_defaults()
        self.last_target = "p2"
        self._snap_active = False
        self._snap_endpoint = None
        self._pending_rail = None

    def _place_defaults(self):
        r = self.table_rect
        self.p1 = QtCore.QPointF(r.left() + r.width() * 0.25, r.center().y())
        self.p2 = QtCore.QPointF(r.right() - r.width() * 0.25, r.center().y())
        self.p3 = QtCore.QPointF(r.center().x() + r.width() * 0.1, r.top() + r.height() * 0.3)
        self.marker = QtCore.QPointF(r.center())

    def _sync_timer(self):
        if not hasattr(self, "_timer"):
            return
        if self.flags["animate"]:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def toast(self, text: str):
        self._toasts.append((text, time.monotonic()))
        self._toasts = self._toasts[-3:]
        self.update()
        QtCore.QTimer.singleShot(2100, self.update)

    def set_flag(self, name: str, value: bool, notify: bool = False):
        self.flags[name] = value
        if name == "animate":
            self._sync_timer()
        if name == "bank_snap" and not value:
            self._snap_active = False
            self._snap_endpoint = None
        if name in self._switches:
            sw = self._switches[name]
            if sw.isChecked() != value:
                sw.blockSignals(True)
                sw.setChecked(value)
                sw.blockSignals(False)
        if name == "react_shot" and value:
            # let the overlay repaint first, then lock C onto the white ball
            QtCore.QTimer.singleShot(60, self.lock_cue_ball)
        if notify:
            label = dict(FLAG_LABELS)[name]
            self.toast(f"{label}: {'ON' if value else 'OFF'}")
        self.update()

    # ---------------- Panel -----------------
    def _build_panel(self):
        self._switches: dict[str, IOSSwitch] = {}
        self.panel = QtWidgets.QFrame(self)
        self.panel.setObjectName("panel")
        self.panel.setStyleSheet(PANEL_QSS)
        self.panel.setVisible(False)
        v = QtWidgets.QVBoxLayout(self.panel)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        head = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("🎱  Pool Aim")
        title.setObjectName("title")
        ver = QtWidgets.QLabel(f"v{__version__}")
        ver.setObjectName("muted")
        head.addWidget(title, 1)
        head.addWidget(ver)
        v.addLayout(head)

        for key, label in FLAG_LABELS:
            row = QtWidgets.QHBoxLayout()
            row.addWidget(QtWidgets.QLabel(label), 1)
            sw = IOSSwitch(checked=self.flags[key])
            sw.toggledImmediately.connect(lambda val, k=key: self.set_flag(k, val))
            self._switches[key] = sw
            row.addWidget(sw, 0, QtCore.Qt.AlignRight)
            v.addLayout(row)

        self._thick_slider = self._add_slider(v, "Line thickness", 1, 10, self.line_thickness, self._on_thickness)
        self._opac_slider = self._add_slider(
            v, "Overlay opacity", 30, 100, int(self.window_opacity * 100), self._on_opacity_changed
        )

        self._angle_widgets = {}
        self._add_angle_slider(v, "T ball angle 1", "angle_t")
        self._add_angle_slider(v, "T ball angle 2 (bank)", "angle_bank")

        v.addWidget(QtWidgets.QLabel("Colour theme"))
        sw_row = QtWidgets.QHBoxLayout()
        sw_row.setSpacing(6)
        for name, rgb in THEMES:
            b = QtWidgets.QPushButton()
            b.setFixedSize(24, 24)
            b.setToolTip(name)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton{{background:rgb{rgb};border-radius:12px;"
                "border:2px solid rgba(255,255,255,120);padding:0;}}"
                "QPushButton:hover{border:2px solid white;}"
            )
            b.clicked.connect(lambda _=False, c=rgb, n=name: self.set_theme(c, n))
            sw_row.addWidget(b)
        custom = QtWidgets.QPushButton("…")
        custom.setFixedSize(24, 24)
        custom.setToolTip("Custom colour")
        custom.setStyleSheet("QPushButton{border-radius:12px;padding:0;}")
        custom.clicked.connect(self._pick_universal_color)
        sw_row.addWidget(custom)
        sw_row.addStretch(1)
        v.addLayout(sw_row)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(6)
        for i, (text, slot) in enumerate(
            [
                ("Swap balls (X)", self.swap_balls),
                ("Auto-target (P)", self.auto_target_ball),
                ("Lock C on white (W)", self.lock_cue_ball),
                ("Reset (R)", self.reset_all),
                ("Save", self.save_config),
                ("Load", self.load_config),
                ("Help (F1)", self.toggle_help),
                ("Fullscreen (F11)", self.toggle_fullscreen),
            ]
        ):
            b = QtWidgets.QPushButton(text)
            b.clicked.connect(slot)
            grid.addWidget(b, i // 2, i % 2)
        v.addLayout(grid)

        note = QtWidgets.QLabel("Screen is read only on Auto-centre click, P or React shot · no network")
        note.setObjectName("muted")
        note.setWordWrap(True)
        v.addWidget(note)
        self.panel.setFixedWidth(300)

    def _add_slider(self, layout, label, lo, hi, val, slot):
        h = QtWidgets.QHBoxLayout()
        h.addWidget(QtWidgets.QLabel(label), 1)
        s = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        s.setFixedWidth(140)
        s.valueChanged.connect(slot)
        h.addWidget(s)
        layout.addLayout(h)
        return s

    def _add_angle_slider(self, layout, label, attr):
        h = QtWidgets.QHBoxLayout()
        h.addWidget(QtWidgets.QLabel(label), 1)
        val = QtWidgets.QLabel(f"{getattr(self, attr):+.1f}°")
        val.setFixedWidth(46)
        s = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        s.setRange(-200, 200)  # tenths of a degree: -20.0 .. +20.0
        s.setValue(int(round(getattr(self, attr) * 10)))
        s.setFixedWidth(100)
        s.valueChanged.connect(lambda v, a=attr: self.set_angle(a, v / 10.0, from_slider=True))
        h.addWidget(val)
        h.addWidget(s)
        layout.addLayout(h)
        self._angle_widgets[attr] = (s, val)

    def set_angle(self, attr, value, from_slider=False, notify=False):
        value = max(-20.0, min(20.0, round(value, 1)))
        setattr(self, attr, value)
        s, lab = self._angle_widgets.get(attr, (None, None)) if hasattr(self, "_angle_widgets") else (None, None)
        if lab is not None:
            lab.setText(f"{value:+.1f}°")
        if s is not None and not from_slider:
            s.blockSignals(True)
            s.setValue(int(round(value * 10)))
            s.blockSignals(False)
        if notify:
            name = "T angle 1" if attr == "angle_t" else "T angle 2 (bank)"
            self.toast(f"{name}: {value:+.1f}°")
        self.update()

    def _sync_panel(self):
        for attr in ("angle_t", "angle_bank"):
            self.set_angle(attr, getattr(self, attr))
        for key, sw in self._switches.items():
            sw.blockSignals(True)
            sw.setChecked(self.flags[key])
            sw.blockSignals(False)
        for slider, val in (
            (self._thick_slider, self.line_thickness),
            (self._opac_slider, int(self.window_opacity * 100)),
        ):
            slider.blockSignals(True)
            slider.setValue(val)
            slider.blockSignals(False)

    def _on_thickness(self, val: int):
        self.line_thickness = val
        self.update()

    def set_theme(self, rgb, name=""):
        self.color_universal = QtGui.QColor(*rgb)
        if name:
            self.toast(f"Theme: {name}")
        self.update()

    def cycle_theme(self):
        name, rgb = next_theme((self.color_universal.red(), self.color_universal.green(), self.color_universal.blue()))
        self.set_theme(rgb, name)

    def _pick_universal_color(self):
        col = QtWidgets.QColorDialog.getColor(self.color_universal, self, "Choose Line Color")
        if col.isValid():
            self.color_universal = col
            self.update()

    def _on_opacity_changed(self, val: int):
        self.window_opacity = max(0.3, val / 100.0)
        self.setWindowOpacity(self.window_opacity)
        self.update()

    def _toggle_panel(self):
        if self.panel.isVisible():
            self.panel.hide()
            return
        self.panel.adjustSize()
        pw, ph = self.panel.width(), self.panel.sizeHint().height()
        b = self.menu_button.geometry()
        x = b.right() + 8 if (b.right() + 8 + pw <= self.width()) else max(0, b.left() - 8 - pw)
        y = min(max(b.top(), 0), max(self.height() - ph, 0))
        self.panel.move(x, y)
        self.panel.raise_()
        self.panel.show()
        self.panel.activateWindow()
        self.panel.setFocus()

    # ---------------- Actions -----------------
    def swap_balls(self):
        self.p1, self.p2 = self.p2, self.p1
        self.last_target = "p1" if self.last_target == "p2" else "p2"
        self.toast("Swapped cue and object ball")

    def bank_to_pocket(self, rail: str, pocket_idx: int):
        """Aim p2 so the line from p1 bounces off `rail` and then drops into pocket `pocket_idx`.

        The bank line bounces a small gap away from the table edge (see SIZING), so the
        mirror is taken across that inset line. The pocket is mirrored across it and the
        straight line from the cue ball to the mirror image crosses the rail at the bounce point.
        """
        l, t_, rt, b = self._path_rect()
        pockets = self.pocket_centers()
        if not (0 <= pocket_idx < len(pockets)):
            return
        pocket = pockets[pocket_idx]
        s = self.p1
        edge = {"left": l, "right": rt, "top": t_, "bottom": b}[rail]
        horizontal = rail in ("left", "right")

        if horizontal:
            mirrored = QtCore.QPointF(2 * edge - pocket.x(), pocket.y())
            sc, mc, pc = s.x(), mirrored.x(), pocket.x()
        else:
            mirrored = QtCore.QPointF(pocket.x(), 2 * edge - pocket.y())
            sc, mc, pc = s.y(), mirrored.y(), pocket.y()

        if abs(pc - edge) < 2 * self.ball_radius + 1.0:
            self.toast("Pocket sits on that rail, pick another")
            return
        if abs(mc - sc) < 1e-6:
            return

        t = (edge - sc) / (mc - sc)  # fraction of the way from the cue ball to the bounce point
        if not (0.0 < t < 1.0):
            self.toast("Cue ball is on the wrong side of that rail")
            return

        bounce = QtCore.QPointF(s.x() + (mirrored.x() - s.x()) * t, s.y() + (mirrored.y() - s.y()) * t)
        if horizontal:
            off_rail = not (t_ <= bounce.y() <= b)
        else:
            off_rail = not (l <= bounce.x() <= rt)
        if off_rail:
            self.toast("That bank doesn't reach the rail from here")
            return

        total = math.hypot(mirrored.x() - s.x(), mirrored.y() - s.y())
        if total < 1:
            return
        ux, uy = (mirrored.x() - s.x()) / total, (mirrored.y() - s.y()) / total
        to_bounce = total * t
        gap = max(dist(self.p1, self.p2), 4 * self.ball_radius)
        gap = min(gap, to_bounce * 0.8)
        self.p2 = QtCore.QPointF(s.x() + ux * gap, s.y() + uy * gap)

        self.last_target = "p2"
        self._snap_active = False
        self._snap_endpoint = None
        self.toast(f"Bank: {rail} rail → pocket {pocket_idx + 1}")
        self.update()

    def nudge_aim(self, degrees: float, notify: bool = True):
        a = math.radians(degrees)
        dx, dy = self.p2.x() - self.p1.x(), self.p2.y() - self.p1.y()
        cs, sn = math.cos(a), math.sin(a)
        new = QtCore.QPointF(self.p1.x() + dx * cs - dy * sn, self.p1.y() + dx * sn + dy * cs)
        self.p2 = self._clamp_point_to_table(new)
        self.last_target = "p2"
        if notify:
            self.toast(f"Aim nudged {degrees:+.1f}°")
        self.update()

    def _bank_path(self, vx, vy, max_banks):
        """Centre line: from circle 1 through circle 2, bouncing off the ball-centre rail."""
        rect = self._path_rect()
        start = geometry.clamp_to_rect(_xy(self.p1), rect)
        segs = geometry.bank_segments(start, (vx, vy), rect, max_banks)
        return [(_pt(p), _pt(q)) for p, q in segs]

    def _side_bank_paths(self, vx, vy, max_banks):
        """Two extra lines, one ball-edge to each side of the centre line (3-line mode)."""
        rect = self._path_rect()
        off = self.ball_radius * SIZING["side_line_balls"]
        px, py = -vy, vx  # perpendicular
        paths = []
        for sign in (-1, 1):
            start = (self.p1.x() + px * off * sign, self.p1.y() + py * off * sign)
            start = geometry.clamp_to_rect(start, rect)
            segs = geometry.bank_segments(start, (vx, vy), rect, max_banks)
            paths.append([(_pt(p), _pt(q)) for p, q in segs])
        return paths

    @staticmethod
    def _miss_distance(a: QtCore.QPointF, b: QtCore.QPointF, pocket: QtCore.QPointF) -> float:
        """How far the line a->b (extended) passes from the pocket centre, sideways."""
        dx, dy = b.x() - a.x(), b.y() - a.y()
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return dist(b, pocket)
        return abs(dx * (pocket.y() - a.y()) - dy * (pocket.x() - a.x())) / length

    # ---------------- More actions -----------------
    def reset_all(self):
        self.reset_layout()
        self.toast("Reset table and balls")

    def toggle_help(self):
        self.show_help = not self.show_help
        self.update()

    def toggle_fullscreen(self):
        screen = self.screen() or QtWidgets.QApplication.primaryScreen()
        if not self._fullscreen:
            self._saved_geometry = self.geometry()
            self.setGeometry(screen.geometry())
        elif self._saved_geometry is not None:
            self.setGeometry(self._saved_geometry)
        self._fullscreen = not self._fullscreen
        self.toast("Covering screen" if self._fullscreen else "Windowed")

    def toggle_lock(self):
        self.locked = not self.locked
        self.toast("Locked 🔒" if self.locked else "Unlocked 🔓")

    # ---------------- Red ball-width path + pocket glow -----------------
    def _red_on(self) -> bool:
        return bool(self.flags["three_line"])

    def _rail_reach(self) -> float:
        """Max distance from a pocket centre for a line that ends at the ball-centre rail to count as going in."""
        return self.pocket_radius * 1.4 + self._bounce_gap() * 1.5

    def _paint_band(self, painter, segs):
        """Red band exactly as wide as the ball along `segs` (list of (QPointF, QPointF)).

        Drawn as ONE stroked path, so where pieces meet (rail bounces, lines leaving the same point) the colour
        does not get darker. Call it BEFORE the normal lines so they sit on top.
        """
        if not segs:
            return
        red = QtGui.QColor(*SIZING["three_line_color"])
        red.setAlpha(SIZING["three_line_alpha"])
        width = 2 * self.ball_radius * SIZING["three_line_ball_scale"]
        path = QtGui.QPainterPath()
        cur = None
        for a, b in segs:
            if cur is None or dist(cur, a) > 0.5:
                path.moveTo(a)
            path.lineTo(b)
            cur = b
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(red, width, cap=QtCore.Qt.RoundCap, join=QtCore.Qt.RoundJoin))
        painter.drawPath(path)

    def _pocket_for(self, a: QtCore.QPointF, b: QtCore.QPointF, max_end_dist: float | None = None):
        """The pocket (QPointF) a ball enters when it rolls from a towards b and beyond, or None."""
        idx = geometry.pocket_on_line(
            _xy(a),
            _xy(b),
            self._cushion_rect(),
            self.pocket_radius * SIZING["pocket_glow_tol"],
            SIZING["pocket_entry_max_deg"],
            max_end_dist,
        )
        return None if idx is None else self.pocket_centers()[idx]

    def _paint_pocket_glow(self, painter, pk: QtCore.QPointF):
        """Soft green glow + ring on a pocket: the red path really drops into it."""
        pulse = self._pulse()
        base = QtGui.QColor(*SIZING["pocket_glow_color"])
        radius = self.pocket_radius * SIZING["pocket_glow_scale"] * (1.0 + 0.12 * pulse)
        grad = QtGui.QRadialGradient(pk, radius)
        for stop, alpha in ((0.0, 200 + int(40 * pulse)), (0.45, 110), (1.0, 0)):
            c = QtGui.QColor(base)
            c.setAlpha(alpha)
            grad.setColorAt(stop, c)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QBrush(grad))
        painter.drawEllipse(pk, radius, radius)
        ring = QtGui.QColor(base)
        ring.setAlpha(255)
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(ring, 2.5))
        painter.drawEllipse(pk, self.pocket_radius + 2, self.pocket_radius + 2)

    # ---------------- React shot -----------------
    @staticmethod
    def _segment_circle_hit(a, b, c, r):
        """Fraction t (0-1) along a->b where a circle of radius r around c is first touched, else None."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        fx, fy = a[0] - c[0], a[1] - c[1]
        qa = dx * dx + dy * dy
        if qa < 1e-9:
            return None
        qb = 2 * (fx * dx + fy * dy)
        qc = fx * fx + fy * fy - r * r
        disc = qb * qb - 4 * qa * qc
        if disc < 0:
            return None
        t = (-qb - math.sqrt(disc)) / (2 * qa)
        return t if 0.0 <= t <= 1.0 else None

    @staticmethod
    def _rotate(v, degrees):
        """Rotate vector v by `degrees` (positive = clockwise on screen)."""
        if not degrees:
            return v
        a = math.radians(degrees)
        c, s_ = math.cos(a), math.sin(a)
        return (v[0] * c - v[1] * s_, v[0] * s_ + v[1] * c)

    def _bounce_path(self, start, v, rect, max_banks, bank_deg):
        """Like geometry.bank_segments, but turns the ball by `bank_deg` after every rail hit (angle 2)."""
        left, top, right, bottom = rect
        pos, (vx, vy) = start, v
        out = []
        for _ in range(max(0, max_banks)):
            seg = geometry.bank_segments(pos, (vx, vy), rect, 1)
            if not seg:
                break
            a, b = seg[0]
            out.append((a, b))
            vertical_rail = abs(b[0] - left) < 1e-4 or abs(b[0] - right) < 1e-4
            if vertical_rail:
                vx = -vx
            else:
                vy = -vy
            if bank_deg:
                rx, ry = self._rotate((vx, vy), bank_deg)
                inward = rx * vx > 0 if vertical_rail else ry * vy > 0
                if inward:  # never turn the ball back into the rail
                    vx, vy = rx, ry
            pos = b
        return out

    def _react_geometry(self):
        """Returns (cue_segments, impact_point, target_segments, target_pocket_point).

        The cue-ball line runs from C through A and bounces off the rails until the cue
        ball touches the target ball (T). The target ball then leaves along the line from
        the cue ball's centre at impact through its own centre.
        """
        dx, dy = self.p2.x() - self.p1.x(), self.p2.y() - self.p1.y()
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return [], None, [], None
        v = (dx / length, dy / length)
        rect = self._path_rect()
        start = geometry.clamp_to_rect(_xy(self.p1), rect)
        raw = geometry.bank_segments(start, v, rect, SIZING["react_max_banks"])

        target = _xy(self.p3)
        cue_segs, impact = [], None
        for a, b in raw:
            t = self._segment_circle_hit(a, b, target, 2 * self.ball_radius)
            if t is not None:
                impact = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                cue_segs.append((a, impact))
                break
            cue_segs.append((a, b))
        cue_out = [(_pt(a), _pt(b)) for a, b in cue_segs]
        if impact is None:
            return cue_out, None, [], None

        u = geometry.unit(impact, target)
        if u == (0.0, 0.0):
            return cue_out, impact, [], None
        u = self._rotate(u, self.angle_t)  # angle 1: tuning of the direction T leaves with

        # Does the target ball go straight into a pocket?
        tol = self.pocket_radius * SIZING["react_pocket_tol"]
        best = None
        for pk in geometry.pocket_centers(self._cushion_rect()):
            wx, wy = pk[0] - target[0], pk[1] - target[1]
            along = wx * u[0] + wy * u[1]
            miss = abs(wx * u[1] - wy * u[0])
            if along > 2 * self.ball_radius and miss <= tol and (best is None or along < best[0]):
                best = (along, pk)
        if best is not None:
            return cue_out, impact, [(_pt(target), _pt(best[1]))], _pt(best[1])

        # Otherwise it travels to the rail and bounces.
        tstart = geometry.clamp_to_rect(target, rect)
        segs = self._bounce_path(tstart, u, rect, SIZING["react_target_banks"], self.angle_bank)
        out = []
        if segs:
            out = [(_pt(target), _pt(segs[0][1]))] + [(_pt(a), _pt(b)) for a, b in segs[1:]]
            # does the last leg run into a pocket (after a rail bounce)?
            last_a = out[-1][0]
            last_b = out[-1][1]
            return cue_out, impact, out, self._pocket_for(last_a, last_b, max_end_dist=self._rail_reach())
        return cue_out, impact, out, None

    def _paint_react(self, painter, thick):
        cue_segs, impact, tgt_segs, pocket = self._react_geometry()
        if self._red_on():
            self._paint_band(painter, cue_segs)
            band_t = list(tgt_segs)
            if pocket is not None and band_t and dist(band_t[-1][1], pocket) > 1.0:
                band_t[-1] = (band_t[-1][0], pocket)  # run the band the whole way into the pocket
            self._paint_band(painter, band_t)
        bank_pen = QtGui.QPen(self.color_universal, max(2, thick + 1), cap=QtCore.Qt.RoundCap)
        for i, (s, e2) in enumerate(cue_segs):
            self._draw_shadow_line(painter, s, e2, narrow=True)
            painter.setPen(bank_pen)
            painter.drawLine(s, e2)
            self._draw_flow(painter, s, e2, speed=60 + 10 * i)
            if i < len(cue_segs) - 1:
                painter.setBrush(self._rgba(200))
                painter.setPen(QtCore.Qt.NoPen)
                self._circle(painter, e2, 2.5, 2.5)

        # cue ball at the moment it touches the target
        if impact is not None:
            painter.setBrush(self._rgba(40))
            painter.setPen(QtGui.QPen(self._rgba(255), 1.8, QtCore.Qt.DotLine))
            scale = SIZING["impact_circle_scale"]
            r_imp = self.ball_radius * scale
            centre = _pt(impact)
            if scale > 1.0 and cue_segs:
                # slide the bigger circle back along the cue line so it touches T instead of overlapping it
                a_pt = _xy(cue_segs[-1][0])
                t_hit = self._segment_circle_hit(a_pt, impact, _xy(self.p3), (1.0 + scale) * self.ball_radius)
                if t_hit is not None:
                    centre = QtCore.QPointF(
                        a_pt[0] + (impact[0] - a_pt[0]) * t_hit, a_pt[1] + (impact[1] - a_pt[1]) * t_hit
                    )
            self._circle(painter, centre, r_imp, r_imp)

        # target ball travel line
        black = QtGui.QColor(*SIZING["react_target_color"])
        painter.setBrush(QtCore.Qt.NoBrush)
        for s, e2 in tgt_segs:
            painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 90), thick + 4, cap=QtCore.Qt.RoundCap))
            painter.drawLine(s, e2)
            painter.setPen(QtGui.QPen(black, thick + 1, cap=QtCore.Qt.RoundCap))
            painter.drawLine(s, e2)
            self._draw_flow(painter, s, e2, speed=70)
        if pocket is not None:
            self._ring(
                painter,
                pocket,
                self.pocket_radius + 3 + 5 * self._pulse(),
                color=self._rgba(int(120 + 130 * self._pulse())),
                width=2,
            )
            if self._red_on():
                self._paint_pocket_glow(painter, pocket)
        return cue_segs, pocket is not None

    def _use_ai(self) -> bool:
        """True when the AI ball finder is switched on and best.pt (+ ultralytics) can be used."""
        if not self.flags["yolo_detect"]:
            return False
        if vision.yolo_available():
            return True
        if not getattr(self, "_ai_warned", False):
            self._ai_warned = True
            self.toast("AI finder off: pip install ultralytics and put best.pt in pool_aim/models/")
        return False

    def _read_scene(self, rgb, dpr, ox, oy):
        """Find every ball, the cue ball and the target ball in a table screenshot.

        Uses the AI model (best.pt) first and the colour-based finder as a backup.
        Returns (scene, to_crop, r_px); positions in `scene` are crop pixels.
        """
        r_px = self.ball_radius * dpr
        to_crop = lambda p: ((p.x() - ox) * dpr, (p.y() - oy) * dpr)  # noqa: E731
        cl, ct, cr, cb = self._cushion_rect()
        pad = r_px * 0.8  # ignore rail highlights hugging the edge
        bounds = ((cl - ox) * dpr + pad, (ct - oy) * dpr + pad, (cr - ox) * dpr - pad, (cb - oy) * dpr - pad)
        pockets = [(*to_crop(c), self.pocket_radius * dpr * 1.3) for c in self.pocket_centers()]
        use_ai = self._use_ai()
        if use_ai and not vision.model_loaded():
            self.toast("Loading AI model...")
            QtWidgets.QApplication.processEvents()
        scene = vision.locate_scene(
            rgb,
            r_px,
            exclude=pockets,
            bounds=bounds,
            threshold=SIZING["auto_target_min_contrast"],
            use_ai=use_ai,
            conf=SIZING["yolo_conf"],
            imgsz=SIZING["yolo_imgsz"],
        )
        return scene, to_crop, r_px

    def _target_path(self, rgb, scene, target_xy, cue_xy, r_px, balls):
        """Where the target ball goes: ((ball_cx, ball_cy), (ux, uy)) in crop pixels, or None.

        1) the game's "Target line" found by the AI (the line crossing the target ball), pointed away from the cue ball
           (or toward the long side of the line when there is no usable cue ball)
        2) otherwise the colour-based search for the game's short ball-path line
        """
        if target_xy is not None:
            # a "cue" that is really the target ball itself (C already on it) is not a cue
            if cue_xy is not None and math.hypot(cue_xy[0] - target_xy[0], cue_xy[1] - target_xy[1]) <= r_px * 2.5:
                cue_xy = None
            for box in scene.target_lines:
                d = vision.target_line_direction(rgb, box, target_xy, cue_xy, r_px)
                if d is not None:
                    return (float(target_xy[0]), float(target_xy[1])), d
        if cue_xy is None:
            return None
        hint = (target_xy[0], target_xy[1], r_px) if target_xy is not None else None
        return vision.detect_target_and_path(rgb, cue_xy, r_px, balls, target_hint=hint)

    def lock_cue_ball(self):
        """Put C on the white ball (reads the screen once). Only works in React shot mode.

        With the AI finder on, T is also put on the ball the game marks as the target.
        """
        if not self.flags["react_shot"]:
            self.toast("Turn on React shot (E) first")
            return
        if not vision.available():
            self.toast("Install opencv-python-headless + numpy for ball detection")
            return
        grabbed = self._grab_table_crop()
        if grabbed is None:
            self.toast("Could not read the screen")
            return
        rgb, dpr, (ox, oy) = grabbed
        scene, to_crop, r_px = self._read_scene(rgb, dpr, ox, oy)
        cue = scene.cue
        if scene.source != "ai" or cue is None:
            cue = vision.find_cue_ball(rgb, scene.balls, r_px, exclude_xy=to_crop(self.p3))
        if cue is None:
            self.toast("Could not find the white ball, drag C onto it")
            return
        self.p1 = self._clamp_point_to_table(QtCore.QPointF(cue[0] / dpr + ox, cue[1] / dpr + oy))
        if scene.target is not None:
            self.p3 = self._clamp_point_to_table(QtCore.QPointF(scene.target[0] / dpr + ox, scene.target[1] / dpr + oy))
            self.toast("C on white ball, T on target ball")
        else:
            self.toast("C locked on white ball")
        self.update()

    # ------------- Geometry helpers -------------
    def _build_grips(self):
        r = lambda: self.table_rect  # noqa: E731
        spec = [
            (lambda: r().topLeft(), lambda p: self._resize_from_points(p, "BR")),
            (lambda: QtCore.QPointF(r().center().x(), r().top()), lambda p: self._resize_edge("top", p)),
            (lambda: r().topRight(), lambda p: self._resize_from_points(p, "BL")),
            (lambda: QtCore.QPointF(r().left(), r().center().y()), lambda p: self._resize_edge("left", p)),
            (lambda: QtCore.QPointF(r().right(), r().center().y()), lambda p: self._resize_edge("right", p)),
            (lambda: r().bottomLeft(), lambda p: self._resize_from_points(p, "TR")),
            (lambda: QtCore.QPointF(r().center().x(), r().bottom()), lambda p: self._resize_edge("bottom", p)),
            (lambda: r().bottomRight(), lambda p: self._resize_from_points(p, "TL")),
        ]
        self.grips = [Grip(g, s) for g, s in spec]

    def _normalize_rect(self):
        r = self.table_rect.normalized()
        if r.width() < SIZING["min_width"]:
            r.setWidth(SIZING["min_width"])
        if r.height() < SIZING["min_height"]:
            r.setHeight(SIZING["min_height"])
        self.table_rect = r

    def _clamp_to_window(self, p):
        return QtCore.QPointF(min(max(p.x(), 0), self.width()), min(max(p.y(), 0), self.height()))

    # Three nested rectangles, all derived from the one outer table_rect:
    #   outer   : table_rect, covers playable area + pockets (what you size and see)
    #   cushion : outer shrunk by cushion_inset; pocket centres sit on its corners/edges
    #   path    : cushion shrunk by ball radius; where a ball CENTRE bounces
    def _cushion_rect(self) -> geometry.Rect:
        r = self.table_rect
        i = SIZING["cushion_inset"]
        return (r.left() + i, r.top() + i, r.right() - i, r.bottom() - i)

    def _bounce_gap(self) -> float:
        """Distance (px) between the table edge and the line where bank shots bounce."""
        return self.table_rect.width() * SIZING["bounce_gap_table"]

    def _path_rect(self) -> geometry.Rect:
        l, t, r, b = self._cushion_rect()
        g = self._bounce_gap()
        return (l + g, t + g, r - g, b - g)

    def _clamp_point_to_table(self, p: QtCore.QPointF) -> QtCore.QPointF:
        return _pt(geometry.clamp_to_rect(_xy(p), self._cushion_rect()))

    def _keep_points_inside(self):
        self.p1 = self._clamp_point_to_table(self.p1)
        self.p2 = self._clamp_point_to_table(self.p2)
        self.p3 = self._clamp_point_to_table(self.p3)
        self.marker = self._clamp_point_to_table(self.marker)

    # ---- manual resize (any side / corner on its own)
    def _resize_from_points(self, new_pos, anchor="TL"):
        r = QtCore.QRectF(self.table_rect)
        p = self._clamp_to_window(new_pos)
        {"TL": r.setTopLeft, "TR": r.setTopRight, "BL": r.setBottomLeft, "BR": r.setBottomRight}[anchor](p)
        self.table_rect = r.normalized()
        self._keep_points_inside()
        self.update()

    def _resize_edge(self, edge, p):
        p = self._clamp_to_window(p)
        r = QtCore.QRectF(self.table_rect)
        {
            "left": lambda: r.setLeft(p.x()),
            "right": lambda: r.setRight(p.x()),
            "top": lambda: r.setTop(p.y()),
            "bottom": lambda: r.setBottom(p.y()),
        }[edge]()
        self.table_rect = r.normalized()
        self._keep_points_inside()
        self.update()

    # ---- auto resize (moving one side moves all four sides by the same amount)
    def _grow_all_sides(self, d: float):
        r = QtCore.QRectF(self.table_rect)
        if d > 0:
            d = min(d, r.left(), r.top(), self.width() - r.right(), self.height() - r.bottom())
        else:
            max_shrink = min(
                (r.width() - SIZING["min_width"]) / 2, (r.height() - SIZING["min_height"]) / 2
            )
            d = max(d, -max(0.0, max_shrink))
        if abs(d) < 1e-6:
            return
        r.adjust(-d, -d, d, d)
        self.table_rect = r
        self._keep_points_inside()
        self.update()

    def _auto_resize_from_grip(self, idx: int, pos: QtCore.QPointF):
        pos = self._clamp_to_window(pos)
        r = self.table_rect
        c = r.center()
        hw, hh = r.width() / 2, r.height() / 2
        dx, dy = abs(pos.x() - c.x()) - hw, abs(pos.y() - c.y()) - hh
        if idx in (1, 6):  # top / bottom edge
            d = dy
        elif idx in (3, 4):  # left / right edge
            d = dx
        else:  # corners
            d = (dx + dy) / 2
        self._grow_all_sides(d)

    # ------------- Pockets -------------
    def pocket_centers(self):
        return [_pt(c) for c in geometry.pocket_centers(self._cushion_rect())]

    def _maybe_snap(self, p: QtCore.QPointF) -> QtCore.QPointF:
        if not self.flags["snap"]:
            return p
        c, d = geometry.nearest_pocket(_xy(p), self._cushion_rect())
        return _pt(c) if d <= self.snap_thresh else p

    def _nearest_pocket_if_close(self, pt: QtCore.QPointF):
        c, d = geometry.nearest_pocket(_xy(pt), self._cushion_rect())
        return _pt(c), d

    # ------------- Painting helpers -------------
    def _rgba(self, alpha: int) -> QtGui.QColor:
        c = QtGui.QColor(self.color_universal)
        c.setAlpha(alpha)
        return c

    def _draw_shadow_line(self, painter: QtGui.QPainter, a: QtCore.QPointF, b: QtCore.QPointF, narrow: bool = False):
        if narrow:
            # bank lines: glow must stay well inside the bounce gap, never reach the rail
            gap = self._bounce_gap()
            outer = max(2, int(min(self.pocket_radius, gap)))
            inner = max(2, int(outer * 0.6))
        else:
            outer = max(2, int(self.pocket_radius))
            inner = max(2, int(self.pocket_radius * 0.6))
        painter.setPen(QtGui.QPen(self._rgba(30), outer, cap=QtCore.Qt.RoundCap))
        painter.drawLine(a, b)
        painter.setPen(QtGui.QPen(self._rgba(70), inner, cap=QtCore.Qt.RoundCap))
        painter.drawLine(a, b)

    def _draw_flow(self, painter, a, b, speed=60.0, alpha=230):
        """Animated light pulses travelling along a segment."""
        if not self.flags["animate"]:
            return
        pen = QtGui.QPen(
            QtGui.QColor(255, 255, 255, alpha), max(1.5, self.line_thickness * 0.6), cap=QtCore.Qt.RoundCap
        )
        pen.setDashPattern([0.1, 16.0])
        pen.setDashOffset(-self.t * speed / max(pen.widthF(), 1.0))
        painter.setPen(pen)
        painter.drawLine(a, b)

    def _pulse(self) -> float:
        return 0.5 + 0.5 * math.sin(self.t * 4.0) if self.flags["animate"] else 0.5

    def _circle(self, painter, *args):
        if not self.flags["hide_circles"]:
            painter.drawEllipse(*args)

    def _ring(self, painter, c, radius, alpha=255, width=2, color=None):
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(color or QtGui.QColor(255, 255, 255, alpha), width))
        self._circle(painter, c, radius, radius)

    # ------------- Painting -------------
    def paintEvent(self, e: QtGui.QPaintEvent):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        self.paint_scene(painter)

    def paint_scene(self, painter: QtGui.QPainter):
        thick = self.line_thickness
        pen_main = QtGui.QPen(self.color_universal, thick, cap=QtCore.Qt.RoundCap)
        react = self.flags["react_shot"]
        red_on = self._red_on()
        glows: list[QtCore.QPointF] = []  # pockets the red path really drops into (drawn on top of the lines)

        # Table outline: playable rectangle with a round bump at every pocket
        cl, ct, cr, cb = self._cushion_rect()
        body = QtGui.QPainterPath()
        body.addRect(QtCore.QRectF(QtCore.QPointF(cl, ct), QtCore.QPointF(cr, cb)))
        bumps = QtGui.QPainterPath()
        for c in self.pocket_centers():
            bumps.addEllipse(c, self.pocket_radius, self.pocket_radius)
        outline = body.united(bumps)
        painter.setPen(self.border_pen)
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawPath(outline.simplified())

        # Pocket lines from marker
        if self.flags["lines"]:
            if red_on:
                # red band only on the pockets the ball can really drop into from here
                centres = self.pocket_centers()
                ok = geometry.makeable_pockets(
                    _xy(self.marker), self._cushion_rect(), 2 * self.ball_radius, SIZING["pocket_entry_max_deg"]
                )
                self._paint_band(painter, [(self.marker, centres[i]) for i in ok])
                glows.extend(centres[i] for i in ok)
            for c in self.pocket_centers():
                self._draw_shadow_line(painter, self.marker, c)
            painter.setPen(pen_main)
            painter.setBrush(QtCore.Qt.NoBrush)
            self._circle(painter, self.marker, self.pocket_radius, self.pocket_radius)
            for c in self.pocket_centers():
                painter.drawLine(self.marker, c)

        end = self.p2

        # Single aim line (hidden in React shot mode)
        if self.flags["single"] and not react:
            if red_on and dist(self.p1, end) > 1:
                self._paint_band(painter, [(self.p1, end)])
                pk = self._pocket_for(self.p1, end)
                if pk is not None:
                    glows.append(pk)
            self._draw_shadow_line(painter, self.p1, end)
            painter.setPen(pen_main)
            painter.drawLine(self.p1, end)

        # Bank / double bank (replaced by React shot when that mode is on)
        segments = []
        dx, dy = self.p2.x() - self.p1.x(), self.p2.y() - self.p1.y()
        snapped = False
        if react:
            self._snap_active = False
            self._snap_endpoint = None
            segments, snapped = self._paint_react(painter, thick)
        elif (self.flags["bank"] or self.flags["double_bank"]) and (dx or dy):
            length = math.hypot(dx, dy)
            vx, vy = dx / length, dy / length
            max_banks = 4 if self.flags["double_bank"] else 2
            bank_pen = QtGui.QPen(self.color_universal, max(2, thick + 1), cap=QtCore.Qt.RoundCap)

            segments = self._bank_path(vx, vy, max_banks)

            if segments and self.flags["bank_snap"]:
                # Stick to a pocket ONLY when the line really goes in: the sideways miss distance
                # from the pocket centre must be small.
                s_last, e_last = segments[-1]
                # the line end stops at the ball-centre rail, so it can sit a bit away from the pocket
                reach = self.pocket_radius * 1.4 + self._bounce_gap() * 1.5
                tol = self.pocket_radius * SIZING["bank_snap_tol"]
                nearest, d_end = self._nearest_pocket_if_close(e_last)
                miss = self._miss_distance(s_last, e_last, nearest)

                if self._snap_active and self._snap_endpoint is not None:
                    d_hold = dist(e_last, self._snap_endpoint)
                    miss_hold = self._miss_distance(s_last, e_last, self._snap_endpoint)
                    if d_hold <= reach * 1.5 and miss_hold <= tol * 1.4:  # small hysteresis, no flicker
                        segments[-1] = (s_last, QtCore.QPointF(self._snap_endpoint))
                    else:
                        self._snap_active = False
                        self._snap_endpoint = None
                if not self._snap_active and d_end <= reach and miss <= tol:
                    self._snap_active = True
                    self._snap_endpoint = QtCore.QPointF(nearest)
                    segments[-1] = (s_last, QtCore.QPointF(self._snap_endpoint))
                snapped = self._snap_active and self._snap_endpoint is not None
                if snapped:
                    pr = self.pocket_radius + 3 + 5 * self._pulse()
                    self._ring(
                        painter, self._snap_endpoint, pr, color=self._rgba(int(120 + 130 * self._pulse())), width=2
                    )
                    self._ring(painter, self._snap_endpoint, self.pocket_radius + 2, color=self._rgba(255), width=1)
            else:
                self._snap_active = False
                self._snap_endpoint = None

            # Red ball-width path (key T): one band as wide as the ball along the whole bank line.
            # Drawn first, the normal line sits on top. When the last leg really drops into a pocket the
            # band runs all the way into it and that pocket glows.
            if red_on and segments:
                if snapped:
                    pk = QtCore.QPointF(self._snap_endpoint)
                else:
                    pk = self._pocket_for(*segments[-1], max_end_dist=self._rail_reach())
                band = list(segments)
                if pk is not None:
                    glows.append(pk)
                    snapped = True
                    if dist(band[-1][1], pk) > 1.0:
                        band[-1] = (band[-1][0], pk)
                self._paint_band(painter, band)

            for i, (s, e2) in enumerate(segments):
                self._draw_shadow_line(painter, s, e2, narrow=True)
                painter.setPen(bank_pen)
                painter.drawLine(s, e2)
                self._draw_flow(painter, s, e2, speed=60 + 10 * i)
                if i < len(segments) - 1:
                    # rail impact marker
                    painter.setBrush(self._rgba(200))
                    painter.setPen(QtCore.Qt.NoPen)
                    self._circle(painter, e2, 2.5, 2.5)
        else:
            self._snap_active = False
            self._snap_endpoint = None

        for pk in glows:
            self._paint_pocket_glow(painter, pk)

        # Ghost ball + cut angle (not used in React shot mode)
        info = None
        if self.flags["ghost"] and not react:
            info = self._paint_ghost(painter, segments, end)

        # Handles
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(QtCore.Qt.white, 2))
        self._circle(painter, self.p1, self.circle_radius, self.circle_radius)
        self._circle(painter, self.p2, self.circle_radius, self.circle_radius)
        if react:
            # third circle: sits on top of the target ball
            painter.setPen(QtGui.QPen(QtCore.Qt.white, 2))
            self._circle(painter, self.p3, self.circle_radius, self.circle_radius)
        if self.carrying is not None:
            c = getattr(self, self.carrying)
            self._ring(painter, c, self.circle_radius + 4 + 4 * self._pulse(), color=self._rgba(210), width=2)
        # tiny labels so first-time users know which is which
        painter.setPen(QtGui.QColor(255, 255, 255, 0 if self.flags["hide_circles"] else 230))
        small = QtGui.QFont(self.font())
        small.setPointSizeF(8.0)
        small.setBold(True)
        painter.setFont(small)
        painter.drawText(QtCore.QRectF(self.p1.x() - 12, self.p1.y() - 12, 24, 24), QtCore.Qt.AlignCenter, "C")
        painter.drawText(
            QtCore.QRectF(self.p2.x() - 12, self.p2.y() - 12, 24, 24), QtCore.Qt.AlignCenter, "A" if react else "8"
        )
        if react:
            painter.drawText(QtCore.QRectF(self.p3.x() - 12, self.p3.y() - 12, 24, 24), QtCore.Qt.AlignCenter, "T")

        # Grips
        if not self.locked:
            painter.setBrush(QtCore.Qt.white)
            painter.setPen(QtCore.Qt.NoPen)
            for g in self.grips:
                gp = g.pos_getter()
                painter.drawRoundedRect(
                    QtCore.QRectF(
                        gp.x() - self.grip_size / 2, gp.y() - self.grip_size / 2, self.grip_size, self.grip_size
                    ),
                    2,
                    2,
                )

        if self.flags["hud"]:
            self._paint_hud(painter, info, segments, snapped)
        self._paint_toasts(painter)
        if self.show_help:
            self._paint_help(painter)

    def _paint_ghost(self, painter, segments, end):
        rect = self._cushion_rect()
        cue, obj = _xy(self.p1), _xy(end)
        if geometry.dist(cue, obj) < 1:
            return None
        best = geometry.best_pocket(cue, obj, rect, self.ball_radius)
        if best is None:
            return None
        idx, angle = best
        pocket = geometry.pocket_centers(rect)[idx]
        ghost = geometry.ghost_ball(obj, pocket, self.ball_radius)

        # object ball -> pocket guide
        pen = QtGui.QPen(self._rgba(220), max(1.5, self.line_thickness * 0.7), QtCore.Qt.DashLine, QtCore.Qt.RoundCap)
        if self.flags["animate"]:
            pen.setDashOffset(-self.t * 3)
        painter.setPen(pen)
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawLine(_pt(obj), _pt(pocket))
        # cue -> ghost
        painter.setPen(QtGui.QPen(self._rgba(120), 1.5, QtCore.Qt.DotLine))
        painter.drawLine(_pt(cue), _pt(ghost))
        # ghost ball
        painter.setBrush(self._rgba(40))
        painter.setPen(QtGui.QPen(self._rgba(255), 1.8, QtCore.Qt.DotLine))
        self._circle(painter, _pt(ghost), self.ball_radius, self.ball_radius)
        # target pocket highlight
        self._ring(painter, _pt(pocket), self.pocket_radius + 4 + 3 * self._pulse(), color=self._rgba(190), width=2)
        # angle label near object ball
        label = f"{angle:.0f}°"
        font = QtGui.QFont(self.font())
        font.setPointSizeF(10.0)
        font.setBold(True)
        painter.setFont(font)
        fm = QtGui.QFontMetricsF(font)
        w = fm.horizontalAdvance(label) + 14
        box = QtCore.QRectF(obj[0] + self.ball_radius + 6, obj[1] - 30, w, 20)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor(15, 17, 23, 215))
        painter.drawRoundedRect(box, 10, 10)
        painter.setPen(self._rgba(255))
        painter.drawText(box, QtCore.Qt.AlignCenter, label)
        length = geometry.dist(cue, obj) + geometry.dist(obj, pocket)
        return {"pocket": idx + 1, "angle": angle, "length": length}

    def _pill(self, painter, rect, text, alpha=215, accent=False):
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor(15, 17, 23, alpha))
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        if accent:
            painter.setPen(QtGui.QPen(self._rgba(160), 1))
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        painter.setPen(QtGui.QColor(240, 242, 248))
        painter.drawText(rect, QtCore.Qt.AlignCenter, text)

    def _paint_hud(self, painter, info, segments, snapped):
        font = QtGui.QFont(self.font())
        font.setPointSizeF(9.5)
        painter.setFont(font)
        parts = ["🔒 Locked" if self.locked else "🔓 Unlocked"]
        parts.append("Auto size" if self.flags["auto_size"] else "Manual size")
        if self.flags["react_shot"]:
            parts.append("React shot")
            if self.angle_t or self.angle_bank:
                parts.append(f"T angle {self.angle_t:+.1f}° / bank {self.angle_bank:+.1f}°")
        if info:
            diff = geometry.difficulty(info["angle"], info["length"], self.table_rect.width())
            parts.append(f"Cut {info['angle']:.0f}° → pocket {info['pocket']}")
            parts.append(diff)
        if segments:
            banks = max(0, len(segments) - 1)
            parts.append(f"{banks} bank{'s' if banks != 1 else ''}")
            if snapped:
                parts.append("pocketed ✔")
        text = "   ·   ".join(parts)
        fm = QtGui.QFontMetricsF(font)
        w = fm.horizontalAdvance(text) + 36
        rect = QtCore.QRectF((self.width() - w) / 2, 12, w, 28)
        self._pill(painter, rect, text, accent=True)

    def _paint_toasts(self, painter):
        now = time.monotonic()
        self._toasts = [(t, b) for t, b in self._toasts if now - b < 2.0]
        font = QtGui.QFont(self.font())
        font.setPointSizeF(10.0)
        painter.setFont(font)
        fm = QtGui.QFontMetricsF(font)
        for i, (text, born) in enumerate(reversed(self._toasts)):
            age = now - born
            a = 1.0 if age < 1.4 else max(0.0, 1 - (age - 1.4) / 0.6)
            rise = min(age / 0.2, 1.0)
            w = fm.horizontalAdvance(text) + 34
            y = self.height() - 56 - i * 36 + (1 - rise) * 12
            painter.setOpacity(a)
            self._pill(painter, QtCore.QRectF((self.width() - w) / 2, y, w, 28), text, alpha=235, accent=True)
        painter.setOpacity(1.0)

    def _paint_help(self, painter):
        w, h = 440.0, 60.0 + 26.0 * len(SHORTCUTS)
        box = QtCore.QRectF((self.width() - w) / 2, max(60.0, (self.height() - h) / 2), w, h)
        painter.setPen(QtGui.QPen(self._rgba(120), 1))
        painter.setBrush(QtGui.QColor(18, 20, 27, 240))
        painter.drawRoundedRect(box, 16, 16)
        title = QtGui.QFont(self.font())
        title.setPointSizeF(13.0)
        title.setBold(True)
        painter.setFont(title)
        painter.setPen(QtGui.QColor(255, 255, 255))
        painter.drawText(
            QtCore.QRectF(box.left() + 20, box.top() + 10, w - 40, 30), QtCore.Qt.AlignVCenter, "Pool Aim — shortcuts"
        )
        body = QtGui.QFont(self.font())
        body.setPointSizeF(10.0)
        painter.setFont(body)
        for i, (key, desc) in enumerate(SHORTCUTS):
            y = box.top() + 48 + i * 26
            painter.setPen(self._rgba(255))
            painter.drawText(QtCore.QRectF(box.left() + 20, y, 170, 22), QtCore.Qt.AlignVCenter, key)
            painter.setPen(QtGui.QColor(215, 218, 228))
            painter.drawText(QtCore.QRectF(box.left() + 200, y, w - 220, 22), QtCore.Qt.AlignVCenter, desc)

    # ------------- Input -------------
    def keyPressEvent(self, e: QtGui.QKeyEvent):
        k = e.key()
        ctrl = e.modifiers() & QtCore.Qt.ControlModifier
        if ctrl and k == QtCore.Qt.Key_S:
            self.save_config()
            return
        if ctrl and k == QtCore.Qt.Key_L:
            self.load_config()
            return
        simple = {
            QtCore.Qt.Key_O: self.auto_target_ball,
            QtCore.Qt.Key_F2: self._toggle_panel,
            QtCore.Qt.Key_X: self.swap_balls,
            QtCore.Qt.Key_P: self.auto_target_ball,
            QtCore.Qt.Key_U: self.adjust_aim_line,
            QtCore.Qt.Key_R: self.reset_all,
            QtCore.Qt.Key_C: self.cycle_theme,
            QtCore.Qt.Key_F1: self.toggle_help,
            QtCore.Qt.Key_Question: self.toggle_help,
            QtCore.Qt.Key_F11: self.toggle_fullscreen,
            QtCore.Qt.Key_Return: self.toggle_lock,
            QtCore.Qt.Key_Enter: self.toggle_lock,
            QtCore.Qt.Key_G: lambda: self.set_flag("ghost", not self.flags["ghost"], notify=True),
            QtCore.Qt.Key_H: lambda: self.set_flag("hud", not self.flags["hud"], notify=True),
            QtCore.Qt.Key_A: lambda: self.set_flag("animate", not self.flags["animate"], notify=True),
            QtCore.Qt.Key_T: lambda: self.set_flag("three_line", not self.flags["three_line"], notify=True),
            QtCore.Qt.Key_S: lambda: self.set_flag("bank_snap", not self.flags["bank_snap"], notify=True),
            QtCore.Qt.Key_M: lambda: self.set_flag("auto_size", not self.flags["auto_size"], notify=True),
            QtCore.Qt.Key_B: lambda: self.set_flag("ball_detect", not self.flags["ball_detect"], notify=True),
            QtCore.Qt.Key_Q: lambda: self.set_flag("yolo_detect", not self.flags["yolo_detect"], notify=True),
            QtCore.Qt.Key_E: lambda: self.set_flag("react_shot", not self.flags["react_shot"], notify=True),
            QtCore.Qt.Key_W: self.lock_cue_ball,
            QtCore.Qt.Key_Y: lambda: self.set_flag("hide_circles", not self.flags["hide_circles"], notify=True),
        }
        if k in simple and not ctrl:
            simple[k]()
            return
        if k == QtCore.Qt.Key_Escape:
            self._pending_rail = None
            if self.show_help:
                self.toggle_help()
            elif self.carrying is not None:
                self.carrying = None
                self.update()
            else:
                self.close()
            return

        # + / - grow or shrink every side together (auto size)
        if k in (QtCore.Qt.Key_Plus, QtCore.Qt.Key_Equal, QtCore.Qt.Key_Minus, QtCore.Qt.Key_Underscore):
            if not self.locked:
                step = SIZING["auto_step_big"] if e.modifiers() & QtCore.Qt.ShiftModifier else SIZING["auto_step"]
                grow = k in (QtCore.Qt.Key_Plus, QtCore.Qt.Key_Equal)
                self._grow_all_sides(step if grow else -step)
            return

        # I / J / K / L pick a rail, then 1-6 picks the pocket (tap, or hold the rail key)
        if k in RAIL_KEYS and not ctrl:
            rail, label = RAIL_KEYS[k]
            if e.isAutoRepeat():  # holding the key: keep it armed without spamming toasts
                self._pending_rail_time = time.monotonic()
                return
            self._pending_rail = rail
            self._pending_rail_time = time.monotonic()
            self.toast(f"{label}: now press 1-6")
            return

        if QtCore.Qt.Key_1 <= k <= QtCore.Qt.Key_6:
            idx = k - QtCore.Qt.Key_1
            rail = self._pending_rail
            armed = rail is not None and time.monotonic() - self._pending_rail_time < RAIL_TIMEOUT
            if armed:
                self.bank_to_pocket(rail, idx)
                return
            self._pending_rail = None
            target = self.pocket_centers()[idx]
            setattr(self, self.last_target, QtCore.QPointF(target))
            self.update()
            return
        if k == QtCore.Qt.Key_7:
            self.bank_to_pocket("right", 0)
            return
        if k in (QtCore.Qt.Key_Comma, QtCore.Qt.Key_Period, QtCore.Qt.Key_Less, QtCore.Qt.Key_Greater):
            step = 0.0010 if e.modifiers() & QtCore.Qt.ShiftModifier else 0.0002
            grow = k in (QtCore.Qt.Key_Period, QtCore.Qt.Key_Greater)
            self.ball_ratio = min(0.04, max(0.005, self.ball_ratio + (step if grow else -step)))
            self.toast(f"Ball radius: {self.ball_radius:.1f}px (ratio {self.ball_ratio:.4f})")
            self.update()
            return
        if k == QtCore.Qt.Key_0:
            self.set_angle("angle_t", 0.0)
            self.set_angle("angle_bank", 0.0)
            self.toast("T ball angles reset to 0")
            return
        if k in (QtCore.Qt.Key_Left, QtCore.Qt.Key_Right, QtCore.Qt.Key_Up, QtCore.Qt.Key_Down):
            step = 2.0 if e.modifiers() & QtCore.Qt.ShiftModifier else 0.5
            attr = "angle_t" if k in (QtCore.Qt.Key_Left, QtCore.Qt.Key_Right) else "angle_bank"
            sign = 1 if k in (QtCore.Qt.Key_Right, QtCore.Qt.Key_Up) else -1
            self.set_angle(attr, getattr(self, attr) + sign * step, notify=True)
            return
        if k in (QtCore.Qt.Key_BracketLeft, QtCore.Qt.Key_BracketRight):
            step = 2.0 if e.modifiers() & QtCore.Qt.ShiftModifier else 0.5
            self.nudge_aim(-step if k == QtCore.Qt.Key_BracketLeft else step)
            return
        super().keyPressEvent(e)

    def _event_pos(self, e):
        return QtCore.QPointF(
            e.position() if hasattr(e, "position") else (e.localPos() if hasattr(e, "localPos") else e.pos())
        )

    def _detect_ball_centre(self, pos: QtCore.QPointF):
        """Screenshot a small crop around `pos`, find the ball there, return its centre (overlay coords)."""
        if not vision.available():
            self.toast("Install opencv-python-headless + numpy for ball detection")
            return None
        if self._use_ai():  # the AI needs the whole table in view, a tiny crop is not enough
            grabbed = self._grab_table_crop()
            if grabbed is not None:
                rgb, dpr, (ox, oy) = grabbed
                scene, to_crop, r_px = self._read_scene(rgb, dpr, ox, oy)
                if scene.source == "ai":
                    ball = vision.nearest_ball(scene.balls, to_crop(pos), r_px * 1.6)
                    if ball is not None:
                        return QtCore.QPointF(ball[0] / dpr + ox, ball[1] / dpr + oy)
        half = max(24, int(self.ball_radius * 4))
        gp = self.mapToGlobal(QtCore.QPoint(int(pos.x()), int(pos.y())))
        screen = QtGui.QGuiApplication.screenAt(gp) or self.screen()
        gx, gy = gp.x() - half, gp.y() - half
        old = self.windowOpacity()
        self.setWindowOpacity(0.0)  # hide our own lines so only the game is captured
        QtWidgets.QApplication.processEvents()
        QtCore.QThread.msleep(60)
        try:
            pix = screen.grabWindow(0, gx, gy, 2 * half, 2 * half)
        finally:
            self.setWindowOpacity(old)
        if pix.isNull():
            return None
        dpr = pix.devicePixelRatio() or 1.0
        rgb = vision.qimage_to_rgb(pix.toImage())
        found = vision.find_ball(rgb, (half * dpr, half * dpr), self.ball_radius * dpr)
        if not found:
            return None
        fx, fy, _ = found
        return QtCore.QPointF(pos.x() + (fx / dpr - half), pos.y() + (fy / dpr - half))

    # ---------------- Auto-target (keys O / P) -----------------
    def _grab_table_crop(self):
        """Screenshot the table area with the overlay hidden.

        Returns (rgb, dpr, (origin_x, origin_y)) where origin is the table's top-left in
        overlay coordinates, or None if the grab failed.
        """
        r = self.table_rect
        gp = self.mapToGlobal(QtCore.QPoint(int(r.left()), int(r.top())))
        screen = QtGui.QGuiApplication.screenAt(gp) or self.screen()
        old = self.windowOpacity()
        self.setWindowOpacity(0.0)  # hide our own lines so only the game is captured
        QtWidgets.QApplication.processEvents()
        QtCore.QThread.msleep(120)
        QtWidgets.QApplication.processEvents()
        try:
            pix = screen.grabWindow(0, gp.x(), gp.y(), int(r.width()), int(r.height()))
        finally:
            self.setWindowOpacity(old)
        if pix.isNull():
            return None
        dpr = pix.devicePixelRatio() or 1.0
        return vision.qimage_to_rgb(pix.toImage()), dpr, (r.left(), r.top())

    def auto_target_ball(self):
        """Keys O / P: centre C on the cue ball and 8 on the first ball along the aim line."""
        import os

        if not vision.available():
            self.toast("Install opencv-python-headless + numpy for ball detection")
            return
        if dist(self.p1, self.p2) < 1:
            self.toast("Aim the cue ball first")
            return

        grabbed = self._grab_table_crop()
        if grabbed is None:
            self.toast("Could not read the screen")
            return
        rgb, dpr, (ox, oy) = grabbed

        scene, to_crop, r_px = self._read_scene(rgb, dpr, ox, oy)
        balls = scene.balls

        # snap the C circle onto the cue ball (AI: the white ball anywhere; otherwise the ball C is on / next to)
        cue = scene.cue if (scene.source == "ai" and scene.cue) else None
        if cue is None:
            cue = vision.nearest_ball(balls, to_crop(self.p1), r_px * 2.5)
        if cue is not None:
            self.p1 = self._clamp_point_to_table(QtCore.QPointF(cue[0] / dpr + ox, cue[1] / dpr + oy))

        # The game draws a long line cue -> target ball, and a SHORT line leaving the target
        # ball that shows where it will travel. C goes on the target ball, 8 goes along that
        # short line (the direction the target ball will move), not along the arriving line.
        start = to_crop(self.p1)
        target_xy = scene.target[:2] if scene.target is not None else None
        if target_xy is not None:
            found = self._target_path(rgb, scene, target_xy, start, r_px, balls)
        else:
            found = vision.detect_target_and_path(rgb, start, r_px, balls)
        if found is None:
            if os.environ.get("POOL_AIM_DEBUG"):
                log.info("Auto-target debug picture: %s", vision.debug_dump(rgb, balls, start, None, r_px))
            if scene.target:
                self.toast("Target ball found, but not the game's ball-path line")
            else:
                self.toast("Could not find the game's ball-path line")
            return
        (bx, by), (ux, uy) = found

        if os.environ.get("POOL_AIM_DEBUG"):
            log.info("Auto-target debug picture: %s", vision.debug_dump(rgb, balls, (bx, by), (ux, uy), r_px))

        # C circle onto the target ball
        self.p1 = self._clamp_point_to_table(QtCore.QPointF(bx / dpr + ox, by / dpr + oy))

        # 8 circle along the target ball's travel direction
        cl2, ct2, cr2, cb2 = self._cushion_rect()
        dist_px = max(6 * self.ball_radius, 2 * self.ball_radius)
        target = None
        while dist_px >= 2 * self.ball_radius:
            cand = QtCore.QPointF(self.p1.x() + ux * dist_px, self.p1.y() + uy * dist_px)
            if cl2 <= cand.x() <= cr2 and ct2 <= cand.y() <= cb2:
                target = cand
                break
            dist_px *= 0.9
        if target is None:
            self.toast("Ball path leaves the table too close to the ball")
            return
        self._place("p2", target, snap=False)
        self.last_target = "p2"
        self._snap_active = False
        self._snap_endpoint = None
        self.toast("C on target ball, 8 on its path")
        self.update()

    def adjust_aim_line(self):
        """Key U: keep C where it is, re-read the game's ball-path line and re-point 8 along it."""
        if self.flags["react_shot"] and vision.available():
            self._react_follow_game_line()
            return
        import os

        if not vision.available():
            self.toast("Install opencv-python-headless + numpy for ball detection")
            return
        grabbed = self._grab_table_crop()
        if grabbed is None:
            self.toast("Could not read the screen")
            return
        rgb, dpr, (ox, oy) = grabbed

        scene, to_crop, r_px = self._read_scene(rgb, dpr, ox, oy)
        balls = scene.balls

        # The target ball is the AI's "Target ball" (or else the ball under C). C itself is NOT moved.
        c_crop = to_crop(self.p1)
        target = scene.target or vision.nearest_ball(balls, c_crop, r_px * 2.5)
        target_xy = (target[0], target[1]) if target is not None else c_crop
        cue = scene.cue if scene.source == "ai" else None
        if cue is None:
            cue = vision.find_cue_ball(rgb, balls, r_px, exclude_xy=target_xy)
        if cue is None:
            self.toast("Could not find the cue ball")
            return
        found = self._target_path(rgb, scene, target_xy, (cue[0], cue[1]), r_px, [(target_xy[0], target_xy[1], r_px)])
        if found is None:
            self.toast("Could not find the game's ball-path line")
            return
        _, (ux, uy) = found
        if os.environ.get("POOL_AIM_DEBUG"):
            log.info("Adjust-aim debug picture: %s", vision.debug_dump(rgb, balls, target_xy, (ux, uy), r_px))

        cl2, ct2, cr2, cb2 = self._cushion_rect()
        dist_px = max(dist(self.p1, self.p2), 6 * self.ball_radius)
        new = None
        while dist_px >= 2 * self.ball_radius:
            cand = QtCore.QPointF(self.p1.x() + ux * dist_px, self.p1.y() + uy * dist_px)
            if cl2 <= cand.x() <= cr2 and ct2 <= cand.y() <= cb2:
                new = cand
                break
            dist_px *= 0.9
        if new is None:
            self.toast("Ball path leaves the table too close to the ball")
            return
        self._place("p2", new, snap=False)
        self.last_target = "p2"
        self._snap_active = False
        self._snap_endpoint = None
        self.toast("8 circle re-aimed (C unchanged)")
        self.update()

    def _react_follow_game_line(self):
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

    def _drop_carried(self, pos: QtCore.QPointF):
        name = self.carrying
        self.carrying = None
        if self.flags["ball_detect"]:
            centre = self._detect_ball_centre(pos)
            if centre is not None:
                self._place(name, centre, snap=False)
                self.toast("Circle centred on ball")
                self.update()
                return
            self.toast("No ball found there, placed at click")
        self._place(name, pos)
        self.update()

    def _place(self, which: str, pt: QtCore.QPointF, snap: bool = True):
        pt = self._clamp_point_to_table(pt)
        if snap:
            pt = self._maybe_snap(pt)
        setattr(self, which, pt)

    def mousePressEvent(self, e: QtGui.QMouseEvent):
        pos = self._event_pos(e)
        left = e.button() == QtCore.Qt.LeftButton

        if self.carrying is not None and left:
            self._drop_carried(pos)
            return

        if left:
            names = ("p1", "p2", "p3") if self.flags["react_shot"] else ("p1", "p2")
            for name in names:
                if dist(pos, getattr(self, name)) <= self.handle_radius:
                    self.carrying = name
                    self.last_target = name
                    self.carry_offset = pos - getattr(self, name)
                    self.update()
                    return

        if self.carrying is None:
            if dist(pos, self.marker) <= self.pocket_radius:
                self.dragging_handle = "marker"
                return
            if not self.locked:
                for i, g in enumerate(self.grips):
                    if dist(pos, g.pos_getter()) <= self.grip_size:
                        self.dragging_handle = ("grip", i)
                        return
                if self.table_rect.contains(pos):
                    self.dragging_handle = ("table", pos - self.table_rect.topLeft())
                    return

        self.dragging_handle = None
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QtGui.QMouseEvent):
        pos = self._event_pos(e)

        if self.carrying is not None:
            self._place(self.carrying, pos - self.carry_offset)
            self.update()
            return

        if self.dragging_handle == "marker":
            self.marker = self._clamp_point_to_table(pos)
            self.update()
            return
        if isinstance(self.dragging_handle, tuple):
            kind, arg = self.dragging_handle
            if kind == "grip":
                if self.flags["auto_size"]:
                    self._auto_resize_from_grip(arg, pos)
                else:
                    self.grips[arg].pos_setter(pos)
                    self._normalize_rect()
                    self.update()
                return
            if kind == "table":
                moved = QtCore.QRectF(self.table_rect)
                new_tl = pos - arg
                moved.translate(new_tl.x() - moved.left(), new_tl.y() - moved.top())
                if moved.left() < 0:
                    moved.translate(-moved.left(), 0)
                if moved.top() < 0:
                    moved.translate(0, -moved.top())
                if moved.right() > self.width():
                    moved.translate(self.width() - moved.right(), 0)
                if moved.bottom() > self.height():
                    moved.translate(0, self.height() - moved.bottom())
                dp = QtCore.QPointF(moved.left() - self.table_rect.left(), moved.top() - self.table_rect.top())
                self.table_rect = moved
                self.p1 += dp
                self.p2 += dp
                self.p3 += dp
                self.marker += dp
                self.update()
                return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QtGui.QMouseEvent):
        was_marker = self.dragging_handle == "marker"
        self.dragging_handle = None
        if was_marker and self.flags["ball_detect"]:
            centre = self._detect_ball_centre(self.marker)
            if centre is not None:
                self._place("marker", centre, snap=False)
                self.update()
        super().mouseReleaseEvent(e)

    # ------------- Persist -------------
    def save_config(self):
        r = self.table_rect
        cfg = {
            "table_rect": [r.left(), r.top(), r.width(), r.height()],
            "p1": [self.p1.x(), self.p1.y()],
            "p2": [self.p2.x(), self.p2.y()],
            "p3": [self.p3.x(), self.p3.y()],
            "marker": [self.marker.x(), self.marker.y()],
            "last_target": self.last_target,
            "toggles": dict(self.flags),
            "visuals": {"thickness": self.line_thickness, "opacity": self.window_opacity},
            "angles": {"t": self.angle_t, "bank": self.angle_bank},
            "ball_ratio": self.ball_ratio,
            "color": [
                self.color_universal.red(),
                self.color_universal.green(),
                self.color_universal.blue(),
                self.color_universal.alpha(),
            ],
        }
        try:
            log.info("Config saved to %s", config.save(cfg))
            self.toast("Settings saved ✔")
        except OSError as ex:
            log.error("Save failed: %s", ex)
            self.toast("Could not save settings")

    def load_config(self):
        cfg = config.load()
        if not cfg:
            return
        if "table_rect" in cfg:
            self.table_rect = QtCore.QRectF(*cfg["table_rect"])
        for name in ("p1", "p2", "p3", "marker"):
            if name in cfg:
                setattr(self, name, QtCore.QPointF(*cfg[name]))
        self.last_target = cfg.get("last_target", self.last_target)
        for k, v in cfg.get("toggles", {}).items():
            if k in self.flags:  # ignore removed flags from older config files
                self.flags[k] = v
        self.ball_ratio = float(cfg.get("ball_ratio", self.ball_ratio))
        ang = cfg.get("angles", {})
        self.angle_t = float(ang.get("t", self.angle_t))
        self.angle_bank = float(ang.get("bank", self.angle_bank))
        vis = cfg.get("visuals", {})
        self.line_thickness = vis.get("thickness", self.line_thickness)
        self.window_opacity = vis.get("opacity", self.window_opacity)
        self.setWindowOpacity(self.window_opacity)
        if "color" in cfg:
            self.color_universal = QtGui.QColor(*cfg["color"])
        self._keep_points_inside()
        if hasattr(self, "_switches"):
            self._sync_panel()
            self._sync_timer()
            self.toast("Settings loaded ✔")
        log.info("Config loaded")
        self.update()


def parse_args(argv=None):
    ap = argparse.ArgumentParser(prog="pool-aim", description="Passive on-screen aiming overlay for pool/billiards.")
    ap.add_argument("--version", action="version", version=f"pool-aim {__version__}")
    ap.add_argument("--no-animation", action="store_true", help="start with animations disabled")
    ap.add_argument("--fullscreen", action="store_true", help="start with the overlay covering the whole screen")
    ap.add_argument("--reset-config", action="store_true", help="ignore the saved settings file for this run")
    return ap.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if args.reset_config:
        import os
        import tempfile

        os.environ["POOL_AIM_CONFIG"] = os.path.join(tempfile.mkdtemp(prefix="pool-aim-"), "config.json")
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    app = QtWidgets.QApplication(sys.argv[:1])
    w = Overlay(animate=False if args.no_animation else None)
    w.show()
    if args.fullscreen:
        w.toggle_fullscreen()
    w.toast("Press F1 for help")
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()