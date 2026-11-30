"""Config flow: DHCP discovery, network scan, manual."""
from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.aipai_ato.const import DOMAIN

CF = "custom_components.aipai_ato.config_flow."


async def test_dhcp_discovery(hass: HomeAssistant):
    with patch(CF + "fetch_serial", AsyncMock(return_value=("4711", "W01"))), \
         patch("custom_components.aipai_ato.async_setup_entry", AsyncMock(return_value=True)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP},
            data=DhcpServiceInfo(ip="192.168.1.50", hostname="esp-47ac2e", macaddress="8c4f0047ac2e"),
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "discovery_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"]["serial"] == "4711"
        assert result["data"]["host"] == "192.168.1.50"
        assert result["data"]["broker"] == "mqtt.doseen.com"


async def test_dhcp_other_esp_aborts(hass: HomeAssistant):
    with patch(CF + "fetch_serial", AsyncMock(side_effect=ValueError("A+"))):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP},
            data=DhcpServiceInfo(ip="192.168.1.51", hostname="esp-123456", macaddress="aabbcc000000"),
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_aipai_ato"


async def test_scan(hass: HomeAssistant):
    with patch(CF + "scan_network", AsyncMock(return_value={"192.168.1.50": ("4711", "W01")})), \
         patch("custom_components.aipai_ato.async_setup_entry", AsyncMock(return_value=True)):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        assert result["type"] is FlowResultType.MENU
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "scan"})
        assert result["step_id"] == "scan"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": "192.168.1.50"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["result"].unique_id == "4711"


async def test_scan_nothing_found(hass: HomeAssistant):
    with patch(CF + "scan_network", AsyncMock(return_value={})):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "scan"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_found"


async def test_getip_parser():
    import re
    from custom_components.aipai_ato.config_flow import GETIP_RE
    m = GETIP_RE.match("192.168.1.43,1234567,false,W01")
    assert m and m.group(1) == "1234567" and m.group(2) == "W01"
    assert not GETIP_RE.match("A+")
    assert not GETIP_RE.match("192.168.1.44,123,false,L06")  # a light, not an ATO
