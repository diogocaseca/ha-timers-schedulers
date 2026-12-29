"""Sensors describing the pending jobs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TimersConfigEntry
from .entity import TimersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimersConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(
        [
            ActiveSensor(entry, "sensor", "active"),
            NextSensor(entry, "sensor", "next"),
        ]
    )


class ActiveSensor(TimersEntity, SensorEntity):
    """How many jobs are pending, with their details as attributes."""

    _unrecorded_attributes = frozenset({"items"})

    @property
    def native_value(self) -> int:
        """Return the number of pending jobs."""
        return len(self._manager.pending)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the pending jobs."""
        return {"items": [job.as_dict() for job in self._manager.pending]}


class NextSensor(TimersEntity, SensorEntity):
    """When the next job is due."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Return the due time of the next job."""
        pending = self._manager.pending
        return pending[0].due if pending else None
