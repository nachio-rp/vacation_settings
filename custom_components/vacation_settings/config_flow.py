"""Config flow and options flow of the Vacation settings integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .compat import vol
from .const import (
    CAT_AUTOMATIONS,
    CAT_HEATERS,
    CAT_SOCKETS,
    CATEGORIES,
    CONF_COUNTDOWN_UNITS,
    CONF_ENTITY_ID,
    CONF_STATE,
    CONF_TEMPERATURE,
    DEFAULT_COUNTDOWN_UNITS,
    DEFAULT_MAX_TEMPERATURE,
    DEFAULT_MIN_TEMPERATURE,
    DEFAULT_TEMPERATURE,
    DOMAIN,
    NAME,
    SOCKET_OFF,
    SOCKET_ON,
    UNIT_SECONDS,
)

CONF_ENTITIES = "entities"


class VacationConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the integration. There is nothing to ask, only to confirm."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the setup."""
        if user_input is not None:
            return self.async_create_entry(
                title=NAME,
                data={},
                options={cat: [] for cat in CATEGORIES},
            )
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> VacationOptionsFlow:
        """Return the options flow."""
        return VacationOptionsFlow()


class VacationOptionsFlow(OptionsFlowWithReload):
    """Choose the heaters, sockets and automations and their values."""

    def __init__(self) -> None:
        """Initialize the flow."""
        self._options: dict[str, list[dict[str, Any]]] | None = None
        self._category: str | None = None
        self._queue: list[str] = []
        self._collected: list[dict[str, Any]] = []
        self._existing: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _working_options(self) -> dict[str, list[dict[str, Any]]]:
        """Return the working copy of the options."""
        if self._options is None:
            self._options = {
                cat: [dict(item) for item in self.config_entry.options.get(cat, [])]
                for cat in CATEGORIES
            }
            # Not a device category, but it has to survive saving.
            self._options[CONF_COUNTDOWN_UNITS] = list(
                self.config_entry.options.get(
                    CONF_COUNTDOWN_UNITS, DEFAULT_COUNTDOWN_UNITS
                )
            )
        return self._options

    def _friendly_name(self, entity_id: str) -> str:
        """Return a readable name of an entity."""
        state = self.hass.states.get(entity_id)
        if state is not None and state.name:
            return f"{state.name} ({entity_id})"
        return entity_id

    def _start_selection(self, category: str, selected: list[str]) -> None:
        """Remember the selection and the existing values of a category."""
        options = self._working_options()
        self._category = category
        self._queue = list(selected)
        self._collected = []
        self._existing = {
            item[CONF_ENTITY_ID]: item for item in options.get(category, [])
        }

    async def _async_next_value(self) -> ConfigFlowResult:
        """Ask for the value of the next device, or finish the category."""
        assert self._category is not None
        if not self._queue:
            self._working_options()[self._category] = self._collected
            return await self.async_step_init()
        if self._category == CAT_HEATERS:
            return await self.async_step_heater_value()
        if self._category == CAT_SOCKETS:
            return await self.async_step_socket_value()
        # Automations have no value, they are only disabled.
        self._collected = [{CONF_ENTITY_ID: entity_id} for entity_id in self._queue]
        self._queue = []
        return await self._async_next_value()

    # ------------------------------------------------------------------
    # Main menu
    # ------------------------------------------------------------------

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the main menu."""
        self._working_options()
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                CAT_HEATERS,
                CAT_SOCKETS,
                CAT_AUTOMATIONS,
                "countdown",
                "save",
            ],
        )

    async def async_step_countdown(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the units of the countdown sensors."""
        options = self._working_options()
        if user_input is not None:
            chosen = user_input.get(CONF_COUNTDOWN_UNITS) or DEFAULT_COUNTDOWN_UNITS
            options[CONF_COUNTDOWN_UNITS] = list(chosen)
            return await self.async_step_init()
        return self.async_show_form(
            step_id="countdown",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_COUNTDOWN_UNITS, default=options[CONF_COUNTDOWN_UNITS]
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=list(UNIT_SECONDS),
                            multiple=True,
                            mode=selector.SelectSelectorMode.LIST,
                            translation_key="countdown_unit",
                        )
                    )
                }
            ),
        )

    async def async_step_save(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save all changes as the new options."""
        return self.async_create_entry(data=self._working_options())

    # ------------------------------------------------------------------
    # Heaters
    # ------------------------------------------------------------------

    async def async_step_heaters(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the heaters."""
        options = self._working_options()
        if user_input is not None:
            self._start_selection(CAT_HEATERS, user_input.get(CONF_ENTITIES, []))
            return await self._async_next_value()
        current = [item[CONF_ENTITY_ID] for item in options[CAT_HEATERS]]
        return self.async_show_form(
            step_id=CAT_HEATERS,
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_ENTITIES, description={"suggested_value": current}
                    ): (
                        selector.EntitySelector(
                            selector.EntitySelectorConfig(
                                domain="climate", multiple=True
                            )
                        )
                    )
                }
            ),
        )

    async def async_step_heater_value(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the vacation temperature of one heater."""
        entity_id = self._queue[0]
        if user_input is not None:
            self._collected.append(
                {
                    CONF_ENTITY_ID: entity_id,
                    CONF_TEMPERATURE: float(user_input[CONF_TEMPERATURE]),
                }
            )
            self._queue.pop(0)
            return await self._async_next_value()

        state = self.hass.states.get(entity_id)
        attributes = state.attributes if state is not None else {}
        minimum = _as_float(attributes.get("min_temp"), DEFAULT_MIN_TEMPERATURE)
        maximum = _as_float(attributes.get("max_temp"), DEFAULT_MAX_TEMPERATURE)
        existing = self._existing.get(entity_id, {})
        default = _as_float(
            existing.get(CONF_TEMPERATURE),
            _as_float(attributes.get("temperature"), DEFAULT_TEMPERATURE),
        )
        default = min(max(default, minimum), maximum)
        return self.async_show_form(
            step_id="heater_value",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TEMPERATURE, default=default): (
                        selector.NumberSelector(
                            selector.NumberSelectorConfig(
                                min=minimum,
                                max=maximum,
                                step=0.5,
                                mode=selector.NumberSelectorMode.BOX,
                                unit_of_measurement="°C",
                            )
                        )
                    )
                }
            ),
            description_placeholders={"entity": self._friendly_name(entity_id)},
        )

    # ------------------------------------------------------------------
    # Sockets
    # ------------------------------------------------------------------

    async def async_step_sockets(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the sockets."""
        options = self._working_options()
        if user_input is not None:
            self._start_selection(CAT_SOCKETS, user_input.get(CONF_ENTITIES, []))
            return await self._async_next_value()
        current = [item[CONF_ENTITY_ID] for item in options[CAT_SOCKETS]]
        return self.async_show_form(
            step_id=CAT_SOCKETS,
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_ENTITIES, description={"suggested_value": current}
                    ): (
                        selector.EntitySelector(
                            selector.EntitySelectorConfig(
                                domain=["switch", "light"], multiple=True
                            )
                        )
                    )
                }
            ),
        )

    async def async_step_socket_value(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the vacation state of one socket."""
        entity_id = self._queue[0]
        if user_input is not None:
            self._collected.append(
                {CONF_ENTITY_ID: entity_id, CONF_STATE: user_input[CONF_STATE]}
            )
            self._queue.pop(0)
            return await self._async_next_value()

        default = self._existing.get(entity_id, {}).get(CONF_STATE, SOCKET_OFF)
        return self.async_show_form(
            step_id="socket_value",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATE, default=default): (
                        selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[SOCKET_ON, SOCKET_OFF],
                                mode=selector.SelectSelectorMode.DROPDOWN,
                                translation_key="socket_state",
                            )
                        )
                    )
                }
            ),
            description_placeholders={"entity": self._friendly_name(entity_id)},
        )

    # ------------------------------------------------------------------
    # Automations
    # ------------------------------------------------------------------

    async def async_step_automations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the automations that are disabled during the vacation."""
        options = self._working_options()
        if user_input is not None:
            self._start_selection(CAT_AUTOMATIONS, user_input.get(CONF_ENTITIES, []))
            return await self._async_next_value()
        current = [item[CONF_ENTITY_ID] for item in options[CAT_AUTOMATIONS]]
        return self.async_show_form(
            step_id=CAT_AUTOMATIONS,
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_ENTITIES, description={"suggested_value": current}
                    ): (
                        selector.EntitySelector(
                            selector.EntitySelectorConfig(
                                domain="automation", multiple=True
                            )
                        )
                    )
                }
            ),
        )


def _as_float(value: Any, default: float) -> float:
    """Convert a value to float, or return the default."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
