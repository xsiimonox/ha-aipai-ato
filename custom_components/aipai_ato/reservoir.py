"""Reservoir level estimation from pump run time.

remaining_ml -= pump_seconds * flow_ml_s

The flow rate is calibrated by running the pump for a fixed time and
entering the delivered volume. State is persisted in .storage.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

STORAGE_VERSION = 1


class ReservoirTracker:
    def __init__(self, hass: HomeAssistant, serial: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"aipai_ato.{serial}"
        )
        self.capacity_l: float = 0.0  # 0 = not configured
        self.remaining_ml: float = 0.0
        self.flow_ml_s: float | None = None  # None = not calibrated
        self.warn_pct: float = 15.0
        self.pump_seconds_total: float = 0.0

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.capacity_l = float(data.get("capacity_l", 0.0))
        self.remaining_ml = float(data.get("remaining_ml", 0.0))
        flow = data.get("flow_ml_s")
        self.flow_ml_s = float(flow) if flow else None
        self.warn_pct = float(data.get("warn_pct", 15.0))
        self.pump_seconds_total = float(data.get("pump_seconds_total", 0.0))

    def _save(self) -> None:
        self._store.async_delay_save(self.as_dict, 5)

    def as_dict(self) -> dict[str, Any]:
        return {
            "capacity_l": self.capacity_l,
            "remaining_ml": self.remaining_ml,
            "flow_ml_s": self.flow_ml_s,
            "warn_pct": self.warn_pct,
            "pump_seconds_total": self.pump_seconds_total,
        }

    # ---------------------------------------------------------------- values
    @property
    def configured(self) -> bool:
        return self.capacity_l > 0 and self.flow_ml_s is not None

    @property
    def remaining_l(self) -> float | None:
        if self.capacity_l <= 0:
            return None
        return round(self.remaining_ml / 1000, 2)

    @property
    def level_pct(self) -> float | None:
        if self.capacity_l <= 0:
            return None
        return round(min(100.0, max(0.0, self.remaining_ml / (self.capacity_l * 10))), 1)

    @property
    def low(self) -> bool | None:
        pct = self.level_pct
        if pct is None or self.flow_ml_s is None:
            return None
        return pct <= self.warn_pct

    # --------------------------------------------------------------- changes
    def add_pump_time(self, seconds: float) -> None:
        if seconds <= 0:
            return
        self.pump_seconds_total += seconds
        if self.flow_ml_s:
            self.remaining_ml = max(0.0, self.remaining_ml - seconds * self.flow_ml_s)
        self._save()

    def consume_ml(self, ml: float) -> None:
        self.remaining_ml = max(0.0, self.remaining_ml - ml)
        self._save()

    def set_capacity(self, liters: float) -> None:
        was_full = self.capacity_l <= 0
        self.capacity_l = max(0.0, float(liters))
        if was_full:  # first configuration: assume the reservoir is full
            self.remaining_ml = self.capacity_l * 1000
        self.remaining_ml = min(self.remaining_ml, self.capacity_l * 1000)
        self._save()

    def set_remaining(self, liters: float) -> None:
        self.remaining_ml = min(max(0.0, float(liters)) * 1000, self.capacity_l * 1000)
        self._save()

    def refill(self) -> None:
        self.remaining_ml = self.capacity_l * 1000
        self._save()

    def set_flow(self, ml_s: float | None) -> None:
        self.flow_ml_s = float(ml_s) if ml_s else None
        self._save()

    def set_warn(self, pct: float) -> None:
        self.warn_pct = float(pct)
        self._save()
