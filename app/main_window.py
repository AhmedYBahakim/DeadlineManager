"""Main application window: header, dashboards and settings wiring."""

from __future__ import annotations

import textwrap
from datetime import date, datetime
from typing import TYPE_CHECKING, Callable, Optional

from PyQt6.QtCore import QEvent, QSettings, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, asset_path, autostart
from .database import Database
from .deadline_card import DeadlineCard, deadline_palette
from .models import (
    CATEGORIES,
    GROUP_ORDER,
    Deadline,
    apply_custom_categories,
    deadline_matches,
    group_for,
    next_occurrence,
    progress_scale,
    set_urgency_thresholds,
    sort_key,
)
from .theme import apply_theme, get_theme

if TYPE_CHECKING:
    from .calendar_view import CalendarView
    from .notes_view import NotesView


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        child = item.layout()
        if child is not None:
            clear_layout(child)


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.settings = QSettings()
        self._load_workflow_settings()
        self.theme = get_theme(str(self.settings.value("appearance/theme", "Light")))
        self.default_view = str(
            self.settings.value("general/default_view", "Timeline")
        )
        self.completed_expanded = False
        self._active_cards: list[DeadlineCard] = []
        self._ready = False
        self._last_tick_date = date.today()
        self._force_quit = False
        self.tray: Optional[QSystemTrayIcon] = None

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(640, 480)
        self.resize(1220, 800)

        apply_theme(QApplication.instance(), self.theme)
        self._build()
        self._setup_tray()
        self._restore_geometry()
        QTimer.singleShot(0, self._initial_refresh)
        self._start_timer()
        self._install_shortcuts()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        central = QWidget()
        central.setObjectName("Root")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())
        root.addWidget(self._build_topbar())

        self.stack = QStackedWidget()
        self.timeline_scroll = QScrollArea()
        self.timeline_scroll.setWidgetResizable(True)
        self.timeline_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.timeline_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        timeline_content = QWidget()
        self.timeline_layout = QVBoxLayout(timeline_content)
        self.timeline_layout.setContentsMargins(20, 14, 20, 20)
        self.timeline_layout.setSpacing(6)
        self.timeline_scroll.setWidget(timeline_content)

        self.calendar: Optional[CalendarView] = None
        self.calendar_placeholder = QWidget()
        self.notes: Optional[NotesView] = None
        self.notes_placeholder = QWidget()
        self.stack.addWidget(self.timeline_scroll)
        self.stack.addWidget(self.calendar_placeholder)
        self.stack.addWidget(self.notes_placeholder)
        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        index = {"Timeline": 0, "Calendar": 1, "Notes": 2}.get(
            self.default_view, 0
        )
        self.stack.setCurrentIndex(index)
        self.timeline_button.setChecked(index == 0)
        self.calendar_button.setChecked(index == 1)
        self.notes_button.setChecked(index == 2)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("Header")
        header.setFixedHeight(70)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 0, 16, 0)
        layout.setSpacing(12)

        icon_label = QLabel()
        icon_label.setFixedSize(30, 30)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = QApplication.instance().windowIcon()
        if not icon.isNull():
            icon_label.setPixmap(icon.pixmap(28, 28))
        layout.addWidget(icon_label)

        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        app_title = QLabel(APP_NAME)
        app_title.setObjectName("AppTitle")
        subtitle = QLabel("Keep every deadline in sight")
        subtitle.setObjectName("AppSubtitle")
        title_box.addWidget(app_title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)
        layout.addStretch()

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("Search")
        self.search_edit.setPlaceholderText("Search deadlines")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setFixedWidth(238)
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(150)
        self._filter_timer.timeout.connect(self._on_filters_changed)
        self.search_edit.textChanged.connect(self._filter_timer.start)
        layout.addWidget(self.search_edit)

        self.filter_combo = QComboBox()
        self.filter_combo.addItem("All categories")
        self.filter_combo.addItems(list(CATEGORIES.keys()))
        self.filter_combo.setFixedWidth(150)
        self.filter_combo.currentTextChanged.connect(self._on_filters_changed)
        layout.addWidget(self.filter_combo)

        new_button = QPushButton("+  New deadline")
        new_button.setObjectName("Primary")
        new_button.setCursor(Qt.CursorShape.PointingHandCursor)
        new_button.setToolTip("Create a deadline (Ctrl+N)")
        new_button.clicked.connect(lambda: self._new_deadline())
        layout.addWidget(new_button)

        settings_button = QPushButton()
        settings_button.setObjectName("IconButton")
        settings_button.setFixedSize(36, 36)
        settings_button.setIconSize(QSize(18, 18))
        settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_button.setToolTip("Settings (Ctrl+,)")
        settings_button.clicked.connect(self._open_settings)
        self.settings_button = settings_button
        self._update_settings_icon()
        layout.addWidget(settings_button)
        return header

    def _update_settings_icon(self) -> None:
        name = (
            "settings_dark_theme.png"
            if self.theme.is_dark
            else "settings_light_theme.png"
        )
        self.settings_button.setIcon(QIcon(str(asset_path(name))))

    def _build_topbar(self) -> QWidget:
        topbar = QWidget()
        topbar.setObjectName("Page")
        layout = QHBoxLayout(topbar)
        layout.setContentsMargins(20, 13, 20, 0)
        layout.setSpacing(12)

        segment_box = QFrame()
        segment_box.setObjectName("SegmentBox")
        segment_layout = QHBoxLayout(segment_box)
        segment_layout.setContentsMargins(3, 3, 3, 3)
        segment_layout.setSpacing(2)

        self.timeline_button = QPushButton("Timeline")
        self.timeline_button.setObjectName("Segment")
        self.timeline_button.setCheckable(True)
        self.timeline_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.timeline_button.setToolTip("Deadline bars, nearest first (Ctrl+1)")
        self.calendar_button = QPushButton("Calendar")
        self.calendar_button.setObjectName("Segment")
        self.calendar_button.setCheckable(True)
        self.calendar_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.calendar_button.setToolTip("Month calendar (Ctrl+2)")
        self.notes_button = QPushButton("Notes")
        self.notes_button.setObjectName("Segment")
        self.notes_button.setCheckable(True)
        self.notes_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.notes_button.setToolTip("Notepad: create and switch notes (Ctrl+3)")

        self.segment_group = QButtonGroup(self)
        self.segment_group.setExclusive(True)
        self.segment_group.addButton(self.timeline_button, 0)
        self.segment_group.addButton(self.calendar_button, 1)
        self.segment_group.addButton(self.notes_button, 2)
        self.segment_group.idClicked.connect(self._switch_view)
        segment_layout.addWidget(self.timeline_button)
        segment_layout.addWidget(self.calendar_button)
        segment_layout.addWidget(self.notes_button)
        layout.addWidget(segment_box)

        layout.addStretch()

        self.startup_button = QPushButton("Start with Windows")
        self.startup_button.setObjectName("Toggle")
        self.startup_button.setCheckable(True)
        self.startup_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.startup_button.toggled.connect(self._toggle_startup)
        layout.addWidget(self.startup_button)
        self._sync_startup_button()

        self.status_label = QLabel()
        self.status_label.setObjectName("StatusLabel")
        self.status_label.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.status_label)
        return topbar

    def _sync_startup_button(self) -> None:
        enabled = autostart.is_enabled()
        self.startup_button.blockSignals(True)
        self.startup_button.setChecked(enabled)
        self.startup_button.blockSignals(False)
        self.startup_button.setToolTip(
            "Deadline Manager opens when you sign in to Windows. "
            "Click to turn this off."
            if enabled
            else "Click to open Deadline Manager automatically when you sign "
            "in to Windows."
        )

    def _toggle_startup(self, checked: bool) -> None:
        if autostart.set_enabled(checked):
            self._sync_startup_button()
            return
        self._sync_startup_button()
        QMessageBox.warning(
            self,
            "Startup setting",
            "Windows did not accept the startup change. You can still launch "
            "the app manually.",
        )

    # --------------------------------------------------------------- lifecycle
    def _start_timer(self) -> None:
        self.timer = QTimer(self)
        self.timer.setInterval(30_000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _install_shortcuts(self) -> None:
        self._shortcuts = []

        def add(sequence: str, callback: Callable) -> None:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)

        add("Ctrl+N", lambda: self._new_deadline())
        add("Ctrl+F", self._focus_search)
        add("Ctrl+,", self._open_settings)
        add("Ctrl+1", lambda: self._set_view(0))
        add("Ctrl+2", lambda: self._set_view(1))
        add("Ctrl+3", lambda: self._set_view(2))
        add("Ctrl+R", self.refresh_all)
        add("Escape", self._escape)

    def _focus_search(self) -> None:
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def _escape(self) -> None:
        if self.search_edit.text():
            self.search_edit.clear()

    def _restore_geometry(self) -> None:
        geometry = self.settings.value("window/geometry")
        if geometry:
            self.restoreGeometry(geometry)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if self.notes is not None:
            self.notes.flush()
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.sync()
        if (
            not self._force_quit
            and self.tray is not None
            and self.tray.isVisible()
        ):
            self.hide()
            if (
                not self.settings.value("ui/tray_hint_shown", False, type=bool)
                and QSystemTrayIcon.supportsMessages()
            ):
                self.tray.showMessage(
                    "Deadline Manager is still running",
                    "It stays in the notification area so reminders keep "
                    "working. Right-click the tray icon and choose Quit to "
                    "exit completely.",
                    QSystemTrayIcon.MessageIcon.Information,
                    5000,
                )
                self.settings.setValue("ui/tray_hint_shown", True)
            event.ignore()
            return
        super().closeEvent(event)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(QIcon(str(asset_path("icon.ico"))), self)
        tray.setToolTip("Deadline Manager")
        menu = QMenu(self)
        show_act = QAction("Show / Hide", self)
        show_act.triggered.connect(self._toggle_window_visibility)
        menu.addAction(show_act)
        add_act = QAction("New deadline\u2026", self)
        add_act.triggered.connect(lambda: (self._show_from_tray(), self._new_deadline()))
        menu.addAction(add_act)
        menu.addSeparator()
        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self._quit_app)
        menu.addAction(quit_act)
        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: self._show_from_tray()
            if reason == QSystemTrayIcon.ActivationReason.Trigger
            else None
        )
        tray.show()
        self.tray = tray

    def _show_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()

    def _toggle_window_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self._show_from_tray()

    def _quit_app(self) -> None:
        self._force_quit = True
        if self.tray is not None:
            self.tray.hide()
        self.close()
        # The window is usually already hidden when Quit is chosen from the
        # tray, and Qt only ends the event loop when the last *visible* window
        # closes. Quit explicitly so no hidden process is left behind.
        application = QApplication.instance()
        if application is not None:
            application.quit()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._tick()
        super().changeEvent(event)

    # ------------------------------------------------------------------ views
    def _set_view(self, index: int) -> None:
        button = self.segment_group.button(index)
        if button is not None:
            button.setChecked(True)
        self._switch_view(index)

    def _switch_view(self, index: int) -> None:
        if index < 0 or index > 2:
            return
        if index == 1:
            if self.calendar is None:
                self._ensure_calendar()
            else:
                self.calendar.reload()
        elif index == 2 and self.notes is None:
            self._ensure_notes()
        self.stack.setCurrentIndex(index)

    def _ensure_calendar(self) -> CalendarView:
        """Create the calendar page on first use so startup stays light."""
        if self.calendar is not None:
            return self.calendar
        from .calendar_view import CalendarView

        self.calendar = CalendarView(self.db, self.theme)
        self.calendar.add_requested.connect(self._new_deadline)
        self.calendar.edit_requested.connect(self._edit_deadline)
        self.calendar.delete_requested.connect(self._delete_deadline)
        self.calendar.toggle_requested.connect(self._toggle_deadline)
        self.calendar.set_filters(
            self.search_edit.text(), self.filter_combo.currentText()
        )
        self.stack.insertWidget(1, self.calendar)
        self.stack.removeWidget(self.calendar_placeholder)
        self.calendar_placeholder.deleteLater()
        self.calendar_placeholder = None
        self.calendar.reload()
        return self.calendar

    def _ensure_notes(self) -> NotesView:
        """Create the notes page on first use so startup stays light."""
        if self.notes is not None:
            return self.notes
        from .notes_view import NotesView

        self.notes = NotesView(self.db, self.theme)
        self.stack.insertWidget(2, self.notes)
        self.stack.removeWidget(self.notes_placeholder)
        self.notes_placeholder.deleteLater()
        self.notes_placeholder = None
        return self.notes

    # ------------------------------------------------------------------ data
    def _initial_refresh(self) -> None:
        """Populate the window after it is visible, not during construction."""
        if self.stack.currentIndex() == 1:
            self._ensure_calendar()
        elif self.stack.currentIndex() == 2:
            self._ensure_notes()
        self.refresh_all()
        self._ready = True

    def refresh_all(self) -> None:
        items = self.db.all_deadlines()
        self._rebuild_timeline(items)
        if self.calendar is not None and self.stack.currentIndex() == 1:
            self.calendar.reload(items)
        self._update_status(items)

    def _on_filters_changed(self) -> None:
        self._rebuild_timeline()
        if self.calendar is not None:
            self.calendar.set_filters(
                self.search_edit.text(), self.filter_combo.currentText()
            )
        if self.notes is not None:
            self.notes.set_search(self.search_edit.text())

    def _is_filtering(self) -> bool:
        return bool(self.search_edit.text().strip()) or (
            self.filter_combo.currentText() != "All categories"
        )

    def _visible_items(
        self, items: Optional[list[Deadline]] = None
    ) -> tuple[list[Deadline], list[Deadline]]:
        query = self.search_edit.text()
        category = self.filter_combo.currentText()
        active: list[Deadline] = []
        completed: list[Deadline] = []
        for deadline in items if items is not None else self.db.all_deadlines():
            if not deadline_matches(deadline, query, category):
                continue
            (completed if deadline.completed else active).append(deadline)
        active.sort(key=sort_key)
        completed.sort(key=sort_key, reverse=True)
        return active, completed

    def _rebuild_timeline(
        self, items: Optional[list[Deadline]] = None
    ) -> None:
        scrollbar = self.timeline_scroll.verticalScrollBar()
        position = scrollbar.value()

        clear_layout(self.timeline_layout)
        self._active_cards = []

        all_items = items if items is not None else self.db.all_deadlines()
        active, completed = self._visible_items(all_items)
        filtering = self._is_filtering()
        now = datetime.now()
        scale = progress_scale([d for d in all_items if not d.completed], now)
        palette = deadline_palette(
            [d for d in all_items if not d.completed], self.theme, now
        )

        if not all_items:
            self.timeline_layout.addWidget(
                self._empty_state(
                    "No deadlines yet",
                    "Add an assignment, a test, a meeting or anything else with a "
                    "date. It will appear here and on your calendar.",
                    "Add your first deadline",
                    lambda: self._new_deadline(),
                )
            )
        elif filtering and not active and not completed:
            self.timeline_layout.addWidget(
                self._empty_state(
                    "No deadlines match",
                    "Try a different search term or category filter.",
                    "Clear filters",
                    self._clear_filters,
                )
            )
        else:
            completed_total = sum(1 for d in all_items if d.completed)
            if not active and not filtering:
                if completed_total:
                    caught_up = QLabel(
                        "You're all caught up \u2014 nothing on the horizon."
                    )
                    caught_up.setObjectName("Muted")
                    caught_up.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    caught_up.setStyleSheet("font-size: 13px; padding: 10px;")
                    self.timeline_layout.addWidget(caught_up)
                else:
                    self.timeline_layout.addWidget(
                        self._empty_state(
                            "No active deadlines",
                            "Everything here is completed. Add something new to "
                            "keep the countdown running.",
                            "Add a deadline",
                            lambda: self._new_deadline(),
                        )
                    )

            buckets: dict[str, list[Deadline]] = {name: [] for name in GROUP_ORDER}
            for deadline in active:
                buckets[group_for(deadline, now)].append(deadline)

            for name in GROUP_ORDER:
                items = buckets[name]
                if not items:
                    continue
                label = QLabel(f"{name.upper()}  \u00b7  {len(items)}")
                label.setObjectName("GroupHeader")
                self.timeline_layout.addWidget(label)
                ordered = sorted(
                    items, key=sort_key, reverse=(name == "Overdue")
                )
                for deadline in ordered:
                    self.timeline_layout.addWidget(
                        self._make_card(
                            deadline, now, scale, palette.get(id(deadline))
                        )
                    )

        if completed:
            arrow = "\u25be" if self.completed_expanded else "\u25b8"
            toggle = QPushButton(f"{arrow}  Completed ({len(completed)})")
            toggle.setObjectName("SectionToggle")
            toggle.setCursor(Qt.CursorShape.PointingHandCursor)
            toggle.clicked.connect(self._toggle_completed_section)
            self.timeline_layout.addWidget(toggle)
            if self.completed_expanded:
                for deadline in completed:
                    self.timeline_layout.addWidget(
                        self._make_card(
                            deadline, now, scale, palette.get(id(deadline))
                        )
                    )

        self.timeline_layout.addStretch()

        def restore() -> None:
            scrollbar.setValue(min(position, scrollbar.maximum()))

        QTimer.singleShot(0, restore)

    def _make_card(
        self,
        deadline: Deadline,
        now: datetime,
        scale: float,
        color: Optional[QColor] = None,
    ) -> DeadlineCard:
        card = DeadlineCard(deadline, self.theme, now, scale, color)
        card.edit_requested.connect(self._edit_deadline)
        card.delete_requested.connect(self._delete_deadline)
        card.toggle_requested.connect(self._toggle_deadline)
        card.note_requested.connect(self._open_linked_note)
        card.subtasks_requested.connect(self._open_subtasks)
        if not deadline.completed:
            self._active_cards.append(card)
        return card

    def _empty_state(
        self,
        title: str,
        body: str,
        action_text: str,
        action: Callable,
    ) -> QFrame:
        frame = QFrame()
        frame.setObjectName("EmptyCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(36, 38, 36, 38)
        layout.setSpacing(9)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        heading = QLabel(title)
        heading.setObjectName("EmptyTitle")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        description = QLabel(
            textwrap.fill(body, 64, break_long_words=False, break_on_hyphens=False)
        )
        description.setObjectName("EmptyBody")
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description.setWordWrap(False)
        layout.addWidget(description, 0, Qt.AlignmentFlag.AlignCenter)

        button = QPushButton(action_text)
        button.setObjectName("Primary")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(action)
        layout.addSpacing(6)
        layout.addWidget(button, 0, Qt.AlignmentFlag.AlignCenter)
        return frame

    def _clear_filters(self) -> None:
        self.search_edit.blockSignals(True)
        self.filter_combo.blockSignals(True)
        self.search_edit.clear()
        self.filter_combo.setCurrentIndex(0)
        self.search_edit.blockSignals(False)
        self.filter_combo.blockSignals(False)
        self._rebuild_timeline()

    def _toggle_completed_section(self) -> None:
        self.completed_expanded = not self.completed_expanded
        self._rebuild_timeline()

    def _update_status(self, items: Optional[list[Deadline]] = None) -> None:
        now = datetime.now()
        items = items if items is not None else self.db.all_deadlines()
        active = sum(1 for d in items if not d.completed)
        overdue = sum(
            1 for d in items if not d.completed and d.due_at < now
        )
        done = sum(1 for d in items if d.completed)
        if not items:
            self.status_label.setText("No deadlines yet")
            return
        parts = [f"{active} active"]
        if overdue:
            parts.append(
                f'<span style="color:{self.theme.danger}">{overdue} overdue</span>'
            )
        if done:
            parts.append(f"{done} completed")
        self.status_label.setText(" &nbsp;\u00b7&nbsp; ".join(parts))

    def _tick(self) -> None:
        if not self._ready:
            return
        now = datetime.now()
        items = self.db.all_deadlines()
        scale = progress_scale(
            [d for d in items if not d.completed], now
        )
        cards = list(self._active_cards)
        palette = deadline_palette(
            [card.deadline for card in cards], self.theme, now
        )
        regroup = False
        for card in cards:
            if group_for(card.deadline, now) != card.group:
                regroup = True
            card.refresh(now, scale, palette.get(id(card.deadline)))
        if regroup:
            self._rebuild_timeline(items)
        today = now.date()
        if today != self._last_tick_date:
            self._last_tick_date = today
            if self.calendar is not None:
                self.calendar.reload(items)
        self._check_notifications(items, now)

    def _check_notifications(
        self, items: list[Deadline], now: datetime
    ) -> None:
        if self.tray is None or not QSystemTrayIcon.supportsMessages():
            return
        for d in items:
            if d.completed or d.id is None:
                continue
            secs = (d.due_at - now).total_seconds()
            kind = None
            if secs <= 0:
                kind = "due"
            elif secs <= 3600:
                kind = "1h"
            elif secs <= 24 * 3600:
                kind = "24h"
            if kind and not self.db.has_notified(d.id, kind):
                self.db.mark_notified(d.id, kind)
                msg = (
                    "Due now!"
                    if kind == "due"
                    else f"Due in {'< 1 hour' if kind == '1h' else '< 24 hours'}"
                )
                self.tray.showMessage(d.title, msg)
        self._update_status(items)

    # --------------------------------------------------------------- actions
    def _new_deadline(self, default_date=None) -> None:
        from .editor_dialog import DeadlineEditorDialog

        if isinstance(default_date, bool):
            default_date = None
        if default_date is None and self.stack.currentIndex() == 1:
            default_date = self._ensure_calendar().selected_date()
        dialog = DeadlineEditorDialog(
            self.theme,
            deadline=None,
            default_date=default_date,
            notes=self.db.all_notes(),
            parent=self,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            result = dialog.result_deadline()
            if result is not None:
                self.db.add(result)
                self.refresh_all()

    def _edit_deadline(self, deadline: Deadline) -> None:
        from .editor_dialog import DeadlineEditorDialog

        dialog = DeadlineEditorDialog(
            self.theme, deadline=deadline, notes=self.db.all_notes(), parent=self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            result = dialog.result_deadline()
            if result is not None:
                self.db.update(result)
                self.refresh_all()

    def _open_linked_note(self, deadline: Deadline) -> None:
        note_id = deadline.linked_note_id
        if note_id is None:
            return
        if self.search_edit.text():
            self.search_edit.blockSignals(True)
            self.search_edit.clear()
            self.search_edit.blockSignals(False)
            self._on_filters_changed()
        self._set_view(2)
        self._ensure_notes().show_note(note_id)

    def _open_subtasks(self, deadline: Deadline) -> None:
        if not deadline.subtasks:
            return
        from .subtask_dialog import SubtaskDialog

        dialog = SubtaskDialog(deadline, self.theme, parent=self)
        dialog.exec()
        updated = dialog.subtasks()
        if updated == deadline.subtasks:
            return
        deadline.subtasks = updated
        if deadline.id is not None:
            self.db.update(deadline)
        self.refresh_all()

    def _delete_deadline(self, deadline: Deadline) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Delete deadline")
        box.setText(f"Delete \u201c{deadline.title}\u201d?")
        box.setInformativeText("This action can't be undone.")
        box.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        box.setDefaultButton(QMessageBox.StandardButton.No)
        yes = box.button(QMessageBox.StandardButton.Yes)
        if yes is not None:
            yes.setText("Delete")
        no = box.button(QMessageBox.StandardButton.No)
        if no is not None:
            no.setText("Cancel")
        if box.exec() == QMessageBox.StandardButton.Yes and deadline.id is not None:
            self.db.delete(deadline.id)
            self.refresh_all()

    def _toggle_deadline(self, deadline: Deadline) -> None:
        if deadline.id is None:
            return
        completing = not deadline.completed
        self.db.set_completed(deadline.id, completing)
        if completing and deadline.recurrence != "None":
            next_due = next_occurrence(deadline.due_at, deadline.recurrence)
            if next_due is not None:
                self.db.add(
                    Deadline(
                        id=None,
                        title=deadline.title,
                        description=deadline.description,
                        category=deadline.category,
                        due_at=next_due,
                        created_at=datetime.now(),
                        priority=deadline.priority,
                        all_day=deadline.all_day,
                        recurrence=deadline.recurrence,
                    )
                )
        self.refresh_all()

    def _open_settings(self) -> None:
        from .settings_dialog import SettingsDialog

        dialog = SettingsDialog(
            self.theme, self.default_view, self.db.path, parent=self
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()

        startup_wanted = bool(values["autostart"])
        if startup_wanted != autostart.is_enabled():
            if not autostart.set_enabled(startup_wanted):
                QMessageBox.warning(
                    self,
                    "Startup setting",
                    "Windows did not accept the startup change. You can still "
                    "launch the app manually.",
                )

        self.default_view = str(values["default_view"])
        self.settings.setValue("general/default_view", self.default_view)

        new_theme = get_theme(str(values["theme"]))
        if new_theme.name != self.theme.name:
            self.theme = new_theme
            apply_theme(QApplication.instance(), new_theme)
            self.settings.setValue("appearance/theme", new_theme.name)
            self._update_settings_icon()
            if self.calendar is not None:
                self.calendar.set_theme(new_theme)

        cats = values.get("categories")
        if isinstance(cats, dict):
            apply_custom_categories(cats)
            self.settings.setValue(
                "workflow/categories",
                "\n".join(f"{k}: {v}" for k, v in CATEGORIES.items()),
            )
            current_cat = self.filter_combo.currentText()
            self.filter_combo.blockSignals(True)
            self.filter_combo.clear()
            self.filter_combo.addItem("All categories")
            for name in CATEGORIES:
                self.filter_combo.addItem(name)
            idx = self.filter_combo.findText(current_cat)
            self.filter_combo.setCurrentIndex(max(0, idx))
            self.filter_combo.blockSignals(False)

        crit_h = int(values.get("critical_hours", 24))
        soon_d = int(values.get("soon_days", 3))
        win_d = int(values.get("window_days", 7))
        set_urgency_thresholds(crit_h, soon_d, win_d)
        self.settings.setValue("workflow/critical_hours", crit_h)
        self.settings.setValue("workflow/soon_days", soon_d)
        self.settings.setValue("workflow/window_days", win_d)
        self._sync_startup_button()
        self.settings.sync()
        self.refresh_all()

    def _load_workflow_settings(self) -> None:
        raw_cats = str(self.settings.value("workflow/categories", ""))
        if raw_cats:
            parsed: dict[str, str] = {}
            for raw in raw_cats.splitlines():
                if ":" not in raw:
                    continue
                name, color = raw.split(":", 1)
                name, color = name.strip(), color.strip()
                if name and color.startswith("#") and len(color) in (4, 7):
                    parsed[name] = color
            if parsed:
                apply_custom_categories(parsed)
        crit_h = int(self.settings.value("workflow/critical_hours", 24))
        soon_d = int(self.settings.value("workflow/soon_days", 3))
        win_d = int(self.settings.value("workflow/window_days", 7))
        set_urgency_thresholds(crit_h, soon_d, win_d)
        self.settings.sync()
