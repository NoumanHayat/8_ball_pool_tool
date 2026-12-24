"""Power box: a movable box over the game's power bar that shows how far the cue is pulled.

It looks for the white cue tip (with the dark band under it) inside the box and converts its
height into a percentage. The screen shows 0-100 %; internally it goes to 101.3 for the path. Nothing is ever drawn inside the box, so the overlay does not spoil its
own reading and the game's bar stays visible.
"""
from __future__ import annotations

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets

# Height of the cue tip inside the coloured slot (0 = top edge, 1 = bottom edge),
# measured from three screenshots taken at 0 %, 50 % and 100 %.
DEFAULT_MARKS = [0.019, 0.504, 0.907]
PERCENTS = [0, 50, 100]
DEFAULT_RECT = (60.0, 200.0, 36.0, 480.0)  # x, y, w, h in screen coordinates
LEFT, TOP, RIGHT, BOTTOM = 46, 56, 34, 36  # room around the box for the tab, marks and buttons
SLOT_ASPECT = 0.075  # slot width / height


def _white(rgb):
    a = rgb.astype(np.int16)
    return (a.min(2) > 165) & (a.max(2) - a.min(2) < 45)


def find_tip(rgb):
    """Height of the cue tip as a fraction of the crop (0..1), or None."""
    h, w = rgb.shape[:2]
    if h < 40 or w < 6:
        return None
    mid = rgb[:, int(w * 0.25) : max(int(w * 0.75), int(w * 0.25) + 1)]
    need = max(2, int(mid.shape[1] * 0.12))
    white = _white(mid).sum(1) >= need
    dark = (mid.max(2) < 85).sum(1) >= need
    reach = max(4, int(h * 0.04))
    for y in np.flatnonzero(white):
        if dark[y + 1 : y + 1 + reach].any():  # the band under the tip
            return float(y) / h
    return None


def to_percent(frac, marks):
    """Straight-line steps between the 0 %, 50 % and 100 % marks.

    The cue can be pulled a little past the 100 mark, and the ball goes further when it is,
    so readings there carry on above 100 (up to 101.3) with the 50-100 slope.
    """
    if frac > marks[2]:
        return float(min(100.0 + (frac - marks[2]) * 50.0 / (marks[2] - marks[1]), 101.3))
    return float(np.interp(frac, marks, PERCENTS))


FULL_PULL = 100.88  # model percent measured with the cue pulled all the way


def shown(percent):
    """Number to display: full pull reads 100. The path still uses the unscaled ``percent``."""
    if percent <= 50:
        return percent
    return min(100.0, 50.0 + (percent - 50.0) * 50.0 / (FULL_PULL - 50.0))


def find_bar(rgb):
    """Find the resting (not pulled) cue in a big screenshot.

    Returns (x, y, w, h) of the slot in image pixels, or None.
    """
    a = rgb.astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    wood = (r > 190) & (g > 135) & (g < 220) & (b > 75) & (b < 170) & (r - g > 30) & (g - b > 25)
    h, w = wood.shape
    run = np.zeros(w, dtype=np.int32)
    best = np.zeros(w, dtype=np.int32)
    end = np.zeros(w, dtype=np.int32)
    for y in range(h):  # longest vertical run of wood colour in every column
        run = np.where(wood[y], run + 1, 0)
        better = run > best
        best[better] = run[better]
        end[better] = y
    white = _white(rgb)
    for x in np.argsort(best)[::-1]:  # longest first
        length = int(best[x])
        if length < 100:
            return None
        cols = np.flatnonzero((best >= length * 0.9) & (np.abs(end - end[x]) <= 6) & (np.abs(np.arange(w) - x) < 30))
        cx = int(round(cols.mean()))
        start = int(end[x]) - length + 1
        above = max(0, start - int(length * 0.12))
        hits = np.flatnonzero(white[above:start, max(0, cx - 4) : cx + 5].any(1))
        if not len(hits):
            continue  # a long wooden strip with no cue tip on top: not the power bar
        tip = above + int(hits[0])
        height = (int(end[x]) + 3 - tip) / (1.0 - DEFAULT_MARKS[0])
        top = int(end[x]) + 3 - height
        return (cx - height * SLOT_ASPECT / 2, top, height * SLOT_ASPECT, height)
    return None


