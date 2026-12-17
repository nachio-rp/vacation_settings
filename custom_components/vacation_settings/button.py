"""Buttons of the Vacation settings integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity

from .const import KEY_END_AUTOMATIONS, KEY_END_HEATERS, KEY_END_SOCKETS
from .entity import VacationEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import VacationConfigEntry
    from .manager import VacationManager

# Entity key of the button -> key of the end that it clears.
BUTTONS = {
    "clear_end_heaters": KEY_END_HEATERS,
    "clear_end_sockets": KEY_END_SOCKETS,
    "clear_end_automations": KEY_END_AUTOMATIONS,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VacationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons."""
    manager = entry.runtime_data
    async_add_entities(
        VacationClearEndButton(manager, key, end_key)
        for key, end_key in BUTTONS.items()
    )


class VacationClearEndButton(ButtonEntity, VacationEntity):
    """Clear an end date: the rules then apply until the vacation is cancelled."""

    def __init__(self, manager: VacationManager, key: str, end_key: str) -> None:
        """Initialize the button."""
        VacationEntity.__init__(self, manager, key)
        self._end_key = end_key

    async def async_press(self) -> None:
        """Clear the end date."""
        await self._manager.async_set_datetime(self._end_key, None)
