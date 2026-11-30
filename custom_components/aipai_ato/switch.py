"""Switches for AIPAI Smart ATO.

auto_topup  Off -> ``motorStop`` (same as "Stop" / "water change mode on" in the app)
            On  -> ``reFilter`` (same as "water change mode off" in the app)
            State: ``isrun != 0``

pump        On  -> ``motorStart``: the pump runs CONTINUOUSLY until ``motorStop``
            (tested: it ignores waterTime). The coordinator sends ``motorStop``
            automatically after ``max_pump_time`` seconds and re-enables auto
            top-up (``reFilter``) if it was on before. State: ``isrun == 3``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AipaiConfigEntry
from .const import ISRUN_STOPPED
from .entity import AipaiEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: AipaiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities([AipaiAutoTopupSwitch(c, "auto_topup"), AipaiPumpSwitch(c, "pump")])


class AipaiAutoTopupSwitch(AipaiEntity, SwitchEntity):
    _attr_icon = "mdi:water-sync"

    @property
    def is_on(self) -> bool | None:
        isrun = self._get("isrun")
        if isrun is None:
            return None
        return isrun != ISRUN_STOPPED

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_command({"type": "reFilter"})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_command({"type": "motorStop", "status": 1})


class AipaiPumpSwitch(AipaiEntity, SwitchEntity):
    _attr_icon = "mdi:water-pump"

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.manual_run_active:
            return True
        if self._get("isrun") is None:
            return None
        return bool(self._get("pumping"))

    @property
    def extra_state_attributes(self):
        return {"max_pump_time": self.coordinator.max_pump_time}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_pump_start()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_pump_stop()
