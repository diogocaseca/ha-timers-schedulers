"""Message input."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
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
    async_add_entities([MessageInput(entry, "text", "message")])


class MessageInput(TimersEntity, TextEntity):
    """The message of the form."""

    _attr_native_max = 255

    @property
    def native_value(self) -> str:
        """Return the typed message."""
        return self._manager.message

    async def async_set_value(self, value: str) -> None:
        """Store the typed message."""
        self._manager.message = value
        self.async_write_ha_state()
