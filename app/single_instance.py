"""Keep a single copy of Deadline Manager running.

Starting the app again while it is already running (usually hidden in the
notification area) brings the existing window to the front and exits the new
process. That prevents a growing list of Deadline Manager processes in Task
Manager.

The primary instance listens on a per-user local socket. A second instance
connects to that socket, asks for the window to be shown, and returns ``False``
from :meth:`SingleInstance.acquire` so ``main`` can exit immediately.
"""

from __future__ import annotations

import os
import time

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

CONNECT_TIMEOUT_MS = 200
RETRY_INTERVAL_SECONDS = 0.05
STARTUP_WAIT_SECONDS = 3.0


def server_name() -> str:
    """Return a local socket name that is unique to this user and session."""
    user = os.environ.get("USERNAME") or os.environ.get("USER") or "user"
    session = os.environ.get("SESSIONNAME", "")
    raw = f"DeadlineManager-{user}-{session}"
    return "".join(
        character if character.isalnum() or character in "-_." else "_"
        for character in raw
    )


def notify_existing_instance(name: str) -> bool:
    """Ask an already-running instance to show its window.

    Returns ``True`` when a running instance accepted the request.
    """
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(CONNECT_TIMEOUT_MS):
        return False
    socket.write(b"show")
    socket.flush()
    socket.waitForBytesWritten(CONNECT_TIMEOUT_MS)
    socket.disconnectFromServer()
    return True


class SingleInstance(QObject):
    """Coordinate the primary app instance and later launches."""

    show_requested = pyqtSignal()

    def __init__(
        self, name: str | None = None, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self.name = name or server_name()
        self._primary = False
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._accept_connections)

    @property
    def is_primary(self) -> bool:
        return self._primary

    def acquire(self, wait_seconds: float = STARTUP_WAIT_SECONDS) -> bool:
        """Become the primary instance or notify the existing one.

        Returns ``True`` when this process should keep running and ``False``
        when another copy has been asked to show itself.
        """
        deadline = time.monotonic() + max(0.0, wait_seconds)
        while True:
            if notify_existing_instance(self.name):
                return False
            if self._server.listen(self.name):
                self._primary = True
                return True
            if time.monotonic() >= deadline:
                break
            time.sleep(RETRY_INTERVAL_SECONDS)

        # A stale socket file can survive an unclean shutdown on some
        # platforms. Clear it and try once more.
        QLocalServer.removeServer(self.name)
        if self._server.listen(self.name):
            self._primary = True
            return True

        # Never leave the user without a window just because the guard failed;
        # run normally in that unlikely case.
        return True

    def _accept_connections(self) -> None:
        while self._server.hasPendingConnections():
            connection = self._server.nextPendingConnection()
            if connection is None:
                continue
            connection.disconnectFromServer()
            connection.deleteLater()
            self.show_requested.emit()

    def close(self) -> None:
        if self._server.isListening():
            self._server.close()
