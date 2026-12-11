from datetime import datetime, timedelta

from app.models import (
    Deadline,
    deadline_matches,
    group_for,
    progress_scale,
    remaining_compact,
    sort_key,
    urgency_state,
)


def _make_deadline(
    *,
    title: str = "Task",
    description: str = "",
    category: str = "Assignment",
    priority: str = "Normal",
    due_at: datetime | None = None,
    completed: bool = False,
    all_day: bool = False,
    item_id: int = 1,
) -> Deadline:
    now = datetime(2026, 6, 1, 12, 0)
    return Deadline(
        id=item_id,
        title=title,
        description=description,
        category=category,
        due_at=due_at or (now + timedelta(days=1)),
        created_at=now - timedelta(days=1),
        priority=priority,
        completed=completed,
        all_day=all_day,
    )


def test_urgency_state() -> None:
    now = datetime(2026, 6, 1, 12, 0)
    assert urgency_state(_make_deadline(due_at=now - timedelta(hours=1)), now) == "overdue"
    assert urgency_state(_make_deadline(due_at=now + timedelta(hours=5)), now) == "critical"
    assert urgency_state(_make_deadline(due_at=now + timedelta(days=2)), now) == "soon"
    assert urgency_state(_make_deadline(due_at=now + timedelta(days=10)), now) == "calm"


def test_group_for() -> None:
    now = datetime(2026, 6, 1, 12, 0)  # Monday
    assert group_for(_make_deadline(due_at=now - timedelta(minutes=1)), now) == "Overdue"
    assert group_for(_make_deadline(due_at=now + timedelta(hours=2)), now) == "Today"
    assert group_for(_make_deadline(due_at=now + timedelta(days=1)), now) == "Tomorrow"
    assert group_for(_make_deadline(due_at=now + timedelta(days=4)), now) == "This week"
    assert group_for(_make_deadline(due_at=now + timedelta(days=14)), now) == "Later"


def test_remaining_compact() -> None:
    now = datetime(2026, 6, 1, 12, 0)
    assert "45m" in remaining_compact(_make_deadline(due_at=now - timedelta(minutes=45)), now)
    assert "3h" in remaining_compact(_make_deadline(due_at=now + timedelta(hours=3, minutes=10)), now)
    assert "2d" in remaining_compact(_make_deadline(due_at=now + timedelta(days=2, hours=4)), now)


def test_progress_scale_and_sort_key() -> None:
    now = datetime(2026, 6, 1, 12, 0)
    d_low = _make_deadline(due_at=now + timedelta(days=1), priority="Low", item_id=1)
    d_high = _make_deadline(due_at=now + timedelta(days=1), priority="High", item_id=2)
    d_norm = _make_deadline(due_at=now + timedelta(days=1), priority="Normal", item_id=3)
    ordered = sorted([d_low, d_high, d_norm], key=sort_key)
    assert [d.priority for d in ordered] == ["High", "Normal", "Low"]

    scale = progress_scale([d_low], now)
    assert scale > 0


def test_deadline_matches() -> None:
    d = _make_deadline(title="CS101 Midterm", description="Chapters 1-4", category="Test")
    assert deadline_matches(d, "midterm", "All categories")
    assert deadline_matches(d, "chapters", "Test")
    assert not deadline_matches(d, "chapters", "Personal")
    assert not deadline_matches(d, "homework", "All categories")
