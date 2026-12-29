"""Buttons that act on the form."""

from __future__ import annotations

from datetime import time, timedelta

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TimersConfigEntry
from .const import DOMAIN
from .entity import TimersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimersConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the buttons."""
    async_add_entities(
        [
            StartTimerButton(entry, "button", "start_timer"),
            ScheduleButton(entry, "button", "schedule"),
            CancelButton(entry, "button", "cancel"),
        ]
    )


class _SubmitButton(TimersEntity, ButtonEntity):
    def _clear_form(self) -> None:
        self._manager.hours = 0
        self._manager.minutes = 0
        self._manager.date = None
        self._manager.message = ""
        self._manager.speakers = True
        self._manager.async_notify_listeners()


class StartTimerButton(_SubmitButton):
    """Start a timer lasting the typed hours and minutes."""

    async def async_press(self) -> None:
        """Start the timer."""
        await self._manager.async_start_timer(
            timedelta(hours=self._manager.hours, minutes=self._manager.minutes),
            self._manager.message,
            self._manager.speakers,
        )
        self._clear_form()


class ScheduleButton(_SubmitButton):
    """Schedule the message for the chosen date and time."""

    async def async_press(self) -> None:
        """Schedule the message."""
        await self._manager.async_schedule(
            time(self._manager.hours, self._manager.minutes),
            self._manager.message,
            self._manager.date,
            self._manager.speakers,
        )
        self._clear_form()


class CancelButton(TimersEntity, ButtonEntity):
    """Cancel the job chosen in the select entity."""

    async def async_press(self) -> None:
        """Cancel the job."""
        if self._manager.selected_id is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="nothing_selected"
            )
        await self._manager.async_cancel(self._manager.selected_id)
