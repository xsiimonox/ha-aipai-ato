"""Top-up guard."""
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.aipai_ato.const import DOMAIN, EVENT_GUARD_TRIPPED
from custom_components.aipai_ato.coordinator import parse_read_log
from custom_components.aipai_ato.guard import TopupGuard

from .test_parse import PAYLOAD


async def test_hour_limit():
    g = TopupGuard(max_per_hour=3, max_per_day=0)
    assert not g.observe(10, now=0)  # baseline, no delta
    assert not g.observe(12, now=600)
    assert not g.observe(13, now=1200)  # 3 in last hour
    assert g.observe(14, now=1800)  # 4 > 3 -> trip
    assert g.tripped and g.reason == "per_hour" and g.tripped_value == 4
    assert not g.observe(20, now=1900)  # latched, no second trip
    g.reset()
    assert not g.tripped and g.last_hour(1900) == 0


async def test_hour_window_expires():
    g = TopupGuard(max_per_hour=3, max_per_day=0)
    g.observe(0, now=0)
    g.observe(3, now=100)
    assert not g.observe(4, now=3800)  # the first 3 are older than 1h
    assert g.last_hour(3800) == 1


async def test_midnight_reset_counts_as_delta():
    g = TopupGuard(max_per_hour=2, max_per_day=0)
    g.observe(50, now=0)
    assert not g.observe(1, now=60)  # new day: +1
    assert g.observe(3, now=120)  # +2 -> 3 in last hour


async def test_day_limit_and_ack():
    g = TopupGuard(max_per_hour=0, max_per_day=5)
    assert not g.observe(5, now=0)
    assert g.observe(6, now=10)
    g.reset()
    assert not g.observe(8, now=20)  # acknowledged for today
    assert not g.observe(0, now=30)  # midnight
    assert g.observe(6, now=40)  # trips again on the new day


async def test_coordinator_trip_switches_off(hass: HomeAssistant):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"serial": "123", "host": ""},
        options={"guard_max_per_hour": 2, "guard_max_per_day": 0, "guard_auto_off": True},
    )
    entry.add_to_hass(hass)
    sent, events = [], []
    hass.bus.async_listen(EVENT_GUARD_TRIPPED, lambda e: events.append(e.data))

    async def cmd(self, payload):
        sent.append(payload["type"])

    base = parse_read_log(PAYLOAD)  # topups_today = 13
    P = "custom_components.aipai_ato.coordinator.AipaiAtoCoordinator."
    with patch(P + "async_start", AsyncMock()), patch(P + "async_stop", AsyncMock()), \
         patch(P + "_async_update_data", AsyncMock(return_value=base)), \
         patch(P + "async_command", cmd):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coord = entry.runtime_data
        guard = [s.entity_id for s in hass.states.async_all("binary_sensor") if "guard" in s.entity_id or "excessive" in s.entity_id][0]
        last_hour = [s.entity_id for s in hass.states.async_all("sensor") if s.entity_id.endswith("last_hour")][0]

        # simulate device answers with a rising counter (13 -> 14 -> 16)
        coord._handle_message(dict(PAYLOAD))
        msg = dict(PAYLOAD, msg=PAYLOAD["msg"].replace("7,13,0,", "7,14,0,"))
        coord._handle_message(msg)
        await hass.async_block_till_done()
        assert hass.states.get(guard).state == "off"
        assert hass.states.get(last_hour).state == "1"

        msg = dict(PAYLOAD, msg=PAYLOAD["msg"].replace("7,13,0,", "7,16,0,"))
        coord._handle_message(msg)
        await hass.async_block_till_done()
        assert hass.states.get(guard).state == "on"
        assert hass.states.get(guard).attributes["reason"] == "per_hour"
        assert sent == ["motorStop"]
        assert events and events[0]["value"] == 3

        reset = [s.entity_id for s in hass.states.async_all("button") if "reset" in s.entity_id][0]
        await hass.services.async_call("button", "press", {"entity_id": reset}, blocking=True)
        assert hass.states.get(guard).state == "off"
        await hass.config_entries.async_unload(entry.entry_id)
