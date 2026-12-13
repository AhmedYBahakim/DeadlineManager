import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QPushButton

from app import APP_NAME
from app import main_window as main_window_module
from app import subtask_dialog as subtask_dialog_module
from app.calendar_view import CalendarView
from app.database import Database
from app.editor_dialog import DeadlineEditorDialog
from app.models import Deadline, Note
from app.notes_view import NotesView
from app.subtask_dialog import SubtaskDialog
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

    def value(self, key: str, default=None, type=None):
        value = self._values.get(key, default)
        if type is bool and value is not None:
            return bool(value)
        return value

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


class _FakeTray:
    def __init__(self) -> None:
        self.hidden = False
        self.messages: list[tuple] = []

    def isVisible(self) -> bool:  # noqa: N802 - Qt naming
        return True

    def hide(self) -> None:  # noqa: N802 - Qt naming
        self.hidden = True

    def showMessage(self, *args) -> None:  # noqa: N802 - Qt naming
        self.messages.append(args)


class _FakeApplication:
    quit_called = False

    @classmethod
    def instance(cls):
        return cls

    @classmethod
    def quit(cls) -> None:
        cls.quit_called = True


def _make_window(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(main_window_module, "QSettings", _MemorySettings)
    db = Database(tmp_path / "window.db")
    window = main_window_module.MainWindow(db)
    tray = _FakeTray()
    window.tray = tray
    window.show()
    return window, tray, db


def test_closing_window_hides_to_tray(qapp, tmp_path: Path, monkeypatch) -> None:
    window, tray, db = _make_window(tmp_path, monkeypatch)

    # Closing the window keeps the app alive in the notification area.
    assert window.close() is False
    assert not window.isVisible()
    assert not tray.hidden
    assert window._force_quit is False
    db.close()


def test_tray_quit_exits_completely(qapp, tmp_path: Path, monkeypatch) -> None:
    window, tray, db = _make_window(tmp_path, monkeypatch)
    window.close()  # hide to tray first, like the user did
    assert not window.isVisible()

    _FakeApplication.quit_called = False
    monkeypatch.setattr(main_window_module, "QApplication", _FakeApplication)
    window._quit_app()

    assert tray.hidden
    assert _FakeApplication.quit_called
    assert window._force_quit is True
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


def test_editor_dialog_subtask_removal_and_time_presets(qapp) -> None:
    dialog = DeadlineEditorDialog(DARK)
    preset_texts = [button.text() for button in dialog.findChildren(QPushButton)]
    assert "Today" not in preset_texts
    assert "Tomorrow" not in preset_texts
    assert "+3 days" not in preset_texts
    assert "Next Mon" not in preset_texts
    assert "12:00 AM" in preset_texts

    dialog.subtask_input.setText("Draft")
    dialog._add_subtask()
    dialog.subtask_input.setText("Review")
    dialog._add_subtask()
    assert dialog.subtasks_list.count() == 2

    dialog.subtasks_list.item(0).setSelected(True)
    assert dialog.remove_sub_button.isEnabled()
    dialog._remove_selected_subtasks()
    assert dialog.subtasks_list.count() == 1
    assert dialog.subtasks_list.item(0).text() == "Review"

    dialog._apply_time_preset(0, 0)
    assert dialog.time_edit.time().hour() == 0
    assert dialog.time_edit.time().minute() == 0


def test_linked_note_button_opens_the_note(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(main_window_module, "QSettings", _MemorySettings)
    db = Database(tmp_path / "linked-note.db")
    now = datetime(2026, 6, 1, 12, 0)
    note = db.add_note(
        Note(title="Research notes", body="Sources", created_at=now, updated_at=now)
    )
    db.add(
        Deadline(
            id=None,
            title="Write essay",
            due_at=now + timedelta(days=1),
            created_at=now,
            linked_note_id=note.id,
        )
    )

    window = main_window_module.MainWindow(db)
    try:
        window._initial_refresh()
        assert len(window._active_cards) == 1
        card = window._active_cards[0]
        assert card.note_button is not None

        card.note_button.click()

        assert window.stack.currentIndex() == 2
        assert window.notes is not None
        assert window.notes.current_note is not None
        assert window.notes.current_note.id == note.id
    finally:
        window._force_quit = True
        window.close()
        db.close()


def test_subtask_dialog_reports_checked_items(qapp) -> None:
    now = datetime(2026, 6, 1, 12, 0)
    deadline = Deadline(
        title="Essay",
        due_at=now + timedelta(days=1),
        created_at=now,
        subtasks=[
            {"title": "Draft", "done": False},
            {"title": "Revise", "done": True},
        ],
    )
    dialog = SubtaskDialog(deadline, DARK)
    assert dialog.progress_label.text() == "1 of 2 complete"

    dialog.list.item(0).setCheckState(Qt.CheckState.Checked)

    assert dialog.subtasks() == [
        {"title": "Draft", "done": True},
        {"title": "Revise", "done": True},
    ]
    assert dialog.progress_label.text() == "2 of 2 complete"


def test_subtask_button_saves_completion(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    class FakeSubtaskDialog:
        def __init__(self, deadline, theme, parent=None) -> None:
            self.deadline = deadline

        def exec(self) -> int:
            return 1

        def subtasks(self):
            return [{"title": "Draft", "done": True}]

    monkeypatch.setattr(
        subtask_dialog_module, "SubtaskDialog", FakeSubtaskDialog
    )
    monkeypatch.setattr(main_window_module, "QSettings", _MemorySettings)
    db = Database(tmp_path / "subtasks.db")
    now = datetime(2026, 6, 1, 12, 0)
    db.add(
        Deadline(
            id=None,
            title="Write essay",
            due_at=now + timedelta(days=1),
            created_at=now,
            subtasks=[{"title": "Draft", "done": False}],
        )
    )

    window = main_window_module.MainWindow(db)
    try:
        window._initial_refresh()
        card = window._active_cards[0]
        assert card.subtasks_button is not None

        card.subtasks_button.click()

        stored = db.all_deadlines()[0]
        assert stored.subtasks == [{"title": "Draft", "done": True}]
    finally:
        window._force_quit = True
        window.close()
        db.close()


def test_calendar_and_notes_filtering(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "ui.db")
    # Run from midday so the entries below stay on the same calendar day even
    # when the test suite is executed near midnight.
    now = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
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
