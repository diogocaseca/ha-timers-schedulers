"""Tests for the config and options flows."""

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.timers_schedulers.const import DOMAIN


async def test_user_flow(hass, phone, speak):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    selector = result["data_schema"].schema["notify_targets"]
    assert [o["value"] for o in selector.config["options"]] == [
        "notify.mobile_app_pixel"
    ]
    flow_id = result["flow_id"]
    result = await hass.config_entries.flow.async_configure(flow_id, {})
    assert result["errors"] == {"base": "no_targets"}
    result = await hass.config_entries.flow.async_configure(
        flow_id, {"speakers": ["media_player.sala"]}
    )
    assert result["errors"] == {"tts_entity": "tts_required"}
    options = {
        "notify_targets": ["notify.mobile_app_pixel"],
        "speakers": ["media_player.sala"],
        "tts_entity": "tts.voice",
    }
    result = await hass.config_entries.flow.async_configure(flow_id, options)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == options


async def test_options_flow(hass, entry, phone, speak):
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"notify_targets": ["notify.mobile_app_pixel"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # Clearing the speakers really removes them.
    assert dict(entry.options) == {"notify_targets": ["notify.mobile_app_pixel"]}


async def test_quiet_hours_validation(hass, entry, speak):
    assert await hass.config_entries.async_setup(entry.entry_id)
    speakers = {"speakers": ["media_player.sala"], "tts_entity": "tts.voice"}
    phones = {"notify_targets": ["notify.mobile_app_pixel"]}
    quiet = {"quiet_start": "22:00:00", "quiet_end": "07:00:00"}
    result = await hass.config_entries.options.async_init(entry.entry_id)
    for data, errors in (
        ({**phones, "quiet_start": "22:00:00"}, {"base": "quiet_range"}),
        ({**speakers, **quiet}, {"notify_targets": "quiet_needs_phone"}),
    ):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], data
        )
        assert result["errors"] == errors
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**phones, **speakers, **quiet}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
