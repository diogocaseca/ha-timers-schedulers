"""Chooses which job the cancel button acts on."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TimersConfigEntry
from .entity import TimersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimersConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the select."""
    async_add_entities([PendingSelect(entry, "select", "pending")])


class PendingSelect(TimersEntity, SelectEntity):
    """The pending jobs."""

    def __init__(self, entry: TimersConfigEntry, platform: str, key: str) -> None:
        """Initialize the select."""
        super().__init__(entry, platform, key)
        self._ids_by_label: dict[str, str] = {}
        self._update()

    def _update(self) -> None:
        self._ids_by_label = {}
        self._attr_current_option = None
        for job in self._manager.pending:
            label = base = f"{job.title} – {job.message[:80]}"
            number = 2
            while label in self._ids_by_label:
                label = f"{base} ({number})"
                number += 1
            self._ids_by_label[label] = job.id
            # Followed by id, as the label may change when others finish.
            if job.id == self._manager.selected_id:
                self._attr_current_option = label
        self._attr_options = list(self._ids_by_label)
        if self._attr_current_option is None:
            self._manager.selected_id = None

    async def async_added_to_hass(self) -> None:
        """Refresh the options whenever the jobs change."""
        self._update()
        self.async_on_remove(self._manager.async_add_listener(self._refresh))

    @callback
    def _refresh(self) -> None:
        self._update()
        self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        """Choose a job."""
        self._manager.selected_id = self._ids_by_label[option]
        self._refresh()
