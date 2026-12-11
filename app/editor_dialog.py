"""Add / edit deadline dialog."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Optional

from PyQt6.QtCore import QDate, QPoint, QSize, QTime, Qt
from PyQt6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QCalendarWidget,
    QComboBox,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from . import asset_path
from .models import CATEGORIES, PRIORITIES, RECURRENCES, Deadline, Note
from .theme import Theme


def dot_icon(color: str, size: int = 12) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(2, 2, size - 4, size - 4)
    painter.end()
    return QIcon(pixmap)


def field_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("FieldLabel")
    return label


class DateField(QWidget):
    """Date input with a dedicated calendar popup button."""

    def __init__(self, theme: Theme, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.theme = theme
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.edit = QDateEdit()
        self.edit.setCalendarPopup(False)
        self.edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.edit.setDisplayFormat("ddd, MMM d, yyyy")
        self.edit.setDate(QDate.currentDate())
        self.edit.setMinimumDate(QDate(2000, 1, 1))
        self.edit.setMaximumDate(QDate(2100, 12, 31))
        layout.addWidget(self.edit, 1)

        self.button = QPushButton()
        self.button.setObjectName("DateButton")
        self.button.setFixedSize(38, 38)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setToolTip("Pick a date from the calendar")
        icon_name = (
            "calendar_dark_theme.png" if theme.is_dark else "calendar_light_theme.png"
        )
        self.button.setIcon(QIcon(str(asset_path(icon_name))))
        self.button.setIconSize(QSize(17, 17))
        self.button.clicked.connect(self._open_picker)
        layout.addWidget(self.button)

    def date(self) -> QDate:
        return self.edit.date()

    def setDate(self, value: QDate) -> None:
        self.edit.setDate(value)

    def _open_picker(self) -> None:
        popup = QDialog(self, Qt.WindowType.Popup)
        popup.setObjectName("CalendarPopup")
        layout = QVBoxLayout(popup)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(0)

        calendar = QCalendarWidget()
        calendar.setGridVisible(False)
        calendar.setNavigationBarVisible(True)
        calendar.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )
        calendar.setHorizontalHeaderFormat(
            QCalendarWidget.HorizontalHeaderFormat.ShortDayNames
        )
        calendar.setSelectedDate(self.edit.date())
        layout.addWidget(calendar)

        def choose(value: QDate) -> None:
            self.edit.setDate(value)
            popup.accept()

        calendar.clicked.connect(choose)
        popup.adjustSize()

        global_pos = self.button.mapToGlobal(
            QPoint(self.button.width() - popup.width(), self.button.height() + 6)
        )
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            x = min(
                max(global_pos.x(), available.left() + 8),
                available.right() - popup.width() - 8,
            )
            y = min(
                max(global_pos.y(), available.top() + 8),
                available.bottom() - popup.height() - 8,
            )
            popup.move(x, y)
        else:
            popup.move(global_pos)
        popup.exec()


class DeadlineEditorDialog(QDialog):
    """Modal form used for both creating and editing deadlines."""

    def __init__(
        self,
        theme: Theme,
        deadline: Optional[Deadline] = None,
        default_date: Optional[date] = None,
        notes: Optional[list[Note]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.existing = deadline
        self._notes = notes or []
        self._result: Optional[Deadline] = None

        self.setWindowTitle("Edit deadline" if deadline else "New deadline")
        self.setModal(True)
        self.setMinimumWidth(580)

        self._build()
        self._populate(default_date)
        self._wire()
        self._on_all_day(self.all_day.isChecked())
        self._update_warning()
        self.title_edit.setFocus()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(14)

        header = QVBoxLayout()
        header.setSpacing(3)
        title = QLabel("Edit deadline" if self.existing else "New deadline")
        title.setObjectName("DialogTitle")
        subtitle = QLabel(
            "Update the details — the timeline will reorder itself."
            if self.existing
            else "It will show up on the timeline and calendar right away."
        )
        subtitle.setObjectName("DialogSubtitle")
        header.addWidget(title)
        header.addWidget(subtitle)
        root.addLayout(header)

        root.addWidget(field_label("TITLE"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("e.g. History essay, Physics test, Team stand-up")
        self.title_edit.setClearButtonEnabled(True)
        root.addWidget(self.title_edit)

        self.title_error = QLabel("Please enter a title.")
        self.title_error.setObjectName("ErrorText")
        self.title_error.setVisible(False)
        root.addWidget(self.title_error)

        selection_row = QHBoxLayout()
        selection_row.setSpacing(14)

        category_col = QVBoxLayout()
        category_col.setSpacing(5)
        category_col.addWidget(field_label("CATEGORY"))
        self.category_combo = QComboBox()
        for name, color in CATEGORIES.items():
            self.category_combo.addItem(dot_icon(color), name)
        category_col.addWidget(self.category_combo)
        selection_row.addLayout(category_col, 1)

        priority_col = QVBoxLayout()
        priority_col.setSpacing(5)
        priority_col.addWidget(field_label("PRIORITY"))
        self.priority_combo = QComboBox()
        for name in PRIORITIES:
            self.priority_combo.addItem(name)
        priority_col.addWidget(self.priority_combo)
        selection_row.addLayout(priority_col, 1)

        recur_col = QVBoxLayout()
        recur_col.setSpacing(5)
        recur_col.addWidget(field_label("REPEAT"))
        self.recurrence_combo = QComboBox()
        for name in RECURRENCES:
            self.recurrence_combo.addItem(name)
        recur_col.addWidget(self.recurrence_combo)
        selection_row.addLayout(recur_col, 1)
        root.addLayout(selection_row)

        due_row = QHBoxLayout()
        due_row.setSpacing(14)

        date_col = QVBoxLayout()
        date_col.setSpacing(5)
        date_col.addWidget(field_label("DUE DATE"))
        self.date_field = DateField(self.theme)
        self.date_edit = self.date_field.edit
        date_col.addWidget(self.date_field)
        due_row.addLayout(date_col, 2)

        time_col = QVBoxLayout()
        time_col.setSpacing(5)
        time_col.addWidget(field_label("TIME"))
        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("h:mm AP")
        self.time_edit.setTime(QTime(17, 0))
        self.time_edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.time_edit.setFixedWidth(112)
        time_col.addWidget(self.time_edit)
        due_row.addLayout(time_col)

        self.all_day = QPushButton("All day")
        self.all_day.setObjectName("Toggle")
        self.all_day.setCheckable(True)
        self.all_day.setCursor(Qt.CursorShape.PointingHandCursor)
        self.all_day.setToolTip("Due at the end of the chosen date")
        due_row.addWidget(self.all_day, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(due_row)

        presets_row = QHBoxLayout()
        presets_row.setSpacing(4)
        for label, hour, minute in (
            ("12:00 AM", 0, 0),
            ("5:00 PM", 17, 0),
            ("11:59 PM", 23, 59),
        ):
            btn = QPushButton(label)
            btn.setObjectName("CardAction")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, h=hour, m=minute: self._apply_time_preset(
                    h, m
                )
            )
            presets_row.addWidget(btn)
        presets_row.addStretch()
        root.addLayout(presets_row)

        self.warning = QLabel()
        self.warning.setObjectName("WarnText")
        self.warning.setWordWrap(True)
        self.warning.setVisible(False)
        root.addWidget(self.warning)

        root.addWidget(field_label("DESCRIPTION (OPTIONAL)"))
        self.description_edit = QPlainTextEdit()
        self.description_edit.setPlaceholderText(
            "Add notes, requirements, or a meeting link\u2026"
        )
        self.description_edit.setFixedHeight(76)
        root.addWidget(self.description_edit)

        sub_row = QHBoxLayout()
        sub_row.setSpacing(6)
        self.subtask_input = QLineEdit()
        self.subtask_input.setPlaceholderText("Add a subtask\u2026")
        self.subtask_input.returnPressed.connect(self._add_subtask)
        sub_row.addWidget(self.subtask_input, 1)
        add_sub = QPushButton("Add")
        add_sub.setObjectName("CardAction")
        add_sub.setCursor(Qt.CursorShape.PointingHandCursor)
        add_sub.clicked.connect(self._add_subtask)
        sub_row.addWidget(add_sub)

        self.remove_sub_button = QPushButton("Remove")
        self.remove_sub_button.setObjectName("CardAction")
        self.remove_sub_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_sub_button.setEnabled(False)
        self.remove_sub_button.setToolTip(
            "Remove the selected subtask (or press Delete)"
        )
        self.remove_sub_button.clicked.connect(self._remove_selected_subtasks)
        sub_row.addWidget(self.remove_sub_button)
        root.addLayout(sub_row)

        self.subtasks_list = QListWidget()
        self.subtasks_list.setFixedHeight(76)
        self.subtasks_list.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.subtasks_list.itemSelectionChanged.connect(
            self._update_remove_sub_button
        )
        self.subtasks_list.setToolTip(
            "Select a subtask and click Remove, or press Delete"
        )
        root.addWidget(self.subtasks_list)

        delete_shortcut = QShortcut(
            QKeySequence(QKeySequence.StandardKey.Delete), self.subtasks_list
        )
        delete_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        delete_shortcut.activated.connect(self._remove_selected_subtasks)
        self._subtask_delete_shortcut = delete_shortcut

        note_row = QHBoxLayout()
        note_row.setSpacing(8)
        note_row.addWidget(field_label("LINKED NOTE"))
        self.note_combo = QComboBox()
        self.note_combo.addItem("None", None)
        for note in self._notes:
            self.note_combo.addItem(note.display_title(), note.id)
        note_row.addWidget(self.note_combo, 1)
        root.addLayout(note_row)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.completed_toggle = QPushButton("Mark completed")
        self.completed_toggle.setObjectName("Toggle")
        self.completed_toggle.setCheckable(True)
        self.completed_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.completed_toggle.toggled.connect(self._on_completed_toggled)
        footer.addWidget(self.completed_toggle)
        footer.addStretch()
        cancel = QPushButton("Cancel")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.save_button = QPushButton(
            "Save changes" if self.existing else "Add deadline"
        )
        self.save_button.setObjectName("Primary")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save)
        footer.addWidget(self.save_button)
        root.addLayout(footer)

        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self._save)
        self._shortcut = shortcut

    # --------------------------------------------------------------- populate
    def _populate(self, default_date: Optional[date]) -> None:
        now = datetime.now()
        if self.existing:
            deadline = self.existing
            self.title_edit.setText(deadline.title)
            self.description_edit.setPlainText(deadline.description)
            index = self.category_combo.findText(deadline.category)
            self.category_combo.setCurrentIndex(max(0, index))
            index = self.priority_combo.findText(deadline.priority)
            self.priority_combo.setCurrentIndex(max(0, index))
            index = self.recurrence_combo.findText(deadline.recurrence)
            self.recurrence_combo.setCurrentIndex(max(0, index))
            self.date_edit.setDate(
                QDate(deadline.due_at.year, deadline.due_at.month, deadline.due_at.day)
            )
            self.time_edit.setTime(
                QTime(deadline.due_at.hour, deadline.due_at.minute)
            )
            self.all_day.setChecked(deadline.all_day)
            self.completed_toggle.setChecked(deadline.completed)
            self._on_completed_toggled(deadline.completed)
            for item in deadline.subtasks:
                self._append_subtask_item(
                    str(item.get("title", "")), bool(item.get("done", False))
                )
            if deadline.linked_note_id is not None:
                idx = self.note_combo.findData(deadline.linked_note_id)
                if idx >= 0:
                    self.note_combo.setCurrentIndex(idx)
            return

        target = default_date or now.date()
        # If no explicit date was supplied, tomorrow is a friendlier default.
        if default_date is None:
            target = (now + timedelta(days=1)).date()
            self.all_day.setChecked(False)
        else:
            self.all_day.setChecked(now.hour >= 17 and target == now.date())
        self.time_edit.setEnabled(not self.all_day.isChecked())
        self.date_edit.setDate(QDate(target.year, target.month, target.day))
        self.time_edit.setTime(QTime(17, 0))

    # ------------------------------------------------------------------- wire
    def _wire(self) -> None:
        self.title_edit.textChanged.connect(self._clear_title_error)
        self.date_edit.dateChanged.connect(self._update_warning)
        self.time_edit.timeChanged.connect(self._update_warning)
        self.all_day.toggled.connect(self._on_all_day)
        self.all_day.toggled.connect(self._update_warning)

    def _on_all_day(self, checked: bool) -> None:
        self.time_edit.setEnabled(not checked)
        self.all_day.setText("\u2713 All day" if checked else "All day")

    def _on_completed_toggled(self, checked: bool) -> None:
        self.completed_toggle.setText(
            "\u2713 Completed" if checked else "Mark completed"
        )

    def _apply_time_preset(self, hour: int, minute: int) -> None:
        if self.all_day.isChecked():
            self.all_day.setChecked(False)
        self.time_edit.setTime(QTime(hour, minute))

    def _clear_title_error(self) -> None:
        if self.title_error.isVisible():
            self.title_error.setVisible(False)
            self.title_edit.setStyleSheet("")

    def _candidate_due(self) -> datetime:
        selected = self.date_edit.date().toPyDate()
        if self.all_day.isChecked():
            return datetime.combine(selected, time(23, 59))
        qt_time = self.time_edit.time()
        return datetime.combine(selected, time(qt_time.hour(), qt_time.minute()))

    def _update_warning(self) -> None:
        past = self._candidate_due() < datetime.now()
        self.warning.setVisible(past)
        if past:
            self.warning.setText(
                "This date is already in the past \u2014 it will show as overdue."
            )

    def _add_subtask(self) -> None:
        text = self.subtask_input.text().strip()
        if not text:
            return
        self._append_subtask_item(text, False)
        self.subtask_input.clear()

    def _append_subtask_item(self, title: str, done: bool) -> None:
        item = QListWidgetItem(title)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(
            Qt.CheckState.Checked if done else Qt.CheckState.Unchecked
        )
        self.subtasks_list.addItem(item)

    def _update_remove_sub_button(self) -> None:
        self.remove_sub_button.setEnabled(bool(self.subtasks_list.selectedItems()))

    def _remove_selected_subtasks(self) -> None:
        rows = sorted(
            {
                self.subtasks_list.row(item)
                for item in self.subtasks_list.selectedItems()
            },
            reverse=True,
        )
        for row in rows:
            self.subtasks_list.takeItem(row)
        self._update_remove_sub_button()

    def _collect_subtasks(self) -> list[dict[str, object]]:
        result: list[dict[str, object]] = []
        for i in range(self.subtasks_list.count()):
            item = self.subtasks_list.item(i)
            result.append(
                {
                    "title": item.text(),
                    "done": item.checkState() == Qt.CheckState.Checked,
                }
            )
        return result

    # ------------------------------------------------------------------- save
    def _save(self) -> None:
        title = self.title_edit.text().strip()
        if not title:
            self.title_error.setVisible(True)
            self.title_edit.setStyleSheet(
                f"border: 1px solid {self.theme.danger};"
            )
            self.title_edit.setFocus()
            return

        due_at = self._candidate_due()
        existing = self.existing
        completed = self.completed_toggle.isChecked()
        if completed:
            completed_at = (
                existing.completed_at
                if existing and existing.completed and existing.completed_at
                else datetime.now()
            )
        else:
            completed_at = None
        self._result = Deadline(
            id=existing.id if existing else None,
            title=title,
            description=self.description_edit.toPlainText().strip(),
            category=self.category_combo.currentText(),
            priority=self.priority_combo.currentText(),
            due_at=due_at,
            created_at=existing.created_at if existing else datetime.now(),
            completed=completed,
            completed_at=completed_at,
            all_day=self.all_day.isChecked(),
            recurrence=self.recurrence_combo.currentText(),
            subtasks=self._collect_subtasks(),
            linked_note_id=self.note_combo.currentData(),
        )
        self.accept()

    def result_deadline(self) -> Optional[Deadline]:
        return self._result
