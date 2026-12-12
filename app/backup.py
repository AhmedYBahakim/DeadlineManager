"""Backup, export, and import helpers for deadlines."""

from __future__ import annotations

import csv
import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Deadline


def create_rolling_backup(db_path: Path, keep: int = 5) -> Optional[Path]:
    """Copy a consistent snapshot of the database to the backups folder."""
    if not db_path.exists():
        return None
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"deadlines_{stamp}.db"
    try:
        source = sqlite3.connect(str(db_path), timeout=5)
        target = sqlite3.connect(str(dest))
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
    except sqlite3.Error:
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass
        return None
    existing = sorted(backup_dir.glob("deadlines_*.db"))
    for old in existing[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
    return dest


def create_rolling_backup_async(db_path: Path, keep: int = 5) -> None:
    """Create a backup on a daemon thread so startup stays responsive."""
    thread = threading.Thread(
        target=create_rolling_backup,
        args=(db_path, keep),
        name="deadline-manager-backup",
        daemon=True,
    )
    thread.start()


def export_json(deadlines: list[Deadline], path: Path) -> None:
    payload = [
        {
            "title": d.title,
            "description": d.description,
            "category": d.category,
            "priority": d.priority,
            "due_at": d.due_at.isoformat(timespec="seconds"),
            "created_at": d.created_at.isoformat(timespec="seconds"),
            "completed": d.completed,
            "all_day": d.all_day,
            "recurrence": d.recurrence,
            "subtasks": d.subtasks,
        }
        for d in deadlines
    ]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def export_csv(deadlines: list[Deadline], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "title",
                "description",
                "category",
                "priority",
                "due_at",
                "completed",
                "all_day",
                "recurrence",
            ]
        )
        for d in deadlines:
            writer.writerow(
                [
                    d.title,
                    d.description,
                    d.category,
                    d.priority,
                    d.due_at.isoformat(timespec="seconds"),
                    int(d.completed),
                    int(d.all_day),
                    d.recurrence,
                ]
            )


def export_ics(deadlines: list[Deadline], path: Path) -> None:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//DeadlineManager//EN",
    ]
    for d in deadlines:
        dt = d.due_at.strftime("%Y%m%dT%H%M%S")
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:deadline-{d.id or 0}@deadlinemanager",
                f"DTSTART:{dt}",
                f"SUMMARY:{d.title}",
                f"CATEGORIES:{d.category}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


def import_json(path: Path) -> list[Deadline]:
    data = json.loads(path.read_text(encoding="utf-8"))
    result: list[Deadline] = []
    for item in data:
        result.append(
            Deadline(
                id=None,
                title=str(item.get("title", "Untitled")),
                description=str(item.get("description", "")),
                category=str(item.get("category", "Other")),
                priority=str(item.get("priority", "Normal")),
                due_at=datetime.fromisoformat(item["due_at"]),
                created_at=datetime.fromisoformat(
                    item.get("created_at", datetime.now().isoformat(timespec="seconds"))
                ),
                completed=bool(item.get("completed", False)),
                all_day=bool(item.get("all_day", False)),
                recurrence=str(item.get("recurrence", "None")),
                subtasks=list(item.get("subtasks", [])),
            )
        )
    return result


def import_csv(path: Path) -> list[Deadline]:
    result: list[Deadline] = []
    with path.open("r", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            result.append(
                Deadline(
                    id=None,
                    title=row.get("title", "Untitled"),
                    description=row.get("description", ""),
                    category=row.get("category", "Other"),
                    priority=row.get("priority", "Normal"),
                    due_at=datetime.fromisoformat(row["due_at"]),
                    created_at=datetime.now(),
                    completed=bool(int(row.get("completed", "0"))),
                    all_day=bool(int(row.get("all_day", "0"))),
                    recurrence=row.get("recurrence", "None"),
                )
            )
    return result
