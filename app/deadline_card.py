"""Deadline cards and the progress bar."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .models import (
    Deadline,
    format_due,
    friendly_duration,
    group_for,
    progress_scale,
    remaining_compact,
    remaining_fraction,
    urgency_state,
)
from .theme import (
    Theme,
    badge_style,
    category_style,
    rgba,
)


def repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class ElidedLabel(QLabel):
    """A single-line label that shortens its text with an ellipsis."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._full_text = text
        self._strikeout = False
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._full_text = text
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._full_text

    def set_strikeout(self, enabled: bool) -> None:
        self._strikeout = enabled
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt naming
        metrics = self.fontMetrics()
        return QSize(metrics.horizontalAdvance(self._full_text), metrics.height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt naming
        return QSize(40, self.fontMetrics().height())

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        metrics = self.fontMetrics()
        width = max(0, self.contentsRect().width())
        elided = metrics.elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, width
        )
        font = self.font()
        font.setStrikeOut(self._strikeout)
        painter.setFont(font)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(
            self.contentsRect(),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            elided,
        )


class ProgressBar(QWidget):
    """A thick, rounded remaining-time bar painted with a gradient."""

    def __init__(
        self,
        theme: Theme,
        height: int = 20,
        track: Optional[QColor] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._value = 0.0
        self._color = QColor(theme.accent)
        self._color_mid: Optional[QColor] = None
        self._color_right = QColor(theme.accent)
        self._track = track or QColor(theme.border)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_track(self, color: QColor) -> None:
        self._track = QColor(color)
        self.update()

    def set_value(
        self,
        value: float,
        color: str | QColor,
        color_mid: Optional[str | QColor] = None,
        color_right: Optional[str | QColor] = None,
    ) -> None:
        self._value = max(0.0, min(1.0, value))
        self._color = QColor(color)
        self._color_mid = QColor(color_mid) if color_mid else None
        self._color_right = QColor(color_right) if color_right else self._color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        rect = QRectF(self.rect())
        radius = rect.height() / 2
        painter.setBrush(self._track)
        painter.drawRoundedRect(rect, radius, radius)

        if self._value > 0.0:
            width = max(rect.height(), rect.width() * self._value)
            fill = QRectF(rect.left(), rect.top(), width, rect.height())
            gradient = QLinearGradient(
                fill.left(), fill.top(), fill.right(), fill.bottom()
            )
            gradient.setColorAt(0.0, self._color)
            if self._color_mid is not None:
                gradient.setColorAt(0.55, self._color_mid)
            gradient.setColorAt(1.0, self._color_right)
            painter.setBrush(gradient)
            painter.drawRoundedRect(fill, radius, radius)


# Bars form a cold-to-hot spectrum: distant deadlines sit in indigo/blue, move
# through teal and green as they approach, then warm into amber, orange and red.
# Stops are keyed to days remaining and interpolated on a log time axis so dates
# spread over months still receive clearly different colours.
HUE_STOPS: tuple[tuple[float, float], ...] = (
    (0.0, 0.0),      # due or overdue: deep red
    (1.0, 12.0),     # within a day: red
    (3.0, 28.0),     # a few days: orange-red
    (7.0, 48.0),     # one week: amber
    (14.0, 70.0),    # two weeks: yellow
    (30.0, 110.0),   # one month: green
    (60.0, 135.0),   # two months: green-teal
    (120.0, 155.0),  # four months: teal
    (240.0, 176.0),  # eight months: cyan-blue
    (365.0, 192.0),  # a year or more: muted blue
)
HUE_JITTER = 1.5  # small per-deadline tint, keeps ordering obvious
MIN_HUE_GAP = 4.0  # minimum separation between adjacent visible bars
GOLDEN_RATIO = 0.6180339887498949


def _stable_seed(deadline: Deadline) -> int:
    if deadline.id is not None:
        return int(deadline.id)
    return sum(ord(ch) for ch in deadline.title) + deadline.due_at.toordinal()


def _jitter(seed: int) -> float:
    return ((seed * GOLDEN_RATIO) % 1.0) * 2.0 - 1.0  # -1 .. 1, stable


def _days_remaining(deadline: Deadline, now: datetime) -> float:
    return max(0.0, (deadline.due_at - now).total_seconds() / 86_400.0)


def _hue_for_days(days: float) -> float:
    """Interpolate the cold-to-hot hue stops on a log day axis."""
    point = math.log1p(max(0.0, days))
    for (day_a, hue_a), (day_b, hue_b) in zip(HUE_STOPS, HUE_STOPS[1:]):
        point_b = math.log1p(day_b)
        if point <= point_b:
            point_a = math.log1p(day_a)
            span = point_b - point_a
            share = 0.0 if span <= 0 else (point - point_a) / span
            return hue_a + (hue_b - hue_a) * share
    return HUE_STOPS[-1][1]


def _make_color(
    hue: float,
    theme: Theme,
    jitter: float = 0.0,
    days: float = 0.0,
) -> QColor:
    saturation = 0.66 + jitter * 0.04
    value = 0.80 + jitter * 0.04
    if days > 90.0:
        # Let long-range cool colours recede instead of competing with urgent
        # reds. The fade completes at roughly a year out.
        fade = min(1.0, (days - 90.0) / 275.0)
        saturation -= 0.16 * fade
        value += 0.03 * fade
    if theme.is_dark:
        saturation = min(1.0, saturation + 0.06)
        value = min(1.0, value + 0.16)
    return QColor.fromHsvF(
        (hue % 360.0) / 360.0,
        max(0.0, min(1.0, saturation)),
        max(0.0, min(1.0, value)),
    )


def deadline_color(
    deadline: Deadline,
    theme: Theme,
    now: Optional[datetime] = None,
) -> QColor:
    """A single deadline's colour on the cold-to-hot urgency spectrum."""
    now = now or datetime.now()
    days = _days_remaining(deadline, now)
    jitter = _jitter(_stable_seed(deadline))
    hue = _hue_for_days(days) + jitter * HUE_JITTER
    return _make_color(hue, theme, jitter, days)


def deadline_palette(
    deadlines: list[Deadline] | tuple[Deadline, ...],
    theme: Theme,
    now: Optional[datetime] = None,
) -> dict[int, QColor]:
    """Urgency colours for a set of deadlines, keyed by object identity.

    Bars are sorted by their raw hue and nudged apart when two are closer than
    ``MIN_HUE_GAP``, so neighbouring deadlines never look identical while the
    overall cold-to-hot ordering is preserved.
    """
    now = now or datetime.now()
    palette: dict[int, QColor] = {}
    active: list[list[float]] = []

    for deadline in deadlines:
        if deadline.completed:
            continue
        jitter = _jitter(_stable_seed(deadline))
        days = _days_remaining(deadline, now)
        hue = _hue_for_days(days) + jitter * HUE_JITTER
        if days <= 0.0:
            # Overdue entries stay in the deep-red family; their tint and
            # brightness still vary per deadline.
            palette[id(deadline)] = _make_color(hue, theme, jitter, days)
        else:
            active.append([hue, id(deadline), jitter, days])

    active.sort(key=lambda item: item[0])
    if active:
        gap = min(MIN_HUE_GAP, 200.0 / max(1, len(active) - 1))
        previous: Optional[float] = None
        for item in active:
            hue = item[0]
            if previous is not None and hue < previous + gap:
                hue = previous + gap
            item[0] = hue
            previous = hue
            palette[int(item[1])] = _make_color(
                hue, theme, item[2], item[3]
            )
    return palette


def bar_gradient(color: QColor) -> tuple[QColor, QColor, QColor]:
    """Three gradient stops: shaded edge, base colour, warm highlight."""
    hue, saturation, value, _ = color.getHsvF()
    hue_degrees = (hue * 360.0) % 360.0
    heat = max(0.0, min(1.0, (125.0 - hue_degrees) / 125.0))
    start = color.darker(int(112 + 10 * heat))
    middle = QColor(color)
    warm_hue = (hue_degrees + 10.0 + 6.0 * heat) % 360.0
    end = QColor.fromHsvF(
        warm_hue / 360.0,
        min(1.0, max(0.0, saturation * 0.96)),
        min(1.0, max(0.0, value * (1.06 + 0.04 * heat))),
    )
    return start, middle, end


STATUS_LABELS = {
    "calm": "ON TRACK",
    "soon": "SOON",
    "critical": "URGENT",
    "overdue": "OVERDUE",
}


class DeadlineCard(QFrame):
    edit_requested = pyqtSignal(object)
    delete_requested = pyqtSignal(object)
    toggle_requested = pyqtSignal(object)
    note_requested = pyqtSignal(object)
    subtasks_requested = pyqtSignal(object)

    def __init__(
        self,
        deadline: Deadline,
        theme: Theme,
        now: Optional[datetime] = None,
        scale: Optional[float] = None,
        color: Optional[QColor] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.deadline = deadline
        self.theme = theme
        self.now = now or datetime.now()
        self.scale = scale
        self._color = QColor(color) if color is not None else None
        self.group = group_for(deadline, self.now)
        self._state = "calm"

        self.setObjectName("DeadlineCard")
        self.setProperty("completed", deadline.completed)
        self.setProperty(
            "overdue", (not deadline.completed) and self.deadline.due_at < self.now
        )
        self.setCursor(Qt.CursorShape.ArrowCursor)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 7)
        outer.setSpacing(4)

        # Title row: category, optional priority dot, title, status.
        top = QHBoxLayout()
        top.setSpacing(7)
        chip = QLabel(deadline.category)
        chip.setStyleSheet(category_style(theme, deadline.category, compact=True))
        top.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)

        if deadline.priority == "High":
            prio = QLabel("\u25cf")
            prio.setToolTip("High priority")
            prio.setStyleSheet(f"color: {theme.danger}; font-size: 11px;")
            top.addWidget(prio, 0, Qt.AlignmentFlag.AlignVCenter)
        elif deadline.priority == "Low":
            prio = QLabel("\u25cb")
            prio.setToolTip("Low priority")
            prio.setStyleSheet(f"color: {theme.text_muted}; font-size: 11px;")
            top.addWidget(prio, 0, Qt.AlignmentFlag.AlignVCenter)

        self.title_label = ElidedLabel(deadline.title)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setToolTip(deadline.title)
        if deadline.completed:
            self.title_label.set_strikeout(True)
        top.addWidget(self.title_label, 1)

        self.badge = QLabel()
        top.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(top)

        description = deadline.touched_description()
        if description:
            self.description_label = ElidedLabel(description)
            self.description_label.setObjectName("CardDescription")
            self.description_label.setToolTip(deadline.description.strip())
            outer.addWidget(self.description_label)

        # The big remaining-time bar with its countdown alongside.
        bar_row = QHBoxLayout()
        bar_row.setSpacing(10)
        self.progress = ProgressBar(theme, height=20)
        bar_row.addWidget(self.progress, 1)

        self.remaining_label = QLabel()
        self.remaining_label.setObjectName("CardRemaining")
        self.remaining_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.remaining_label.setMinimumWidth(92)
        bar_row.addWidget(self.remaining_label, 0)
        self.progress_row = bar_row
        outer.addLayout(bar_row)

        # Footer with due date and actions.
        footer = QHBoxLayout()
        footer.setSpacing(2)
        meta = QLabel(
            f"Was due {format_due(deadline)}" if deadline.completed
            else format_due(deadline)
        )
        meta.setObjectName("CardMeta")
        footer.addWidget(meta)
        footer.addStretch()

        self.done = QPushButton("\u2713 Done" if deadline.completed else "Done")
        self.done.setObjectName("DoneToggle")
        self.done.setCheckable(True)
        self.done.setChecked(deadline.completed)
        self.done.setCursor(Qt.CursorShape.PointingHandCursor)
        self.done.setToolTip(
            "Reopen this deadline" if deadline.completed else "Mark as done"
        )
        self.done.clicked.connect(lambda: self.toggle_requested.emit(self.deadline))
        footer.addWidget(self.done)

        self.subtasks_button: Optional[QPushButton] = None
        if not deadline.completed:
            if deadline.subtasks:
                done_cnt, total_cnt = deadline.subtasks_progress()
                self.subtasks_button = QPushButton(
                    f"\u2611 {done_cnt}/{total_cnt}"
                )
                self.subtasks_button.setObjectName("CardAction")
                self.subtasks_button.setCursor(
                    Qt.CursorShape.PointingHandCursor
                )
                self.subtasks_button.setToolTip(
                    f"Open checklist \u2014 {done_cnt} of {total_cnt} done"
                )
                self.subtasks_button.setFixedHeight(22)
                self.subtasks_button.setStyleSheet(
                    "font-size: 13px; padding: 0px 6px;"
                )
                self.subtasks_button.clicked.connect(
                    lambda: self.subtasks_requested.emit(self.deadline)
                )
                footer.addWidget(self.subtasks_button)
            if deadline.recurrence != "None":
                recur = QLabel(f"\u21bb {deadline.recurrence}")
                recur.setObjectName("CardMeta")
                recur.setToolTip(f"Repeats {deadline.recurrence.lower()}")
                footer.addWidget(recur)

        self.note_button: Optional[QPushButton] = None
        if deadline.linked_note_id is not None:
            self.note_button = QPushButton("\U0001f4dd")
            self.note_button.setObjectName("CardAction")
            self.note_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.note_button.setToolTip("Open the linked note")
            self.note_button.setFixedHeight(22)
            self.note_button.setStyleSheet("font-size: 14px; padding: 0px 6px;")
            self.note_button.clicked.connect(
                lambda: self.note_requested.emit(self.deadline)
            )
            footer.addWidget(self.note_button)

        edit = QPushButton("Edit")
        edit.setObjectName("CardAction")
        edit.setCursor(Qt.CursorShape.PointingHandCursor)
        edit.setToolTip("Edit this deadline")
        edit.clicked.connect(lambda: self.edit_requested.emit(self.deadline))
        footer.addWidget(edit)

        delete = QPushButton("Delete")
        delete.setObjectName("DangerAction")
        delete.setCursor(Qt.CursorShape.PointingHandCursor)
        delete.setToolTip("Delete this deadline")
        delete.clicked.connect(lambda: self.delete_requested.emit(self.deadline))
        footer.addWidget(delete)
        outer.addLayout(footer)

        if deadline.completed:
            self.progress.hide()
            self.remaining_label.hide()
            self.badge.setText("Completed")
            self.badge.setStyleSheet(
                f"background: {rgba(theme.success, 0.14)}; color: {theme.success}; "
                "border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 700;"
            )
        else:
            self.refresh(self.now, scale)

    def refresh(
        self,
        now: Optional[datetime] = None,
        scale: Optional[float] = None,
        color: Optional[QColor] = None,
    ) -> None:
        self.now = now or datetime.now()
        if self.deadline.completed:
            return
        if color is not None:
            self._color = QColor(color)
        self.scale = scale or progress_scale([self.deadline], self.now)

        state = urgency_state(self.deadline, self.now)
        bar_color = self._color or deadline_color(self.deadline, self.theme, self.now)
        color_left, color_mid, color_right = bar_gradient(bar_color)
        self.badge.setText(STATUS_LABELS[state])
        self.badge.setStyleSheet(badge_style(self.theme, state, compact=True))

        fraction = remaining_fraction(self.deadline, self.now, self.scale)
        self.progress.set_value(fraction, color_left, color_mid, color_right)
        if state == "overdue":
            seconds = (self.now - self.deadline.due_at).total_seconds()
            self.remaining_label.setText(f"{friendly_duration(seconds)} ago")
            label_color = self.theme.danger
        else:
            self.remaining_label.setText(
                remaining_compact(self.deadline, self.now)
            )
            label_color = (
                bar_color.lighter(126).name()
                if self.theme.is_dark
                else bar_color.darker(112).name()
            )
        self.remaining_label.setStyleSheet(
            f"color: {label_color}; font-size: 12px; font-weight: 700;"
        )

        track = QColor(self.theme.danger)
        if state == "overdue":
            track.setAlphaF(0.10)
        else:
            track = QColor(self.theme.border)
            track.setAlphaF(0.12)
        self.progress.set_track(track)
        self.progress.setToolTip(
            f"{remaining_compact(self.deadline, self.now)} \u00b7 due {format_due(self.deadline)}"
        )

        overdue = state == "overdue"
        if bool(self.property("overdue")) != overdue:
            self.setProperty("overdue", overdue)
            repolish(self)
