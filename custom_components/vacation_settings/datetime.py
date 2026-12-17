"""Date and time entities of the Vacation settings integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.util import dt as dt_util

from .const import KEY_END_AUTOMATIONS, KEY_END_HEATERS, KEY_END_SOCKETS, KEY_START
from .entity import VacationEntity

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import VacationConfigEntry
    from .manager import VacationManager

KEYS = (KEY_START, KEY_END_HEATERS, KEY_END_SOCKETS, KEY_END_AUTOMATIONS)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VacationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the date and time entities."""
    manager = entry.runtime_data
    async_add_entities(VacationDateTime(manager, key) for key in KEYS)


class VacationDateTime(DateTimeEntity, VacationEntity):
    """The start or one of the ends of the vacation."""

    def __init__(self, manager: VacationManager, key: str) -> None:
        """Initialize the entity."""
        VacationEntity.__init__(self, manager, key)
        self._key = key

    @property
    def native_value(self) -> datetime | None:
        """Return the date and time, or None if it is not set."""
        value = self._manager.get_datetime(self._key)
        return dt_util.as_local(value) if value is not None else None

    async def async_set_value(self, value: datetime) -> None:
        """Set a new date and time."""
        await self._manager.async_set_datetime(self._key, value)
