"""Pump switch: safety stop and restoring auto top-up (no network)."""
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.aipai_ato.const import DOMAIN
from custom_components.aipai_ato.coordinator import parse_read_log

from .test_parse import PAYLOAD


async def test_pump_safety_stop_restores_auto(hass: HomeAssistant):
    entry = MockConfigEntry(domain=DOMAIN, data={"serial": "123", "host": ""}, options={"max_pump_time": 20})
    entry.add_to_hass(hass)
    sent = []

    async def cmd(self, payload):
        sent.append(payload["type"])

    with patch("custom_components.aipai_ato.coordinator.AipaiAtoCoordinator.async_start", AsyncMock()), \
         patch("custom_components.aipai_ato.coordinator.AipaiAtoCoordinator.async_stop", AsyncMock()), \
         patch("custom_components.aipai_ato.coordinator.AipaiAtoCoordinator._async_update_data",
               AsyncMock(return_value=parse_read_log(PAYLOAD))), \
         patch("custom_components.aipai_ato.coordinator.AipaiAtoCoordinator.async_command", cmd), \
         patch("custom_components.aipai_ato.coordinator.asyncio.sleep", AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        pump = [s.entity_id for s in hass.states.async_all("switch") if s.entity_id.endswith("_pump")][0]
        assert hass.states.get(pump).state == "off"

        await hass.services.async_call("switch", "turn_on", {"entity_id": pump}, blocking=True)
        assert sent == ["motorStart"]

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=21))
        await hass.async_block_till_done()
        assert sent == ["motorStart", "motorStop", "reFilter"]
        await hass.config_entries.async_unload(entry.entry_id)