class PowerMeter:
    def __init__(self):
        self.rect = QtCore.QRectF(*DEFAULT_RECT)
        self.marks = list(DEFAULT_MARKS)
        self.percent = None  # current reading
        self.last_pull = None  # last reading above 0, kept after you let go
        self._drag = None

    # ---------- reading ----------
    def update_from(self, rgb) -> bool:
        """Read one crop of the box. Returns True if the display needs repainting."""
        tip = None if rgb is None else find_tip(rgb)
        new = None if tip is None else round(to_percent(tip, self.marks), 2)
        changed = new != self.percent
        self.percent = new
        if new is not None and new >= 2:
            self.last_pull = new
        return changed

    # ---------- where things are ----------
    def _tab(self):
        return QtCore.QRectF(self.rect.center().x() - 45, self.rect.top() - 50, 90, 44)

    def _find_button(self):
        return QtCore.QRectF(self.rect.center().x() - 28, self.rect.bottom() + 8, 56, 22)

    def _grip(self):
        return QtCore.QRectF(self.rect.right() + 4, self.rect.bottom() + 4, 14, 14)

    def _mark_y(self, i):
        return self.rect.top() + self.marks[i] * self.rect.height()

    def _mark_handle(self, i):
        return QtCore.QRectF(self.rect.left() - 40, self._mark_y(i) - 8, 34, 16)

    # ---------- mouse ----------
    def press(self, pos) -> str | None:
        """Returns "find", "drag", "inside" (leave it to the game) or None (not ours)."""
        if self._find_button().contains(pos):
            return "find"
        if self._grip().contains(pos):
            self._drag = ("size", None)
        elif self._tab().contains(pos):
            self._drag = ("move", pos - self.rect.topLeft())
        else:
            for i in range(3):
                if self._mark_handle(i).contains(pos):
                    self._drag = ("mark", i)
                    break
            else:
                return "inside" if self.rect.contains(pos) else None
        return "drag"

    def move(self, pos) -> bool:
        if self._drag is None:
            return False
        kind, arg = self._drag
        if kind == "move":
            self.rect.moveTopLeft(pos - arg)
        elif kind == "size":
            self.rect.setRight(max(self.rect.left() + 12, pos.x() - 4))
            self.rect.setBottom(max(self.rect.top() + 100, pos.y() - 4))
        else:  # drag a 0 / 50 / 100 mark, keeping them in order
            f = (pos.y() - self.rect.top()) / self.rect.height()
            lo = self.marks[arg - 1] + 0.02 if arg > 0 else 0.0
            hi = self.marks[arg + 1] - 0.02 if arg < 2 else 1.0
            self.marks[arg] = min(max(f, lo), hi)
        return True

    @property
    def dragging(self):
        """"move", "size", "mark" or None."""
        return None if self._drag is None else self._drag[0]

    def release(self) -> bool:
        was, self._drag = self._drag is not None, None
        return was

    # ---------- drawing (everything is OUTSIDE the box) ----------
    def paint(self, painter, color):
        painter.save()
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.setPen(QtGui.QPen(color, 2))
        painter.drawRect(self.rect.adjusted(-3, -3, 3, 3))
        font = painter.font()
        font.setPointSizeF(8.0)
        font.setBold(True)
        painter.setFont(font)
        dark = QtGui.QColor(15, 17, 23, 235)
        for i, pct in enumerate(PERCENTS):
            box = self._mark_handle(i)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(dark)
            painter.drawRoundedRect(box, 5, 5)
            painter.setPen(QtGui.QColor("white"))
            painter.drawText(box, QtCore.Qt.AlignCenter, str(pct))
            painter.drawLine(QtCore.QPointF(box.right(), self._mark_y(i)),
                             QtCore.QPointF(self.rect.left() - 3, self._mark_y(i)))
        for box in (self._tab(), self._find_button()):
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(dark)
            painter.drawRoundedRect(box, 8, 8)
        painter.setPen(QtGui.QColor("white"))
        painter.drawText(self._find_button(), QtCore.Qt.AlignCenter, "Find")
        tab = self._tab()
        last = "" if self.last_pull is None else f"last {shown(self.last_pull):.2f}%"
        painter.drawText(tab.adjusted(0, 27, 0, 0), QtCore.Qt.AlignCenter, last)
        font.setPointSizeF(15.0)
        painter.setFont(font)
        now = "--" if self.percent is None else f"{shown(self.percent):.2f}%"
        painter.drawText(tab.adjusted(0, 0, 0, -15), QtCore.Qt.AlignCenter, now)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor("white"))
        painter.drawRect(self._grip())
        painter.restore()


class PowerWindow(QtWidgets.QWidget):
    """The power box as its own small window, so it can sit anywhere on the screen.

    The inside of the box is fully transparent: nothing is drawn there, and clicks
    there go through to the game.
    """

    findRequested = QtCore.pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
            | QtCore.Qt.Tool
            | QtCore.Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(QtCore.Qt.WA_MacAlwaysShowToolWindow, True)
        self.meter = PowerMeter()
        self.color = QtGui.QColor("white")
        self._move_offset = None
        self.place(*DEFAULT_RECT)

    def place(self, x, y, w, h):
        """Put the box (not the window) at this screen position and size."""
        self.meter.rect = QtCore.QRectF(LEFT, TOP, max(12, w), max(100, h))
        self.move(int(round(x)) - LEFT, int(round(y)) - TOP)
        self._fit()

    def box(self) -> QtCore.QRect:
        """The box in screen coordinates."""
        r = self.meter.rect
        return QtCore.QRect(self.x() + LEFT, self.y() + TOP, int(r.width()), int(r.height()))

    def _fit(self):
        r = self.meter.rect
        # at least 110 wide so the reading tab is never cut off
        self.resize(max(110, int(r.right()) + RIGHT), int(r.bottom()) + BOTTOM)
        self.update()

    def paintEvent(self, _):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        self.meter.paint(painter, self.color)

    def mousePressEvent(self, e):
        if e.button() != QtCore.Qt.LeftButton:
            return
        hit = self.meter.press(QtCore.QPointF(e.pos()))
        if hit == "find":
            self.findRequested.emit()
        elif hit == "drag" and self.meter.dragging == "move":
            self._move_offset = e.globalPos() - self.pos()

    def mouseMoveEvent(self, e):
        if self._move_offset is not None:
            self.move(e.globalPos() - self._move_offset)
        elif self.meter.move(QtCore.QPointF(e.pos())):
            self._fit()

    def mouseReleaseEvent(self, _):
        self._move_offset = None
        self.meter.release()

    def state(self):
        b = self.box()
        return {"screen_rect": [b.x(), b.y(), b.width(), b.height()], "marks": list(self.meter.marks)}

    def load(self, data):
        if "screen_rect" in data:
            self.place(*data["screen_rect"])
        if len(data.get("marks", [])) == 3:
            self.meter.marks = [float(m) for m in data["marks"]]