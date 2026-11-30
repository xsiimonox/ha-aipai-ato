"""Live test against the real device. Run with:  pytest tests/test_live.py --live
Only reads state (readLog); sends no control commands."""
import os

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant

from custom_components.aipai_ato.const import DOMAIN

pytestmark = [
    pytest.mark.skipif(not (os.environ.get("AIPAI_LIVE") and os.environ.get("AIPAI_HOST")), reason="set AIPAI_LIVE=1 and AIPAI_HOST"),
    pytest.mark.enable_socket,
]
HOST = os.environ.get("AIPAI_HOST", "")


@pytest.fixture
def real_network():
    import socket
    import pytest_socket
    from pytest_homeassistant_custom_component import plugins

    saved = socket.socket.connect, socket.getaddrinfo
    socket.socket.connect = pytest_socket._true_connect
    socket.getaddrinfo = plugins._real_getaddrinfo
    yield
    socket.socket.connect, socket.getaddrinfo = saved


async def test_live_setup(hass: HomeAssistant, socket_enabled, real_network):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": HOST, "serial": "", "broker": "mqtt.doseen.com", "broker_port": 1883,
         "broker_username": "aplus", "broker_password": "19491001"},
    )
    assert result["type"] == "create_entry", result
    print("ENTRY", result["title"], result["data"])
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.state is config_entries.ConfigEntryState.LOADED
    states = {s.entity_id: (s.state, dict(s.attributes)) for s in hass.states.async_all()}
    for k, v in sorted(states.items()):
        print(k, v[0], {a: b for a, b in v[1].items() if a in ("unit_of_measurement", "raw", "offset", "device_class")})
    temp = [v for k, v in states.items() if k.startswith("sensor.") and "temperatur" in k]
    assert temp and float(temp[0][0]) > 0
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
