"""The manager that runs the vacation mode."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CAT_AUTOMATIONS,
    CAT_HEATERS,
    CAT_SOCKETS,
    CATEGORIES,
    CATEGORY_BY_END_KEY,
    CONF_ENTITY_ID,
    CONF_STATE,
    CONF_TEMPERATURE,
    DEFAULT_MAX_TEMPERATURE,
    DEFAULT_MIN_TEMPERATURE,
    DOMAIN,
    END_KEY_BY_CATEGORY,
    KEY_START,
    LOOP_GUARD_DELAY,
    LOOP_GUARD_MAX_CORRECTIONS,
    LOOP_GUARD_WINDOW,
    PAUSE_DEFAULT_HOURS,
    PAUSE_MAX_HOURS,
    PAUSE_MIN_HOURS,
    PHASE_ACTIVE,
    RESTORE_RETRY_ATTEMPTS,
    RESTORE_RETRY_DELAY,
    SOCKET_OFF,
    SOCKET_ON,
    STATUS_PAUSED,
    STORAGE_VERSION,
    TEMPERATURE_TOLERANCE,
)
from .logic import category_phase, first_invalid_end, next_change, overall_status

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import Event, EventStateChangedData

_LOGGER = logging.getLogger(__name__)

_UNUSABLE_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


def _parse_datetime(value: str | None) -> datetime | None:
    """Parse a stored ISO string into an aware datetime."""
    if not value:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    return dt_util.as_utc(parsed)


class VacationManager:
    """Hold the vacation state and enforce the rules on the devices."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the manager."""
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )

        # Persistent state.
        self.enabled = False
        self.start: datetime | None = None
        self.ends: dict[str, datetime | None] = dict.fromkeys(CATEGORIES)
        # Original values remembered at the start of the vacation.
        self.snapshots: dict[str, dict[str, Any]] = {cat: {} for cat in CATEGORIES}
        # Whether the rules of a category are currently applied.
        self.applied: dict[str, bool] = dict.fromkeys(CATEGORIES, False)
        # Interruption of the vacation: until when, for how many hours it is
        # started, and the categories that are currently set to the normal state.
        self.pause_until: datetime | None = None
        self.pause_hours = PAUSE_DEFAULT_HOURS
        self.paused: set[str] = set()

        # Runtime state.
        self._lock = asyncio.Lock()
        self._started = False
        self._listeners: list[CALLBACK_TYPE] = []
        self._unsub_started: CALLBACK_TYPE | None = None
        self._unsub_timer: CALLBACK_TYPE | None = None
        self._unsub_states: dict[str, CALLBACK_TYPE] = {}
        self._corrections: dict[str, deque[float]] = {}
        self._loop_retries: dict[str, CALLBACK_TYPE] = {}
        self._restore_retries: dict[str, CALLBACK_TYPE] = {}

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def async_load(self) -> None:
        """Load the persistent state."""
        data = await self._store.async_load() or {}
        self.enabled = bool(data.get("enabled", False))
        self.start = _parse_datetime(data.get("start"))
        stored_ends = data.get("ends", {})
        self.ends = {cat: _parse_datetime(stored_ends.get(cat)) for cat in CATEGORIES}
        stored_snapshots = data.get("snapshots", {})
        self.snapshots = {
            cat: dict(stored_snapshots.get(cat, {})) for cat in CATEGORIES
        }
        stored_applied = data.get("applied", {})
        self.applied = {cat: bool(stored_applied.get(cat, False)) for cat in CATEGORIES}
        self.pause_until = _parse_datetime(data.get("pause_until"))
        self.pause_hours = _as_float(data.get("pause_hours"), PAUSE_DEFAULT_HOURS)
        self.paused = {cat for cat in data.get("paused", []) if cat in CATEGORIES}

    async def _async_save(self) -> None:
        """Save the persistent state."""
        await self._store.async_save(
            {
                "enabled": self.enabled,
                "start": self.start.isoformat() if self.start else None,
                "ends": {
                    cat: end.isoformat() if end else None
                    for cat, end in self.ends.items()
                },
                "snapshots": self.snapshots,
                "applied": self.applied,
                "pause_until": self.pause_until.isoformat() if self.pause_until else None,
                "pause_hours": self.pause_hours,
                "paused": sorted(self.paused),
            }
        )

    @callback
    def async_start(self) -> None:
        """Start working once Home Assistant has started."""
        self._unsub_started = async_at_started(self.hass, self._async_started)

    async def _async_started(self, hass: HomeAssistant) -> None:
        """Home Assistant has started, devices are available now."""
        self._started = True
        await self.async_evaluate()

    @callback
    def async_unload(self) -> None:
        """Stop all listeners and timers. Does not restore any device."""
        if self._unsub_started is not None:
            self._unsub_started()
            self._unsub_started = None
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        for category in list(self._unsub_states):
            self._unsubscribe(category)
        for unsub in (*self._loop_retries.values(), *self._restore_retries.values()):
            unsub()
        self._loop_retries.clear()
        self._restore_retries.clear()
        self._listeners.clear()

    async def async_remove(self) -> None:
        """Restore everything and delete the stored state (entry removed)."""
        self._started = True
        self.enabled = False
        await self.async_evaluate()
        await self._store.async_remove()
        self.async_unload()

    # ------------------------------------------------------------------
    # Listeners of the entities
    # ------------------------------------------------------------------

    @callback
    def async_add_listener(self, update_callback: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Register a callback that is called when the state changed."""
        self._listeners.append(update_callback)

        @callback
        def remove() -> None:
            if update_callback in self._listeners:
                self._listeners.remove(update_callback)

        return remove

    @callback
    def _notify(self) -> None:
        """Tell the entities that something changed."""
        for update_callback in list(self._listeners):
            update_callback()

    # ------------------------------------------------------------------
    # Configured devices and derived values
    # ------------------------------------------------------------------

    def devices(self, category: str) -> dict[str, Any]:
        """Return the configured devices of a category: entity_id -> value."""
        items = self.entry.options.get(category, [])
        if category == CAT_HEATERS:
            return {
                item[CONF_ENTITY_ID]: float(item[CONF_TEMPERATURE]) for item in items
            }
        if category == CAT_SOCKETS:
            return {item[CONF_ENTITY_ID]: item[CONF_STATE] for item in items}
        return {item[CONF_ENTITY_ID]: None for item in items}

    def _category_of(self, entity_id: str) -> str | None:
        """Return the category an entity is configured in."""
        for category in CATEGORIES:
            if entity_id in self.devices(category):
                return category
        return None

    def phase(self, category: str, now: datetime | None = None) -> str:
        """Return the phase of a category."""
        return category_phase(
            self.enabled,
            self.start,
            self.ends[category],
            now or dt_util.utcnow(),
        )

    def phases(self, now: datetime | None = None) -> dict[str, str]:
        """Return the phase of every category."""
        now = now or dt_util.utcnow()
        return {cat: self.phase(cat, now) for cat in CATEGORIES}

    @property
    def status(self) -> str:
        """Return the overall status."""
        if self.pause_active:
            return STATUS_PAUSED
        configured = [cat for cat in CATEGORIES if self.devices(cat)]
        return overall_status(self.phases(), configured)

    @property
    def next_change(self) -> datetime | None:
        """Return the next moment at which a phase changes."""
        return next_change(
            self.enabled,
            self.start,
            self.ends,
            dt_util.utcnow(),
            self.pause_until,
        )

    @property
    def pause_active(self) -> bool:
        """Return whether the vacation is interrupted right now."""
        return (
            self.enabled
            and self.pause_until is not None
            and dt_util.utcnow() < self.pause_until
        )

    def get_datetime(self, key: str) -> datetime | None:
        """Return the value of one of the datetime entities."""
        if key == KEY_START:
            return self.start
        return self.ends[CATEGORY_BY_END_KEY[key]]

    # ------------------------------------------------------------------
    # Changes made by the user
    # ------------------------------------------------------------------

    async def async_set_enabled(self, enabled: bool) -> None:
        """Switch the vacation mode on or off. Off cancels everything."""
        self.enabled = enabled
        self.pause_until = None
        await self._async_save()
        await self.async_evaluate()

    async def async_set_pause(self, active: bool) -> None:
        """Interrupt the vacation for the chosen hours, or end the interruption."""
        if active:
            if not self.enabled or not any(self.applied.values()):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="pause_needs_vacation"
                )
            self.pause_until = dt_util.utcnow() + timedelta(hours=self.pause_hours)
        else:
            self.pause_until = None
        await self._async_save()
        await self.async_evaluate()

    async def async_set_pause_hours(self, hours: float) -> None:
        """Set the duration of the interruption (restarts a running one)."""
        self.pause_hours = min(max(float(hours), PAUSE_MIN_HOURS), PAUSE_MAX_HOURS)
        if self.pause_active:
            self.pause_until = dt_util.utcnow() + timedelta(hours=self.pause_hours)
        await self._async_save()
        await self.async_evaluate()

    async def async_set_datetime(self, key: str, value: datetime | None) -> None:
        """Set the start or one of the ends. None clears the value."""
        value = dt_util.as_utc(value) if value is not None else None
        start = self.start
        ends = dict(self.ends)
        if key == KEY_START:
            start = value
        else:
            ends[CATEGORY_BY_END_KEY[key]] = value

        # Values are always accepted. The date and time pickers of Home Assistant
        # send the date first (with 00:00), so an exception here would make it
        # impossible to enter an end on the same day as the start. An end that
        # is not after the start is shown in the status sensor instead.
        self.start = start
        self.ends = ends
        invalid = first_invalid_end(start, ends)
        if invalid is not None:
            _LOGGER.warning(
                "%s is not after the start, that category will not be active", invalid
            )
        await self._async_save()
        await self.async_evaluate()

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------

    async def async_evaluate(self) -> None:
        """Bring the devices in line with the current dates and switch."""
        if not self._started:
            self._notify()
            return
        async with self._lock:
            now = dt_util.utcnow()
            if self.pause_until is not None and (
                not self.enabled or now >= self.pause_until
            ):
                # The interruption is over (or the vacation was cancelled).
                self.pause_until = None
                await self._async_save()
            paused = self.pause_until is not None
            for category in CATEGORIES:
                phase = self.phase(category, now)
                if phase == PHASE_ACTIVE:
                    if self.applied[category]:
                        if paused:
                            if category not in self.paused:
                                await self._pause(category)
                        elif category in self.paused:
                            await self._resume(category)
                        else:
                            await self._reconcile(category)
                    elif not paused:
                        await self._activate(category)
                elif self.applied[category]:
                    await self._deactivate(category)
            self._schedule_next(now)
        self._notify()

    @callback
    def _schedule_next(self, now: datetime) -> None:
        """Schedule the next evaluation at the next date."""
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        when = next_change(self.enabled, self.start, self.ends, now, self.pause_until)
        if when is not None:
            self._unsub_timer = async_track_point_in_time(
                self.hass, self._async_timer_fired, when
            )

    async def _async_timer_fired(self, now: datetime) -> None:
        """A date was reached."""
        self._unsub_timer = None
        await self.async_evaluate()

    # ------------------------------------------------------------------
    # Applying and restoring
    # ------------------------------------------------------------------

    async def _activate(self, category: str) -> None:
        """Start enforcing the rules of a category."""
        _LOGGER.info("Vacation mode starts for %s", category)
        self.applied[category] = True
        self.snapshots[category] = {}
        await self._async_save()
        self._subscribe(category)
        for entity_id in self.devices(category):
            await self._enforce(category, entity_id)

    async def _reconcile(self, category: str) -> None:
        """Apply changed options while the rules are active."""
        devices = self.devices(category)
        snapshots = self.snapshots[category]
        removed = [entity_id for entity_id in snapshots if entity_id not in devices]
        for entity_id in removed:
            await self._restore(category, entity_id, snapshots.pop(entity_id))
        if removed:
            await self._async_save()
        self._subscribe(category)
        for entity_id in devices:
            await self._enforce(category, entity_id)

    async def _deactivate(self, category: str) -> None:
        """Stop enforcing and restore the original state of a category."""
        _LOGGER.info("Vacation mode ends for %s, restoring devices", category)
        self._unsubscribe(category)
        snapshots = self.snapshots[category]
        for entity_id, original in list(snapshots.items()):
            self._cancel_loop_retry(entity_id)
            await self._restore(category, entity_id, original)
        self.snapshots[category] = {}
        self.applied[category] = False
        self.paused.discard(category)
        await self._async_save()

    async def _pause(self, category: str) -> None:
        """Interrupt the vacation: put the devices of a category to normal.

        The original values stay remembered, so that the real end of the
        vacation still restores the state from before the vacation.
        """
        _LOGGER.info("Vacation is interrupted for %s", category)
        self._unsubscribe(category)
        devices = self.devices(category)
        for entity_id in devices:
            self._cancel_loop_retry(entity_id)
        if category == CAT_SOCKETS:
            for entity_id in devices:
                await self._restore(category, entity_id, SOCKET_ON)
        else:
            for entity_id, original in list(self.snapshots[category].items()):
                await self._restore(category, entity_id, original)
        self.paused.add(category)
        await self._async_save()

    async def _resume(self, category: str) -> None:
        """The interruption is over: enforce the vacation state again."""
        _LOGGER.info("Vacation continues for %s", category)
        self.paused.discard(category)
        for entity_id in self.devices(category):
            unsub = self._restore_retries.pop(entity_id, None)
            if unsub is not None:
                unsub()
            self._corrections.pop(entity_id, None)
        await self._async_save()
        self._subscribe(category)
        for entity_id in self.devices(category):
            await self._enforce(category, entity_id)

    # ------------------------------------------------------------------
    # State listeners
    # ------------------------------------------------------------------

    @callback
    def _subscribe(self, category: str) -> None:
        """Listen to the devices of a category."""
        self._unsubscribe(category)
        entity_ids = list(self.devices(category))
        if entity_ids:
            self._unsub_states[category] = async_track_state_change_event(
                self.hass, entity_ids, self._async_state_changed
            )

    @callback
    def _unsubscribe(self, category: str) -> None:
        """Stop listening to the devices of a category."""
        unsub = self._unsub_states.pop(category, None)
        if unsub is not None:
            unsub()

    async def _async_state_changed(self, event: Event[EventStateChangedData]) -> None:
        """A configured device changed, enforce the rule again."""
        entity_id = event.data["entity_id"]
        category = self._category_of(entity_id)
        if category is None:
            return
        async with self._lock:
            await self._enforce(category, entity_id)

    # ------------------------------------------------------------------
    # Enforcement of one device
    # ------------------------------------------------------------------

    @staticmethod
    def _snapshot_value(category: str, state: State) -> Any:
        """Return the original value that has to be restored later."""
        if category == CAT_HEATERS:
            temperature = state.attributes.get("temperature")
            try:
                return float(temperature) if temperature is not None else None
            except (TypeError, ValueError):
                return None
        if category == CAT_SOCKETS:
            return state.state if state.state in (SOCKET_ON, SOCKET_OFF) else None
        return state.state == "on"

    @staticmethod
    def _needed_action(
        category: str, entity_id: str, state: State, wanted: Any
    ) -> tuple[str, str, dict[str, Any]] | None:
        """Return the service call that is needed, or None if state is right."""
        if category == CAT_HEATERS:
            minimum = _as_float(
                state.attributes.get("min_temp"), DEFAULT_MIN_TEMPERATURE
            )
            maximum = _as_float(
                state.attributes.get("max_temp"), DEFAULT_MAX_TEMPERATURE
            )
            target = min(max(float(wanted), minimum), maximum)
            current = state.attributes.get("temperature")
            if current is None:
                # The heater has no target temperature (e.g. it is off).
                return None
            try:
                if abs(float(current) - target) < TEMPERATURE_TOLERANCE:
                    return None
            except (TypeError, ValueError):
                return None
            return (
                "climate",
                "set_temperature",
                {"entity_id": entity_id, "temperature": target},
            )
        if category == CAT_SOCKETS:
            if state.state == wanted:
                return None
            service = "turn_on" if wanted == SOCKET_ON else "turn_off"
            return (entity_id.split(".", maxsplit=1)[0], service, {"entity_id": entity_id})
        if state.state == "on":
            return ("automation", "turn_off", {"entity_id": entity_id})
        return None

    async def _enforce(self, category: str, entity_id: str) -> None:
        """Make sure one device is in the vacation state."""
        if not self.applied[category]:
            return
        devices = self.devices(category)
        if entity_id not in devices:
            return
        state = self.hass.states.get(entity_id)
        if state is None or state.state in _UNUSABLE_STATES:
            # Not reachable now. We enforce as soon as it comes back.
            return

        snapshots = self.snapshots[category]
        if entity_id not in snapshots:
            snapshots[entity_id] = self._snapshot_value(category, state)
            await self._async_save()

        action = self._needed_action(category, entity_id, state, devices[entity_id])
        if action is None:
            return
        if not self._allow_correction(category, entity_id):
            return
        await self._call(*action)

    def _allow_correction(self, category: str, entity_id: str) -> bool:
        """Loop protection: return False if we would correct too often."""
        now = self.hass.loop.time()
        times = self._corrections.setdefault(entity_id, deque())
        while times and now - times[0] > LOOP_GUARD_WINDOW:
            times.popleft()
        if len(times) >= LOOP_GUARD_MAX_CORRECTIONS:
            if entity_id not in self._loop_retries:
                _LOGGER.warning(
                    "%s was changed %s times within %s seconds. Another system "
                    "seems to change it back. Waiting %s seconds before the "
                    "next correction",
                    entity_id,
                    LOOP_GUARD_MAX_CORRECTIONS,
                    LOOP_GUARD_WINDOW,
                    LOOP_GUARD_DELAY,
                )
                self._schedule_loop_retry(category, entity_id)
            return False
        times.append(now)
        return True

    @callback
    def _schedule_loop_retry(self, category: str, entity_id: str) -> None:
        """Try again after a pause."""

        async def _retry(_now: datetime) -> None:
            self._loop_retries.pop(entity_id, None)
            self._corrections.pop(entity_id, None)
            async with self._lock:
                await self._enforce(category, entity_id)

        self._loop_retries[entity_id] = async_call_later(
            self.hass, LOOP_GUARD_DELAY, _retry
        )

    @callback
    def _cancel_loop_retry(self, entity_id: str) -> None:
        """Forget a pending loop protection retry."""
        unsub = self._loop_retries.pop(entity_id, None)
        if unsub is not None:
            unsub()
        self._corrections.pop(entity_id, None)

    # ------------------------------------------------------------------
    # Restoring one device
    # ------------------------------------------------------------------

    async def _restore(self, category: str, entity_id: str, original: Any) -> None:
        """Put one device back to its original state."""
        await self._restore_attempt(category, entity_id, original, attempt=1)

    async def _restore_attempt(
        self, category: str, entity_id: str, original: Any, attempt: int
    ) -> None:
        """Try to restore a device, and try again later if it is unreachable."""
        state = self.hass.states.get(entity_id)
        if state is None or state.state in _UNUSABLE_STATES:
            if attempt > RESTORE_RETRY_ATTEMPTS:
                _LOGGER.warning(
                    "Giving up restoring %s, it stayed unavailable", entity_id
                )
                return
            _LOGGER.warning(
                "Cannot restore %s now, it is unavailable. Trying again later",
                entity_id,
            )

            async def _retry(_now: datetime) -> None:
                self._restore_retries.pop(entity_id, None)
                await self._restore_attempt(category, entity_id, original, attempt + 1)

            previous = self._restore_retries.pop(entity_id, None)
            if previous is not None:
                previous()
            self._restore_retries[entity_id] = async_call_later(
                self.hass, RESTORE_RETRY_DELAY, _retry
            )
            return

        if category == CAT_HEATERS:
            if original is None:
                return
            await self._call(
                "climate",
                "set_temperature",
                {"entity_id": entity_id, "temperature": float(original)},
            )
        elif category == CAT_SOCKETS:
            if original not in (SOCKET_ON, SOCKET_OFF) or state.state == original:
                return
            service = "turn_on" if original == SOCKET_ON else "turn_off"
            await self._call(
                entity_id.split(".", maxsplit=1)[0], service, {"entity_id": entity_id}
            )
        elif original is True and state.state != "on":
            await self._call("automation", "turn_on", {"entity_id": entity_id})

    async def _call(self, domain: str, service: str, data: dict[str, Any]) -> None:
        """Call a service and log, but never raise, if it fails."""
        _LOGGER.debug("Calling %s.%s with %s", domain, service, data)
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except HomeAssistantError as err:
            _LOGGER.warning(
                "Calling %s.%s for %s failed: %s",
                domain,
                service,
                data.get("entity_id"),
                err,
            )


def _as_float(value: Any, default: float) -> float:
    """Convert a value to float, or return the default."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


__all__ = ["END_KEY_BY_CATEGORY", "VacationManager"]
