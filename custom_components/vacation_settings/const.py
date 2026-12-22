"""Constants for the Vacation settings integration."""

from __future__ import annotations

DOMAIN = "vacation_settings"
NAME = "Urlaubseinstellungen"

STORAGE_VERSION = 1

# Categories that can be switched into vacation mode.
CAT_HEATERS = "heaters"
CAT_SOCKETS = "sockets"
CAT_AUTOMATIONS = "automations"
CATEGORIES = (CAT_HEATERS, CAT_SOCKETS, CAT_AUTOMATIONS)

# Keys inside the options of a config entry.
CONF_ENTITY_ID = "entity_id"
CONF_TEMPERATURE = "temperature"
CONF_STATE = "state"

# Keys of the datetime entities / manager values.
KEY_START = "start"
KEY_END_HEATERS = "end_heaters"
KEY_END_SOCKETS = "end_sockets"
KEY_END_AUTOMATIONS = "end_automations"

END_KEY_BY_CATEGORY = {
    CAT_HEATERS: KEY_END_HEATERS,
    CAT_SOCKETS: KEY_END_SOCKETS,
    CAT_AUTOMATIONS: KEY_END_AUTOMATIONS,
}
CATEGORY_BY_END_KEY = {value: key for key, value in END_KEY_BY_CATEGORY.items()}

# Phase of one category.
PHASE_INACTIVE = "inactive"  # master switch is off
PHASE_SCHEDULED = "scheduled"  # master switch on, start not reached yet
PHASE_ACTIVE = "active"  # rules are being enforced
PHASE_ENDED = "ended"  # end reached, original state restored

# Overall status shown by the status sensor.
STATUS_INACTIVE = "inactive"
STATUS_SCHEDULED = "scheduled"
STATUS_ACTIVE = "active"
STATUS_FINISHED = "finished"
STATUS_PAUSED = "paused"  # vacation interrupted for a number of hours
STATUS_OPTIONS = [
    STATUS_INACTIVE,
    STATUS_SCHEDULED,
    STATUS_ACTIVE,
    STATUS_PAUSED,
    STATUS_FINISHED,
]

# Interrupting the vacation for a number of hours.
PAUSE_MIN_HOURS = 0.5
PAUSE_MAX_HOURS = 20.0
PAUSE_STEP_HOURS = 0.5
PAUSE_DEFAULT_HOURS = 2.0

# Countdown sensors: which units are shown.
CONF_COUNTDOWN_UNITS = "countdown_units"
UNIT_SECONDS = {"days": 86400, "hours": 3600, "minutes": 60, "seconds": 1}
DEFAULT_COUNTDOWN_UNITS = ["days", "hours", "minutes"]

SOCKET_ON = "on"
SOCKET_OFF = "off"

DEFAULT_TEMPERATURE = 17.0
DEFAULT_MIN_TEMPERATURE = 5.0
DEFAULT_MAX_TEMPERATURE = 30.0
TEMPERATURE_TOLERANCE = 0.05

# Loop protection: if a device has to be corrected more than
# LOOP_GUARD_MAX_CORRECTIONS times within LOOP_GUARD_WINDOW seconds, another
# system is probably fighting against us. We then wait LOOP_GUARD_DELAY
# seconds before the next attempt instead of correcting immediately.
LOOP_GUARD_MAX_CORRECTIONS = 5
LOOP_GUARD_WINDOW = 300
LOOP_GUARD_DELAY = 120

# Restoring a device that is unavailable at the end of the vacation: retry.
RESTORE_RETRY_DELAY = 300
RESTORE_RETRY_ATTEMPTS = 12
