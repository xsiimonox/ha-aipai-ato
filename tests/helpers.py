from contextlib import contextmanager
from unittest.mock import AsyncMock, patch

from custom_components.aipai_ato.coordinator import parse_read_log

P = "custom_components.aipai_ato.coordinator.AipaiAtoCoordinator."


@contextmanager
def mocked_device(payload, sent: list):
    """Coordinator without MQTT: commands are recorded in ``sent``."""

    async def cmd(self, p):
        sent.append(p)

    async def start(self):
        await self.async_load_storage()

    async def stop(self):
        await self.log.async_flush()
        await self.temps.async_flush()

    with patch(P + "async_start", start), patch(P + "async_stop", stop), \
         patch(P + "_async_update_data", AsyncMock(return_value=parse_read_log(payload))), \
         patch(P + "async_command", cmd), \
         patch("custom_components.aipai_ato.coordinator.asyncio.sleep", AsyncMock()):
        yield


def entity(hass, domain, suffix):
    ids = [s.entity_id for s in hass.states.async_all(domain) if s.entity_id.endswith(suffix)]
    assert ids, f"{domain}.*{suffix} not found: {[s.entity_id for s in hass.states.async_all(domain)]}"
    return ids[0]
