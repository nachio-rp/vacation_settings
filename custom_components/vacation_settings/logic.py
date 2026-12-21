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
)

__all__ = [
    "CAT_AUTOMATIONS",
    "CAT_HEATERS",
    "CAT_SOCKETS",
    "category_phase",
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
