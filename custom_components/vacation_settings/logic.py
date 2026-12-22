"""Pure scheduling logic of the Vacation settings integration.

This module has no Home Assistant imports so that it is easy to test.
"""

from __future__ import annotations

from datetime import datetime

from .const import (
    CAT_AUTOMATIONS,
    CAT_HEATERS,
    CAT_SOCKETS,
    CATEGORIES,
    END_KEY_BY_CATEGORY,
    PHASE_ACTIVE,
    PHASE_ENDED,
    PHASE_INACTIVE,
    PHASE_SCHEDULED,
    STATUS_ACTIVE,
    STATUS_FINISHED,
    STATUS_INACTIVE,
    STATUS_SCHEDULED,
    UNIT_SECONDS,
)

__all__ = [
    "CAT_AUTOMATIONS",
    "CAT_HEATERS",
    "CAT_SOCKETS",
    "category_phase",
    "countdown_text",
    "vacation_end",
    "first_invalid_end",
    "next_change",
    "overall_status",
]


def category_phase(
    enabled: bool,
    start: datetime | None,
    end: datetime | None,
    now: datetime,
) -> str:
    """Return the phase of one category.

    - master switch off            -> inactive
    - start in the future          -> scheduled
    - end reached                  -> ended
    - otherwise                    -> active (no start means: right away,
                                      no end means: until cancelled)
    """
    if not enabled:
        return PHASE_INACTIVE
    if start is not None and now < start:
        return PHASE_SCHEDULED
    if end is not None and now >= end:
        return PHASE_ENDED
    return PHASE_ACTIVE


def overall_status(phases: dict[str, str], configured: list[str]) -> str:
    """Return the overall status from the phases of the categories.

    Only categories that have devices count. If no category has devices,
    all categories count so that the status still follows the dates.
    """
    relevant = [phases[cat] for cat in (configured or list(CATEGORIES))]
    if any(phase == PHASE_ACTIVE for phase in relevant):
        return STATUS_ACTIVE
    if any(phase == PHASE_SCHEDULED for phase in relevant):
        return STATUS_SCHEDULED
    if any(phase == PHASE_ENDED for phase in relevant):
        return STATUS_FINISHED
    return STATUS_INACTIVE


def next_change(
    enabled: bool,
    start: datetime | None,
    ends: dict[str, datetime | None],
    now: datetime,
    pause_until: datetime | None = None,
) -> datetime | None:
    """Return the next moment at which a phase changes, or None."""
    if not enabled:
        return None
    candidates: list[datetime] = []
    if pause_until is not None and pause_until > now:
        candidates.append(pause_until)
    if start is not None and start > now:
        candidates.append(start)
    for end in ends.values():
        if end is not None and end > now:
            candidates.append(end)
    return min(candidates) if candidates else None


def first_invalid_end(
    start: datetime | None, ends: dict[str, datetime | None]
) -> str | None:
    """Return the key of the first end that is not after the start, or None."""
    if start is None:
        return None
    for category in CATEGORIES:
        key = END_KEY_BY_CATEGORY[category]
        end = ends.get(category)
        if end is not None and end <= start:
            return key
    return None


_UNIT_LABELS = {
    # unit: (German singular, German plural, English)
    "days": ("Tag", "Tage", "d"),
    "hours": ("Std", "Std", "h"),
    "minutes": ("Min", "Min", "min"),
    "seconds": ("Sek", "Sek", "s"),
}


def countdown_text(seconds: float, units: list[str], german: bool) -> str:
    """Format a remaining duration with the chosen units.

    The largest chosen unit takes everything above it, what is smaller than
    the smallest chosen unit is cut off.
    """
    chosen = [unit for unit in UNIT_SECONDS if unit in units] or list(UNIT_SECONDS)[:3]
    remaining = max(int(seconds), 0)
    parts: list[tuple[int, str]] = []
    for unit in chosen:
        value, remaining = divmod(remaining, UNIT_SECONDS[unit])
        singular, plural, english = _UNIT_LABELS[unit]
        label = (singular if value == 1 else plural) if german else english
        parts.append((value, label))
    while len(parts) > 1 and parts[0][0] == 0:
        parts.pop(0)
    if len(parts) == 1 and parts[0][0] == 0 and seconds > 0:
        singular, _plural, english = _UNIT_LABELS[chosen[-1]]
        return f"< 1 {singular if german else english}"
    return " ".join(f"{value} {label}" for value, label in parts)


def vacation_end(
    start: datetime | None,
    ends: dict[str, datetime | None],
    categories: list[str],
) -> tuple[bool, datetime | None]:
    """Return (open_end, last_end) of the vacation.

    Only the given categories count (all if the list is empty). A category
    whose end is not after the start is never active and is ignored.
    """
    relevant = [
        ends.get(category)
        for category in (categories or list(CATEGORIES))
        if start is None or ends.get(category) is None or ends[category] > start
    ]
    if any(end is None for end in relevant):
        return True, None
    return False, max((end for end in relevant if end is not None), default=None)
