"""Numbers for AIPAI Smart ATO."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfTime, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AipaiConfigEntry
from .const import MODE_TIMER
from .entity import AipaiEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: AipaiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities(
        [
            AipaiWaterTime(c, "water_time"),
            AipaiTempOffset(c, "temperature_offset"),
            AipaiReservoirNumber(c, "reservoir_capacity"),
            AipaiReservoirNumber(c, "reservoir_content"),
            AipaiReservoirNumber(c, "flow_rate"),
            AipaiReservoirNumber(c, "reservoir_warn"),
        ]
    )


class AipaiWaterTime(AipaiEntity, NumberEntity):
    """Pump run time per top-up in timer mode (5-60 s)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 5
    _attr_native_max_value = 60
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_icon = "mdi:timer-outline"

    @property
    def native_value(self):
        return self._get("water_time")

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_command(
            {
                "type": "deviceSet",
                "waterMode": MODE_TIMER,
                "waterTime": int(value) * 1000,
                "status": 1,
            }
        )


class AipaiTempOffset(AipaiEntity, NumberEntity):
    """Temperature compensation (``tempPlus``)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = -5
    _attr_native_max_value = 5
    _attr_native_step = 0.1
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_icon = "mdi:thermometer-plus"

    @property
    def native_value(self):
        return self._get("temperature_offset") or 0.0

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_command({"type": "tempPlus", "value": round(value, 1)})


RESERVOIR_NUMBERS = {
    # key: (min, max, step, unit, icon, getter, setter)
    "reservoir_capacity": (0, 1000, 0.1, UnitOfVolume.LITERS, "mdi:storage-tank",
                           lambda r: r.capacity_l, lambda r, v: r.set_capacity(v)),
    "reservoir_content": (0, 1000, 0.1, UnitOfVolume.LITERS, "mdi:water",
                          lambda r: r.remaining_l, lambda r, v: r.set_remaining(v)),
    "flow_rate": (0, 500, 0.01, "mL/s", "mdi:speedometer",
                  lambda r: r.flow_ml_s, lambda r, v: r.set_flow(v)),
    "reservoir_warn": (0, 100, 1, PERCENTAGE, "mdi:alert-outline",
                       lambda r: r.warn_pct, lambda r, v: r.set_warn(v)),
}


class AipaiReservoirNumber(AipaiEntity, NumberEntity):
    """Reservoir settings, stored by the integration."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        mn, mx, step, unit, icon, self._getter, self._setter = RESERVOIR_NUMBERS[key]
        self._attr_native_min_value = mn
        self._attr_native_max_value = mx
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        if key == "reservoir_content":
            self._attr_entity_category = None

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self._getter(self.coordinator.reservoir)

    async def async_set_native_value(self, value: float) -> None:
        self._setter(self.coordinator.reservoir, value)
        self.coordinator.reservoir_changed()
        self.async_write_ha_state()
