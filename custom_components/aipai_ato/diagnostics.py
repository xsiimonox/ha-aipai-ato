"""Diagnostics download (Einstellungen → Geräte → AIPAI Smart ATO → Diagnose herunterladen)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import AipaiConfigEntry
from .const import CONF_BROKER_PASS, CONF_BROKER_USER

TO_REDACT = {CONF_BROKER_PASS, CONF_BROKER_USER}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: AipaiConfigEntry) -> dict[str, Any]:
    c = entry.runtime_data
    data = dict(c.data or {})
    data.pop("log", None)  # long per-day arrays
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "connection": {
            "mqtt_connected": c._connected.is_set(),
            "device_online": c._online,
            "last_update_success": c.last_update_success,
            "update_interval_s": c.update_interval.total_seconds() if c.update_interval else None,
        },
        "state": data,
        "last_ack": {"type": c.last_event_type, "msg": c.last_event},
        "reservoir": c.reservoir.as_dict(),
        "calibration": c.calibration,
        "guard": {
            "tripped": c.guard.tripped, "reason": c.guard.reason, "value": c.guard.tripped_value,
            "max_per_hour": c.guard.max_per_hour, "max_per_day": c.guard.max_per_day,
        },
        "temperature_24h": c.temps.stats(24),
        "temperature_samples": len(c.temps.samples),
        "event_log": list(c.log.entries)[-300:],
    }
