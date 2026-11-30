"""AIPAI Smart ATO integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import UpdateFailed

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
    CONF_MAX_PUMP_TIME,
    DEFAULT_MAX_PUMP_TIME,
    CONF_GUARD_AUTO_OFF,
    CONF_GUARD_MAX_DAY,
    CONF_GUARD_MAX_HOUR,
    DEFAULT_GUARD_AUTO_OFF,
    DEFAULT_GUARD_MAX_DAY,
    DEFAULT_GUARD_MAX_HOUR,
)
from .coordinator import AipaiAtoCoordinator
from .const import DOMAIN
from .services import async_remove_panel, async_setup_panel, async_setup_services

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

type AipaiConfigEntry = ConfigEntry[AipaiAtoCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: AipaiConfigEntry) -> bool:
    conf = {**entry.data, **entry.options}
    coordinator = AipaiAtoCoordinator(
        hass,
        serial=conf[CONF_SERIAL],
        client_suffix=entry.entry_id[-8:],
        broker=conf.get(CONF_BROKER, DEFAULT_BROKER),
        port=int(conf.get(CONF_BROKER_PORT, DEFAULT_BROKER_PORT)),
        username=conf.get(CONF_BROKER_USER, DEFAULT_BROKER_USER),
        password=conf.get(CONF_BROKER_PASS, DEFAULT_BROKER_PASS),
        poll_interval=int(conf.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)),
        max_pump_time=int(conf.get(CONF_MAX_PUMP_TIME, DEFAULT_MAX_PUMP_TIME)),
        guard_max_per_hour=int(conf.get(CONF_GUARD_MAX_HOUR, DEFAULT_GUARD_MAX_HOUR)),
        guard_max_per_day=int(conf.get(CONF_GUARD_MAX_DAY, DEFAULT_GUARD_MAX_DAY)),
        guard_auto_off=bool(conf.get(CONF_GUARD_AUTO_OFF, DEFAULT_GUARD_AUTO_OFF)),
    )
    try:
        await coordinator.async_start()
    except UpdateFailed as err:
        raise ConfigEntryNotReady(str(err)) from err

    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady:
        await coordinator.async_stop()
        raise

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_setup_services(hass)
    await async_setup_panel(hass)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: AipaiConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AipaiConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_stop()
        others = [e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id != entry.entry_id]
        if not others:
            async_remove_panel(hass)
    return ok
