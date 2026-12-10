"""Notes tab: a lightweight notebook with a note list and editor."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .database import Database
from .models import Note
from .theme import Theme


class NotesView(QWidget):
    """A simple note list with an editor that saves as you type."""

    def __init__(
        self,
        db: Database,
        theme: Theme,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.theme = theme
        self.current_note: Optional[Note] = None
        self._loading = False
        self._dirty = False

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self._save_now)

        self._build()
        self.reload()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 20)
        root.setSpacing(14)

        sidebar = QFrame()
        sidebar.setObjectName("SidePanel")
        sidebar.setFixedWidth(270)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 12, 14, 12)
        side.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        heading = QLabel("Notes")
        heading.setObjectName("SideDate")
        header.addWidget(heading)
        header.addStretch()
        self.new_button = QPushButton("+ New")
        self.new_button.setObjectName("Primary")
        self.new_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_button.setToolTip("Create a new note")
        self.new_button.clicked.connect(self.new_note)
        header.addWidget(self.new_button)
        side.addLayout(header)

        self.note_list = QListWidget()
        self.note_list.setObjectName("NotesList")
        self.note_list.setSpacing(2)
        self.note_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.note_list.currentItemChanged.connect(self._on_note_selected)
        side.addWidget(self.note_list, 1)
        root.addWidget(sidebar)

        editor = QFrame()
        editor.setObjectName("NoteEditor")
        edit = QVBoxLayout(editor)
        edit.setContentsMargins(18, 14, 18, 12)
        edit.setSpacing(6)

        self.title_edit = QLineEdit()
        self.title_edit.setObjectName("NoteTitle")
        self.title_edit.setPlaceholderText("Note title")
        self.title_edit.textChanged.connect(self._on_editor_changed)
        edit.addWidget(self.title_edit)

        self.body_edit = QPlainTextEdit()
        self.body_edit.setObjectName("NoteBody")
        self.body_edit.setPlaceholderText(
            "Start typing. Everything here is saved automatically."
        )
        self.body_edit.textChanged.connect(self._on_editor_changed)
        edit.addWidget(self.body_edit, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.status_label = QLabel()
        self.status_label.setObjectName("Muted")
        self.status_label.setStyleSheet("font-size: 11px;")
        footer.addWidget(self.status_label)
        footer.addStretch()
        self.delete_button = QPushButton("Delete note")
        self.delete_button.setObjectName("DangerAction")
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.clicked.connect(self._delete_current)
        footer.addWidget(self.delete_button)
        edit.addLayout(footer)

        root.addWidget(editor, 1)

    # ------------------------------------------------------------------ data
    def reload(self) -> None:
        self._flush_save()
        notes = self.db.all_notes()
        current_id = self.current_note.id if self.current_note else None

        self._loading = True
        self.note_list.clear()
        target: Optional[QListWidgetItem] = None
        for note in notes:
            item = QListWidgetItem(note.display_title())
            item.setData(Qt.ItemDataRole.UserRole, note)
            item.setToolTip(note.display_title())
            self.note_list.addItem(item)
            if note.id == current_id:
                target = item
        if target is None and self.note_list.count():
            target = self.note_list.item(0)
        if target is not None:
            self.note_list.setCurrentItem(target)
        self._loading = False

        if target is not None:
            self._load_editor(target.data(Qt.ItemDataRole.UserRole))
        else:
            self._clear_editor()

    def flush(self) -> None:
        """Save pending edits immediately."""
        self._flush_save()

    def new_note(self) -> None:
        self._flush_save()
        now = datetime.now()
        note = Note(created_at=now, updated_at=now)
        self.db.add_note(note)

        item = QListWidgetItem(note.display_title())
        item.setData(Qt.ItemDataRole.UserRole, note)
        item.setToolTip(note.display_title())
        self.note_list.insertItem(0, item)
        self.note_list.setCurrentItem(item)
        self.title_edit.setFocus()

    # --------------------------------------------------------------- editing
    def _on_note_selected(
        self,
        current: Optional[QListWidgetItem],
        previous: Optional[QListWidgetItem],
    ) -> None:
        if self._loading:
            return
        if previous is not None:
            self._flush_save()
        if current is None:
            self._clear_editor()
            return
        note = current.data(Qt.ItemDataRole.UserRole)
        if isinstance(note, Note):
            self._load_editor(note)

    def _load_editor(self, note: Note) -> None:
        self.current_note = note
        self._loading = True
        self.title_edit.setEnabled(True)
        self.body_edit.setEnabled(True)
        self.delete_button.setEnabled(True)
        self.title_edit.setText(note.title)
        self.body_edit.setPlainText(note.body)
        self._loading = False
        self._dirty = False
        self._save_timer.stop()
        self.status_label.setText("Saved")

    def _clear_editor(self) -> None:
        self.current_note = None
        self._loading = True
        self.title_edit.clear()
        self.body_edit.clear()
        self._loading = False
        self._dirty = False
        self._save_timer.stop()
        self.title_edit.setEnabled(False)
        self.body_edit.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.status_label.setText("No notes yet")

    def _on_editor_changed(self) -> None:
        if self._loading or self.current_note is None:
            return
        self._dirty = True
        self.status_label.setText("Editing\u2026")
        self._save_timer.start()
        item = self.note_list.currentItem()
        if item is not None:
            item.setText(self.title_edit.text().strip() or "Untitled note")

    def _flush_save(self) -> None:
        self._save_timer.stop()
        self._save_now()

    def _save_now(self) -> None:
        if self.current_note is None or not self._dirty:
            return
        self.current_note.title = self.title_edit.text()
        self.current_note.body = self.body_edit.toPlainText()
        self.current_note.updated_at = datetime.now()
        self.db.update_note(self.current_note)
        self._dirty = False
        self.status_label.setText("Saved")
        item = self.note_list.currentItem()
        if item is not None:
            item.setText(self.current_note.display_title())

    def _delete_current(self) -> None:
        note = self.current_note
        if note is None or note.id is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete note",
            f"Delete \u201c{note.display_title()}\u201d?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self._save_timer.stop()
        self._dirty = False
        self.db.delete_note(note.id)

        row = self.note_list.currentRow()
        self._loading = True
        self.note_list.takeItem(row)
        if self.note_list.count():
            self.note_list.setCurrentRow(min(row, self.note_list.count() - 1))
            target = self.note_list.currentItem()
        else:
            target = None
        self._loading = False

        if target is not None:
            next_note = target.data(Qt.ItemDataRole.UserRole)
            if isinstance(next_note, Note):
                self._load_editor(next_note)
        else:
            self._clear_editor()
