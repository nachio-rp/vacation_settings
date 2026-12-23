"""Status sensor of the Vacation settings integration."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CATEGORIES,
    CONF_COUNTDOWN_UNITS,
    DEFAULT_COUNTDOWN_UNITS,
    KEY_END_AUTOMATIONS,
    KEY_END_HEATERS,
    KEY_END_SOCKETS,
    KEY_START,
    STATUS_OPTIONS,
)
from .entity import VacationEntity
from .logic import countdown_text, first_invalid_end, vacation_end

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import VacationConfigEntry
    from .manager import VacationManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VacationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the status sensor."""
    manager = entry.runtime_data
    async_add_entities(
        [
            VacationStatusSensor(manager),
            PauseUntilSensor(manager),
            StartCountdownSensor(manager),
            EndCountdownSensor(manager),
            PauseCountdownSensor(manager),
        ]
    )


class _CountdownSensor(SensorEntity, VacationEntity):
    """A remaining time as text, in the units chosen in the options."""

    _attr_icon = "mdi:timer-outline"

    def __init__(self, manager: VacationManager, key: str) -> None:
        """Initialize the sensor."""
        VacationEntity.__init__(self, manager, key)

    @property
    def _units(self) -> list[str]:
        """Return the units chosen in the options."""
        options = self._manager.entry.options
        return options.get(CONF_COUNTDOWN_UNITS) or DEFAULT_COUNTDOWN_UNITS

    async def async_added_to_hass(self) -> None:
        """Count down regularly, not only when the vacation changes."""
        await super().async_added_to_hass()
        # A state is only written when the text changes.
        interval = timedelta(seconds=1 if "seconds" in self._units else 5)
        self.async_on_remove(
            async_track_time_interval(self.hass, self._async_tick, interval)
        )

    @callback
    def _async_tick(self, now: datetime) -> None:
        """Update the remaining time."""
        self.async_write_ha_state()

    def _text(self, target: datetime) -> str | None:
        """Return the time until the target, None if it has passed."""
        seconds = (target - dt_util.utcnow()).total_seconds()
        if seconds <= 0:
            return None
        german = self.hass.config.language.startswith("de")
        return countdown_text(seconds, self._units, german)


class StartCountdownSensor(_CountdownSensor):
    """Time until the vacation starts."""

    def __init__(self, manager: VacationManager) -> None:
        """Initialize the sensor."""
        super().__init__(manager, "countdown_start")

    @property
    def native_value(self) -> str | None:
        """Return the time until the start, None if nothing is scheduled."""
        manager = self._manager
        if not manager.enabled or manager.start is None:
            return None
        return self._text(manager.start)


class EndCountdownSensor(_CountdownSensor):
    """Time until the last of the ends of the running vacation."""

    def __init__(self, manager: VacationManager) -> None:
        """Initialize the sensor."""
        super().__init__(manager, "countdown_end")

    @property
    def native_value(self) -> str | None:
        """Return the remaining time, None if no vacation is running."""
        manager = self._manager
        if not manager.enabled or (
            manager.start is not None and dt_util.utcnow() < manager.start
        ):
            return None
        configured = [cat for cat in CATEGORIES if manager.devices(cat)]
        open_end, end = vacation_end(manager.start, manager.ends, configured)
        if open_end:
            german = self.hass.config.language.startswith("de")
            return "bis auf Widerruf" if german else "until cancelled"
        return self._text(end) if end is not None else None


class PauseUntilSensor(SensorEntity, VacationEntity):
    """Show until when the vacation is interrupted (empty if it is not)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, manager: VacationManager) -> None:
        """Initialize the sensor."""
        VacationEntity.__init__(self, manager, "pause_until")

    @property
    def native_value(self) -> datetime | None:
        """Return the end of the interruption, or None."""
        manager = self._manager
        return manager.pause_until if manager.pause_active else None


class VacationStatusSensor(SensorEntity, VacationEntity):
    """Show whether the vacation mode is inactive, scheduled, active or finished."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUS_OPTIONS

    def __init__(self, manager: VacationManager) -> None:
        """Initialize the sensor."""
        VacationEntity.__init__(self, manager, "status")

    @property
    def native_value(self) -> str:
        """Return the overall status."""
        return self._manager.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the phase of every category and the next change."""
        manager = self._manager
        attributes: dict[str, Any] = dict(manager.phases())
        for category in CATEGORIES:
            attributes[f"{category}_count"] = len(manager.devices(category))
        for key in (KEY_START, KEY_END_HEATERS, KEY_END_SOCKETS, KEY_END_AUTOMATIONS):
            value = manager.get_datetime(key)
            attributes[key] = dt_util.as_local(value).isoformat() if value else None
        attributes["invalid_end"] = first_invalid_end(manager.start, manager.ends)
        next_change = manager.next_change
        attributes["next_change"] = (
            dt_util.as_local(next_change).isoformat() if next_change else None
        )
        return attributes


class PauseCountdownSensor(_CountdownSensor):
    """Time until the interruption is over."""

    def __init__(self, manager: VacationManager) -> None:
        """Initialize the sensor."""
        super().__init__(manager, "countdown_pause")

    @property
    def native_value(self) -> str | None:
        """Return the remaining time, None if nothing is interrupted."""
        manager = self._manager
        if not manager.pause_active or manager.pause_until is None:
            return None
        return self._text(manager.pause_until)
