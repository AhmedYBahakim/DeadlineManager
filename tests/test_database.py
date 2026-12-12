import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from app.backup import create_rolling_backup
from app.database import Database, default_db_path
from app.models import Deadline, Note


def test_default_db_path_env_override(monkeypatch, tmp_path: Path) -> None:
    custom = tmp_path / "custom.db"
    monkeypatch.setenv("DEADLINE_DB_PATH", str(custom))
    assert default_db_path() == custom


def test_database_pragmas_and_crud(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    assert db.user_version() >= 1
    mode = db.connection.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
    fk = db.connection.execute("PRAGMA foreign_keys").fetchone()[0]
    assert fk == 1

    now = datetime(2026, 6, 1, 12, 0)
    created = db.add(
        Deadline(
            id=None,
            title="Submit report",
            description="PDF format",
            category="Assignment",
            due_at=now + timedelta(days=2),
            created_at=now,
            priority="High",
        )
    )
    assert created.id is not None
    assert len(db.all_deadlines()) == 1

    db.set_completed(created.id, True)
    fetched = db.all_deadlines()[0]
    assert fetched.completed is True
    assert fetched.completed_at is not None

    db.delete(created.id)
    assert db.all_deadlines() == []


def test_rolling_backup_captures_current_rows(tmp_path: Path) -> None:
    db = Database(tmp_path / "backup.db")
    now = datetime(2026, 6, 1, 12, 0)
    db.add(
        Deadline(
            id=None,
            title="Back me up",
            due_at=now + timedelta(days=1),
            created_at=now,
        )
    )

    destination = create_rolling_backup(db.path)
    assert destination is not None
    assert destination.exists()

    snapshot = sqlite3.connect(destination)
    try:
        rows = snapshot.execute("SELECT title FROM deadlines").fetchall()
    finally:
        snapshot.close()
        db.close()
    assert rows == [("Back me up",)]


def test_note_crud_and_ordering(tmp_path: Path) -> None:
    db = Database(tmp_path / "notes.db")
    now = datetime(2026, 6, 1, 12, 0)
    n1 = db.add_note(Note(id=None, title="First", body="A", created_at=now, updated_at=now))
    n2 = db.add_note(Note(id=None, title="Second", body="B", created_at=now, updated_at=now))
    assert [n.title for n in db.all_notes()] == ["First", "Second"]

    n2.pinned = True
    db.update_note(n2)
    assert [n.title for n in db.all_notes()] == ["Second", "First"]

    db.delete_note(n1.id)
    assert [n.title for n in db.all_notes()] == ["Second"]
