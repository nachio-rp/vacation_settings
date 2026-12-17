"""Status sensor of the Vacation settings integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.util import dt as dt_util

from .const import (
    CATEGORIES,
    KEY_END_AUTOMATIONS,
    KEY_END_HEATERS,
    KEY_END_SOCKETS,
    KEY_START,
    STATUS_OPTIONS,
)
from .entity import VacationEntity
from .logic import first_invalid_end

if TYPE_CHECKING:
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
    async_add_entities([VacationStatusSensor(entry.runtime_data)])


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
