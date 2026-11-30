"""Constants for the AIPAI Smart ATO integration."""

DOMAIN = "aipai_ato"

CONF_SERIAL = "serial"
CONF_BROKER = "broker"
CONF_BROKER_PORT = "broker_port"
CONF_BROKER_USER = "broker_username"
CONF_BROKER_PASS = "broker_password"
CONF_POLL_INTERVAL = "poll_interval"

# Values hardcoded in the vendor app (DOSEEN / AIPAI "ctrl-water.html").
from .doseen_mqtt import (  # noqa: E402  shared with AiPai Studio
    BROKER_HOST as DEFAULT_BROKER,
    BROKER_PASSWORD as DEFAULT_BROKER_PASS,
    BROKER_PORT_TCP as DEFAULT_BROKER_PORT,
    BROKER_USERNAME as DEFAULT_BROKER_USER,
)
DEFAULT_POLL_INTERVAL = 30  # seconds
CONF_MAX_PUMP_TIME = "max_pump_time"
# motorStart runs the pump until motorStop - safety auto-off for manual runs
DEFAULT_MAX_PUMP_TIME = 30  # seconds

# "isrun" values reported by the device
ISRUN_STOPPED = 0  # manually stopped / water change mode
ISRUN_RUNNING = 1  # normal operation
ISRUN_FAULT = 2  # reservoir empty or pump fault
ISRUN_PUMPING = 3  # pump running (seen after motorStart; not handled by vendor app)

STATUS_MAP = {
    ISRUN_STOPPED: "stopped",
    ISRUN_RUNNING: "running",
    ISRUN_FAULT: "fault",
    ISRUN_PUMPING: "pumping",
}

MODE_TRADITIONAL = 0  # float-switch logic: pump runs until sensor reached
MODE_TIMER = 1  # pump runs for waterTime when water is low
MODE_MAP = {MODE_TRADITIONAL: "traditional", MODE_TIMER: "timer"}

# Top-up guard (own protection, independent of the firmware)
CONF_GUARD_MAX_HOUR = "guard_max_per_hour"
CONF_GUARD_MAX_DAY = "guard_max_per_day"
CONF_GUARD_AUTO_OFF = "guard_auto_off"
DEFAULT_GUARD_MAX_HOUR = 10  # 0 = off
DEFAULT_GUARD_MAX_DAY = 100  # 0 = off
DEFAULT_GUARD_AUTO_OFF = True
EVENT_GUARD_TRIPPED = "aipai_ato_guard_tripped"
