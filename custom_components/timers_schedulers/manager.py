"""Creates, persists and delivers timers and schedules."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import uuid4

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_NOTIFY_TARGETS,
    CONF_QUIET_END,
    CONF_QUIET_START,
    CONF_SPEAKERS,
    CONF_TTS_ENTITY,
    DELIVERY_TIMEOUT,
    DOMAIN,
    KIND_SCHEDULE,
    KIND_TIMER,
    STORAGE_KEY,
    STORAGE_VERSION,
    TARGET_READY_TIMEOUT,
)

_LOGGER = logging.getLogger(__name__)

_ICONS = {KIND_TIMER: "⏱️", KIND_SCHEDULE: "📅"}


@dataclass(frozen=True, slots=True)
class Job:
    """A message to be delivered at a point in time."""

    id: str
    kind: str
    message: str
    due: datetime  # Always UTC.
    speakers: bool = True  # False: only the phones receive it.

    @property
    def title(self) -> str:
        """Return the kind and original due time, in local time."""
        return f"{_ICONS[self.kind]} {dt_util.as_local(self.due):%d/%m/%Y %H:%M}"

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serializable representation."""
        return {
            "id": self.id,
            "kind": self.kind,
            "message": self.message,
            "due": self.due.isoformat(),
            "speakers": self.speakers,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Job:
        """Create a job from its stored representation."""
        return cls(
            id=data["id"],
            kind=data["kind"],
            message=data["message"],
            due=dt_util.as_utc(datetime.fromisoformat(data["due"])),
            speakers=data.get("speakers", True),
        )


def get_store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    """Return the store that keeps jobs across restarts."""
    return Store(hass, STORAGE_VERSION, STORAGE_KEY)


class JobManager:
    """Owns all pending jobs."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the manager."""
        self.hass = hass
        self._entry = entry
        self._store = get_store(hass)
        # Every job not completely delivered yet; this is what is persisted.
        self._jobs: dict[str, Job] = {}
        self._delivering: set[str] = set()
        self._unsub_due: dict[str, CALLBACK_TYPE] = {}
        self._listeners: set[CALLBACK_TYPE] = set()
        self._started = False

        # Form state, edited through the number, text and select entities.
        self.hours = 0
        self.minutes = 0
        self.date: date | None = None
        self.message = ""
        self.speakers = True
        self.selected_id: str | None = None

    async def async_load(self) -> None:
        """Restore the jobs and arm them once Home Assistant has started."""
        if data := await self._store.async_load():
            self._jobs = {item["id"]: Job.from_dict(item) for item in data["jobs"]}
        # Phones and speakers are only usable after startup, so overdue jobs
        # must wait for it.
        self._entry.async_on_unload(async_at_started(self.hass, self._async_start))
        self._entry.async_on_unload(self._async_disarm_all)

    async def _async_start(self, _hass: HomeAssistant) -> None:
        self._started = True
        for job in self.pending:
            self._async_arm(job)

    @callback
    def _async_disarm_all(self) -> None:
        while self._unsub_due:
            self._unsub_due.popitem()[1]()

    @property
    def pending(self) -> list[Job]:
        """Return the jobs waiting for their time, soonest first."""
        return sorted(
            (job for job in self._jobs.values() if job.id not in self._delivering),
            key=lambda job: job.due,
        )

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Call listener whenever the jobs or the form change."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def async_notify_listeners(self) -> None:
        """Tell the entities to refresh."""
        for listener in list(self._listeners):
            listener()

    async def async_start_timer(
        self, duration: timedelta, message: str, speakers: bool = True
    ) -> Job:
        """Create a job that is due after duration."""
        if duration <= timedelta(0):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="empty_duration"
            )
        return await self._async_add(
            KIND_TIMER, message, dt_util.utcnow() + duration, speakers
        )

    async def async_schedule(
        self, at: time, message: str, on: date | None = None, speakers: bool = True
    ) -> Job:
        """Create a job due at a local time.

        Without a date, it is due the next time the clock reads that time.
        """
        now = dt_util.now()
        due = now.replace(
            hour=at.hour, minute=at.minute, second=at.second, microsecond=0
        )
        if on is not None:
            due = due.replace(year=on.year, month=on.month, day=on.day)
            if due <= now:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="date_in_past"
                )
        elif due <= now:
            due += timedelta(days=1)
        return await self._async_add(
            KIND_SCHEDULE, message, dt_util.as_utc(due), speakers
        )

    async def _async_add(
        self, kind: str, message: str, due: datetime, speakers: bool
    ) -> Job:
        message = message.strip()
        if not message:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="empty_message"
            )
        if not speakers and not self._entry.options.get(CONF_NOTIFY_TARGETS):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_phone"
            )
        job = Job(uuid4().hex, kind, message, due, speakers)
        self._jobs[job.id] = job
        # Written right away, not delayed: a power cut must not lose the job.
        await self._async_save()
        # It may have been cancelled while it was being written.
        if self._started and job.id in self._jobs:
            self._async_arm(job)
        self.async_notify_listeners()
        return job

    async def async_cancel(self, job_id: str) -> None:
        """Cancel a pending job."""
        if job_id not in self._jobs or job_id in self._delivering:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="job_not_found"
            )
        if unsub := self._unsub_due.pop(job_id, None):
            unsub()
        del self._jobs[job_id]
        self.async_notify_listeners()
        await self._async_save()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {"jobs": [job.as_dict() for job in self._jobs.values()]}
        )

    @callback
    def _async_arm(self, job: Job) -> None:
        if job.id in self._unsub_due or job.id in self._delivering:
            return

        @callback
        def _due(_now: datetime | None = None) -> None:
            self._unsub_due.pop(job.id, None)
            self._delivering.add(job.id)
            self._entry.async_create_background_task(
                self.hass, self._async_deliver(job), f"{DOMAIN} deliver {job.id}"
            )
            self.async_notify_listeners()

        if job.due <= dt_util.utcnow():
            _due()
        else:
            self._unsub_due[job.id] = async_track_point_in_utc_time(
                self.hass, _due, job.due
            )

    async def _async_deliver(self, job: Job) -> None:
        """Deliver a job to every target and only then forget it.

        If Home Assistant stops halfway the job is still stored, so it is
        delivered again: a repeated message is better than a lost one.
        """
        options = self._entry.options
        tts_entity = options.get(CONF_TTS_ENTITY)
        deliveries = [
            self._async_attempt(
                target,
                lambda target=target: self._notify_ready(target),
                lambda target=target: self._async_send_notification(target, job),
            )
            for target in options.get(CONF_NOTIFY_TARGETS, [])
        ]
        if tts_entity and job.speakers and not self._is_quiet():
            deliveries.extend(
                self._async_attempt(
                    speaker,
                    lambda speaker=speaker: (
                        self._entity_ready(speaker) and self._entity_ready(tts_entity)
                    ),
                    lambda speaker=speaker: self._async_speak(speaker, tts_entity, job),
                )
                for speaker in options.get(CONF_SPEAKERS, [])
            )

        if not any(await asyncio.gather(*deliveries)):
            _LOGGER.error("Could not deliver '%s' to any phone or speaker", job.message)
            persistent_notification.async_create(
                self.hass, job.message, job.title, f"{DOMAIN}_{job.id}"
            )

        del self._jobs[job.id]
        self._delivering.discard(job.id)
        await self._async_save()

    def _is_quiet(self) -> bool:
        """Return whether speakers must stay silent now.

        Uses the current time, not the due time, so a message that is late
        because Home Assistant was down does not play during the night.
        """
        options = self._entry.options
        if not (options.get(CONF_QUIET_START) and options.get(CONF_QUIET_END)):
            return False
        start = time.fromisoformat(options[CONF_QUIET_START])
        end = time.fromisoformat(options[CONF_QUIET_END])
        now = dt_util.now().time()
        if start < end:
            return start <= now < end
        return now >= start or now < end  # Crosses midnight.

    async def _async_attempt(
        self,
        target: str,
        is_ready: Callable[[], bool],
        deliver: Callable[[], Awaitable[None]],
    ) -> bool:
        """Deliver to one target, without affecting the others if it fails."""
        try:
            async with asyncio.timeout(TARGET_READY_TIMEOUT):
                while not is_ready():
                    await asyncio.sleep(1)
        except TimeoutError:
            _LOGGER.warning("%s is unavailable, message not delivered to it", target)
            return False
        try:
            async with asyncio.timeout(DELIVERY_TIMEOUT):
                await deliver()
        except Exception:
            _LOGGER.exception("Failed to deliver message to %s", target)
            return False
        return True

    def _entity_ready(self, entity_id: str) -> bool:
        state = self.hass.states.get(entity_id)
        return state is not None and state.state != STATE_UNAVAILABLE

    def _notify_ready(self, target: str) -> bool:
        return self.hass.services.has_service(
            "notify", target.removeprefix("notify.")
        ) or self._entity_ready(target)

    async def _async_send_notification(self, target: str, job: Job) -> None:
        data: dict[str, Any] = {"message": job.message, "title": job.title}
        service = target.removeprefix("notify.")
        if not self.hass.services.has_service("notify", service):
            service = "send_message"
            data["entity_id"] = target
        elif service.startswith("mobile_app_"):
            # Makes Android deliver immediately even when the phone is idle.
            data["data"] = {"ttl": 0, "priority": "high"}
        await self.hass.services.async_call("notify", service, data, blocking=True)

    async def _async_speak(self, speaker: str, tts_entity: str, job: Job) -> None:
        await self.hass.services.async_call(
            "tts",
            "speak",
            {
                "entity_id": tts_entity,
                "media_player_entity_id": speaker,
                "message": job.message,
            },
            blocking=True,
        )
