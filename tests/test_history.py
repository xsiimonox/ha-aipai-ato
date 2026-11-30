"""Event log, temperature recording, websocket API, diagnostics."""
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.aipai_ato.const import DOMAIN
from custom_components.aipai_ato.diagnostics import async_get_config_entry_diagnostics
from custom_components.aipai_ato.history import TemperatureHistory

from .helpers import entity, mocked_device
from .test_parse import PAYLOAD
from .test_reservoir import bump


async def test_temperature_history_interval_and_stats(hass: HomeAssistant):
    th = TemperatureHistory(hass, "x")
    assert th.add(24.0, now=1000)
    assert not th.add(24.5, now=1100)  # < 5 min
    assert th.add(25.0, now=1300)
    assert th.add(26.0, now=1600)
    assert th.stats(1, now=1600) == {"min": 24.0, "max": 26.0, "avg": 25.0}
    assert len(th.since(0.1, now=1600)) == 2  # last 6 min
    th.add(20.0, now=1000 + 31 * 86400)  # older than 30 days are dropped
    assert len(th.samples) == 1


async def test_event_log_and_websocket(hass: HomeAssistant, hass_ws_client, hass_storage):
    entry = MockConfigEntry(domain=DOMAIN, data={"serial": "123", "host": "", "broker_password": "secret"})
    entry.add_to_hass(hass)
    with mocked_device(PAYLOAD, []):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        c = entry.runtime_data
        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": "aipai_ato/log/subscribe", "serial": "123"})
        assert (await ws.receive_json())["success"]

        c._handle_message(dict(PAYLOAD))  # status running (first reading)
        c._handle_message(bump(14, isrun=2, temp="31.5"))  # fault, top-up, temp jump + out of range
        c._handle_message({"type": "motorStart", "msg": "水泵已运行"})
        c._set_online(False, "keine Antwort")
        await hass.async_block_till_done()

        codes = [e["code"] for e in c.log.entries]
        for code in ("start", "status", "topup", "temp_jump", "temp_range", "ack", "device_offline"):
            assert code in codes, (code, codes)
        fault = [e for e in c.log.entries if e["code"] == "status"][-1]
        assert fault["level"] == "error" and "Wassermangel" in fault["message"]
        ack = [e for e in c.log.entries if e["code"] == "ack"][-1]
        assert "Pumpe läuft" in ack["message"]

        pushed = []

        async def result(msg_id):
            while True:
                m = await ws.receive_json()
                if m["type"] == "event":
                    pushed.append(m["event"])
                elif m["id"] == msg_id:
                    return m

        await ws.send_json({"id": 2, "type": "aipai_ato/log", "serial": "123", "limit": 3})
        msg = await result(2)
        assert pushed and pushed[-1]["code"] == "device_offline"  # live push to the panel
        assert msg["success"] and len(msg["result"]) == 3
        assert msg["result"][-1]["code"] == "device_offline"

        await ws.send_json({"id": 3, "type": "aipai_ato/temperature", "serial": "123", "hours": 24})
        msg = await result(3)
        assert msg["success"] and len(msg["result"]["samples"]) == 1  # 5-min interval
        assert msg["result"]["stats"]["max"] == 24.7

        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert diag["entry"]["data"]["broker_password"] == "**REDACTED**"
        assert diag["event_log"] and "status" in diag["state"]

        await hass.services.async_call(DOMAIN, "clear_log", {}, blocking=True)
        assert [e["code"] for e in c.log.entries] == ["log_cleared"]

        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    # persisted on unload
    assert hass_storage["aipai_ato.123.log"]["data"]["entries"][-1]["code"] == "log_cleared"
    assert hass_storage["aipai_ato.123.temperature"]["data"]["samples"]


async def test_set_timezone_and_clock_hint(hass: HomeAssistant):
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = MockConfigEntry(domain=DOMAIN, data={"serial": "123", "host": ""})
    entry.add_to_hass(hass)
    sent = []
    with mocked_device(PAYLOAD, sent):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        c = entry.runtime_data
        from homeassistant.util import dt as dt_util
        from datetime import timedelta
        ahead = (dt_util.now() + timedelta(hours=1)).replace(tzinfo=None)
        c._handle_message(dict(PAYLOAD, year=ahead.year, month=ahead.month, day=ahead.day,
                               hour=ahead.hour, minute=ahead.minute))
        clock = [e for e in c.log.entries if e["code"] == "clock"][-1]
        assert "Zeitzone" in clock["message"]
        value = await c.async_set_timezone()
        offset = dt_util.now().utcoffset().total_seconds() / 3600
        assert value == str(int(offset))
        assert sent[0] == {"type": "timeZoneSet", "timeZone": value}
        assert sent[1]["type"] == "timeSet"
        await hass.config_entries.async_unload(entry.entry_id)


async def test_temperature_backfilled_from_recorder(recorder_mock, hass: HomeAssistant, hass_ws_client, freezer):
    """Before the own recording starts, the panel shows the sensor's HA history."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.components.recorder.common import (
        async_wait_recording_done as wait_recorded,
    )

    entry = MockConfigEntry(domain=DOMAIN, data={"serial": "123", "host": ""})
    entry.add_to_hass(hass)
    with mocked_device(PAYLOAD, []):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        c = entry.runtime_data
        sensor = entity(hass, "sensor", "_temperature")
        # sensor history from earlier versions (6 h and 3 h ago)
        now = dt_util.utcnow()
        for hours, value in ((6, 25.1), (3, 25.6), (2, "unavailable")):
            freezer.move_to(now - timedelta(hours=hours))
            hass.states.async_set(sensor, str(value))
            await hass.async_block_till_done()
            await wait_recorded(hass)
        freezer.move_to(now)
        c.temps.samples = []
        c.temps.add(25.9)

        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": "aipai_ato/temperature", "serial": "123", "hours": 24})
        msg = await ws.receive_json()
        assert msg["success"], msg
        r = msg["result"]
        assert r["recorded"] == 1 and r["from_recorder"] >= 2, r
        values = [s[1] for s in r["samples"]]
        assert 25.1 in values and 25.6 in values and values[-1] == 25.9
        assert [s[0] for s in r["samples"]] == sorted(s[0] for s in r["samples"])
        assert r["stats"]["min"] == 25.1 and r["stats"]["max"] == 25.9
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
