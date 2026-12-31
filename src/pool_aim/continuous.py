"""Continuous shot recording (key V): every shot on the live screen is saved until V is pressed again.

One thread takes the pictures without stopping, a second one analyses the finished shots.
Needs the power box (Z) on the power bar. Menu -> "Shot recorder" must be ON.
"""
from __future__ import annotations

import logging
import queue
import sys
import threading
import time

import numpy as np
from PyQt5 import QtCore, QtGui

from . import power, shot_recorder, vision
from .spin import SpinWatch

log = logging.getLogger("pool_aim")


class ContinuousRecorder(QtCore.QObject):
    toggle = QtCore.pyqtSignal()  # V pressed (safe to emit from the hotkey thread)
    _message = QtCore.pyqtSignal(str)

    def __init__(self, overlay):
        super().__init__(overlay)
        self.o = overlay
        self.active = self._arming = False
        self.saved = 0
        self.last = ""
        self._pressed = 0.0
        self._stop = threading.Event()
        self._jobs = queue.Queue()
        self._worker = None
        self.working = False  # a shot is being analysed
        self.toggle.connect(self.press_v)
        self._message.connect(self._show)

    def press_v(self):
        if not self.o.flags["recorder"]:
            return
        now = time.monotonic()
        if now - self._pressed < 0.4:  # overlay + global key
            return
        self._pressed = now
        if self.active or self._arming:
            self.stop()
            return
        rec = self.o.recorder
        if not (self.o.flags["yolo_detect"] and vision.yolo_available()):
            self._show("best.pt is not running: turn AI ball finder on (Q) and pip install ultralytics")
            return
        if rec._warm is not None:
            rec._warm.join()  # never load the model from two places at once
        if rec.busy:
            self._show("Stop the R recording first")
            return
        if not vision.available() or not self.o.flags["power_box"]:
            self._show("Turn the power box on (Z) and put it on the power bar")
            return
        if not self.o.isVisible():
            self.o.toggle_visible()
        self._arming = True
        self.o.panel.hide()
        QtCore.QTimer.singleShot(300, self._start)

    def stop(self):
        was = self.active
        self.active = self._arming = False
        self._stop.set()
        if was:
            self._show("Stopped. Finishing the shots still waiting...")

    def _start(self):
        if not self._arming:
            return
        self._arming = False
        o = self.o
        left, top, right, bottom = o._cushion_rect()
        r = (right - left) / 64  # ball diameter = 1/32 of the table width
        pad = 2 * r
        origin = o.mapToGlobal(QtCore.QPoint(0, 0))
        table = QtCore.QRect(int(origin.x() + left - pad), int(origin.y() + top - pad),
                             int(right - left + 2 * pad), int(bottom - top + 2 * pad))
        rect = (origin.x() + left - table.x(), origin.y() + top - table.y(),
                origin.x() + right - table.x(), origin.y() + bottom - table.y())

        def region(area):
            screen = QtGui.QGuiApplication.screenAt(area.center()) or o.screen()
            d = 1.0 if sys.platform == "darwin" else screen.devicePixelRatio()
            return {"left": int(round(area.x() * d)), "top": int(round(area.y() * d)),
                    "width": int(round(area.width() * d)), "height": int(round(area.height() * d))}

        if self._worker is None:
            self._worker = threading.Thread(target=self._analyse, daemon=True)
            self._worker.start()
        self._stop = threading.Event()
        self.active = True
        threading.Thread(target=self._capture, daemon=True, args=(
            region(table), (table.width(), table.height()), region(o.power.box()),
            list(o.power.meter.marks), rect, r, self._stop)).start()
        o.update()

    def _capture(self, table, size, bar, marks, rect, r, stop):
        try:
            import cv2
            import mss

            from .record_video import Splitter

            splitter, watch = Splitter(), SpinWatch()
            with mss.mss() as sct:
                while not stop.is_set():
                    t0 = time.perf_counter()
                    rgb, _ = shot_recorder.ShotRecorder._grab(sct, table, size[0])
                    strip, _ = shot_recorder.ShotRecorder._grab(sct, bar, size[0])
                    bgr = np.ascontiguousarray(rgb[:, :, ::-1])
                    if (bgr.shape[1], bgr.shape[0]) != size:  # Retina: back to overlay pixels
                        bgr = cv2.resize(bgr, size, interpolation=cv2.INTER_AREA)
                    if splitter.shot is None and watch.feed(bgr[:, :, ::-1], t0):
                        splitter.pause()
                        time.sleep(1 / shot_recorder.CAPTURE_FPS)
                        continue
                    item = (t0, cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])[1])
                    tip = power.find_tip(np.ascontiguousarray(strip))
                    done = splitter.feed(t0, item, None if tip is None else power.to_percent(tip, marks))
                    if done is not None:
                        self._jobs.put((done[0], rect, r, done[1], watch.take()))
                        self._message.emit("Shot captured")
                    time.sleep(max(0.0, 1 / shot_recorder.CAPTURE_FPS - (time.perf_counter() - t0)))
        except Exception as ex:  # noqa: BLE001
            log.exception("Continuous recorder failed")
            self.active = False
            self._message.emit(f"Recording failed: {ex}")

    def _find(self, rgb, r, prev):
        """Same ball finding as the R recorder: best.pt first, colour search as backup."""
        rec = self.o.recorder
        rgb = np.ascontiguousarray(rgb)
        if prev is None:
            return rec._lock_ball(rgb, r)
        return rec._find_one(rgb, r, prev, True) or shot_recorder.find_white_ball(rgb, r)

    def _analyse(self):
        from .record_video import analyse

        while True:
            frames, rect, r, raw, spin = self._jobs.get()
            self.working = True
            try:
                text = analyse(frames, rect, r, raw, shot_recorder.FOLDER, "live", self._find, spin)
                if text.startswith("saved"):
                    self.saved += 1
            except Exception as ex:  # noqa: BLE001
                log.exception("Could not analyse a shot")
                text = f"not saved: {ex}"
            self.working = False
            log.info("Continuous: %s", text)
            self._message.emit(text)

    def _show(self, text):
        self.last = text
        self.o.toast(text)
        self.o.update()

    def paint(self, painter):
        font = QtGui.QFont(self.o.font())
        font.setPointSizeF(10.0)
        painter.setFont(font)
        text = f"● Continuous recording (V = stop)  --  saved {self.saved}, waiting {self._jobs.qsize()}  --  {self.last}"
        w = QtGui.QFontMetricsF(font).horizontalAdvance(text) + 34
        y = min(self.o.table_rect.bottom() + 10, self.o.height() - 30)
        self.o._pill(painter, QtCore.QRectF((self.o.width() - w) / 2, y, w, 26), text, accent=True)