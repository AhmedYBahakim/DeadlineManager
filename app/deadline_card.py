"""Deadline cards, the pinned "next up" banner and the progress bar."""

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
    remaining_long,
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


# One distinct hue per deadline, cycled in the order entries were created so
# neighbouring bars never share a colour.
BAR_PALETTE: tuple[str, ...] = (
    "#3b78e0",  # blue
    "#14a08a",  # teal
    "#2f9a63",  # green
    "#b8860b",  # gold
    "#d2692f",  # orange
    "#cf4d6c",  # rose
    "#9b59d0",  # violet
    "#5a73d8",  # indigo
    "#0f8fbf",  # cyan
    "#7d9b1f",  # olive
)


def deadline_color(deadline: Deadline, theme: Theme) -> QColor:
    """A stable, distinct colour for this deadline's bar."""
    if deadline.id is not None:
        seed = int(deadline.id)
    else:
        seed = sum(ord(ch) for ch in deadline.title) + deadline.due_at.toordinal()
    base = QColor(BAR_PALETTE[seed % len(BAR_PALETTE)])
    return base.lighter(122) if theme.is_dark else base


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
        color = deadline_color(self.deadline, self.theme)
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


class HeroCard(QFrame):
    """Pinned summary for the nearest active deadline."""

    edit_requested = pyqtSignal(object)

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
        overdue = self.deadline.due_at < self.now
        self.setObjectName("HeroCard")
        self.setProperty("overdue", overdue)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 11)
        layout.setSpacing(3)

        top = QHBoxLayout()
        top.setSpacing(8)
        overline = QLabel("OVERDUE" if overdue else "NEXT UP")
        overline.setObjectName("HeroOverline")
        top.addWidget(overline)
        top.addStretch()

        chip = QLabel(deadline.category)
        chip.setStyleSheet(
            "background: rgba(255, 255, 255, 0.18); color: #ffffff; "
            "border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 600;"
        )
        top.addWidget(chip)

        edit = QPushButton("Edit")
        edit.setObjectName("HeroEdit")
        edit.setCursor(Qt.CursorShape.PointingHandCursor)
        edit.clicked.connect(lambda: self.edit_requested.emit(self.deadline))
        top.addWidget(edit)
        layout.addLayout(top)

        title = QLabel(deadline.title)
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        summary_row = QHBoxLayout()
        summary_row.setSpacing(10)
        self.countdown = QLabel()
        self.countdown.setObjectName("HeroCountdown")
        summary_row.addWidget(self.countdown, 0, Qt.AlignmentFlag.AlignVCenter)
        summary_row.addStretch()
        meta = QLabel(format_due(deadline))
        meta.setObjectName("HeroMeta")
        summary_row.addWidget(meta, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(summary_row)

        self.progress = ProgressBar(
            theme,
            height=20,
            track=QColor(255, 255, 255, 30),
        )
        layout.addWidget(self.progress)

        self.refresh(self.now, scale)

    def refresh(
        self,
        now: Optional[datetime] = None,
        scale: Optional[float] = None,
    ) -> None:
        self.now = now or datetime.now()
        self.scale = scale or progress_scale([self.deadline], self.now)
        overdue = self.deadline.due_at < self.now
        self.countdown.setText(remaining_long(self.deadline, self.now))
        fraction = remaining_fraction(self.deadline, self.now, self.scale)
        color = deadline_color(self.deadline, self.theme)
        if overdue:
            color = QColor("#ffffff")
        self.progress.set_track(
            QColor(255, 255, 255, 18 if overdue else 40)
        )
        self.progress.set_value(
            fraction,
            color.lighter(112),
            color.lighter(146),
        )
        if bool(self.property("overdue")) != overdue:
            self.setProperty("overdue", overdue)
            repolish(self)
