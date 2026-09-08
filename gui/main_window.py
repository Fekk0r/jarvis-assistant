"""Main desktop window: the orb, a status line, and a scrollable
chat/log panel with a text box (voice is optional -- everything also
works by typing).
"""
from PySide6.QtCore import Qt, QThread, Signal, Slot, QMetaObject, Q_ARG
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextEdit,
)

from gui.avatar_widget import AvatarWidget


class AssistantWorker(QThread):
    """Runs a single handle_text call off the GUI thread so voice/LLM
    calls never freeze the window."""
    result_ready = Signal(dict)

    def __init__(self, assistant, text, source="ui"):
        super().__init__()
        self.assistant = assistant
        self.text = text
        self.source = source

    def run(self):
        result = self.assistant.handle_text(self.text, source=self.source)
        self.result_ready.emit(result or {})


class MainWindow(QWidget):
    def __init__(self, assistant):
        super().__init__()
        self.assistant = assistant
        self.setWindowTitle("Jarvis")
        self.resize(380, 560)
        self.setStyleSheet("background-color: #0b0f14; color: #d8e6f2;")

        layout = QVBoxLayout(self)

        self.orb = AvatarWidget(self)
        layout.addWidget(self.orb, alignment=Qt.AlignHCenter)

        self.status_label = QLabel("idle")
        self.status_label.setAlignment(Qt.AlignHCenter)
        self.status_label.setStyleSheet("color: #6fa8dc; font-size: 12px; letter-spacing: 2px;")
        layout.addWidget(self.status_label)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet(
            "background-color: #10161d; border: 1px solid #1c2733; border-radius: 8px; padding: 8px;"
        )
        layout.addWidget(self.log, stretch=1)

        input_row = QHBoxLayout()
        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("Type a command, or just talk...")
        self.input_box.setStyleSheet(
            "background-color: #10161d; border: 1px solid #1c2733; border-radius: 6px; "
            "padding: 6px; color: #d8e6f2;"
        )
        self.input_box.returnPressed.connect(self._send)

        send_btn = QPushButton("Send")
        send_btn.clicked.connect(self._send)

        input_row.addWidget(self.input_box)
        input_row.addWidget(send_btn)
        layout.addLayout(input_row)

        self._worker = None
        self._lock_ref = None
        self.assistant.on_state_change = self.set_state

    def set_state(self, state: str):
        # May be called from a background thread (voice loop, TTS
        # worker). Qt widgets can only be touched on the GUI thread,
        # so hop over via a queued signal invocation instead of
        # calling straight through.
        QMetaObject.invokeMethod(self, "_apply_state", Qt.QueuedConnection, Q_ARG(str, state))

    @Slot(str)
    def _apply_state(self, state):
        self.orb.set_state(state)
        self.status_label.setText(state.upper())

    def _send(self):
        text = self.input_box.text().strip()
        if not text:
            return
        self.input_box.clear()
        self._append_log(f"You: {text}")

        self._worker = AssistantWorker(self.assistant, text, source="gui")
        self._worker.result_ready.connect(self._on_result)
        self._worker.start()

    def _on_result(self, result):
        self._append_log(f"Jarvis: {result.get('message', '')}")

    def _append_log(self, line):
        self.log.append(line)
