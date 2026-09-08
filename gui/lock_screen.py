"""'Assistant Lock' overlay.

IMPORTANT: this locks the Jarvis *assistant* (it stops acting on
voice/text until your face is recognized again, or you type your
fallback password). It is NOT a Windows login/credential-provider
replacement -- Windows' own lock screen (Win+L) is untouched and is
still your real security boundary. Face recognition can fail (bad
lighting, a stale camera frame), so there is always a password
fallback -- see scripts/set_lock_password.py.
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton

from core.lock_auth import check_password


class LockScreen(QWidget):
    def __init__(self, face_auth, on_unlock):
        super().__init__()
        self.face_auth = face_auth
        self.on_unlock = on_unlock

        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setStyleSheet("background-color: #05070a; color: #d8e6f2;")
        self.showFullScreen()

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        self.preview = QLabel()
        self.preview.setFixedSize(320, 240)
        self.preview.setStyleSheet("border: 2px solid #1c2733; border-radius: 8px;")
        layout.addWidget(self.preview, alignment=Qt.AlignHCenter)

        self.status = QLabel("Jarvis locked -- looking for your face...")
        self.status.setAlignment(Qt.AlignHCenter)
        self.status.setStyleSheet("font-size: 16px; margin-top: 12px;")
        layout.addWidget(self.status)

        self.password_box = QLineEdit()
        self.password_box.setEchoMode(QLineEdit.Password)
        self.password_box.setPlaceholderText("...or type your fallback password")
        self.password_box.setFixedWidth(280)
        self.password_box.returnPressed.connect(self._try_password)
        layout.addWidget(self.password_box, alignment=Qt.AlignHCenter)

        unlock_btn = QPushButton("Unlock")
        unlock_btn.clicked.connect(self._try_password)
        layout.addWidget(unlock_btn, alignment=Qt.AlignHCenter)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(200)

    def _tick(self):
        frame = self.face_auth.get_preview_frame()
        if frame is not None:
            self._show_frame(frame)

        user = self.face_auth.get_user()
        if user:
            self.status.setText(f"Welcome back, {user}.")
            QTimer.singleShot(400, self._unlock)

    def _show_frame(self, frame):
        import cv2
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        self.preview.setPixmap(
            QPixmap.fromImage(qimg).scaled(self.preview.width(), self.preview.height(), Qt.KeepAspectRatio)
        )

    def _try_password(self):
        if check_password(self.password_box.text()):
            self._unlock()
        else:
            self.status.setText("Wrong password. Try again, or wait for face match.")
            self.password_box.clear()

    def _unlock(self):
        self.timer.stop()
        self.close()
        self.on_unlock()
