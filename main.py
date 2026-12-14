"""Entry point: starts the backend assistant, the optional web
dashboard, and the desktop GUI.

    python main.py

After install.bat, you can also launch it from the Start Menu, or let
it autostart with Windows if you chose that during install.
"""
import sys
import threading


def run_web_server():
    # Imported here (not at module top) so a missing uvicorn/fastapi only
    # disables the dashboard instead of preventing the desktop app from
    # starting at all.
    import uvicorn

    import config
    from web import server as web_server

    uvicorn.run(web_server.app, host=config.HOST, port=config.PORT, log_level="warning")


def main():
    import config
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtCore import QTimer
    from core.assistant import JarvisAssistant
    from core.lock_auth import password_is_set
    from gui.main_window import MainWindow
    from gui.lock_screen import LockScreen

    app = QApplication(sys.argv)

    assistant = JarvisAssistant()

    # The web dashboard is optional: if fastapi/uvicorn aren't installed,
    # the desktop assistant still works fine without it.
    try:
        from web import server as web_server
        web_server.attach(assistant)
        threading.Thread(target=run_web_server, daemon=True).start()
    except ImportError as e:
        print(f"[WARN] Web dashboard disabled (missing dependency): {e}")

    window = MainWindow(assistant)
    assistant.start()

    if not password_is_set():
        QMessageBox.information(
            window,
            "Set a fallback password",
            "No Assistant Lock password is set yet.\n\n"
            "Run: python scripts\\set_lock_password.py\n"
            "so you're never locked out if face recognition fails.",
        )

    def unlock():
        assistant.assistant_locked = False
        window._lock_ref = None

    def check_lock():
        if assistant.assistant_locked and window._lock_ref is None:
            window._lock_ref = LockScreen(assistant.face, on_unlock=unlock)
            window._lock_ref.show()

    watcher = QTimer()
    watcher.timeout.connect(check_lock)
    watcher.start(500)

    window.show()

    # Optional system-tray icon (see config.ENABLE_TRAY). Keep a reference
    # on `window` so the tray object isn't garbage-collected.
    window._tray_ref = None
    if config.ENABLE_TRAY:
        try:
            from gui.tray import TrayIcon
            window._tray_ref = TrayIcon(window, assistant, app)
            window._tray_ref.show()
        except Exception as e:
            print(f"[WARN] System tray unavailable: {e}")

    sys.exit(app.exec())


if __name__ == "__main__":
    try:
        main()
    except ImportError as e:
        print(f"[ERROR] Missing dependency: {e}")
        print("Run install.bat again, or: pip install -r requirements.txt")
        sys.exit(1)
