"""Slider for the duration of an interruption of the vacation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime

from .const import PAUSE_MAX_HOURS, PAUSE_MIN_HOURS, PAUSE_STEP_HOURS
from .entity import VacationEntity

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
    """Set up the slider."""
    async_add_entities([PauseHoursNumber(entry.runtime_data)])


class PauseHoursNumber(NumberEntity, VacationEntity):
    """How many hours the vacation is interrupted."""

    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = PAUSE_MIN_HOURS
    _attr_native_max_value = PAUSE_MAX_HOURS
    _attr_native_step = PAUSE_STEP_HOURS
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_icon = "mdi:timer-sand"

    def __init__(self, manager: VacationManager) -> None:
        """Initialize the slider."""
        VacationEntity.__init__(self, manager, "pause_hours")

    @property
    def native_value(self) -> float:
        """Return the chosen duration in hours."""
        return self._manager.pause_hours

    async def async_set_native_value(self, value: float) -> None:
        """Set the duration. A running interruption restarts with it."""
        await self._manager.async_set_pause_hours(value)
