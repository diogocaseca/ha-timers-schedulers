"""Config and options flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TimeSelector,
)

from .const import (
    CONF_NOTIFY_TARGETS,
    CONF_QUIET_END,
    CONF_QUIET_START,
    CONF_SPEAKERS,
    CONF_TTS_ENTITY,
    DOMAIN,
)


def _notify_options(hass: HomeAssistant) -> list[SelectOptionDict]:
    """List notify actions and entities, phones first."""
    options = {
        f"notify.{service}": f"notify.{service}"
        for service in hass.services.async_services_for_domain("notify")
        if service not in ("notify", "send_message", "persistent_notification")
    }
    registry = er.async_get(hass)
    for state in hass.states.async_all("notify"):
        reg_entry = registry.async_get(state.entity_id)
        # Phones are already listed through their notify.mobile_app_* action.
        if reg_entry is None or reg_entry.platform != "mobile_app":
            options.setdefault(state.entity_id, f"{state.name} ({state.entity_id})")
    return [
        SelectOptionDict(value=value, label=label)
        for value, label in sorted(
            options.items(),
            key=lambda item: (not item[0].startswith("notify.mobile_app_"), item[0]),
        )
    ]


def _schema(hass: HomeAssistant) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(CONF_NOTIFY_TARGETS): SelectSelector(
                SelectSelectorConfig(
                    options=_notify_options(hass),
                    multiple=True,
                    custom_value=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_SPEAKERS): EntitySelector(
                EntitySelectorConfig(domain="media_player", multiple=True)
            ),
            vol.Optional(CONF_TTS_ENTITY): EntitySelector(
                EntitySelectorConfig(domain="tts")
            ),
            vol.Optional(CONF_QUIET_START): TimeSelector(),
            vol.Optional(CONF_QUIET_END): TimeSelector(),
        }
    )


def _validate(user_input: dict[str, Any]) -> dict[str, str]:
    if not user_input.get(CONF_NOTIFY_TARGETS) and not user_input.get(CONF_SPEAKERS):
        return {"base": "no_targets"}
    if user_input.get(CONF_SPEAKERS) and not user_input.get(CONF_TTS_ENTITY):
        return {CONF_TTS_ENTITY: "tts_required"}
    start, end = user_input.get(CONF_QUIET_START), user_input.get(CONF_QUIET_END)
    if start or end:
        if not start or not end or start == end:
            return {"base": "quiet_range"}
        if not user_input.get(CONF_NOTIFY_TARGETS):
            return {CONF_NOTIFY_TARGETS: "quiet_needs_phone"}
    return {}


class TimersSchedulersConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return TimersSchedulersOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the phones and speakers."""
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := _validate(user_input)):
            return self.async_create_entry(
                title="Timers & Schedulers", data={}, options=user_input
            )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                _schema(self.hass), user_input
            ),
            errors=errors,
        )


class TimersSchedulersOptionsFlow(OptionsFlow):
    """Change the phones and speakers; applies to jobs already created."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the phones and speakers."""
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := _validate(user_input)):
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _schema(self.hass),
                user_input if user_input is not None else self.config_entry.options,
            ),
            errors=errors,
        )
