"""Persistent event log (for troubleshooting) and temperature recording.

Both are kept by the integration itself in ``.storage`` so they work even
when the recorder is disabled or purges after 10 days.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

LOG_MAX_ENTRIES = 1000
TEMP_INTERVAL = 300  # one sample every 5 minutes
TEMP_KEEP_DAYS = 30

LEVELS = ("info", "warning", "error")


class EventLog:
    """Ring buffer of device / integration events."""

    def __init__(self, hass: HomeAssistant, serial: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"aipai_ato.{serial}.log")
        self.entries: deque[dict[str, Any]] = deque(maxlen=LOG_MAX_ENTRIES)
        self._listeners: list[Callable[[dict[str, Any]], None]] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.entries.extend(data.get("entries", [])[-LOG_MAX_ENTRIES:])

    @callback
    def add(self, level: str, code: str, message: str, **data: Any) -> dict[str, Any]:
        entry = {
            "ts": dt_util.utcnow().isoformat(timespec="seconds"),
            "level": level if level in LEVELS else "info",
            "code": code,
            "message": message,
        }
        if data:
            entry["data"] = data
        self.entries.append(entry)
        self._store.async_delay_save(lambda: {"entries": list(self.entries)}, 10)
        for listener in list(self._listeners):
            listener(entry)
        return entry

    @callback
    def clear(self) -> None:
        self.entries.clear()
        self._store.async_delay_save(lambda: {"entries": []}, 1)

    @callback
    def subscribe(self, listener: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        def _unsub() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _unsub

    async def async_flush(self) -> None:
        await self._store.async_save({"entries": list(self.entries)})


def sample_stats(samples: list[list[float]]) -> dict[str, float | None]:
    """Min / max / mean of ``[epoch, value]`` samples."""
    values = [s[1] for s in samples]
    if not values:
        return {"min": None, "max": None, "avg": None}
    return {
        "min": min(values),
        "max": max(values),
        "avg": round(sum(values) / len(values), 2),
    }


def downsample(points: list[tuple[float, float]], interval: float = TEMP_INTERVAL) -> list[list[float]]:
    """Keep at most one point per ``interval`` (the first one), sorted by time."""
    out: list[list[float]] = []
    for ts, value in sorted(points):
        if out and ts - out[-1][0] < interval:
            continue
        out.append([int(ts), round(float(value), 2)])
    return out


class TemperatureHistory:
    """Temperature samples [epoch_seconds, °C], one per TEMP_INTERVAL, 30 days."""

    def __init__(self, hass: HomeAssistant, serial: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"aipai_ato.{serial}.temperature")
        self.samples: list[list[float]] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.samples = [list(s) for s in data.get("samples", [])]
        self._prune(time.time())

    def _prune(self, now: float) -> None:
        cutoff = now - TEMP_KEEP_DAYS * 86400
        if self.samples and self.samples[0][0] < cutoff:
            self.samples = [s for s in self.samples if s[0] >= cutoff]

    @callback
    def add(self, temp: float | None, now: float | None = None) -> bool:
        """Record a sample if the interval has passed. Returns True if stored."""
        if temp is None:
            return False
        now = time.time() if now is None else now
        if self.samples and now - self.samples[-1][0] < TEMP_INTERVAL:
            return False
        self.samples.append([int(now), round(float(temp), 2)])
        self._prune(now)
        self._store.async_delay_save(lambda: {"samples": self.samples}, 60)
        return True

    def since(self, hours: float, now: float | None = None) -> list[list[float]]:
        now = time.time() if now is None else now
        cutoff = now - hours * 3600
        return [s for s in self.samples if s[0] >= cutoff]

    def stats(self, hours: float = 24, now: float | None = None) -> dict[str, float | None]:
        return sample_stats(self.since(hours, now))

    async def async_flush(self) -> None:
        await self._store.async_save({"samples": self.samples})
