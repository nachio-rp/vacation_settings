"""The Vacation settings integration (Urlaubseinstellungen)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import NAME
from .manager import VacationManager

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.DATETIME,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

type VacationConfigEntry = ConfigEntry[VacationManager]

# Default title of entries created up to version 0.4.0.
OLD_TITLE = "Urlaubseinstellungen"


async def async_setup_entry(hass: HomeAssistant, entry: VacationConfigEntry) -> bool:
    """Set up Vacation settings from a config entry."""
    # Only the old default title is replaced, a title chosen by the user stays.
    if entry.title == OLD_TITLE:
        hass.config_entries.async_update_entry(entry, title=NAME)

    manager = VacationManager(hass, entry)
    await manager.async_load()
    entry.runtime_data = manager

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Start working once Home Assistant has started and the devices are there.
    manager.async_start()
    entry.async_on_unload(manager.async_unload)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VacationConfigEntry) -> bool:
    """Unload a config entry. Devices stay as they are until the entry is set up again."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: VacationConfigEntry) -> None:
    """Restore all devices and delete the stored state when the entry is removed."""
    manager = VacationManager(hass, entry)
    await manager.async_load()
    await manager.async_remove()
