"""Tests for creation, delivery and persistence."""

from datetime import timedelta

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.timers_schedulers import manager
from custom_components.timers_schedulers.const import DOMAIN

START = "2026-12-29 12:00:00+00:00"


@pytest.fixture(autouse=True)
async def _clock(hass, freezer):
    await hass.config.async_set_time_zone("America/Cuiaba")  # UTC-4: 08:00 local
    freezer.move_to(START)


async def setup(hass, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def advance(hass, freezer, **delta):
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


async def call(hass, service, **data):
    return await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=service != "cancel"
    )


async def press(hass, key):
    await hass.services.async_call(
        "button", "press", {"entity_id": f"button.{DOMAIN}_{key}"}, blocking=True
    )


async def fill(hass, hours, minutes, message):
    for key, value in (("hours", hours), ("minutes", minutes)):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": f"number.{DOMAIN}_{key}", "value": value},
            blocking=True,
        )
    await hass.services.async_call(
        "text",
        "set_value",
        {"entity_id": f"text.{DOMAIN}_message", "value": message},
        blocking=True,
    )


def stored(hass_storage):
    return hass_storage[DOMAIN]["data"]["jobs"]


async def test_timer_from_form(hass, entry, phone, speak, freezer, hass_storage):
    await setup(hass, entry)
    await fill(hass, 0, 10, "Tirar o bolo")
    await press(hass, "start_timer")

    assert hass.states.get(f"sensor.{DOMAIN}_active").state == "1"
    assert hass.states.get(f"sensor.{DOMAIN}_next").state == "2026-12-29T12:10:00+00:00"
    assert hass.states.get(f"text.{DOMAIN}_message").state == ""
    assert hass.states.get(f"number.{DOMAIN}_minutes").state == "0"

    await advance(hass, freezer, minutes=9, seconds=58)
    assert not phone and not speak

    await advance(hass, freezer, seconds=3)
    assert len(phone) == len(speak) == 1
    assert phone[0].data["message"] == "Tirar o bolo"
    assert phone[0].data["title"].endswith("29/12/2026 08:10")
    assert phone[0].data["data"] == {"ttl": 0, "priority": "high"}
    assert speak[0].data["message"] == "Tirar o bolo"
    assert speak[0].data["media_player_entity_id"] == "media_player.sala"
    assert hass.states.get(f"sensor.{DOMAIN}_active").state == "0"
    assert stored(hass_storage) == []


@pytest.mark.parametrize(
    ("hours", "minutes", "due"),
    [
        (14, 30, "2026-12-29T18:30:00+00:00"),  # Later today.
        (7, 0, "2026-12-30T11:00:00+00:00"),  # Already passed: tomorrow.
        (8, 0, "2026-12-30T12:00:00+00:00"),  # Right now: tomorrow.
        (0, 0, "2026-12-30T04:00:00+00:00"),  # Midnight.
    ],
)
async def test_schedule_from_form(hass, entry, hours, minutes, due):
    await setup(hass, entry)
    await fill(hass, hours, minutes, "Remédio")
    await press(hass, "schedule")
    assert hass.states.get(f"sensor.{DOMAIN}_next").state == due


async def test_schedule_with_date(hass, entry, phone, speak, freezer):
    await setup(hass, entry)
    await fill(hass, 9, 15, "Dentista")
    await hass.services.async_call(
        "date",
        "set_value",
        {"entity_id": f"date.{DOMAIN}_date", "date": "2027-01-05"},
        blocking=True,
    )
    await press(hass, "schedule")
    assert hass.states.get(f"date.{DOMAIN}_date").state == "unknown"
    assert hass.states.get(f"sensor.{DOMAIN}_next").state == "2027-01-05T13:15:00+00:00"

    job = await call(hass, "schedule", date="2026-12-29", time="08:01", message="hoje")
    assert job["due"] == "2026-12-29T12:01:00+00:00"
    for past in (
        {"date": "2026-12-29", "time": "07:59"},
        {"date": "2026-12-28", "time": "23:00"},
    ):
        with pytest.raises(ServiceValidationError):
            await call(hass, "schedule", message="x", **past)

    await advance(hass, freezer, days=6, hours=23)
    assert [c.data["message"] for c in phone] == ["hoje"]
    await advance(hass, freezer, hours=3)
    assert [c.data["message"] for c in phone] == ["hoje", "Dentista"]


async def test_jobs_survive_restart(hass, entry, phone, speak, freezer, hass_storage):
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=30, message="timer")
    await call(hass, "schedule", time="14:30", message="agendado")
    # On disk immediately, so even a power cut does not lose them.
    assert [job["message"] for job in stored(hass_storage)] == ["timer", "agendado"]

    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(timedelta(minutes=10))
    await setup(hass, entry)
    assert hass.states.get(f"sensor.{DOMAIN}_active").state == "2"

    await advance(hass, freezer, minutes=19)
    assert not phone
    # The countdown kept running while Home Assistant was down.
    await advance(hass, freezer, minutes=1, seconds=1)
    assert [c.data["message"] for c in phone] == ["timer"]
    await advance(hass, freezer, hours=6)
    assert [c.data["message"] for c in phone] == ["timer", "agendado"]
    assert len(speak) == 2


async def test_overdue_job_delivered_after_startup(
    hass, entry, phone, speak, hass_storage
):
    hass_storage[DOMAIN] = {
        "version": 1,
        "key": DOMAIN,
        "data": {
            "jobs": [
                {
                    "id": "abc",
                    "kind": "timer",
                    "message": "perdido",
                    "due": "2026-12-29T11:00:00+00:00",
                }
            ]
        },
    }
    hass.set_state(CoreState.starting)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not phone and not speak  # Phones and speakers may not be ready yet.

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(phone) == len(speak) == 1
    assert phone[0].data["title"].endswith("29/12/2026 07:00")
    assert stored(hass_storage) == []


