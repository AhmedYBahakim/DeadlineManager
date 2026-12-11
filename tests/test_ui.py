import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from app import APP_NAME
from app import main_window as main_window_module
from app.calendar_view import CalendarView
from app.database import Database
from app.editor_dialog import DeadlineEditorDialog
from app.models import Deadline
from app.notes_view import NotesView
from app.theme import DARK


@pytest.fixture(scope="session")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class _MemorySettings:
    """In-memory stand-in for QSettings so tests never touch the registry."""

    def __init__(self) -> None:
        self._values: dict[str, object] = {}

    def value(self, key: str, default=None):
        return self._values.get(key, default)

    def setValue(self, key: str, value: object) -> None:
        self._values[key] = value

    def sync(self) -> None:
        pass


def test_main_window_constructs(qapp, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(main_window_module, "QSettings", _MemorySettings)
    db = Database(tmp_path / "startup.db")
    window = main_window_module.MainWindow(db)
    assert window.windowTitle() == APP_NAME
    assert window.startup_button is not None
    window._force_quit = True
    window.close()
    db.close()


def test_editor_dialog_completion_toggle(qapp) -> None:
    now = datetime(2026, 6, 1, 12, 0)
    existing = Deadline(
        id=1,
        title="Exam",
        description="",
        category="Test",
        due_at=now + timedelta(days=1),
        created_at=now,
        priority="High",
        completed=False,
    )
    dialog = DeadlineEditorDialog(DARK, deadline=existing)
    assert not dialog.completed_toggle.isChecked()
    dialog.completed_toggle.setChecked(True)
    dialog._save()
    result = dialog.result_deadline()
    assert result is not None
    assert result.completed is True
    assert result.completed_at is not None


def test_calendar_and_notes_filtering(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "ui.db")
    now = datetime.now()
    db.add(
        Deadline(
            id=None,
            title="Math Homework",
            description="",
            category="Assignment",
            due_at=now + timedelta(hours=3),
            created_at=now,
        )
    )
    db.add(
        Deadline(
            id=None,
            title="Dentist",
            description="",
            category="Personal",
            due_at=now + timedelta(hours=4),
            created_at=now,
        )
    )

    cal = CalendarView(db, DARK)
    cal.reload()
    assert len(cal._by_day[now.date()]) == 2
    cal.set_filters("math", "All categories")
    assert len(cal._by_day[now.date()]) == 1

    notes = NotesView(db, DARK)
    notes.reload()
    notes.new_note()
    notes.title_edit.setText("Grocery List")
    notes.flush()
    notes.set_search("grocery")
    assert notes.note_list.count() == 1
    notes.set_search("nonexistent")
    assert notes.note_list.count() == 0
