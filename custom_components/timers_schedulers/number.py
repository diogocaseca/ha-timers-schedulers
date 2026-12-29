"""Hour and minute inputs."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TimersConfigEntry
from .entity import TimersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimersConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the inputs."""
    async_add_entities([TimeInput(entry, "hours", 23), TimeInput(entry, "minutes", 59)])


class TimeInput(TimersEntity, NumberEntity):
    """The hours or minutes of the form."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_step = 1

    def __init__(self, entry: TimersConfigEntry, key: str, maximum: int) -> None:
        """Initialize the input."""
        super().__init__(entry, "number", key)
        self._attr_native_max_value = maximum

    @property
    def native_value(self) -> int:
        """Return the typed value."""
        return getattr(self._manager, self._key)

    async def async_set_native_value(self, value: float) -> None:
        """Store the typed value."""
        setattr(self._manager, self._key, int(value))
        self.async_write_ha_state()
