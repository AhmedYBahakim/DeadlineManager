"""Notes tab: a lightweight notebook with a note list and editor."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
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
        self._search_query: str = ""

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
        sidebar.setMinimumWidth(190)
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
        self.note_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.note_list.model().rowsMoved.connect(self._on_rows_moved)
        self.note_list.currentItemChanged.connect(self._on_note_selected)
        side.addWidget(self.note_list, 1)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(sidebar)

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

        self.preview_view = QTextBrowser()
        self.preview_view.setObjectName("NoteBody")
        self.preview_view.setOpenExternalLinks(True)
        self.preview_view.setVisible(False)
        edit.addWidget(self.preview_view, 1)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.status_label = QLabel()
        self.status_label.setObjectName("Muted")
        self.status_label.setStyleSheet("font-size: 11px;")
        footer.addWidget(self.status_label)
        footer.addStretch()

        self.preview_button = QPushButton("Preview")
        self.preview_button.setObjectName("CardAction")
        self.preview_button.setCheckable(True)
        self.preview_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.preview_button.setToolTip("Toggle Markdown preview")
        self.preview_button.toggled.connect(self._toggle_preview)
        footer.addWidget(self.preview_button)

        self.move_up_button = QPushButton("\u2191 Up")
        self.move_up_button.setObjectName("CardAction")
        self.move_up_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.move_up_button.setToolTip("Move this note up within its group")
        self.move_up_button.clicked.connect(lambda: self._move_current(-1))
        footer.addWidget(self.move_up_button)

        self.move_down_button = QPushButton("\u2193 Down")
        self.move_down_button.setObjectName("CardAction")
        self.move_down_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.move_down_button.setToolTip("Move this note down within its group")
        self.move_down_button.clicked.connect(lambda: self._move_current(1))
        footer.addWidget(self.move_down_button)

        self.pin_button = QPushButton("Pin")
        self.pin_button.setObjectName("Toggle")
        self.pin_button.setCheckable(True)
        self.pin_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pin_button.setToolTip("Pin this note to the top")
        self.pin_button.clicked.connect(self._toggle_pin)
        footer.addWidget(self.pin_button)

        self.delete_button = QPushButton("Delete note")
        self.delete_button.setObjectName("DangerAction")
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.clicked.connect(self._delete_current)
        footer.addWidget(self.delete_button)
        edit.addLayout(footer)

        splitter.addWidget(editor)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([270, 650])
        root.addWidget(splitter, 1)

    # ------------------------------------------------------------------ data
    def set_search(self, query: str) -> None:
        cleaned = query.strip().lower()
        if cleaned == self._search_query:
            return
        self._search_query = cleaned
        self.reload()

    def reload(self, select_id: Optional[int] = None) -> None:
        self._flush_save()
        notes = self.db.all_notes()
        if self._search_query:
            q = self._search_query
            notes = [
                n for n in notes
                if q in n.title.lower() or q in n.body.lower()
            ]
        current_id = (
            select_id
            if select_id is not None
            else (self.current_note.id if self.current_note else None)
        )

        self._loading = True
        self.note_list.clear()
        target: Optional[QListWidgetItem] = None
        for note in notes:
            item = QListWidgetItem(
                self._item_text(note.display_title(), note.pinned)
            )
            item.setData(Qt.ItemDataRole.UserRole, note)
            item.setToolTip(
                ("Pinned note  \u00b7  " if note.pinned else "")
                + note.display_title()
            )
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

    def show_note(self, note_id: int) -> bool:
        """Select and display a specific note, ignoring the list filter."""
        self._search_query = ""
        if not any(note.id == note_id for note in self.db.all_notes()):
            return False
        self.reload(select_id=note_id)
        item = self.note_list.currentItem()
        if item is not None:
            self.note_list.scrollToItem(item)
        self.body_edit.setFocus()
        return True

    def flush(self) -> None:
        """Save pending edits immediately."""
        self._flush_save()

    def new_note(self) -> None:
        self._flush_save()
        now = datetime.now()
        note = Note(created_at=now, updated_at=now, position=0)
        self.db.add_note(note)

        notes = self.db.all_notes()
        self._promote_to_group_top(notes, note.id)
        self.db.reorder_notes(notes)

        self.reload(select_id=note.id)
        self.title_edit.setFocus()

    # ------------------------------------------------------------- ordering
    def _item_text(self, title: str, pinned: bool) -> str:
        label = title.strip() or "Untitled note"
        return f"\u2605  {label}" if pinned else label

    def _promote_to_group_top(self, notes: list[Note], note_id: int) -> None:
        """Move a note to the top of the pinned or unpinned block."""
        index = next(
            (i for i, note in enumerate(notes) if note.id == note_id), None
        )
        if index is None:
            return
        note = notes.pop(index)
        target = 0 if note.pinned else sum(1 for n in notes if n.pinned)
        notes.insert(target, note)

    def _toggle_pin(self, checked: bool) -> None:
        if self._loading or self.current_note is None:
            return
        if self.current_note.id is None:
            return
        self._flush_save()
        note = self.current_note
        note.pinned = bool(checked)
        self.db.update_note(note)

        notes = self.db.all_notes()
        self._promote_to_group_top(notes, note.id)
        self.db.reorder_notes(notes)
        self.reload(select_id=note.id)

    def _move_current(self, delta: int) -> None:
        if self.current_note is None or self.current_note.id is None:
            return
        self._flush_save()
        notes = self.db.all_notes()
        index = next(
            (i for i, note in enumerate(notes) if note.id == self.current_note.id),
            None,
        )
        if index is None:
            return
        neighbour = index + delta
        if neighbour < 0 or neighbour >= len(notes):
            return

        current = notes[index]
        other = notes[neighbour]
        if other.pinned != current.pinned:
            return

        notes[index], notes[neighbour] = other, current
        self.db.reorder_notes(notes)
        self.reload(select_id=current.id)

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
        self.title_edit.setText(note.title)
        self.body_edit.setPlainText(note.body)
        self.pin_button.blockSignals(True)
        self.pin_button.setChecked(note.pinned)
        self.pin_button.blockSignals(False)
        self.pin_button.setText("Pinned" if note.pinned else "Pin")
        self.pin_button.setToolTip(
            "Unpin this note" if note.pinned else "Pin this note to the top"
        )
        self._loading = False
        self._dirty = False
        self._search_query: str = ""
        self._save_timer.stop()
        self._update_actions()
        self.status_label.setText("Saved")

    def _clear_editor(self) -> None:
        self.current_note = None
        self._loading = True
        self.title_edit.clear()
        self.body_edit.clear()
        self.pin_button.blockSignals(True)
        self.pin_button.setChecked(False)
        self.pin_button.blockSignals(False)
        self.pin_button.setText("Pin")
        self.pin_button.setToolTip("Pin this note to the top")
        self._loading = False
        self._dirty = False
        self._search_query: str = ""
        self._save_timer.stop()
        self.title_edit.setEnabled(False)
        self.body_edit.setEnabled(False)
        self._update_actions()
        self.status_label.setText("No notes yet")

    def _update_actions(self) -> None:
        enabled = self.current_note is not None
        self.move_up_button.setEnabled(enabled)
        self.move_down_button.setEnabled(enabled)
        self.pin_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)

    def _on_editor_changed(self) -> None:
        if self._loading or self.current_note is None:
            return
        self._dirty = True
        self.status_label.setText("Editing\u2026")
        self._save_timer.start()
        item = self.note_list.currentItem()
        if item is not None:
            item.setText(
                self._item_text(
                    self.title_edit.text(), self.current_note.pinned
                )
            )

    def _toggle_preview(self, checked: bool) -> None:
        if checked:
            self.preview_view.setMarkdown(self.body_edit.toPlainText())
        self.body_edit.setVisible(not checked)
        self.preview_view.setVisible(checked)

    def _on_rows_moved(self) -> None:
        if self._loading:
            return
        for idx in range(self.note_list.count()):
            item = self.note_list.item(idx)
            note = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(note, Note) and note.position != idx:
                note.position = idx
                self.db.update_note(note)

    def _update_note_meta(self, prefix: str = "Saved") -> None:
        if self.current_note is None:
            self.status_label.setText("")
            return
        words = len(self.body_edit.toPlainText().split())
        stamp = self.current_note.updated_at.strftime("%b %d, %H:%M")
        self.status_label.setText(
            f"{prefix}  \u00b7  Updated {stamp}  \u00b7  {words} words"
        )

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
            item.setText(
                self._item_text(
                    self.current_note.display_title(),
                    self.current_note.pinned,
                )
            )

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
        self.db.reorder_notes(self.db.all_notes())
        self.current_note = None
        self.reload()
