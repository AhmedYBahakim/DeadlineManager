"""Light and dark visual themes for the application."""

from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

from . import asset_path


@dataclass(frozen=True)
class Theme:
    name: str
    is_dark: bool
    bg: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    border_strong: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_dark: str
    danger: str
    danger_dark: str
    warning: str
    success: str
    on_accent: str = "#ffffff"


LIGHT = Theme(
    name="Light",
    is_dark=False,
    bg="#f3f5f9",
    surface="#ffffff",
    surface_alt="#eef1f6",
    surface_hover="#e7ebf2",
    border="#e0e5ee",
    border_strong="#cbd4e1",
    text="#1b2430",
    text_muted="#687587",
    accent="#3b78e0",
    accent_hover="#2f68c9",
    accent_dark="#2f63c4",
    danger="#d64545",
    danger_dark="#bf3939",
    warning="#c88510",
    success="#2f9a63",
)

DARK = Theme(
    name="Dark",
    is_dark=True,
    bg="#14171d",
    surface="#1c2027",
    surface_alt="#242932",
    surface_hover="#2b313c",
    border="#2e3541",
    border_strong="#3d4655",
    text="#e9edf4",
    text_muted="#9aa5b5",
    accent="#5b93f3",
    accent_hover="#74a5f7",
    accent_dark="#3d6fce",
    danger="#ef6a6a",
    danger_dark="#c94b4b",
    warning="#e0a23f",
    success="#4fb37c",
)

_THEMES = {"Light": LIGHT, "Dark": DARK}


def get_theme(name: str) -> Theme:
    return _THEMES.get(name, LIGHT)


def rgba(hex_color: str, alpha: float) -> str:
    color = QColor(hex_color)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"


def urgency_color(theme: Theme, state: str) -> str:
    if state in ("overdue", "critical"):
        return theme.danger
    if state == "soon":
        return theme.warning
    return theme.accent


def badge_style(theme: Theme, state: str, compact: bool = False) -> str:
    color = urgency_color(theme, state)
    padding = "2px 8px" if compact else "3px 9px"
    size = "10px" if compact else "11px"
    radius = "7px" if compact else "8px"
    return (
        f"background: {rgba(color, 0.13)}; color: {color}; "
        f"border-radius: {radius}; padding: {padding}; font-size: {size}; font-weight: 700;"
    )


def category_style(theme: Theme, category: str, compact: bool = False) -> str:
    from .models import CATEGORIES

    base = CATEGORIES.get(category, "#7b8794")
    color = QColor(base)
    foreground = (
        color.lighter(148).name() if theme.is_dark else color.darker(112).name()
    )
    padding = "2px 8px" if compact else "3px 9px"
    size = "10px" if compact else "11px"
    radius = "7px" if compact else "8px"
    return (
        f"background: {rgba(base, 0.16 if not theme.is_dark else 0.24)}; "
        f"color: {foreground}; border-radius: {radius}; padding: {padding}; "
        f"font-size: {size}; font-weight: 600;"
    )


def _arrow_path(theme: Theme) -> str:
    name = "chevron_dark_theme.png" if theme.is_dark else "chevron_light_theme.png"
    return asset_path(name).as_posix()


def _arrow_up_path(theme: Theme) -> str:
    name = (
        "chevron_up_dark_theme.png"
        if theme.is_dark
        else "chevron_up_light_theme.png"
    )
    return asset_path(name).as_posix()


def calendar_chip_style(theme: Theme, category: str) -> str:
    from .models import CATEGORIES

    base = CATEGORIES.get(category, "#7b8794")
    color = QColor(base)
    foreground = color.lighter(155).name() if theme.is_dark else color.darker(122).name()
    alpha = 0.34 if theme.is_dark else 0.16
    hover = min(0.55, alpha + 0.14)
    return (
        "QPushButton { "
        f"background: {rgba(base, alpha)}; color: {foreground}; border: none; "
        "border-radius: 4px; padding: 0px 5px; text-align: left; "
        "font-size: 10px; font-weight: 600; "
        "}"
        "QPushButton:hover { "
        f"background: {rgba(base, hover)}; "
        "}"
    )


