"""Domain model and formatting helpers for deadlines."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

DEFAULT_CATEGORIES: dict[str, str] = {
    "Assignment": "#4c82f7",
    "Test": "#e2536b",
    "Meeting": "#26a679",
    "Personal": "#9b6cf0",
    "Other": "#7b8794",
}

CATEGORIES: dict[str, str] = dict(DEFAULT_CATEGORIES)

URGENCY_CRITICAL_HOURS: int = 24
URGENCY_SOON_DAYS: int = 3
PROGRESS_WINDOW_DAYS: int = 7


def apply_custom_categories(mapping: dict[str, str]) -> None:
    CATEGORIES.clear()
    if mapping:
        CATEGORIES.update(mapping)
    else:
        CATEGORIES.update(DEFAULT_CATEGORIES)


def set_urgency_thresholds(
    critical_hours: int = 24,
    soon_days: int = 3,
    window_days: int = 7,
) -> None:
    global URGENCY_CRITICAL_HOURS, URGENCY_SOON_DAYS, PROGRESS_WINDOW_DAYS
    URGENCY_CRITICAL_HOURS = max(1, critical_hours)
    URGENCY_SOON_DAYS = max(1, soon_days)
    PROGRESS_WINDOW_DAYS = max(1, window_days)

PRIORITIES: tuple[str, ...] = ("Low", "Normal", "High")
PRIORITY_ORDER: dict[str, int] = {"High": 0, "Normal": 1, "Low": 2}
RECURRENCES: tuple[str, ...] = ("None", "Daily", "Weekly", "Biweekly", "Monthly")

GROUP_ORDER: tuple[str, ...] = ("Overdue", "Today", "Tomorrow", "This week", "Later")


@dataclass
class Deadline:
    """A single deadline entry."""

    title: str
    due_at: datetime
    created_at: datetime = field(default_factory=datetime.now)
    description: str = ""
    category: str = "Assignment"
    priority: str = "Normal"
    all_day: bool = False
    completed: bool = False
    completed_at: Optional[datetime] = None
    recurrence: str = "None"
    subtasks: list[dict[str, object]] = field(default_factory=list)
    linked_note_id: Optional[int] = None
    id: Optional[int] = None

    def subtasks_progress(self) -> tuple[int, int]:
        total = len(self.subtasks)
        done = sum(1 for item in self.subtasks if item.get("done"))
        return done, total

    def touched_description(self, limit: int = 280) -> str:
        """Description trimmed for display inside a card."""
        text = " ".join(self.description.split())
        if len(text) <= limit:
            return text
        return text[: limit - 1].rstrip() + "\u2026"


@dataclass
class Note:
    """A free-form note stored beside the deadlines."""

    title: str = ""
    body: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    pinned: bool = False
    position: int = 0
    id: Optional[int] = None

    def display_title(self) -> str:
        return self.title.strip() or "Untitled note"



def format_clock(moment: datetime) -> str:
    """Format a time as ``5:05 PM`` without platform-specific zero padding."""
    hour = moment.hour % 12 or 12
    suffix = "AM" if moment.hour < 12 else "PM"
    return f"{hour}:{moment.minute:02d} {suffix}"


def format_due(deadline: Deadline) -> str:
    """Human friendly due date, including a time unless it is an all-day entry."""
    text = deadline.due_at.strftime("%a, %b %d, %Y")
    if not deadline.all_day:
        text = f"{text} \u00b7 {format_clock(deadline.due_at)}"
    return text


def format_long_date(day: date) -> str:
    return day.strftime("%A, %B %d, %Y")


def friendly_duration(seconds: float, long_form: bool = False) -> str:
    """Render a duration such as ``2d 4h`` or ``2 days, 4 hours``."""
    seconds = abs(int(seconds))
    minutes = seconds // 60
    if minutes < 1:
        return "less than a minute" if long_form else "<1 min"

    days, remainder = divmod(minutes, 1440)
    hours, mins = divmod(remainder, 60)

    if long_form:
        parts: list[str] = []
        if days:
            parts.append(f"{days} day{'s' if days != 1 else ''}")
        if hours:
            parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
        if not days and mins:
            parts.append(f"{mins} minute{'s' if mins != 1 else ''}")
        return ", ".join(parts)

    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if not days and mins:
        parts.append(f"{mins}m")
    return " ".join(parts)


def remaining_compact(deadline: Deadline, now: Optional[datetime] = None) -> str:
    now = now or datetime.now()
    seconds = (deadline.due_at - now).total_seconds()
    if seconds <= 0:
        return f"Overdue {friendly_duration(-seconds)}"
    return f"{friendly_duration(seconds)} left"


def remaining_long(deadline: Deadline, now: Optional[datetime] = None) -> str:
    now = now or datetime.now()
    seconds = (deadline.due_at - now).total_seconds()
    if seconds <= 0:
        return f"Overdue by {friendly_duration(-seconds, long_form=True)}"
    return f"In {friendly_duration(seconds, long_form=True)}"


def urgency_state(deadline: Deadline, now: Optional[datetime] = None) -> str:
    """Return one of ``overdue``, ``critical``, ``soon`` or ``calm``."""
    now = now or datetime.now()
    seconds = (deadline.due_at - now).total_seconds()
    if seconds <= 0:
        return "overdue"
    if seconds < URGENCY_CRITICAL_HOURS * 3600:
        return "critical"
    if seconds < URGENCY_SOON_DAYS * 24 * 3600:
        return "soon"
    return "calm"


def group_for(deadline: Deadline, now: Optional[datetime] = None) -> str:
    """Bucket a deadline into a proximity group (hierarchy for the timeline)."""
    now = now or datetime.now()
    if deadline.due_at < now:
        return "Overdue"
    today = now.date()
    due_day = deadline.due_at.date()
    if due_day == today:
        return "Today"
    if due_day == today + timedelta(days=1):
        return "Tomorrow"
    if deadline.due_at <= now + timedelta(days=7):
        return "This week"
    return "Later"


PROGRESS_WINDOW = timedelta(days=7)


def remaining_seconds(deadline: Deadline, now: Optional[datetime] = None) -> float:
    """Seconds until the due moment, clamped at zero once it has passed."""
    now = now or datetime.now()
    return max(0.0, (deadline.due_at - now).total_seconds())


def progress_scale(
    deadlines: list[Deadline] | tuple[Deadline, ...],
    now: Optional[datetime] = None,
) -> float:
    """Length of the scale used by the remaining-time bars.

    Seven days is the baseline window. When the farthest active deadline is
    further out, the scale stretches to that deadline so closer entries draw
    proportionally shorter bars instead of all sitting at 100%.
    """
    now = now or datetime.now()
    farthest = max((remaining_seconds(d, now) for d in deadlines), default=0.0)
    return max(float(PROGRESS_WINDOW_DAYS * 24 * 3600), farthest)


def remaining_fraction(
    deadline: Deadline,
    now: Optional[datetime] = None,
    scale: Optional[float] = None,
) -> float:
    """Share of the remaining-time scale still left for this deadline."""
    now = now or datetime.now()
    if scale is None:
        scale = progress_scale([deadline], now)
    if scale <= 0:
        return 0.0
    return max(0.0, min(1.0, remaining_seconds(deadline, now) / scale))


def deadline_matches(deadline: Deadline, query: str, category: str) -> bool:
    if category and category != "All categories" and deadline.category != category:
        return False
    query = query.strip().casefold()
    if not query:
        return True
    return query in deadline.title.casefold() or query in deadline.description.casefold()


def sort_key(deadline: Deadline) -> tuple[datetime, int, int]:
    return (
        deadline.due_at,
        PRIORITY_ORDER.get(deadline.priority, 1),
        deadline.id or 0,
    )


def next_occurrence(due_at: datetime, recurrence: str) -> Optional[datetime]:
    if recurrence == "Daily":
        return due_at + timedelta(days=1)
    if recurrence == "Weekly":
        return due_at + timedelta(weeks=1)
    if recurrence == "Biweekly":
        return due_at + timedelta(weeks=2)
    if recurrence == "Monthly":
        import calendar

        year = due_at.year + (1 if due_at.month == 12 else 0)
        month = 1 if due_at.month == 12 else due_at.month + 1
        last_day = calendar.monthrange(year, month)[1]
        return due_at.replace(year=year, month=month, day=min(due_at.day, last_day))
    return None
