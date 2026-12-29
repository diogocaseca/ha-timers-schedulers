"""Fixtures."""

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.timers_schedulers.const import DOMAIN


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Load integrations from custom_components."""


@pytest.fixture
async def phone(hass):
    """Calls received by the phone."""
    return async_mock_service(hass, "notify", "mobile_app_pixel")


@pytest.fixture
async def speak(hass):
    """Calls received by the speaker."""
    hass.states.async_set("tts.voice", "unknown")
    hass.states.async_set("media_player.sala", "idle")
    return async_mock_service(hass, "tts", "speak")


@pytest.fixture
def entry(hass):
    """A configured, not yet loaded, entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={
            "notify_targets": ["notify.mobile_app_pixel"],
            "speakers": ["media_player.sala"],
            "tts_entity": "tts.voice",
        },
    )
    entry.add_to_hass(hass)
    return entry