async def test_job_kept_when_stopped_during_delivery(
    hass, entry, phone, speak, freezer, hass_storage
):
    hass.states.async_set("media_player.sala", "unavailable")
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=1, message="oi")
    freezer.tick(timedelta(minutes=2))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()  # Still waiting for the speaker.
    assert len(phone) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert len(stored(hass_storage)) == 1

    hass.states.async_set("media_player.sala", "idle")
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(speak) == 1
    assert stored(hass_storage) == []


async def test_one_failing_target_does_not_affect_others(
    hass, entry, speak, freezer, monkeypatch
):
    monkeypatch.setattr(manager, "TARGET_READY_TIMEOUT", 0)
    async_mock_service(
        hass, "notify", "mobile_app_pixel", raise_exception=HomeAssistantError("boom")
    )
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "speakers": ["media_player.desligada", "media_player.sala"],
        },
    )
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=1, message="oi")
    await advance(hass, freezer, minutes=2)
    assert [c.data["media_player_entity_id"] for c in speak] == ["media_player.sala"]


async def test_fallback_when_nothing_works(hass, entry, freezer, monkeypatch):
    monkeypatch.setattr(manager, "TARGET_READY_TIMEOUT", 0)
    created = []
    monkeypatch.setattr(
        manager.persistent_notification, "async_create", lambda *a: created.append(a[1])
    )
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=1, message="oi")
    await advance(hass, freezer, minutes=2)
    assert created == ["oi"]


async def test_notify_entity_and_options_change(hass, entry, freezer):
    send = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.tablet", "unknown")
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=1, message="oi")
    # Applies to timers already running.
    hass.config_entries.async_update_entry(
        entry, options={"notify_targets": ["notify.tablet"]}
    )
    await advance(hass, freezer, minutes=2)
    assert send[0].data["entity_id"] == ["notify.tablet"] or (
        send[0].data["entity_id"] == "notify.tablet"
    )
    assert "data" not in send[0].data


async def test_cancel_selected(hass, entry, phone, speak, freezer, hass_storage):
    await setup(hass, entry)
    for _ in range(2):
        await call(hass, "start_timer", minutes=5, message="igual")
    select = f"select.{DOMAIN}_pending"
    options = hass.states.get(select).attributes["options"]
    assert len(set(options)) == 2

    with pytest.raises(ServiceValidationError):
        await press(hass, "cancel")

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": select, "option": options[1]},
        blocking=True,
    )
    await press(hass, "cancel")
    assert len(stored(hass_storage)) == 1
    assert hass.states.get(select).state == "unknown"
    await advance(hass, freezer, minutes=6)
    assert len(phone) == 1


async def test_actions(hass, entry):
    await setup(hass, entry)
    job = await call(hass, "start_timer", hours=1, minutes=90, message="oi")
    assert job["due"] == "2026-12-29T14:30:00+00:00"
    assert (await call(hass, "list")) == {"items": [job]}
    await call(hass, "cancel", id=job["id"])
    assert (await call(hass, "list")) == {"items": []}
    with pytest.raises(ServiceValidationError):
        await call(hass, "cancel", id=job["id"])


async def test_invalid_input(hass, entry):
    await setup(hass, entry)
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_timer", message="sem tempo")
    with pytest.raises(ServiceValidationError):
        await call(hass, "schedule", time="10:00", message="  ")
    assert hass.states.get(f"sensor.{DOMAIN}_active").state == "0"


async def test_remove_deletes_storage(hass, entry, hass_storage):
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=5, message="oi")
    await hass.config_entries.async_remove(entry.entry_id)
    assert DOMAIN not in hass_storage


@pytest.mark.parametrize(
    ("start", "end", "spoken"),
    [
        # Delivered at 08:02 local time.
        ("22:00:00", "07:00:00", 1),
        ("22:00:00", "09:00:00", 0),
        ("08:00:00", "09:00:00", 0),
        ("08:02:00", "22:00:00", 0),
        ("22:00:00", "08:02:00", 1),
        ("09:00:00", "22:00:00", 1),
        ("07:00:00", "06:00:00", 0),
    ],
)
async def test_quiet_hours(hass, entry, phone, speak, freezer, start, end, spoken):
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "quiet_start": start, "quiet_end": end}
    )
    await setup(hass, entry)
    await call(hass, "start_timer", minutes=1, message="oi")
    await advance(hass, freezer, minutes=2)
    assert len(phone) == 1
    assert len(speak) == spoken


async def test_phone_only(hass, entry, phone, speak, freezer):
    await setup(hass, entry)
    switch = f"switch.{DOMAIN}_speakers"
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": switch}, blocking=True
    )
    await fill(hass, 0, 1, "timer")
    await press(hass, "start_timer")
    assert hass.states.get(switch).state == "on"  # Back to the default.
    await call(hass, "schedule", time="08:01", message="agendado", speakers=False)

    # The choice is kept across restarts.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await setup(hass, entry)
    await advance(hass, freezer, minutes=2)
    assert sorted(c.data["message"] for c in phone) == ["agendado", "timer"]
    assert not speak


async def test_phone_only_requires_a_phone(hass, entry, speak):
    hass.config_entries.async_update_entry(
        entry, options={"speakers": ["media_player.sala"], "tts_entity": "tts.voice"}
    )
    await setup(hass, entry)
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_timer", minutes=1, message="oi", speakers=False)
