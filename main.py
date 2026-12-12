"""Entry point for Deadline Manager."""

from __future__ import annotations

import ctypes
import sys
import traceback

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from app import APP_ID, APP_NAME, VERSION, asset_path, autostart
from app.single_instance import SingleInstance


def _install_error_handler(log_path):
    def handle(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as handle_file:
                handle_file.write(text + "\n")
        except OSError:
            pass
        QMessageBox.critical(
            None,
            "Deadline Manager",
            "Something unexpected happened.\n\n"
            f"{exc}\n\nDetails were written to:\n{log_path}",
        )

    sys.excepthook = handle


def _finish_startup_tasks(db_path) -> None:
    """Run non-essential startup work after the window is on screen."""
    from app.backup import create_rolling_backup_async

    create_rolling_backup_async(db_path)
    try:
        autostart.sync()
    except OSError:
        pass


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass

    QApplication.setApplicationName(APP_NAME)
    QApplication.setOrganizationName("DeadlineManager")
    QApplication.setApplicationVersion(VERSION)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    font = QFont("Segoe UI", 10)
    app.setFont(font)

    icon_path = asset_path("icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    # Stop here when another copy is already running. Its window is brought to
    # the front by the local-socket request above, so this process can exit
    # without loading the rest of the app.
    instance = SingleInstance()
    if not instance.acquire():
        return 0

    from app.database import Database
    from app.main_window import MainWindow

    database = Database()
    _install_error_handler(database.path.parent / "error.log")

    window = MainWindow(database)
    instance.show_requested.connect(window._show_from_tray)
    window.show()
    QTimer.singleShot(0, lambda: _finish_startup_tasks(database.path))

    try:
        return app.exec()
    finally:
        instance.close()
        database.close()


if __name__ == "__main__":
    sys.exit(main())
