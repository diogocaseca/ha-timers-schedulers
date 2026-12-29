"""Phone only, or phone and speakers."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TimersConfigEntry
from .entity import TimersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimersConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the switch."""
    async_add_entities([SpeakersSwitch(entry, "switch", "speakers")])


class SpeakersSwitch(TimersEntity, SwitchEntity):
    """Whether the job being created is also announced on the speakers."""

    @property
    def is_on(self) -> bool:
        """Return whether speakers are used."""
        return self._manager.speakers

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Use phones and speakers."""
        self._manager.speakers = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Use only the phones."""
        self._manager.speakers = False
        self.async_write_ha_state()
