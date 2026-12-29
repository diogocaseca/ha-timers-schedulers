"""Date input."""

from __future__ import annotations

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TimersConfigEntry
from .entity import TimersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimersConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the input."""
    async_add_entities([DateInput(entry, "date", "date")])


class DateInput(TimersEntity, DateEntity):
    """The date of the form, only used by schedules."""

    @property
    def native_value(self) -> date | None:
        """Return the chosen date."""
        return self._manager.date

    async def async_set_value(self, value: date) -> None:
        """Store the chosen date."""
        self._manager.date = value
        self.async_write_ha_state()
