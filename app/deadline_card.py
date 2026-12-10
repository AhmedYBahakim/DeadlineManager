"""Deadline cards and the progress bar."""

from __future__ import annotations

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
        color_right: Optional[str | QColor] = None,
    ) -> None:
        self._value = max(0.0, min(1.0, value))
        self._color = QColor(color)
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
            gradient = QLinearGradient(fill.left(), fill.top(), fill.right(), fill.top())
            gradient.setColorAt(0.0, self._color)
            gradient.setColorAt(1.0, self._color_right)
            painter.setBrush(gradient)
            painter.drawRoundedRect(fill, radius, radius)


# Bars run along a single green -> red spectrum as their deadline approaches.
# Far-away deadlines sit near the green end; urgent or overdue ones near red.
FAR_HUE = 148.0  # spring green
NEAR_HUE = 4.0  # deep red
HUE_JITTER = 3.0  # per-deadline tint so two bars never share an exact colour
GOLDEN_RATIO = 0.6180339887498949


def _stable_seed(deadline: Deadline) -> int:
    if deadline.id is not None:
        return int(deadline.id)
    return sum(ord(ch) for ch in deadline.title) + deadline.due_at.toordinal()


def _closeness(deadline: Deadline, now: datetime) -> float:
    """0 for a distant deadline, rising smoothly to 1 as it comes due."""
    days = max(0.0, (deadline.due_at - now).total_seconds() / 86_400.0)
    return 1.0 / (1.0 + days / 6.0)


def deadline_color(
    deadline: Deadline,
    theme: Theme,
    now: Optional[datetime] = None,
) -> QColor:
    """An urgency colour that slides from green to red as the deadline nears.

    Each deadline also gets a small deterministic hue/brightness nudge derived
    from its id, so neighbouring entries stay visibly distinct even when their
    due times (and therefore base urgency) are close together.
    """
    now = now or datetime.now()
    closeness = _closeness(deadline, now)
    seed = _stable_seed(deadline)
    jitter = ((seed * GOLDEN_RATIO) % 1.0) * 2.0 - 1.0  # -1 .. 1, stable

    hue = FAR_HUE + (NEAR_HUE - FAR_HUE) * closeness
    hue += jitter * HUE_JITTER
    saturation = 0.66 + jitter * 0.04
    value = 0.80 + jitter * 0.04
    if theme.is_dark:
        saturation = min(1.0, saturation + 0.06)
        value = min(1.0, value + 0.16)
    return QColor.fromHsvF(
        (hue % 360.0) / 360.0,
        max(0.0, min(1.0, saturation)),
        max(0.0, min(1.0, value)),
    )


def bar_gradient(color: QColor) -> tuple[str, str]:
    return color.name(), color.lighter(132).name()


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

    def __init__(
        self,
        deadline: Deadline,
        theme: Theme,
        now: Optional[datetime] = None,
        scale: Optional[float] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.deadline = deadline
        self.theme = theme
        self.now = now or datetime.now()
        self.scale = scale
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
            high = QLabel("\u25cf")
            high.setToolTip("High priority")
            high.setStyleSheet(f"color: {theme.danger}; font-size: 11px;")
            top.addWidget(high, 0, Qt.AlignmentFlag.AlignVCenter)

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
    ) -> None:
        self.now = now or datetime.now()
        if self.deadline.completed:
            return
        self.scale = scale or progress_scale([self.deadline], self.now)

        state = urgency_state(self.deadline, self.now)
        color = deadline_color(self.deadline, self.theme, self.now)
        color_left, color_right = bar_gradient(color)
        self.badge.setText(STATUS_LABELS[state])
        self.badge.setStyleSheet(badge_style(self.theme, state, compact=True))

        fraction = remaining_fraction(self.deadline, self.now, self.scale)
        self.progress.set_value(fraction, color_left, color_right)
        if state == "overdue":
            seconds = (self.now - self.deadline.due_at).total_seconds()
            self.remaining_label.setText(f"{friendly_duration(seconds)} ago")
            label_color = self.theme.danger
        else:
            self.remaining_label.setText(
                remaining_compact(self.deadline, self.now)
            )
            label_color = (
                color.lighter(126).name()
                if self.theme.is_dark
                else color.darker(112).name()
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
