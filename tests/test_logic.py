"""Tests for the pure scheduling logic (run with pytest)."""

from datetime import datetime, timedelta, timezone

from custom_components.vacation_settings.logic import (
    category_phase,
    first_invalid_end,
    countdown_text,
    next_change,
    vacation_end,
    overall_status,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)


def test_phase_inactive_when_switch_off():
    assert category_phase(False, NOW - HOUR, NOW + HOUR, NOW) == "inactive"


def test_phase_scheduled_before_start():
    assert category_phase(True, NOW + HOUR, None, NOW) == "scheduled"


def test_phase_active_without_start_and_end():
    assert category_phase(True, None, None, NOW) == "active"


def test_phase_ended_after_end():
    assert category_phase(True, NOW - 2 * HOUR, NOW - HOUR, NOW) == "ended"


def test_overall_status():
    phases = {"heaters": "ended", "sockets": "active", "automations": "ended"}
    assert overall_status(phases, ["heaters", "sockets"]) == "active"
    assert overall_status(phases, ["heaters"]) == "finished"


def test_next_change_picks_earliest_future_date():
    ends = {"heaters": NOW + 3 * HOUR, "sockets": NOW + HOUR, "automations": None}
    assert next_change(True, None, ends, NOW) == NOW + HOUR
    assert next_change(False, None, ends, NOW) is None


def test_next_change_includes_end_of_pause():
    ends = {"heaters": NOW + 3 * HOUR, "sockets": None, "automations": None}
    assert next_change(True, None, ends, NOW, NOW + HOUR) == NOW + HOUR
    assert next_change(True, None, ends, NOW, NOW - HOUR) == NOW + 3 * HOUR


def test_end_must_be_after_start():
    ends = {"heaters": NOW, "sockets": None, "automations": None}
    assert first_invalid_end(NOW + HOUR, ends) == "end_heaters"
    assert first_invalid_end(NOW - HOUR, ends) is None


def test_countdown_text_uses_chosen_units():
    seconds = 2 * 86400 + 3 * 3600 + 4 * 60 + 5
    assert countdown_text(seconds, ["days", "hours"], True) == "2 Tage 3 Std"
    assert countdown_text(seconds, ["hours", "minutes"], False) == "51 h 4 min"
    assert countdown_text(90, ["days"], True) == "< 1 Tag"


def test_vacation_end_is_the_last_end():
    ends = {"heaters": NOW + HOUR, "sockets": NOW + 2 * HOUR, "automations": None}
    assert vacation_end(NOW, ends, ["heaters", "sockets"]) == (False, NOW + 2 * HOUR)
    assert vacation_end(NOW, ends, []) == (True, None)
