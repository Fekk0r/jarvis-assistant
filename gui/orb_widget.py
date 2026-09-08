"""Animated 'Jarvis orb' -- a pulsing, glowing circle whose color and
motion reflect the assistant's current state (idle / listening /
thinking / speaking). Pure QPainter, no external image assets needed
-- an original procedural design, not a reproduction of any specific
franchise's UI.
"""
import math

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QRadialGradient, QPen
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "idle": QColor(0, 170, 255),
    "listening": QColor(0, 230, 150),
    "thinking": QColor(255, 170, 0),
    "speaking": QColor(0, 220, 255),
}

STATE_SPEED = {"idle": 0.03, "listening": 0.12, "thinking": 0.18, "speaking": 0.16}


class OrbWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(160, 160)
        self.state = "idle"
        self._phase = 0.0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)  # ~30fps

    def set_state(self, state: str):
        if state in STATE_COLORS:
            self.state = state

    def _tick(self):
        self._phase += STATE_SPEED.get(self.state, 0.05)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        base_radius = min(w, h) * 0.28

        color = STATE_COLORS.get(self.state, STATE_COLORS["idle"])
        pulse = 1.0 + 0.12 * math.sin(self._phase * 2)
        radius = base_radius * pulse

        # outer glow
        glow = QRadialGradient(cx, cy, radius * 2.4)
        glow_color = QColor(color)
        glow_color.setAlpha(90)
        transparent = QColor(color)
        transparent.setAlpha(0)
        glow.setColorAt(0.0, glow_color)
        glow.setColorAt(1.0, transparent)
        painter.setBrush(glow)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(cx - radius * 2.4, cy - radius * 2.4, radius * 4.8, radius * 4.8))

        # core orb
        core = QRadialGradient(cx, cy, radius)
        core.setColorAt(0.0, QColor(255, 255, 255, 230))
        core.setColorAt(0.4, color)
        core.setColorAt(1.0, QColor(color).darker(140))
        painter.setBrush(core)
        painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))

        # rotating ring -- spins faster while "thinking"/"listening"
        painter.setPen(QPen(color, 2))
        painter.setBrush(Qt.NoBrush)
        ring_radius = radius * 1.5
        span = 120 * 16  # Qt angles are in 1/16ths of a degree
        start_angle = int((self._phase * 60) % 360) * 16
        painter.drawArc(
            QRectF(cx - ring_radius, cy - ring_radius, ring_radius * 2, ring_radius * 2),
            start_angle, span,
        )
