"""SQLite persistence for deadlines."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Deadline, Note

_SCHEMA = """
CREATE TABLE IF NOT EXISTS deadlines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Other',
    due_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Normal',
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    all_day INTEGER NOT NULL DEFAULT 0,
    recurrence TEXT NOT NULL DEFAULT 'None',
    subtasks TEXT NOT NULL DEFAULT '[]',
    linked_note_id INTEGER REFERENCES notes(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0,
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS notifications_sent (
    deadline_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    PRIMARY KEY (deadline_id, kind),
    FOREIGN KEY (deadline_id) REFERENCES deadlines(id) ON DELETE CASCADE
);
"""

_MIGRATIONS = {
    "description": "ALTER TABLE deadlines ADD COLUMN description TEXT NOT NULL DEFAULT ''",
    "category": "ALTER TABLE deadlines ADD COLUMN category TEXT NOT NULL DEFAULT 'Other'",
    "priority": "ALTER TABLE deadlines ADD COLUMN priority TEXT NOT NULL DEFAULT 'Normal'",
    "completed": "ALTER TABLE deadlines ADD COLUMN completed INTEGER NOT NULL DEFAULT 0",
    "completed_at": "ALTER TABLE deadlines ADD COLUMN completed_at TEXT",
    "all_day": "ALTER TABLE deadlines ADD COLUMN all_day INTEGER NOT NULL DEFAULT 0",
    "recurrence": "ALTER TABLE deadlines ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'None'",
    "subtasks": "ALTER TABLE deadlines ADD COLUMN subtasks TEXT NOT NULL DEFAULT '[]'",
    "linked_note_id": "ALTER TABLE deadlines ADD COLUMN linked_note_id INTEGER",
}

_NOTE_MIGRATIONS = {
    "pinned": "ALTER TABLE notes ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0",
    "position": "ALTER TABLE notes ADD COLUMN position INTEGER NOT NULL DEFAULT 0",
}


def default_db_path() -> Path:
    """Location of the database, overridable for tests."""
    override = os.environ.get("DEADLINE_DB_PATH")
    if override:
        return Path(override)
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    return root / "DeadlineManager" / "deadlines.db"


def _parse(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _row_to_deadline(row: sqlite3.Row) -> Deadline:
    return Deadline(
        id=row["id"],
        title=row["title"],
        description=row["description"] or "",
        category=row["category"] or "Other",
        due_at=_parse(row["due_at"]) or datetime.now(),
        created_at=_parse(row["created_at"]) or datetime.now(),
        priority=row["priority"] or "Normal",
        completed=bool(row["completed"]),
        completed_at=_parse(row["completed_at"]),
        all_day=bool(row["all_day"]),
        recurrence=row["recurrence"] if "recurrence" in row.keys() and row["recurrence"] else "None",
        subtasks=json.loads(row["subtasks"]) if "subtasks" in row.keys() and row["subtasks"] else [],
        linked_note_id=row["linked_note_id"] if "linked_note_id" in row.keys() else None,
    )


def _row_to_note(row: sqlite3.Row) -> Note:
    return Note(
        id=row["id"],
        title=row["title"] or "",
        body=row["body"] or "",
        created_at=_parse(row["created_at"]) or datetime.now(),
        updated_at=_parse(row["updated_at"]) or datetime.now(),
        pinned=bool(row["pinned"]),
        position=int(row["position"]),
    )


class Database:
    """Small wrapper around the local SQLite database."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path))
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    def user_version(self) -> int:
        return int(self.connection.execute("PRAGMA user_version").fetchone()[0])

    def has_notified(self, deadline_id: int, kind: str) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM notifications_sent WHERE deadline_id = ? AND kind = ?",
            (deadline_id, kind),
        ).fetchone()
        return row is not None

    def mark_notified(self, deadline_id: int, kind: str) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT OR IGNORE INTO notifications_sent (deadline_id, kind, sent_at) VALUES (?, ?, ?)",
                (deadline_id, kind, datetime.now().isoformat(timespec="seconds")),
            )

    def _migrate(self) -> None:
        with self.connection:
            self.connection.executescript(_SCHEMA)
            columns = {
                row["name"]
                for row in self.connection.execute("PRAGMA table_info(deadlines)")
            }
            for name, statement in _MIGRATIONS.items():
                if name not in columns:
                    self.connection.execute(statement)

            note_columns = {
                row["name"]
                for row in self.connection.execute("PRAGMA table_info(notes)")
            }
            position_added = False
            for name, statement in _NOTE_MIGRATIONS.items():
                if name not in note_columns:
                    self.connection.execute(statement)
                    if name == "position":
                        position_added = True
            if position_added:
                # Seed stable initial ordering for notes created before the
                # position column existed.
                self.connection.execute("UPDATE notes SET position = id")

            if self.user_version() < 1:
                self.connection.execute("PRAGMA user_version = 1")

    def all_deadlines(self) -> list[Deadline]:
        rows = self.connection.execute(
            "SELECT * FROM deadlines ORDER BY due_at ASC, id ASC"
        ).fetchall()
        return [_row_to_deadline(row) for row in rows]

    def add(self, deadline: Deadline) -> Deadline:
        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO deadlines
                    (title, description, category, due_at, created_at,
                     priority, completed, completed_at, all_day, recurrence,
                     subtasks, linked_note_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    deadline.title,
                    deadline.description,
                    deadline.category,
                    deadline.due_at.isoformat(timespec="seconds"),
                    deadline.created_at.isoformat(timespec="seconds"),
                    deadline.priority,
                    int(deadline.completed),
                    deadline.completed_at.isoformat(timespec="seconds")
                    if deadline.completed_at
                    else None,
                    int(deadline.all_day),
                    deadline.recurrence,
                    json.dumps(deadline.subtasks),
                    deadline.linked_note_id,
                ),
            )
        deadline.id = int(cursor.lastrowid or 0)
        return deadline

    def update(self, deadline: Deadline) -> None:
        if deadline.id is None:
            raise ValueError("Cannot update a deadline without an id")
        with self.connection:
            self.connection.execute(
                """
                UPDATE deadlines SET
                    title = ?, description = ?, category = ?, due_at = ?,
                    created_at = ?, priority = ?, completed = ?,
                    completed_at = ?, all_day = ?, recurrence = ?,
                    subtasks = ?, linked_note_id = ?
                WHERE id = ?
                """,
                (
                    deadline.title,
                    deadline.description,
                    deadline.category,
                    deadline.due_at.isoformat(timespec="seconds"),
                    deadline.created_at.isoformat(timespec="seconds"),
                    deadline.priority,
                    int(deadline.completed),
                    deadline.completed_at.isoformat(timespec="seconds")
                    if deadline.completed_at
                    else None,
                    int(deadline.all_day),
                    deadline.recurrence,
                    json.dumps(deadline.subtasks),
                    deadline.linked_note_id,
                    deadline.id,
                ),
            )

    def delete(self, deadline_id: int) -> None:
        with self.connection:
            self.connection.execute("DELETE FROM deadlines WHERE id = ?", (deadline_id,))

    def set_completed(self, deadline_id: int, completed: bool) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE deadlines SET completed = ?, completed_at = ? WHERE id = ?",
                (
                    int(completed),
                    datetime.now().isoformat(timespec="seconds") if completed else None,
                    deadline_id,
                ),
            )

    def all_notes(self) -> list[Note]:
        rows = self.connection.execute(
            "SELECT * FROM notes ORDER BY pinned DESC, position ASC, id ASC"
        ).fetchall()
        return [_row_to_note(row) for row in rows]

    def add_note(self, note: Note) -> Note:
        with self.connection:
            cursor = self.connection.execute(
                """
                INSERT INTO notes
                    (title, body, created_at, updated_at, pinned, position)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    note.title,
                    note.body,
                    note.created_at.isoformat(timespec="seconds"),
                    note.updated_at.isoformat(timespec="seconds"),
                    int(note.pinned),
                    int(note.position),
                ),
            )
        note.id = int(cursor.lastrowid or 0)
        return note

    def update_note(self, note: Note) -> None:
        if note.id is None:
            raise ValueError("Cannot update a note without an id")
        with self.connection:
            self.connection.execute(
                """
                UPDATE notes
                SET title = ?, body = ?, updated_at = ?, pinned = ?
                WHERE id = ?
                """,
                (
                    note.title,
                    note.body,
                    note.updated_at.isoformat(timespec="seconds"),
                    int(note.pinned),
                    note.id,
                ),
            )

    def reorder_notes(self, notes: list[Note]) -> None:
        """Persist a new display order by rewriting every note's position."""
        with self.connection:
            self.connection.executemany(
                "UPDATE notes SET position = ? WHERE id = ?",
                [
                    (index, note.id)
                    for index, note in enumerate(notes)
                    if note.id is not None
                ],
            )

    def delete_note(self, note_id: int) -> None:
        with self.connection:
            self.connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))

    def close(self) -> None:
        self.connection.close()
