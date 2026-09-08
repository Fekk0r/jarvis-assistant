"""Animated 'Jarvis avatar' -- a robotic visor-face whose eyes and mouth
react to the assistant's current state (idle / listening / thinking /
speaking). Pure QPainter, no external image assets and no likeness of
any specific character -- an original procedural design, drop-in
replacement for OrbWidget (same set_state(state) interface).
"""
import math
import random

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QRadialGradient, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "idle": QColor(0, 170, 255),
    "listening": QColor(0, 230, 150),
    "thinking": QColor(255, 170, 0),
    "speaking": QColor(0, 220, 255),
}

STATE_SPEED = {"idle": 0.03, "listening": 0.12, "thinking": 0.18, "speaking": 0.22}

EQ_BARS = 7


class AvatarWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(200, 200)
        self.state = "idle"
        self._phase = 0.0
        self._blink = 0.0  # 0 = eyes open, 1 = fully closed
        self._next_blink_at = random.uniform(2.0, 5.0)
        self._eq_levels = [0.2] * EQ_BARS

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)  # ~30fps

    def set_state(self, state: str):
        if state in STATE_COLORS:
            self.state = state

    def _tick(self):
        dt = 0.033
        self._phase += STATE_SPEED.get(self.state, 0.05)

        # idle/listening/thinking: occasional blink; speaking keeps eyes open
        if self.state == "speaking":
            self._blink = 0.0
        else:
            self._next_blink_at -= dt
            if self._next_blink_at <= 0 and self._blink == 0.0:
                self._blink = 0.001  # kick off a blink
            if self._blink > 0.0:
                self._blink += dt * 6
                if self._blink >= 1.6:
                    self._blink = 0.0
                    self._next_blink_at = random.uniform(2.0, 5.0)

        if self.state == "speaking":
            self._eq_levels = [
                0.25 + 0.75 * abs(math.sin(self._phase * (1.5 + i * 0.6) + i))
                for i in range(EQ_BARS)
            ]
        else:
            self._eq_levels = [0.15] * EQ_BARS

        self.update()

    def _blink_scale(self):
        # triangular envelope: 0 -> 1 -> 0 over the blink duration
        if self._blink <= 0.0:
            return 1.0
        t = min(self._blink, 1.6) / 1.6
        closed = 1.0 - abs(t - 0.5) * 2
        return max(0.05, 1.0 - closed)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        color = STATE_COLORS.get(self.state, STATE_COLORS["idle"])

        head_w = min(w, h) * 0.72
        head_h = head_w * 0.62
        head_rect = QRectF(cx - head_w / 2, cy - head_h / 2, head_w, head_h)

        # outer glow behind the head
        glow_r = head_w * 0.9
        glow = QRadialGradient(cx, cy, glow_r)
        glow_color = QColor(color)
        glow_color.setAlpha(70)
        transparent = QColor(color)
        transparent.setAlpha(0)
        glow.setColorAt(0.0, glow_color)
        glow.setColorAt(1.0, transparent)
        painter.setBrush(glow)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(cx - glow_r, cy - glow_r, glow_r * 2, glow_r * 2))

        # visor/head plate
        path = QPainterPath()
        path.addRoundedRect(head_rect, head_h * 0.35, head_h * 0.35)
        plate = QColor(15, 22, 30, 235)
        painter.setBrush(plate)
        painter.setPen(QPen(color, 2))
        painter.drawPath(path)

        # eyes
        eye_w = head_w * 0.16
        eye_h = head_h * 0.34
        eye_y = cy - head_h * 0.08
        eye_gap = head_w * 0.24

        if self.state == "thinking":
            # scanning left-right instead of blinking
            scan = math.sin(self._phase * 1.3) * eye_gap * 0.35
        else:
            scan = 0.0

        blink_scale = self._blink_scale()
        for side in (-1, 1):
            ex = cx + side * eye_gap + scan
            ey_h = eye_h * blink_scale
            eye_rect = QRectF(ex - eye_w / 2, eye_y - ey_h / 2, eye_w, ey_h)
            eye_path = QPainterPath()
            eye_path.addRoundedRect(eye_rect, eye_w * 0.4, eye_w * 0.4)
            eye_color = QColor(255, 255, 255, 235)
            painter.setBrush(eye_color)
            painter.setPen(Qt.NoPen)
            painter.drawPath(eye_path)

            # colored glow ring around each eye
            painter.setPen(QPen(color, 2))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(
                QRectF(ex - eye_w * 0.7, eye_y - eye_h * 0.7, eye_w * 1.4, eye_h * 1.4),
                eye_w * 0.5, eye_w * 0.5,
            )

        # mouth: equalizer bars, flat when not speaking
        mouth_y = cy + head_h * 0.28
        mouth_w = head_w * 0.5
        bar_gap = mouth_w / EQ_BARS
        max_bar_h = head_h * 0.18
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        for i, level in enumerate(self._eq_levels):
            bar_h = max(3.0, max_bar_h * level)
            bx = cx - mouth_w / 2 + i * bar_gap + bar_gap * 0.25
            bar_rect = QRectF(bx, mouth_y - bar_h / 2, bar_gap * 0.5, bar_h)
            painter.drawRoundedRect(bar_rect, bar_gap * 0.2, bar_gap * 0.2)
