"""Quick checklist dialog for completing a deadline's subtasks."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .models import Deadline
from .theme import Theme


class SubtaskDialog(QDialog):
    """Show a deadline's subtasks as a checkable list."""

    def __init__(
        self,
        deadline: Deadline,
        theme: Theme,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.deadline = deadline
        self.theme = theme
        self.setWindowTitle("Subtasks")
        self.setModal(True)
        self.setMinimumWidth(440)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(10)

        title = QLabel("Subtasks")
        title.setObjectName("DialogTitle")
        root.addWidget(title)

        subtitle = QLabel(deadline.title)
        subtitle.setObjectName("DialogSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        self.progress_label = QLabel()
        self.progress_label.setObjectName("Muted")
        self.progress_label.setStyleSheet("font-size: 12px;")
        root.addWidget(self.progress_label)

        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list.setMinimumHeight(180)
        for subtask in deadline.subtasks:
            text = str(subtask.get("title", "")).strip() or "Untitled subtask"
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked
                if subtask.get("done")
                else Qt.CheckState.Unchecked
            )
            item.setToolTip(text)
            self.list.addItem(item)
        self.list.itemChanged.connect(self._update_progress)
        root.addWidget(self.list, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        done = QPushButton("Done")
        done.setObjectName("Primary")
        done.setCursor(Qt.CursorShape.PointingHandCursor)
        done.setDefault(True)
        done.clicked.connect(self.accept)
        footer.addWidget(done)
        root.addLayout(footer)

        self._update_progress()

    def _update_progress(self) -> None:
        total = self.list.count()
        done = sum(
            1
            for row in range(total)
            if self.list.item(row).checkState() == Qt.CheckState.Checked
        )
        self.progress_label.setText(f"{done} of {total} complete")

    def subtasks(self) -> list[dict[str, object]]:
        """Return the checklist in the shape stored on the deadline."""
        result: list[dict[str, object]] = []
        for row in range(self.list.count()):
            item = self.list.item(row)
            result.append(
                {
                    "title": item.text(),
                    "done": item.checkState() == Qt.CheckState.Checked,
                }
            )
        return result
