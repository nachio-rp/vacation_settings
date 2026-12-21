"""The main switch of the Vacation settings integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity

from .entity import VacationEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import VacationConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VacationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch."""
    manager = entry.runtime_data
    async_add_entities([VacationModeSwitch(manager), VacationPauseSwitch(manager)])


class VacationModeSwitch(SwitchEntity, VacationEntity):
    """Switch the vacation mode on. Switching it off cancels the vacation."""

    def __init__(self, manager) -> None:  # noqa: ANN001
        """Initialize the switch."""
        VacationEntity.__init__(self, manager, "vacation_mode")

    @property
    def is_on(self) -> bool:
        """Return whether the vacation mode is switched on."""
        return self._manager.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Switch the vacation mode on."""
        await self._manager.async_set_enabled(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Cancel the vacation: restore everything."""
        await self._manager.async_set_enabled(False)


class VacationPauseSwitch(SwitchEntity, VacationEntity):
    """Interrupt the vacation for the chosen hours. Off returns to vacation."""

    _attr_icon = "mdi:pause-circle-outline"

    def __init__(self, manager) -> None:  # noqa: ANN001
        """Initialize the switch."""
        VacationEntity.__init__(self, manager, "pause")

    @property
    def is_on(self) -> bool:
        """Return whether the vacation is interrupted right now."""
        return self._manager.pause_active

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Interrupt the vacation: heaters, sockets and automations back to normal."""
        await self._manager.async_set_pause(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Return to the vacation right away."""
        await self._manager.async_set_pause(False)
