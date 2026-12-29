"""Constants for the Timers & Schedulers integration."""

DOMAIN = "timers_schedulers"

CARD_URL = f"/{DOMAIN}/card.js"

CONF_NOTIFY_TARGETS = "notify_targets"
CONF_SPEAKERS = "speakers"
CONF_TTS_ENTITY = "tts_entity"
CONF_QUIET_START = "quiet_start"
CONF_QUIET_END = "quiet_end"

STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1

KIND_TIMER = "timer"
KIND_SCHEDULE = "schedule"

# How long to wait for a phone or speaker that is not available yet, which is
# common right after Home Assistant starts.
TARGET_READY_TIMEOUT = 60
# How long a single notification or announcement may take.
DELIVERY_TIMEOUT = 60