def _stones(theme: Theme) -> dict[str, str]:
    t = theme
    return {
        "bg": t.bg,
        "surface": t.surface,
        "surface_alt": t.surface_alt,
        "surface_hover": t.surface_hover,
        "border": t.border,
        "border_strong": t.border_strong,
        "text": t.text,
        "muted": t.text_muted,
        "accent": t.accent,
        "accent_hover": t.accent_hover,
        "accent_dark": t.accent_dark,
        "danger": t.danger,
        "danger_dark": t.danger_dark,
        "warning": t.warning,
        "success": t.success,
        "on_accent": t.on_accent,
        "danger_soft": rgba(t.danger, 0.05),
        "danger_border": rgba(t.danger, 0.45),
        "accent_soft": rgba(t.accent, 0.12),
        "success_soft": rgba(t.success, 0.14),
        "white_14": "rgba(255, 255, 255, 0.14)",
        "white_18": "rgba(255, 255, 255, 0.18)",
        "white_30": "rgba(255, 255, 255, 0.30)",
        "white_78": "rgba(255, 255, 255, 0.78)",
    }


def stylesheet(theme: Theme) -> str:
    s = _stones(theme)
    arrow = _arrow_path(theme)
    arrow_up = _arrow_up_path(theme)
    return f"""
/* ---------- base ---------- */
QMainWindow, QDialog {{
    background: {s["bg"]};
    color: {s["text"]};
}}
QWidget#Root, QWidget#Page {{
    background: {s["bg"]};
}}
QLabel {{
    background: transparent;
    color: {s["text"]};
}}
QLabel#Muted {{
    color: {s["muted"]};
}}
QToolTip {{
    background: {s["surface"]};
    color: {s["text"]};
    border: 1px solid {s["border"]};
    border-radius: 6px;
    padding: 6px 8px;
    font-size: 12px;
}}

/* ---------- header ---------- */
QFrame#Header {{
    background: {s["surface"]};
    border: none;
    border-bottom: 1px solid {s["border"]};
}}
QLabel#AppTitle {{
    color: {s["text"]};
    font-size: 17px;
    font-weight: 700;
}}
QLabel#AppSubtitle {{
    color: {s["muted"]};
    font-size: 11px;
    font-weight: 500;
}}
QLabel#StatusLabel {{
    color: {s["muted"]};
    font-size: 12px;
    font-weight: 500;
}}
QFrame#SegmentBox {{
    background: {s["surface_alt"]};
    border: 1px solid {s["border"]};
    border-radius: 10px;
}}
QPushButton#Segment {{
    background: transparent;
    border: none;
    border-radius: 7px;
    color: {s["muted"]};
    padding: 7px 20px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#Segment:hover {{
    color: {s["text"]};
}}
QPushButton#Segment:checked {{
    background: {s["surface"]};
    color: {s["text"]};
}}
QPushButton#Segment:pressed {{
    background: {s["surface_hover"]};
}}

/* ---------- inputs ---------- */
QLineEdit, QPlainTextEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
    padding: 7px 10px;
    color: {s["text"]};
    selection-background-color: {s["accent"]};
    selection-color: {s["on_accent"]};
}}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QDateEdit:hover, QTimeEdit:hover {{
    border-color: {s["border_strong"]};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus {{
    border-color: {s["accent"]};
}}
QLineEdit#Search {{
    background: {s["surface_alt"]};
    border: 1px solid {s["border"]};
    border-radius: 9px;
    padding: 8px 12px;
}}
QLineEdit#Search:focus {{
    background: {s["surface"]};
    border-color: {s["accent"]};
}}
QComboBox {{
    padding-right: 30px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    border: none;
    width: 28px;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: url("{arrow}");
    width: 12px;
    height: 8px;
}}
QComboBox QAbstractItemView {{
    background: {s["surface"]};
    color: {s["text"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
    padding: 4px;
    outline: 0;
    selection-background-color: {s["accent"]};
    selection-color: {s["on_accent"]};
}}
QDateEdit {{
    padding-right: 10px;
}}
QDateEdit::up-button, QDateEdit::down-button,
QTimeEdit::up-button, QTimeEdit::down-button {{
    width: 0px;
    height: 0px;
    border: none;
}}
QPlainTextEdit {{
    padding: 8px 10px;
}}
QPushButton#DateButton {{
    background: {s["surface_alt"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
    padding: 0px;
}}
QPushButton#DateButton:hover {{
    background: {s["surface_hover"]};
    border-color: {s["accent"]};
}}
QDateEdit:disabled, QTimeEdit:disabled {{
    color: {s["muted"]};
    background: {s["surface_alt"]};
}}
QSpinBox#ThresholdSpin {{
    padding-right: 28px;
}}
QSpinBox#ThresholdSpin::up-button,
QSpinBox#ThresholdSpin::down-button {{
    subcontrol-origin: border;
    width: 22px;
    background: {s["surface_alt"]};
    border-left: 1px solid {s["border"]};
}}
QSpinBox#ThresholdSpin::up-button {{
    subcontrol-position: top right;
    border-top-right-radius: 8px;
}}
QSpinBox#ThresholdSpin::down-button {{
    subcontrol-position: bottom right;
    border-bottom-right-radius: 8px;
}}
QSpinBox#ThresholdSpin::up-button:hover,
QSpinBox#ThresholdSpin::down-button:hover {{
    background: {s["surface_hover"]};
}}
QSpinBox#ThresholdSpin::up-button:pressed,
QSpinBox#ThresholdSpin::down-button:pressed {{
    background: {s["border"]};
}}
QSpinBox#ThresholdSpin::up-arrow {{
    image: url("{arrow_up}");
    width: 14px;
    height: 9px;
}}
QSpinBox#ThresholdSpin::down-arrow {{
    image: url("{arrow}");
    width: 14px;
    height: 9px;
}}

/* ---------- buttons ---------- */
QPushButton {{
    background: {s["surface_alt"]};
    color: {s["text"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton:hover {{
    background: {s["surface_hover"]};
    border-color: {s["border_strong"]};
}}
QPushButton:pressed {{
    background: {s["border"]};
}}
QPushButton#Primary {{
    background: {s["accent"]};
    border: 1px solid {s["accent"]};
    color: {s["on_accent"]};
    font-weight: 600;
    padding: 8px 16px;
}}
QPushButton#Primary:hover {{
    background: {s["accent_hover"]};
    border-color: {s["accent_hover"]};
}}
QPushButton#Primary:pressed {{
    background: {s["accent_dark"]};
}}
QPushButton#Ghost {{
    background: transparent;
    border: none;
    color: {s["muted"]};
    padding: 6px 10px;
}}
QPushButton#Ghost:hover {{
    background: {s["surface_alt"]};
    color: {s["text"]};
}}
QPushButton#IconButton {{
    background: transparent;
    border: none;
    color: {s["muted"]};
    font-size: 17px;
    padding: 4px 8px;
    border-radius: 8px;
}}
QPushButton#IconButton:hover {{
    background: {s["surface_alt"]};
    color: {s["text"]};
}}
QPushButton#CardAction {{
    background: transparent;
    border: none;
    color: {s["muted"]};
    padding: 4px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#CardAction:hover {{
    background: {s["surface_alt"]};
    color: {s["text"]};
}}
QPushButton#DangerAction {{
    background: transparent;
    border: none;
    color: {s["muted"]};
    padding: 4px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#DangerAction:hover {{
    background: {s["danger_soft"]};
    color: {s["danger"]};
}}
QPushButton#Toggle {{
    background: transparent;
    border: 1px solid {s["border"]};
    border-radius: 8px;
    color: {s["muted"]};
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#Toggle:hover {{
    border-color: {s["accent"]};
    color: {s["text"]};
}}
QPushButton#Toggle:checked {{
    background: {s["accent_soft"]};
    border-color: {s["accent"]};
    color: {s["accent"]};
}}
QPushButton#DoneToggle {{
    background: transparent;
    border: 1px solid {s["border"]};
    border-radius: 8px;
    color: {s["muted"]};
    padding: 4px 11px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#DoneToggle:hover {{
    border-color: {s["success"]};
    color: {s["success"]};
}}
QPushButton#DoneToggle:checked {{
    background: {s["success_soft"]};
    border-color: {s["success"]};
    color: {s["success"]};
}}
QPushButton#NavButton {{
    background: {s["surface_alt"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
    color: {s["muted"]};
    padding: 4px 10px;
    font-size: 14px;
    font-weight: 700;
}}
QPushButton#NavButton:hover {{
    background: {s["surface_hover"]};
    color: {s["text"]};
}}
QPushButton#SectionToggle {{
    background: transparent;
    border: none;
    color: {s["muted"]};
    padding: 4px 2px;
    font-size: 12px;
    font-weight: 700;
    text-align: left;
}}
QPushButton#SectionToggle:hover {{
    color: {s["text"]};
}}

/* ---------- cards ---------- */
QFrame#DeadlineCard {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 10px;
}}
QFrame#DeadlineCard:hover {{
    border-color: {s["border_strong"]};
}}
QFrame#DeadlineCard[overdue="true"] {{
    background: {s["danger_soft"]};
    border-color: {s["danger_border"]};
}}
QFrame#DeadlineCard[completed="true"] {{
    background: {s["surface_alt"]};
    border-color: {s["border"]};
}}
QLabel#CardTitle {{
    font-size: 14px;
    font-weight: 600;
}}
QLabel#CardDescription {{
    color: {s["muted"]};
    font-size: 11px;
}}
QLabel#CardMeta {{
    color: {s["muted"]};
    font-size: 11px;
}}
QLabel#CardRemaining {{
    font-size: 12px;
    font-weight: 700;
}}
QLabel#GroupHeader {{
    color: {s["muted"]};
    font-size: 10px;
    font-weight: 700;
    padding: 8px 2px 1px 2px;
}}
QLabel#EmptyTitle {{
    font-size: 19px;
    font-weight: 700;
}}
QLabel#EmptyBody {{
    color: {s["muted"]};
    font-size: 13px;
}}
QFrame#EmptyCard {{
    background: {s["surface"]};
    border: 1px dashed {s["border_strong"]};
    border-radius: 14px;
}}

/* ---------- calendar ---------- */
QLabel#MonthLabel {{
    font-size: 19px;
    font-weight: 700;
}}
QLabel#WeekdayLabel {{
    color: {s["muted"]};
    font-size: 11px;
    font-weight: 700;
}}
QFrame#DayCell {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 10px;
}}
QFrame#DayCell:hover {{
    border-color: {s["border_strong"]};
}}
QFrame#DayCell[outside="true"] {{
    background: transparent;
    border-color: transparent;
}}
QFrame#DayCell[selected="true"] {{
    background: {s["accent_soft"]};
    border-color: {s["accent"]};
}}
QFrame#DayCell[today="true"] {{
    border-color: {s["accent"]};
}}
QFrame#DayCell[today="true"][selected="true"] {{
    background: {s["accent_soft"]};
}}
QLabel#DayNum {{
    color: {s["text"]};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#DayNum[today="true"] {{
    background: {s["accent"]};
    color: {s["on_accent"]};
    border-radius: 9px;
    font-weight: 700;
}}
QLabel#DayNum[outside="true"] {{
    color: {s["muted"]};
}}
QLabel#MoreLabel {{
    color: {s["muted"]};
    font-size: 10px;
    font-weight: 600;
    padding-left: 4px;
}}
QFrame#SidePanel {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 12px;
}}
QLabel#SideDate {{
    font-size: 15px;
    font-weight: 700;
}}
QFrame#SideEntry {{
    background: {s["surface_alt"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
}}
QLabel#SideEntryTitle {{
    font-size: 12px;
    font-weight: 600;
}}

/* ---------- settings / dialogs ---------- */
QLabel#DialogTitle {{
    font-size: 20px;
    font-weight: 700;
}}
QLabel#DialogSubtitle {{
    color: {s["muted"]};
    font-size: 12px;
}}
QLabel#FieldLabel {{
    color: {s["muted"]};
    font-size: 11px;
    font-weight: 700;
}}
QLabel#ErrorText {{
    color: {s["danger"]};
    font-size: 11px;
    font-weight: 600;
}}
QLabel#WarnText {{
    color: {s["warning"]};
    font-size: 11px;
    font-weight: 600;
}}
QFrame#SettingsSection {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 12px;
}}
QLabel#SectionTitle {{
    font-size: 13px;
    font-weight: 700;
}}
QLabel#PathLabel {{
    color: {s["muted"]};
    font-size: 11px;
}}

/* ---------- notes ---------- */
QFrame#NoteEditor {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 12px;
}}
QLineEdit#NoteTitle {{
    background: transparent;
    border: none;
    border-bottom: 1px solid {s["border"]};
    border-radius: 0;
    padding: 6px 2px;
    font-size: 18px;
    font-weight: 700;
    color: {s["text"]};
}}
QLineEdit#NoteTitle:focus {{
    border-bottom: 2px solid {s["accent"]};
}}
QPlainTextEdit#NoteBody {{
    background: transparent;
    border: none;
    padding: 8px 2px;
    color: {s["text"]};
    font-size: 13px;
    selection-background-color: {s["accent"]};
}}
QListWidget#NotesList {{
    background: transparent;
    border: none;
    outline: 0;
}}
QListWidget#NotesList::item {{
    background: {s["surface_alt"]};
    border: 1px solid {s["border"]};
    border-radius: 8px;
    color: {s["text"]};
    padding: 8px 10px;
    margin: 2px 0;
}}
QListWidget#NotesList::item:hover {{
    background: {s["surface_hover"]};
}}
QListWidget#NotesList::item:selected {{
    background: {s["accent_soft"]};
    border-color: {s["accent"]};
    color: {s["text"]};
}}

/* ---------- scrollbars ---------- */
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {s["border_strong"]};
    min-height: 30px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {s["muted"]};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {s["border_strong"]};
    min-width: 30px;
    border-radius: 4px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

/* ---------- native calendar popup ---------- */
QDialog#CalendarPopup {{
    background: {s["surface"]};
    border: 1px solid {s["border"]};
    border-radius: 10px;
}}
QCalendarWidget {{
    background: {s["surface"]};
    border: none;
}}
QCalendarWidget QWidget {{
    background: {s["surface"]};
    color: {s["text"]};
}}
QCalendarWidget QWidget#qt_calendar_navigationbar {{
    background: {s["surface_alt"]};
    border-radius: 8px;
}}
QCalendarWidget QAbstractItemView:enabled {{
    background: {s["surface"]};
    color: {s["text"]};
    selection-background-color: {s["accent"]};
    selection-color: {s["on_accent"]};
}}
QCalendarWidget QToolButton {{
    color: {s["text"]};
    background: transparent;
    font-weight: 600;
    border-radius: 6px;
    padding: 4px 6px;
}}
QCalendarWidget QToolButton:hover {{
    background: {s["surface_hover"]};
}}
QCalendarWidget QMenu {{
    background: {s["surface"]};
    color: {s["text"]};
}}
QCalendarWidget QSpinBox {{
    background: {s["surface"]};
    color: {s["text"]};
    padding: 2px 4px;
}}
"""


def apply_theme(app: QApplication, theme: Theme) -> None:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(theme.bg))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.Base, QColor(theme.surface))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(theme.surface_alt))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(theme.surface))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.Text, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.Button, QColor(theme.surface_alt))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(theme.accent))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(theme.on_accent))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(theme.text_muted))
    palette.setColor(QPalette.ColorRole.Link, QColor(theme.accent))
    palette.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.Text,
        QColor(theme.text_muted),
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.ButtonText,
        QColor(theme.text_muted),
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.WindowText,
        QColor(theme.text_muted),
    )
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(theme))
