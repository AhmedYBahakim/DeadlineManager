"""Month calendar dashboard with deadline chips and a day detail panel."""

from __future__ import annotations

import calendar as calendar_module
import html
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .database import Database
from .models import CATEGORIES, Deadline, deadline_matches, format_clock, format_due
from .theme import Theme, calendar_chip_style


class ChipButton(QPushButton):
    """Calendar chip that elides its label to the available width."""

    def __init__(self, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._full_text = text
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(17)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(20)

    def _update_text(self) -> None:
        available = max(12, self.width() - 12)
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, available
        )
        if elided != self.text():
            self.setText(elided)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._update_text()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._update_text()


class DayCell(QFrame):
    clicked = pyqtSignal(object)
    double_clicked = pyqtSignal(object)

    def __init__(self, day: date, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.day = day
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.day)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.day)
        super().mouseDoubleClickEvent(event)


class SideEntry(QFrame):
    edit_requested = pyqtSignal(object)
    delete_requested = pyqtSignal(object)
    toggle_requested = pyqtSignal(object)

    def __init__(
        self,
        deadline: Deadline,
        theme: Theme,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SideEntry")
        self.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(3)

        top = QHBoxLayout()
        top.setSpacing(7)
        dot = QLabel()
        dot.setFixedSize(8, 8)
        color = CATEGORIES.get(deadline.category, "#7b8794")
        dot.setStyleSheet(f"background: {color}; border-radius: 4px;")
        top.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
        title = QLabel()
        title.setObjectName("SideEntryTitle")
        title.setWordWrap(True)
        if deadline.completed:
            title.setText(f"<s>{html.escape(deadline.title)}</s>")
        else:
            title.setText(deadline.title)
        top.addWidget(title, 1)
        if deadline.completed:
            done = QLabel("Done")
            done.setStyleSheet(
                f"background: {theme.surface}; color: {theme.success}; "
                "border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: 700;"
            )
            top.addWidget(done, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setSpacing(2)
        when = "All day" if deadline.all_day else format_clock(deadline.due_at)
        meta = QLabel(when)
        meta.setObjectName("CardMeta")
        bottom.addWidget(meta)
        bottom.addStretch()
        toggle = QPushButton("Reopen" if deadline.completed else "Done")
        toggle.setObjectName("CardAction")
        toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        toggle.clicked.connect(lambda: self.toggle_requested.emit(deadline))
        bottom.addWidget(toggle)
        edit = QPushButton("Edit")
        edit.setObjectName("CardAction")
        edit.setCursor(Qt.CursorShape.PointingHandCursor)
        edit.clicked.connect(lambda: self.edit_requested.emit(deadline))
        bottom.addWidget(edit)
        delete = QPushButton("Delete")
        delete.setObjectName("DangerAction")
        delete.setCursor(Qt.CursorShape.PointingHandCursor)
        delete.clicked.connect(lambda: self.delete_requested.emit(deadline))
        bottom.addWidget(delete)
        layout.addLayout(bottom)

        self.setToolTip(format_due(deadline))


class CalendarView(QWidget):
    add_requested = pyqtSignal(object)
    edit_requested = pyqtSignal(object)
    delete_requested = pyqtSignal(object)
    toggle_requested = pyqtSignal(object)

    def __init__(
        self,
        db: Database,
        theme: Theme,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.theme = theme
        today = date.today()
        self._year = today.year
        self._month = today.month
        self._selected = today
        self._by_day: dict[date, list[Deadline]] = defaultdict(list)
        self._cells: dict[date, DayCell] = {}
        self._search_query: str = ""
        self._category_filter: str = "All categories"
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 20)
        root.setSpacing(14)

        left_host = QWidget()
        left = QVBoxLayout(left_host)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.month_label = QLabel()
        self.month_label.setObjectName("MonthLabel")
        header.addWidget(self.month_label)
        header.addStretch()

        today_button = QPushButton("Today")
        today_button.setObjectName("NavButton")
        today_button.setCursor(Qt.CursorShape.PointingHandCursor)
        today_button.clicked.connect(self.go_today)
        header.addWidget(today_button)

        prev_button = QPushButton("\u2039")
        prev_button.setObjectName("NavButton")
        prev_button.setFixedWidth(34)
        prev_button.setCursor(Qt.CursorShape.PointingHandCursor)
        prev_button.setToolTip("Previous month")
        prev_button.clicked.connect(lambda: self._shift_month(-1))
        header.addWidget(prev_button)

        next_button = QPushButton("\u203a")
        next_button.setObjectName("NavButton")
        next_button.setFixedWidth(34)
        next_button.setCursor(Qt.CursorShape.PointingHandCursor)
        next_button.setToolTip("Next month")
        next_button.clicked.connect(lambda: self._shift_month(1))
        header.addWidget(next_button)
        left.addLayout(header)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(6)
        self.grid.setContentsMargins(0, 0, 0, 0)
        for column in range(7):
            self.grid.setColumnStretch(column, 1)
        for row in range(1, 7):
            self.grid.setRowStretch(row, 1)

        self.grid_scroll = QScrollArea()
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.grid_scroll.setWidget(self.grid_host)
        left.addWidget(self.grid_scroll, 1)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(left_host)

        self.side_panel = QFrame()
        self.side_panel.setObjectName("SidePanel")
        self.side_panel.setMinimumWidth(220)
        side = QVBoxLayout(self.side_panel)
        side.setContentsMargins(16, 14, 16, 14)
        side.setSpacing(8)

        side_header = QHBoxLayout()
        side_header.setSpacing(8)
        date_box = QVBoxLayout()
        date_box.setSpacing(1)
        self.side_day = QLabel()
        self.side_day.setObjectName("SideDate")
        self.side_date = QLabel()
        self.side_date.setObjectName("Muted")
        date_box.addWidget(self.side_day)
        date_box.addWidget(self.side_date)
        side_header.addLayout(date_box, 1)

        add_button = QPushButton("+ Add")
        add_button.setObjectName("Primary")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.setToolTip("Add a deadline for the selected day")
        add_button.clicked.connect(lambda: self.add_requested.emit(self._selected))
        side_header.addWidget(add_button, 0, Qt.AlignmentFlag.AlignTop)
        side.addLayout(side_header)

        self.side_count = QLabel()
        self.side_count.setObjectName("Muted")
        side.addWidget(self.side_count)

        self.entries_host = QWidget()
        self.entries_layout = QVBoxLayout(self.entries_host)
        self.entries_layout.setContentsMargins(0, 0, 0, 0)
        self.entries_layout.setSpacing(8)
        self.entries_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.entries_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self.entries_host)
        side.addWidget(scroll, 1)
        splitter.addWidget(self.side_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([640, 320])
        root.addWidget(splitter, 1)

    # ------------------------------------------------------------------ data
    def reload(self, items: Optional[list[Deadline]] = None) -> None:
        today = date.today()
        if self._selected.year != self._year or self._selected.month != self._month:
            self._selected = today if (today.year, today.month) == (
                self._year,
                self._month,
            ) else date(self._year, self._month, 1)

        self._by_day = defaultdict(list)
        for deadline in items if items is not None else self.db.all_deadlines():
            if not deadline_matches(
                deadline, self._search_query, self._category_filter
            ):
                continue
            self._by_day[deadline.due_at.date()].append(deadline)

        self.month_label.setText(
            date(self._year, self._month, 1).strftime("%B %Y")
        )
        self._rebuild_grid(today)
        self._rebuild_side_panel()

    def set_filters(self, query: str, category: str) -> None:
        if query == self._search_query and category == self._category_filter:
            return
        self._search_query = query
        self._category_filter = category
        self.reload()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.reload()

    def selected_date(self) -> date:
        return self._selected

    # --------------------------------------------------------------- calendar
    def _rebuild_grid(self, today: date) -> None:
        self._cells.clear()
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for column, name in enumerate(weekdays):
            label = QLabel(name)
            label.setObjectName("WeekdayLabel")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(label, 0, column)

        weeks = calendar_module.Calendar(firstweekday=0).monthdatescalendar(
            self._year, self._month
        )
        while len(weeks) < 6:
            cursor = weeks[-1][-1] + timedelta(days=1)
            weeks.append([cursor + timedelta(days=offset) for offset in range(7)])

        for row, week in enumerate(weeks, start=1):
            for column, day in enumerate(week):
                cell = self._build_day_cell(day, today)
                self._cells[day] = cell
                self.grid.addWidget(cell, row, column)

    def _build_day_cell(self, day: date, today: date) -> DayCell:
        outside = day.month != self._month or day.year != self._year
        cell = DayCell(day)
        cell.setObjectName("DayCell")
        cell.setProperty("outside", outside)
        cell.setProperty("selected", day == self._selected)
        cell.setProperty("today", day == today)
        cell.setMinimumHeight(76)
        cell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        cell.clicked.connect(self._on_day_clicked)
        cell.double_clicked.connect(self._on_day_double_clicked)

        layout = QVBoxLayout(cell)
        layout.setContentsMargins(6, 4, 6, 5)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(0)
        number = QLabel(str(day.day))
        number.setObjectName("DayNum")
        number.setProperty("today", day == today)
        number.setProperty("outside", outside)
        number.setFixedSize(22, 20)
        number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(number)
        top.addStretch()
        layout.addLayout(top)

        if not outside:
            items = self._by_day.get(day, [])
            for deadline in items[:3]:
                prefix = "\u2713 " if deadline.completed else ""
                chip = ChipButton(f"{prefix}{deadline.title}")
                chip.setObjectName("CalendarChip")
                chip.setStyleSheet(
                    calendar_chip_style(
                        self.theme,
                        "Other" if deadline.completed else deadline.category,
                    )
                )
                tooltip = f"{deadline.title}\n{format_due(deadline)}"
                if deadline.completed:
                    tooltip += "\nCompleted"
                chip.setToolTip(tooltip)
                chip.clicked.connect(
                    lambda checked=False, d=deadline: self._open_from_chip(d)
                )
                layout.addWidget(chip)
            if len(items) > 3:
                more = QPushButton(f"+{len(items) - 3} more")
                more.setObjectName("MoreLabel")
                more.setFlat(True)
                more.setCursor(Qt.CursorShape.PointingHandCursor)
                more.setStyleSheet("text-align: left; border: none; padding: 0px;")
                more.setToolTip(
                    f"Show all {len(items)} items for {day.strftime('%b %d')}"
                )
                more.clicked.connect(
                    lambda checked=False, d=day: self._on_day_clicked(d)
                )
                layout.addWidget(more)
        layout.addStretch()
        return cell

    # ------------------------------------------------------------------ side
    def _rebuild_side_panel(self) -> None:
        self.side_day.setText(self._selected.strftime("%A"))
        self.side_date.setText(self._selected.strftime("%B %d, %Y"))

        while self.entries_layout.count():
            item = self.entries_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

        entries = self._by_day.get(self._selected, [])
        self.side_count.setText(
            "Nothing scheduled" if not entries else (
                "1 deadline" if len(entries) == 1 else f"{len(entries)} deadlines"
            )
        )

        if not entries:
            empty = QLabel("Nothing due this day. Enjoy the breathing room.")
            empty.setObjectName("Muted")
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.entries_layout.addSpacing(20)
            self.entries_layout.addWidget(empty)
        else:
            for deadline in entries:
                entry = SideEntry(deadline, self.theme)
                entry.edit_requested.connect(self.edit_requested.emit)
                entry.delete_requested.connect(self.delete_requested.emit)
                entry.toggle_requested.connect(self.toggle_requested.emit)
                self.entries_layout.addWidget(entry)
        self.entries_layout.addStretch()

    # --------------------------------------------------------------- actions
    def _open_from_chip(self, deadline: Deadline) -> None:
        self._selected = deadline.due_at.date()
        self.edit_requested.emit(deadline)

    def _on_day_clicked(self, day: date) -> None:
        if day.month != self._month or day.year != self._year:
            self._year = day.year
            self._month = day.month
            self._selected = day
            self.reload()
            return
        if day == self._selected:
            return
        prev = self._selected
        self._selected = day
        for target_day, is_selected in ((prev, False), (day, True)):
            cell = self._cells.get(target_day)
            if cell is not None:
                cell.setProperty("selected", is_selected)
                cell.style().unpolish(cell)
                cell.style().polish(cell)
        self._rebuild_side_panel()

    def _on_day_double_clicked(self, day: date) -> None:
        if day.month != self._month or day.year != self._year:
            self._year = day.year
            self._month = day.month
        self._selected = day
        self.reload()
        self.add_requested.emit(day)

    def _shift_month(self, delta: int) -> None:
        month = self._month + delta
        year = self._year
        while month < 1:
            month += 12
            year -= 1
        while month > 12:
            month -= 12
            year += 1
        self._year, self._month = year, month
        today = date.today()
        if (today.year, today.month) == (year, month):
            self._selected = today
        else:
            self._selected = date(year, month, 1)
        self.reload()

    def go_today(self) -> None:
        today = date.today()
        self._year, self._month = today.year, today.month
        self._selected = today
        self.reload()
