"""MQTT wiring through the shared doseen_mqtt module (no broker)."""
from types import SimpleNamespace
from unittest.mock import Mock

from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

from custom_components.aipai_ato import doseen_mqtt
from custom_components.aipai_ato.const import DEFAULT_BROKER, DEFAULT_BROKER_PORT
from custom_components.aipai_ato.coordinator import AipaiAtoCoordinator


def make(hass):
    return AipaiAtoCoordinator(hass, "W01X", DEFAULT_BROKER, DEFAULT_BROKER_PORT, "u", "p", 30, client_suffix="abc")


async def test_defaults_come_from_shared_module():
    assert (DEFAULT_BROKER, DEFAULT_BROKER_PORT) == ("mqtt.doseen.com", 1883)


async def test_client_topics_and_credentials(hass):
    coord = make(hass)
    assert coord._sub_topic == "water/W01X/dev"
    assert coord._pub_topic == "water/W01X/mob"
    client = coord._client
    assert client._client_id == b"water-W01X-HA-abc"
    assert client._username == b"u" and client._password == b"p"
    assert client._callback_api_version == doseen_mqtt.mqtt.CallbackAPIVersion.VERSION2
    assert client._transport == "tcp"


async def test_connect_subscribes_and_messages_are_decoded(hass):
    coord = make(hass)
    paho = Mock()
    coord._on_connect(paho, None, {}, ReasonCode(PacketTypes.CONNACK, "Success"), None)
    paho.subscribe.assert_called_once_with("water/W01X/dev", qos=0)
    handled = []
    coord._handle_message = handled.append
    coord._on_message(None, None, SimpleNamespace(topic="t", payload=b'{"type":"readLog"}'))
    coord._on_message(None, None, SimpleNamespace(topic="t", payload=b"junk"))
    await hass.async_block_till_done()
    assert handled == [{"type": "readLog"}]
