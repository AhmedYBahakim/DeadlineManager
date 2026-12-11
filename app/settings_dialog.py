"""Settings dialog: appearance, launch at sign-in, default view and data."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import VERSION, autostart
from .models import (
    CATEGORIES,
    PROGRESS_WINDOW_DAYS,
    URGENCY_CRITICAL_HOURS,
    URGENCY_SOON_DAYS,
)
from .theme import Theme


class SettingsDialog(QDialog):
    def __init__(
        self,
        theme: Theme,
        default_view: str,
        db_path: Path,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.db_path = db_path
        self.setWindowTitle("Settings")
        self.setModal(True)
        self.setFixedWidth(580)
        self._build(default_view)

    def _section(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("SettingsSection")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("SectionTitle")
        layout.addWidget(label)
        return frame, layout

    def _hint(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("Muted")
        label.setWordWrap(True)
        label.setStyleSheet("font-size: 12px;")
        return label

    def _build(self, default_view: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(12)

        title = QLabel("Settings")
        title.setObjectName("DialogTitle")
        root.addWidget(title)
        subtitle = QLabel("Make Deadline Manager fit the way you work.")
        subtitle.setObjectName("DialogSubtitle")
        root.addWidget(subtitle)

        appearance, appearance_layout = self._section("Appearance")
        theme_row = QHBoxLayout()
        theme_row.setSpacing(10)
        theme_label = QLabel("Theme")
        theme_row.addWidget(theme_label)
        theme_row.addStretch()
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Light", "Dark"])
        index = self.theme_combo.findText(self.theme.name)
        self.theme_combo.setCurrentIndex(max(0, index))
        self.theme_combo.setFixedWidth(150)
        theme_row.addWidget(self.theme_combo)
        appearance_layout.addLayout(theme_row)
        appearance_layout.addWidget(
            self._hint("Switch between a bright palette and a comfortable dark one.")
        )
        root.addWidget(appearance)

        startup, startup_layout = self._section("Startup")
        startup_row = QHBoxLayout()
        startup_row.setSpacing(10)
        startup_label = QLabel("Open Deadline Manager when I sign in")
        startup_row.addWidget(startup_label)
        startup_row.addStretch()
        self.startup_toggle = QPushButton()
        self.startup_toggle.setObjectName("Toggle")
        self.startup_toggle.setCheckable(True)
        self.startup_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.startup_toggle.setChecked(autostart.is_enabled())
        self.startup_toggle.setFixedWidth(72)
        self._refresh_startup_toggle()
        self.startup_toggle.toggled.connect(self._refresh_startup_toggle)
        startup_row.addWidget(self.startup_toggle)
        startup_layout.addLayout(startup_row)
        startup_layout.addWidget(
            self._hint(
                "Adds a per-user Windows startup entry. No administrator rights needed, "
                "and you can review it later under Settings \u2192 Apps \u2192 Startup "
                "or Task Manager \u2192 Startup apps."
            )
        )
        root.addWidget(startup)

        general, general_layout = self._section("General")
        view_row = QHBoxLayout()
        view_row.setSpacing(10)
        view_label = QLabel("Dashboard shown at launch")
        view_row.addWidget(view_label)
        view_row.addStretch()
        self.view_combo = QComboBox()
        self.view_combo.addItems(["Timeline", "Calendar", "Notes"])
        index = self.view_combo.findText(default_view)
        self.view_combo.setCurrentIndex(max(0, index))
        self.view_combo.setFixedWidth(150)
        view_row.addWidget(self.view_combo)
        general_layout.addLayout(view_row)
        root.addWidget(general)

        data, data_layout = self._section("Data")
        path = QLabel(str(self.db_path))
        path.setObjectName("PathLabel")
        path.setWordWrap(True)
        path.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        data_layout.addWidget(path)
        open_button = QPushButton("Open data folder")
        open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        open_button.clicked.connect(self._open_folder)
        open_row = QHBoxLayout()
        open_row.addWidget(open_button)
        open_row.addStretch()
        data_layout.addLayout(open_row)
        root.addWidget(data)

        workflow = QFrame()
        workflow.setObjectName("SettingGroup")
        wf_layout = QVBoxLayout(workflow)
        wf_layout.setContentsMargins(14, 12, 14, 12)
        wf_layout.setSpacing(8)
        wf_title = QLabel("Categories & Urgency Windows")
        wf_title.setObjectName("SettingTitle")
        wf_layout.addWidget(wf_title)

        self.categories_edit = QPlainTextEdit()
        self.categories_edit.setFixedHeight(78)
        self.categories_edit.setToolTip("One category per line: Name: #hexcolor")
        self.categories_edit.setPlainText(
            "\n".join(f"{name}: {color}" for name, color in CATEGORIES.items())
        )
        wf_layout.addWidget(self.categories_edit)

        thresh_row = QHBoxLayout()
        thresh_row.setSpacing(10)
        self.critical_spin = QSpinBox()
        self.critical_spin.setRange(1, 168)
        self.critical_spin.setValue(URGENCY_CRITICAL_HOURS)
        self.critical_spin.setSuffix(" h")
        self.soon_spin = QSpinBox()
        self.soon_spin.setRange(1, 30)
        self.soon_spin.setValue(URGENCY_SOON_DAYS)
        self.soon_spin.setSuffix(" d")
        self.window_spin = QSpinBox()
        self.window_spin.setRange(1, 60)
        self.window_spin.setValue(PROGRESS_WINDOW_DAYS)
        self.window_spin.setSuffix(" d")
        for spin in (self.critical_spin, self.soon_spin, self.window_spin):
            spin.setObjectName("ThresholdSpin")
            spin.setMinimumWidth(86)
        for lbl, spin in (
            ("Critical <", self.critical_spin),
            ("Soon <", self.soon_spin),
            ("Window", self.window_spin),
        ):
            thresh_row.addWidget(QLabel(lbl))
            thresh_row.addWidget(spin)
        wf_layout.addLayout(thresh_row)
        root.addWidget(workflow)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        about = QLabel(f"Deadline Manager {VERSION} \u00b7 stored only on this device")
        about.setObjectName("Muted")
        about.setStyleSheet("font-size: 11px;")
        footer.addWidget(about)
        footer.addStretch()
        cancel = QPushButton("Cancel")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        save = QPushButton("Save")
        save.setObjectName("Primary")
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.setDefault(True)
        save.clicked.connect(self.accept)
        footer.addWidget(save)
        root.addLayout(footer)

    def _open_folder(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.db_path.parent)))

    def _refresh_startup_toggle(self, checked: bool | None = None) -> None:
        enabled = (
            self.startup_toggle.isChecked() if checked is None else bool(checked)
        )
        self.startup_toggle.setText("On" if enabled else "Off")
        self.startup_toggle.setToolTip(
            "Deadline Manager will open when you sign in."
            if enabled
            else "Deadline Manager will not open automatically."
        )

    def _parse_categories(self) -> dict[str, str]:
        parsed: dict[str, str] = {}
        for raw in self.categories_edit.toPlainText().splitlines():
            line = raw.strip()
            if not line or ":" not in line:
                continue
            name, color = line.split(":", 1)
            name = name.strip()
            color = color.strip()
            if name and color.startswith("#") and len(color) in (4, 7):
                parsed[name] = color
        return parsed

    def values(self) -> dict[str, object]:
        return {
            "theme": self.theme_combo.currentText(),
            "default_view": self.view_combo.currentText(),
            "autostart": self.startup_toggle.isChecked(),
            "categories": self._parse_categories(),
            "critical_hours": self.critical_spin.value(),
            "soon_days": self.soon_spin.value(),
            "window_days": self.window_spin.value(),
        }
