"""Green circle and X/Y axes over the game's spin ball, shown only while the spin window is open."""
from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets

from . import vision
from .spin import find_spin

GREEN = QtGui.QColor(0, 230, 80)
MARGIN = 14  # room around the circle


class SpinGuide(QtWidgets.QWidget):
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint | QtCore.Qt.Tool
            | QtCore.Qt.WindowTransparentForInput | QtCore.Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(QtCore.Qt.WA_MacAlwaysShowToolWindow, True)

        self.radius = 0.0
        self.value = (0.0, 0.0)
        self.ring = QtCore.QPointF()
        self.misses = 0

        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def closeEvent(self, e):
        self.timer.stop()
        super().closeEvent(e)

    def tick(self):
        if not self.app.isVisible() or not vision.available():
            self.hide()
            return
        table = self.app.table_rect
        area = QtCore.QRect(
            self.app.mapToGlobal(table.topLeft().toPoint()), table.size().toSize()
        )
        screen = QtGui.QGuiApplication.screenAt(area.center())
        rgb = None if screen is None else self.app._grab_screen(screen, area)
        found = None if rgb is None else find_spin(rgb)
        if found is None:
            self.misses += 1
            if self.misses >= 2:  # one bad picture must not make it blink
                self.hide()
            return
        self.misses = 0

        self.value, (cx, cy, r), (rx, ry) = found
        scale = rgb.shape[1] / area.width()  # picture pixels -> screen units
        cx, cy, r, rx, ry = (v / scale for v in (cx, cy, r, rx, ry))
        half = int(r * 1.03) + MARGIN
        left = int(round(area.x() + cx)) - half
        top = int(round(area.y() + cy)) - half
        self.radius = r
        self.ring = QtCore.QPointF(area.x() + rx - left, area.y() + ry - top)
        self.setGeometry(left, top, half * 2, half * 2)
        if not self.isVisible():
            self.show()
            self.raise_()
        self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        c = QtCore.QPointF(self.width() / 2, self.height() / 2)
        r = self.radius

        # circle just outside the spin ball
        p.setPen(QtGui.QPen(GREEN, 3))
        p.drawEllipse(c, r * 1.03, r * 1.03)

        # axes, with a gap around the red ring so it stays readable
        keep = QtGui.QPainterPath()
        keep.addRect(QtCore.QRectF(self.rect()))
        hole = QtGui.QPainterPath()
        hole.addEllipse(self.ring, r * 0.2, r * 0.2)
        p.save()
        p.setClipPath(keep.subtracted(hole))
        p.setPen(QtGui.QPen(GREEN, 2))
        end = r * 0.96
        p.drawLine(QtCore.QPointF(c.x() - end, c.y()), QtCore.QPointF(c.x() + end, c.y()))
        p.drawLine(QtCore.QPointF(c.x(), c.y() - end), QtCore.QPointF(c.x(), c.y() + end))
        for i in range(-3, 4):  # ticks every 0.25 of the radius
            d = i * 0.25 * r
            p.drawLine(QtCore.QPointF(c.x() + d, c.y() - 5), QtCore.QPointF(c.x() + d, c.y() + 5))
            p.drawLine(QtCore.QPointF(c.x() - 5, c.y() + d), QtCore.QPointF(c.x() + 5, c.y() + d))
        p.restore()

        font = p.font()
        font.setBold(True)
        font.setPixelSize(max(11, int(r * 0.09)))
        p.setFont(font)
        p.setPen(QtGui.QColor(0, 160, 60))
        p.drawText(QtCore.QPointF(c.x() + r * 0.82, c.y() - 10), "X")
        p.drawText(QtCore.QPointF(c.x() + 10, c.y() - r * 0.82), "Y")
        x, y = self.value
        p.drawText(QtCore.QPointF(c.x() + r * 0.12, c.y() + r * 0.62), f"x {x:+.2f}  y {y:+.2f}")
