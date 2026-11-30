"""Buttons for AIPAI Smart ATO."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AipaiConfigEntry
from .entity import AipaiEntity


@dataclass(frozen=True, kw_only=True)
class AipaiButtonDescription(ButtonEntityDescription):
    payload: Callable[[], dict[str, Any]]


BUTTONS: tuple[AipaiButtonDescription, ...] = (
    # "Force continue" in the vendor app after a stop / fault
    AipaiButtonDescription(
        key="resume",
        icon="mdi:play-circle-outline",
        payload=lambda: {"type": "motorRecover"},
    ),
    AipaiButtonDescription(
        key="sync_time",
        icon="mdi:clock-check-outline",
        entity_category=EntityCategory.CONFIG,
        payload=lambda: {"type": "timeSet", "time": int(time.time())},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: AipaiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [AipaiButton(coordinator, d) for d in BUTTONS]
    entities.append(AipaiResetGuardButton(coordinator, "reset_guard"))
    entities += [
        AipaiActionButton(coordinator, k)
        for k in ("reservoir_refilled", "calibration_start", "calibration_cancel", "set_timezone")
    ]
    async_add_entities(entities)


class AipaiActionButton(AipaiEntity, ButtonEntity):
    """Buttons acting on the integration itself."""

    ICONS = {
        "reservoir_refilled": "mdi:water-plus-outline",
        "calibration_start": "mdi:beaker-outline",
        "calibration_cancel": "mdi:beaker-remove-outline",
        "set_timezone": "mdi:earth",
    }

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_icon = self.ICONS[key]
        if key.startswith("calibration") or key == "set_timezone":
            self._attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        c = self.coordinator
        key = self._attr_translation_key
        if key == "reservoir_refilled":
            c.reservoir.refill()
            c.log.add("info", "reservoir", "Behälter als aufgefüllt markiert")
            c.reservoir_changed()
        elif key == "calibration_start":
            await c.async_start_calibration()
        elif key == "calibration_cancel":
            c.cancel_calibration()
        elif key == "set_timezone":
            await c.async_set_timezone()


class AipaiResetGuardButton(AipaiEntity, ButtonEntity):
    _attr_icon = "mdi:shield-refresh"

    async def async_press(self) -> None:
        self.coordinator.reset_guard()


class AipaiButton(AipaiEntity, ButtonEntity):
    entity_description: AipaiButtonDescription

    def __init__(self, coordinator, description: AipaiButtonDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        await self.coordinator.async_command(self.entity_description.payload())
