"""Mode select for AIPAI Smart ATO."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AipaiConfigEntry
from .const import MODE_TIMER, MODE_TRADITIONAL
from .entity import AipaiEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: AipaiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([AipaiModeSelect(entry.runtime_data, "mode")])


class AipaiModeSelect(AipaiEntity, SelectEntity):
    _attr_options = ["timer", "traditional"]
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:cog-transfer"

    @property
    def current_option(self) -> str | None:
        return self._get("water_mode")

    async def async_select_option(self, option: str) -> None:
        if option == "timer":
            seconds = self._get("water_time") or 10
            payload = {
                "type": "deviceSet",
                "waterMode": MODE_TIMER,
                "waterTime": int(seconds) * 1000,
                "status": 1,
            }
        else:
            payload = {
                "type": "deviceSet",
                "waterMode": MODE_TRADITIONAL,
                "waterTime": 20 * 1000,
                "status": 1,
            }
        await self.coordinator.async_command(payload)
