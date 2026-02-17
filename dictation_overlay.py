#!/usr/bin/env python3
import audioop
import math
import signal
import subprocess
import sys
import threading
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QFont, QPainter, QPainterPath, QPen, QRegion
from PyQt6.QtWidgets import QApplication, QWidget


class OverlayWindow(QWidget):
    def __init__(self, mode: str = "active") -> None:
        super().__init__()
        self.mode = mode
        self.width_px = 260
        self.height_px = 69
        self.radius = 10

        self.level = 0.0
        self.last_level_ts = 0.0
        self.level_lock = threading.Lock()
        self.running = True
        self.spin_phase = 0.0
        self.audio_proc: subprocess.Popen[bytes] | None = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAutoFillBackground(False)
        self.setFixedSize(self.width_px, self.height_px)
        self._apply_round_mask()
        self._move_to_active_screen()

        if self.mode == "active":
            self._start_audio_meter()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)

    def _move_to_active_screen(self) -> None:
        app = QApplication.instance()
        if app is None:
            return
        pos = QCursor.pos()
        screen = app.screenAt(pos)
        if screen is None:
            screen = app.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width_px) // 2
        y = geo.y() + geo.height() - self.height_px - 56
        self.move(x, y)

    def _start_audio_meter(self) -> None:
        cmd = [
            "ffmpeg",
            "-f",
            "pulse",
            "-i",
            "default",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "-",
        ]
        try:
            self.audio_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
            )
        except Exception:
            self.audio_proc = None
            return

        t = threading.Thread(target=self._read_levels, daemon=True)
        t.start()

    def _read_levels(self) -> None:
        if not self.audio_proc or not self.audio_proc.stdout:
            return
        chunk_size = 2048
        while self.running:
            chunk = self.audio_proc.stdout.read(chunk_size)
            if not chunk:
                return
            try:
                rms = audioop.rms(chunk, 2)
            except Exception:
                continue
            norm = min(1.0, rms / 5000.0)
            with self.level_lock:
                self.level = self.level * 0.25 + norm * 0.75
                self.last_level_ts = time.time()

    def _current_level(self) -> float:
        with self.level_lock:
            level = self.level
            last_ts = self.last_level_ts
        if time.time() - last_ts > 0.5:
            phase = time.time() * 2.0
            return 0.08 + 0.06 * (0.5 + 0.5 * math.sin(phase))
        return level

    def _tick(self) -> None:
        if self.mode == "processing":
            self.spin_phase = (self.spin_phase + 18.0) % 360.0
        self.update()

    def _apply_round_mask(self) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, self.width_px, self.height_px), self.radius, self.radius)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # Keep the stroke inset from the masked window edge to avoid clipped pixels.
        rect = QRectF(1.5, 1.5, self.width_px - 3.0, self.height_px - 3.0)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)

        p.fillPath(path, QColor(0, 0, 0, 242))
        border_pen = QPen(QColor(255, 255, 255, 255), 1.25)
        border_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        border_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(border_pen)
        p.drawPath(path)

        p.setPen(QPen(QColor("white"), 1))
        p.setFont(QFont("DejaVu Sans", 9, QFont.Weight.DemiBold))
        label = "ACTIVE" if self.mode == "active" else "PROCESSING"
        p.drawText(QRectF(0, 8, self.width_px, 16), Qt.AlignmentFlag.AlignHCenter, label)

        if self.mode == "active":
            self._draw_bars(p)
        else:
            self._draw_spinner(p)

    def _draw_bars(self, p: QPainter) -> None:
        base_y = 56
        level = self._current_level()
        bars = 17
        spacing = 13
        bar_w = 5.6
        start_x = self.width_px / 2.0 - ((bars - 1) * spacing) / 2.0
        now = time.time()

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white"))

        for i in range(bars):
            wobble = 0.7 + 0.3 * math.sin(now * 14.0 + i * 0.85)
            boost = level**0.75
            h = min(56, 6 + int(boost * 52 * wobble))
            x = start_x + i * spacing
            p.drawRoundedRect(
                QRectF(x - (bar_w / 2.0), base_y - h, bar_w, h),
                bar_w / 2.0,
                bar_w / 2.0,
            )

    def _draw_spinner(self, p: QPainter) -> None:
        cx = self.width_px / 2.0
        cy = 44.0
        r = 14.0

        p.setPen(QPen(QColor(85, 85, 85), 2.0))
        p.drawEllipse(QPointF(cx, cy), r, r)

        pen = QPen(QColor("white"), 3.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(
            int(cx - r),
            int(cy - r),
            int(2 * r),
            int(2 * r),
            int((-self.spin_phase) * 16),
            int(-110 * 16),
        )

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self.running = False
        self.timer.stop()
        if self.audio_proc and self.audio_proc.poll() is None:
            self.audio_proc.terminate()
            try:
                self.audio_proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                self.audio_proc.kill()
        super().closeEvent(event)


def run_overlay(mode: str = "active") -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    window = OverlayWindow(mode=mode)
    window.show()

    def _shutdown(*_args) -> None:
        window.close()
        app.quit()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run_overlay("active"))
