"""Config flow for AIPAI Smart ATO."""

from __future__ import annotations

import asyncio
import ipaddress
import re
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.components import network
from homeassistant.core import callback
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_BROKER,
    CONF_BROKER_PASS,
    CONF_BROKER_PORT,
    CONF_BROKER_USER,
    CONF_POLL_INTERVAL,
    CONF_SERIAL,
    DEFAULT_BROKER,
    DEFAULT_BROKER_PASS,
    DEFAULT_BROKER_PORT,
    DEFAULT_BROKER_USER,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    CONF_MAX_PUMP_TIME,
    DEFAULT_MAX_PUMP_TIME,
    CONF_GUARD_AUTO_OFF,
    CONF_GUARD_MAX_DAY,
    CONF_GUARD_MAX_HOUR,
    DEFAULT_GUARD_AUTO_OFF,
    DEFAULT_GUARD_MAX_DAY,
    DEFAULT_GUARD_MAX_HOUR,
)


GETIP_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+,([^,]+),[^,]*,(W\w*)$")


async def fetch_serial(
    session: aiohttp.ClientSession, host: str, timeout: float = 8
) -> tuple[str, str]:
    """Ask the device for its serial: ``ip,serial,flag,model`` (model W01 = ATO)."""
    async with session.get(
        f"http://{host}/", params={"sta": "getip"},
        timeout=aiohttp.ClientTimeout(total=timeout),
    ) as resp:
        text = (await resp.text()).strip()
    match = GETIP_RE.match(text)
    if not match:
        raise ValueError(f"Not an AIPAI ATO: {text[:60]}")
    return match.group(1).strip(), match.group(2)


async def scan_network(hass) -> dict[str, tuple[str, str]]:
    """Probe every host of the local IPv4 networks. Returns {ip: (serial, model)}."""
    hosts: list[str] = []
    for adapter in await network.async_get_adapters(hass):
        if not adapter["enabled"]:
            continue
        for ip in adapter["ipv4"]:
            prefix = ip["network_prefix"]
            if prefix < 22:  # do not scan huge networks
                prefix = 24
            net = ipaddress.ip_network(f"{ip['address']}/{prefix}", strict=False)
            if net.is_loopback or net.is_link_local:
                continue
            hosts += [str(h) for h in net.hosts() if str(h) != ip["address"]]
    session = async_get_clientsession(hass)
    sem = asyncio.Semaphore(64)
    found: dict[str, tuple[str, str]] = {}

    async def probe(host: str) -> None:
        async with sem:
            try:
                found[host] = await fetch_serial(session, host, timeout=1.5)
            except (aiohttp.ClientError, TimeoutError, ValueError, OSError):
                pass

    await asyncio.gather(*(probe(h) for h in dict.fromkeys(hosts)))
    return found


def _entry_data(host: str, serial: str, model: str, broker: dict[str, Any] | None = None) -> dict[str, Any]:
    broker = broker or {}
    return {
        CONF_HOST: host,
        CONF_SERIAL: serial,
        "model": model,
        CONF_BROKER: broker.get(CONF_BROKER, DEFAULT_BROKER),
        CONF_BROKER_PORT: broker.get(CONF_BROKER_PORT, DEFAULT_BROKER_PORT),
        CONF_BROKER_USER: broker.get(CONF_BROKER_USER, DEFAULT_BROKER_USER),
        CONF_BROKER_PASS: broker.get(CONF_BROKER_PASS, DEFAULT_BROKER_PASS),
    }


class AipaiAtoConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, tuple[str, str]] = {}
        self._discovered: tuple[str, str, str] | None = None

    # ------------------------------------------------------------ discovery
    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        host = discovery_info.ip
        try:
            serial, model = await fetch_serial(async_get_clientsession(self.hass), host, timeout=4)
        except (aiohttp.ClientError, TimeoutError, ValueError, OSError):
            return self.async_abort(reason="not_aipai_ato")
        await self.async_set_unique_id(serial)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
        self._discovered = (host, serial, model)
        self.context["title_placeholders"] = {"serial": serial, "host": host}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._discovered
        host, serial, model = self._discovered
        if user_input is not None:
            return self.async_create_entry(
                title=f"AIPAI ATO {serial}", data=_entry_data(host, serial, model)
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={"serial": serial, "host": host},
        )

    # ------------------------------------------------------------ user
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["scan", "manual"])

    async def async_step_scan(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            host = user_input[CONF_HOST]
            serial, model = self._found[host]
            await self.async_set_unique_id(serial)
            self._abort_if_unique_id_configured(updates={CONF_HOST: host})
            return self.async_create_entry(
                title=f"AIPAI ATO {serial}", data=_entry_data(host, serial, model)
            )
        found = await scan_network(self.hass)
        configured = {e.unique_id for e in self._async_current_entries()}
        self._found = {h: v for h, v in found.items() if v[0] not in configured}
        if not self._found:
            return self.async_abort(reason="no_devices_found")
        options = {h: f"{v[1]} {v[0]} ({h})" for h, v in self._found.items()}
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=next(iter(options))): vol.In(options)}),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input.get(CONF_HOST, "").strip()
            serial = user_input.get(CONF_SERIAL, "").strip()
            model = "W01"
            if host and not serial:
                try:
                    serial, model = await fetch_serial(async_get_clientsession(self.hass), host)
                except (aiohttp.ClientError, TimeoutError, ValueError, OSError):
                    errors["base"] = "cannot_connect"
            elif not serial:
                errors["base"] = "need_host_or_serial"

            if not errors:
                await self.async_set_unique_id(serial)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"AIPAI ATO {serial}",
                    data=_entry_data(host, serial, model, user_input),
                )

        schema = vol.Schema(
            {
                vol.Optional(CONF_HOST, default=""): str,
                vol.Optional(CONF_SERIAL, default=""): str,
                vol.Required(CONF_BROKER, default=DEFAULT_BROKER): str,
                vol.Required(CONF_BROKER_PORT, default=DEFAULT_BROKER_PORT): int,
                vol.Required(CONF_BROKER_USER, default=DEFAULT_BROKER_USER): str,
                vol.Required(CONF_BROKER_PASS, default=DEFAULT_BROKER_PASS): str,
            }
        )
        return self.async_show_form(step_id="manual", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AipaiAtoOptionsFlow()


class AipaiAtoOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        conf = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_POLL_INTERVAL,
                    default=conf.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
                ): vol.All(int, vol.Range(min=10, max=3600)),
                vol.Required(
                    CONF_MAX_PUMP_TIME,
                    default=conf.get(CONF_MAX_PUMP_TIME, DEFAULT_MAX_PUMP_TIME),
                ): vol.All(int, vol.Range(min=5, max=600)),
                vol.Required(
                    CONF_GUARD_MAX_HOUR,
                    default=conf.get(CONF_GUARD_MAX_HOUR, DEFAULT_GUARD_MAX_HOUR),
                ): vol.All(int, vol.Range(min=0, max=100)),
                vol.Required(
                    CONF_GUARD_MAX_DAY,
                    default=conf.get(CONF_GUARD_MAX_DAY, DEFAULT_GUARD_MAX_DAY),
                ): vol.All(int, vol.Range(min=0, max=1000)),
                vol.Required(
                    CONF_GUARD_AUTO_OFF,
                    default=conf.get(CONF_GUARD_AUTO_OFF, DEFAULT_GUARD_AUTO_OFF),
                ): bool,
                vol.Required(CONF_BROKER, default=conf.get(CONF_BROKER, DEFAULT_BROKER)): str,
                vol.Required(
                    CONF_BROKER_PORT, default=conf.get(CONF_BROKER_PORT, DEFAULT_BROKER_PORT)
                ): int,
                vol.Required(
                    CONF_BROKER_USER, default=conf.get(CONF_BROKER_USER, DEFAULT_BROKER_USER)
                ): str,
                vol.Required(
                    CONF_BROKER_PASS, default=conf.get(CONF_BROKER_PASS, DEFAULT_BROKER_PASS)
                ): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
