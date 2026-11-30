"""Reservoir estimate, calibration, services, websocket, panel."""
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.aipai_ato.const import DOMAIN

from .helpers import entity, mocked_device
from .test_parse import PAYLOAD


def bump(today: int, **kw):
    """PAYLOAD with a different counter for today (Nov 30)."""
    return dict(PAYLOAD, msg=PAYLOAD["msg"].replace("7,13,0,", f"7,{today},0,"), **kw)


async def setup(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"serial": "123", "host": ""}, options={"max_pump_time": 20})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_reservoir_and_calibration(hass: HomeAssistant, hass_ws_client):
    sent = []
    with mocked_device(PAYLOAD, sent):
        entry = await setup(hass)
        c = entry.runtime_data
        level = entity(hass, "sensor", "reservoir_level")
        volume = entity(hass, "sensor", "reservoir_volume")
        assert hass.states.get(level).state == "unknown"

        # capacity 10 L -> assumed full
        await hass.services.async_call("number", "set_value",
            {"entity_id": entity(hass, "number", "reservoir_capacity"), "value": 10}, blocking=True)
        assert hass.states.get(level).state == "100.0"

        # calibration: pump 10 s, user measured 150 ml -> 15 ml/s
        await hass.services.async_call("button", "press",
            {"entity_id": entity(hass, "button", "start_calibration_pump_10_s")}, blocking=True)
        await hass.async_block_till_done()
        assert [p["type"] for p in sent] == ["motorStart", "motorStop", "reFilter"]
        assert hass.states.get(entity(hass, "sensor", "calibration")).state == "waiting"
        resp = await hass.services.async_call(DOMAIN, "finish_calibration", {"ml": 150},
                                              blocking=True, return_response=True)
        assert resp == {"flow_ml_s": 15.0}
        assert hass.states.get(volume).state == "9.85"  # 150 ml used for calibration
        assert hass.states.get(entity(hass, "sensor", "calibration")).state == "idle"

        # the calibration run itself bumps the device counter (13 -> 14): ignored.
        # then 2 automatic top-ups (timer mode, 30 s each): 2 * 30 s * 15 ml/s = 900 ml
        c._handle_message(dict(PAYLOAD))
        c._handle_message(bump(14))
        await hass.async_block_till_done()
        assert hass.states.get(volume).state == "9.85"
        c._handle_message(bump(16))
        await hass.async_block_till_done()
        assert hass.states.get(volume).state == "8.95"

        # manual run via HA: its own counter increment must not be counted twice
        sent.clear()
        t = [1000.0]
        with patch("custom_components.aipai_ato.coordinator.time.monotonic", lambda: t[0]):
            await hass.services.async_call("switch", "turn_on",
                {"entity_id": entity(hass, "switch", "pump")}, blocking=True)
            t[0] += 4
            await hass.services.async_call("switch", "turn_off",
                {"entity_id": entity(hass, "switch", "pump")}, blocking=True)
            c._handle_message(bump(17))  # device counted the manual run
        await hass.async_block_till_done()
        assert hass.states.get(volume).state == "8.89"  # 4 s * 15 ml/s = 60 ml only

        # warning + refill
        await hass.services.async_call(DOMAIN, "set_reservoir", {"content_l": 1}, blocking=True)
        assert hass.states.get(entity(hass, "binary_sensor", "reservoir_low")).state == "on"
        await hass.services.async_call("button", "press",
            {"entity_id": entity(hass, "button", "reservoir_refilled")}, blocking=True)
        assert hass.states.get(level).state == "100.0"
        assert hass.states.get(entity(hass, "binary_sensor", "reservoir_low")).state == "off"

        # websocket used by the panel
        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": "aipai_ato/devices"})
        msg = await ws.receive_json()
        assert msg["success"]
        dev = msg["result"][0]
        assert dev["serial"] == "123"
        assert dev["entities"]["pump"] == entity(hass, "switch", "pump")
        assert dev["entities"]["reservoir_level"] == level

        # sidebar panel registered
        assert "aipai-ato" in hass.data["frontend_panels"]
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert "aipai-ato" not in hass.data["frontend_panels"]


async def test_state_persisted(hass: HomeAssistant, hass_storage):
    hass_storage["aipai_ato.123"] = {"version": 1, "key": "aipai_ato.123",
        "data": {"capacity_l": 5, "remaining_ml": 2500, "flow_ml_s": 12.5, "warn_pct": 20}}
    with mocked_device(PAYLOAD, []):
        await setup(hass)
        assert hass.states.get(entity(hass, "sensor", "reservoir_level")).state == "50.0"
        assert hass.states.get(entity(hass, "number", "flow_rate")).state == "12.5"
