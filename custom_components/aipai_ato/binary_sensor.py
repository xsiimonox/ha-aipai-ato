"""Binary sensors for AIPAI Smart ATO."""

from __future__ import annotations

import time

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later

from . import AipaiConfigEntry
from .entity import AipaiEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: AipaiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities(
        [AipaiFault(c, "fault"), AipaiTopupActive(c, "topup_active"), AipaiGuard(c, "guard"),
         AipaiReservoirLow(c, "reservoir_low")]
    )


class AipaiGuard(AipaiEntity, BinarySensorEntity):
    """On when the top-up guard tripped (latched until reset button)."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:water-alert"

    @property
    def is_on(self) -> bool:
        return self.coordinator.guard.tripped

    @property
    def extra_state_attributes(self):
        g = self.coordinator.guard
        return {
            "reason": g.reason,
            "value": g.tripped_value,
            "max_per_hour": g.max_per_hour,
            "max_per_day": g.max_per_day,
            "auto_off": self.coordinator.guard_auto_off,
        }


class AipaiFault(AipaiEntity, BinarySensorEntity):
    """isrun == 2: reservoir empty or pump fault (device needs resume)."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        if self._get("isrun") is None:
            return None
        return bool(self._get("fault"))


class AipaiTopupActive(AipaiEntity, BinarySensorEntity):
    """Derived: the tank level sensor reported LOW and the pump topped up.

    The firmware does not report the float-sensor state directly. Every time
    the sensor reports low water the pump runs for ``waterTime`` and the daily
    counter is incremented. When a poll sees the counter rise, this sensor is
    on for ``waterTime`` (min. one poll interval).
    """

    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:water-plus"

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._unsub: CALLBACK_TYPE | None = None

    def _hold_seconds(self) -> float:
        interval = self.coordinator.update_interval.total_seconds()
        return max(float(self._get("water_time") or 10), interval)

    @property
    def is_on(self) -> bool:
        if self._get("pumping"):
            return True
        t = self.coordinator.topup_detected_at
        return t is not None and (time.monotonic() - t) < self._hold_seconds()

    @property
    def extra_state_attributes(self):
        return {"pumping_reported": bool(self._get("pumping"))}

    @callback
    def _handle_coordinator_update(self) -> None:
        if self.coordinator.topup_detected_at is not None and self.is_on:
            if self._unsub:
                self._unsub()
            remaining = self._hold_seconds() - (
                time.monotonic() - self.coordinator.topup_detected_at
            )
            self._unsub = async_call_later(
                self.hass, max(remaining, 0) + 0.5, self._expire
            )
        super()._handle_coordinator_update()

    @callback
    def _expire(self, _now) -> None:
        self._unsub = None
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
        await super().async_will_remove_from_hass()


class AipaiReservoirLow(AipaiEntity, BinarySensorEntity):
    """Estimated reservoir level at or below the warning threshold."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:storage-tank-outline"

    @property
    def available(self) -> bool:
        return self.coordinator.reservoir.low is not None

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.reservoir.low
