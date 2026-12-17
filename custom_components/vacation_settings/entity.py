"""Base entity of the Vacation settings integration."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME
from .manager import VacationManager


class VacationEntity(Entity):
    """Common base of all entities of the integration."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: VacationManager, key: str) -> None:
        """Initialize the entity."""
        self._manager = manager
        self._attr_translation_key = key
        self._attr_unique_id = f"{manager.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.entry.entry_id)},
            name=NAME,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Update this entity whenever the manager changes."""
        await super().async_added_to_hass()
        self.async_on_remove(self._manager.async_add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        """Write the new state."""
        self.async_write_ha_state()
