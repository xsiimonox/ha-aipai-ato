"""Sensors for AIPAI Smart ATO."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AipaiConfigEntry
from .entity import AipaiEntity


@dataclass(frozen=True, kw_only=True)
class AipaiSensorDescription(SensorEntityDescription):
    value: Callable[[dict[str, Any]], Any]
    attrs: Callable[[dict[str, Any]], dict[str, Any]] | None = None


SENSORS: tuple[AipaiSensorDescription, ...] = (
    AipaiSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value=lambda d: d.get("temperature"),
        attrs=lambda d: {
            "raw": d.get("temperature_raw"),
            "offset": d.get("temperature_offset"),
            "min_24h": d.get("temp_min_24h"),
            "max_24h": d.get("temp_max_24h"),
            "avg_24h": d.get("temp_avg_24h"),
        },
    ),
    AipaiSensorDescription(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=["running", "pumping", "stopped", "fault", "unknown"],
        value=lambda d: d.get("status"),
    ),
    AipaiSensorDescription(
        key="topups_today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement="x",
        value=lambda d: d.get("topups_today"),
    ),
    AipaiSensorDescription(
        key="topups_last_hour",
        native_unit_of_measurement="x",
        icon="mdi:water-alert-outline",
        value=lambda d: d.get("topups_last_hour"),
    ),
    AipaiSensorDescription(
        key="topups_yesterday",
        native_unit_of_measurement="x",
        value=lambda d: d.get("topups_yesterday"),
    ),
    AipaiSensorDescription(
        key="topups_month",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement="x",
        value=lambda d: d.get("topups_month"),
        attrs=lambda d: {"log": d.get("log")},
    ),
    AipaiSensorDescription(
        key="device_time",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda d: d.get("device_time"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: AipaiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [AipaiSensor(coordinator, d) for d in SENSORS]
    entities.append(AipaiLastEventSensor(coordinator, "last_event"))
    entities += [AipaiReservoirSensor(coordinator, d) for d in RESERVOIR_SENSORS]
    async_add_entities(entities)


class AipaiSensor(AipaiEntity, SensorEntity):
    entity_description: AipaiSensorDescription

    def __init__(self, coordinator, description: AipaiSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value(self.coordinator.data or {})

    @property
    def extra_state_attributes(self):
        if self.entity_description.attrs:
            return self.entity_description.attrs(self.coordinator.data or {})
        return None


class AipaiLastEventSensor(AipaiEntity, SensorEntity):
    """Last acknowledgement message the device sent (e.g. ``dianjirun``)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        return self.coordinator.last_event

    @property
    def extra_state_attributes(self):
        return {"type": self.coordinator.last_event_type}


@dataclass(frozen=True, kw_only=True)
class AipaiReservoirDescription(SensorEntityDescription):
    value: Callable[[Any], Any]


RESERVOIR_SENSORS: tuple[AipaiReservoirDescription, ...] = (
    AipaiReservoirDescription(
        key="reservoir_level",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:storage-tank-outline",
        suggested_display_precision=0,
        value=lambda c: c.reservoir.level_pct,
    ),
    AipaiReservoirDescription(
        key="reservoir_volume",
        device_class=SensorDeviceClass.VOLUME_STORAGE,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value=lambda c: c.reservoir.remaining_l,
    ),
    AipaiReservoirDescription(
        key="pump_runtime_total",
        native_unit_of_measurement="s",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda c: round(c.reservoir.pump_seconds_total, 1),
    ),
    AipaiReservoirDescription(
        key="calibration",
        device_class=SensorDeviceClass.ENUM,
        options=["idle", "running", "waiting"],
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:beaker-outline",
        value=lambda c: c.calibration,
    ),
)


class AipaiReservoirSensor(AipaiEntity, SensorEntity):
    """Values computed by the integration (available while the device is not)."""

    entity_description: AipaiReservoirDescription

    def __init__(self, coordinator, description: AipaiReservoirDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.entity_description.value(self.coordinator)

    @property
    def extra_state_attributes(self):
        if self.entity_description.key != "reservoir_level":
            return None
        r = self.coordinator.reservoir
        return {
            "capacity_l": r.capacity_l,
            "flow_ml_s": r.flow_ml_s,
            "calibrated": r.flow_ml_s is not None,
        }
