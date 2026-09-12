"""System-tray icon with a quick menu (show / mute / lock / quit).

Lets Jarvis live in the tray like a proper desktop assistant. The icon
is painted programmatically (a small blue orb) so no image asset is
needed. Optional: set ENABLE_TRAY = False in config to disable.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QRadialGradient
from PySide6.QtWidgets import QSystemTrayIcon, QMenu


def _make_icon(size=64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    cx = cy = size / 2
    radius = size * 0.42
    gradient = QRadialGradient(cx, cy, radius)
    gradient.setColorAt(0.0, QColor(120, 210, 255))
    gradient.setColorAt(1.0, QColor(0, 120, 210))
    painter.setBrush(gradient)
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(int(cx - radius), int(cy - radius), int(radius * 2), int(radius * 2))
    painter.end()
    return QIcon(pixmap)


class TrayIcon(QSystemTrayIcon):
    def __init__(self, window, assistant, app):
        super().__init__(_make_icon(), window)
        self.window = window
        self.assistant = assistant
        self.app = app

        menu = QMenu()

        show_action = menu.addAction("Show / Hide")
        show_action.triggered.connect(self._toggle_window)

        mute_action = menu.addAction("Mute voice")
        mute_action.triggered.connect(self._mute)

        lock_action = menu.addAction("Lock Jarvis")
        lock_action.triggered.connect(self._lock)

        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self._quit)

        self.setContextMenu(menu)
        self.setToolTip("Jarvis Assistant")
        self.activated.connect(self._on_activated)

    def _toggle_window(self):
        if self.window.isVisible():
            self.window.hide()
        else:
            self.window.show()

    def _mute(self):
        self.assistant.speaker.enabled = not self.assistant.speaker.enabled
        state = "muted" if not self.assistant.speaker.enabled else "unmuted"
        self.showMessage("Jarvis", f"Voice {state}.", QSystemTrayIcon.Information, 1500)

    def _lock(self):
        self.assistant.assistant_locked = True
        self.showMessage("Jarvis", "Assistant locked.", QSystemTrayIcon.Information, 1500)

    def _quit(self):
        self.assistant.face.stop()
        self.app.quit()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._toggle_window()
