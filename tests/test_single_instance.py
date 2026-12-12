import os
import time
from uuid import uuid4

import pytest
from PyQt6.QtNetwork import QLocalServer
from PyQt6.QtWidgets import QApplication

from app.single_instance import SingleInstance, server_name


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_server_name_is_a_valid_socket_name() -> None:
    name = server_name()
    assert name.startswith("DeadlineManager-")
    assert all(character.isalnum() or character in "-_." for character in name)


def test_second_instance_notifies_the_primary(qapp) -> None:
    name = f"DeadlineManager-test-{uuid4().hex}"
    primary = SingleInstance(name)
    secondary = SingleInstance(name)
    try:
        assert primary.acquire(wait_seconds=1.0)
        assert primary.is_primary

        shown = []
        primary.show_requested.connect(lambda: shown.append(True))

        assert secondary.acquire(wait_seconds=1.0) is False
        assert secondary.is_primary is False

        for _ in range(50):
            qapp.processEvents()
            if shown:
                break
            time.sleep(0.01)
        assert shown == [True]
    finally:
        primary.close()
        QLocalServer.removeServer(name)
