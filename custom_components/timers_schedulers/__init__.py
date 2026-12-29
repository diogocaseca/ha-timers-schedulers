"""Timers and schedules that survive Home Assistant restarts."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import CARD_URL, DOMAIN
from .manager import JobManager, get_store

type TimersConfigEntry = ConfigEntry[JobManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [
    Platform.BUTTON,
    Platform.DATE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
]


def _get_manager(hass: HomeAssistant) -> JobManager:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="not_configured"
    )


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the dashboard card and load it in the frontend."""
    if "frontend" not in hass.config.components:
        return
    integration = await async_get_integration(hass, DOMAIN)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(Path(__file__).parent / "www/card.js"), True)]
    )
    # The version makes browsers fetch the new card after an update.
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions."""

    await _async_register_card(hass)

    async def start_timer(call: ServiceCall) -> ServiceResponse:
        job = await _get_manager(hass).async_start_timer(
            timedelta(hours=call.data["hours"], minutes=call.data["minutes"]),
            call.data["message"],
            call.data["speakers"],
        )
        return job.as_dict()

    async def schedule(call: ServiceCall) -> ServiceResponse:
        job = await _get_manager(hass).async_schedule(
            call.data["time"],
            call.data["message"],
            call.data.get("date"),
            call.data["speakers"],
        )
        return job.as_dict()

    async def cancel(call: ServiceCall) -> None:
        await _get_manager(hass).async_cancel(call.data["id"])

    async def list_pending(call: ServiceCall) -> ServiceResponse:
        return {"items": [job.as_dict() for job in _get_manager(hass).pending]}

    hass.services.async_register(
        DOMAIN,
        "start_timer",
        start_timer,
        vol.Schema(
            {
                vol.Optional("hours", default=0): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=8760)
                ),
                vol.Optional("minutes", default=0): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=525600)
                ),
                vol.Required("message"): cv.string,
                vol.Optional("speakers", default=True): cv.boolean,
            }
        ),
        SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "schedule",
        schedule,
        vol.Schema(
            {
                vol.Required("time"): cv.time,
                vol.Optional("date"): cv.date,
                vol.Required("message"): cv.string,
                vol.Optional("speakers", default=True): cv.boolean,
            }
        ),
        SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, "cancel", cancel, vol.Schema({vol.Required("id"): cv.string})
    )
    hass.services.async_register(
        DOMAIN, "list", list_pending, vol.Schema({}), SupportsResponse.ONLY
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TimersConfigEntry) -> bool:
    """Set up the integration from its config entry."""
    entry.runtime_data = JobManager(hass, entry)
    await entry.runtime_data.async_load()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TimersConfigEntry) -> bool:
    """Unload the config entry; stored jobs are restored on the next load."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: TimersConfigEntry) -> None:
    """Delete the stored jobs when the integration is removed."""
    await get_store(hass).async_remove()
