"""Services, websocket API and sidebar panel for AIPAI Smart ATO."""

from __future__ import annotations

import logging
import time
from functools import partial
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .history import TEMP_INTERVAL, downsample, sample_stats

_LOGGER = logging.getLogger(__name__)

PANEL_URL = "aipai-ato"
STATIC_URL = "/aipai_ato_static"
PANEL_JS = "aipai-ato-panel.js"
VERSION = "0.3.2"

ATTR_SERIAL = "serial"


def _coordinators(hass: HomeAssistant):
    return {
        e.runtime_data.serial: e.runtime_data
        for e in hass.config_entries.async_loaded_entries(DOMAIN)
    }


def _get(hass: HomeAssistant, call: ServiceCall):
    coords = _coordinators(hass)
    serial = call.data.get(ATTR_SERIAL)
    if serial:
        if serial not in coords:
            raise ServiceValidationError(f"Unknown serial {serial}")
        return coords[serial]
    if len(coords) == 1:
        return next(iter(coords.values()))
    raise ServiceValidationError("Several devices configured - please give 'serial'")


async def async_setup_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, "start_calibration"):
        return
    base = {vol.Optional(ATTR_SERIAL): cv.string}

    async def start_calibration(call: ServiceCall) -> None:
        await _get(hass, call).async_start_calibration()

    async def finish_calibration(call: ServiceCall) -> ServiceResponse:
        flow = _get(hass, call).finish_calibration(call.data["ml"])
        return {"flow_ml_s": flow}

    async def set_reservoir(call: ServiceCall) -> None:
        c = _get(hass, call)
        r = c.reservoir
        if "capacity_l" in call.data:
            r.set_capacity(call.data["capacity_l"])
        if call.data.get("refill"):
            r.refill()
            c.log.add("info", "reservoir", "Behälter als aufgefüllt markiert")
        if "content_l" in call.data:
            r.set_remaining(call.data["content_l"])
        if "flow_ml_s" in call.data:
            r.set_flow(call.data["flow_ml_s"])
        c.reservoir_changed()

    async def pump_run(call: ServiceCall) -> None:
        await _get(hass, call).async_pump_start(call.data["seconds"])

    hass.services.async_register(DOMAIN, "start_calibration", start_calibration, vol.Schema(base))
    hass.services.async_register(
        DOMAIN, "finish_calibration", finish_calibration,
        vol.Schema({**base, vol.Required("ml"): vol.All(vol.Coerce(float), vol.Range(min=1, max=100000))}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, "set_reservoir", set_reservoir,
        vol.Schema({
            **base,
            vol.Optional("capacity_l"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1000)),
            vol.Optional("content_l"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1000)),
            vol.Optional("flow_ml_s"): vol.All(vol.Coerce(float), vol.Range(min=0, max=500)),
            vol.Optional("refill"): cv.boolean,
        }),
    )
    async def clear_log(call: ServiceCall) -> None:
        c = _get(hass, call)
        c.log.clear()
        c.log.add("info", "log_cleared", "Protokoll geleert")

    hass.services.async_register(DOMAIN, "clear_log", clear_log, vol.Schema(base))
    hass.services.async_register(
        DOMAIN, "pump_run", pump_run,
        vol.Schema({**base, vol.Required("seconds"): vol.All(vol.Coerce(float), vol.Range(min=1, max=600))}),
    )


# ------------------------------------------------------------------ websocket
@websocket_api.websocket_command({vol.Required("type"): "aipai_ato/devices"})
@callback
def ws_devices(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    reg = er.async_get(hass)
    result = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        c = entry.runtime_data
        entities = {}
        for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
            prefix = f"{c.serial}_"
            if ent.unique_id.startswith(prefix):
                entities[ent.unique_id[len(prefix):]] = ent.entity_id
        result.append({
            "entry_id": entry.entry_id,
            "serial": c.serial,
            "title": entry.title,
            "entities": entities,
            "calibration_seconds": c.calibration_seconds,
            "max_pump_time": c.max_pump_time,
        })
    connection.send_result(msg["id"], result)


def _by_serial(hass: HomeAssistant, serial: str):
    coords = _coordinators(hass)
    return coords.get(serial)


@websocket_api.websocket_command(
    {vol.Required("type"): "aipai_ato/log", vol.Required("serial"): str,
     vol.Optional("limit", default=500): int}
)
@callback
def ws_log(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    c = _by_serial(hass, msg["serial"])
    if c is None:
        connection.send_error(msg["id"], "not_found", "Unknown serial")
        return
    connection.send_result(msg["id"], list(c.log.entries)[-msg["limit"]:])


@websocket_api.websocket_command(
    {vol.Required("type"): "aipai_ato/log/subscribe", vol.Required("serial"): str}
)
@callback
def ws_log_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    c = _by_serial(hass, msg["serial"])
    if c is None:
        connection.send_error(msg["id"], "not_found", "Unknown serial")
        return

    @callback
    def forward(entry: dict[str, Any]) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], entry))

    connection.subscriptions[msg["id"]] = c.log.subscribe(forward)
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): "aipai_ato/temperature", vol.Required("serial"): str,
     vol.Optional("hours", default=24): vol.All(vol.Coerce(float), vol.Range(min=1, max=24 * 30))}
)
@websocket_api.async_response
async def ws_temperature(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    c = _by_serial(hass, msg["serial"])
    if c is None:
        connection.send_error(msg["id"], "not_found", "Unknown serial")
        return
    now = time.time()
    start = now - msg["hours"] * 3600
    own = c.temps.since(msg["hours"], now)
    # The own recording only starts when the integration is installed and has
    # gaps while Home Assistant is down. Fill the time before its first sample
    # from the recorder history of the temperature sensor.
    until = own[0][0] if own else now
    older: list[list[float]] = []
    if until - start > 2 * TEMP_INTERVAL:
        older = await _recorder_samples(hass, c.serial, start, until - TEMP_INTERVAL / 2)
    samples = older + own
    connection.send_result(msg["id"], {
        "samples": samples,
        "stats": sample_stats(samples),
        "recorded": len(own),
        "from_recorder": len(older),
    })


async def _recorder_samples(hass: HomeAssistant, serial: str, start: float, end: float) -> list[list[float]]:
    """Temperature sensor history from the HA recorder, one value per 5 minutes."""
    if "recorder" not in hass.config.components:
        return []
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{serial}_temperature")
    if entity_id is None:
        return []
    from homeassistant.components.recorder import get_instance, history

    start_dt = dt_util.utc_from_timestamp(start)
    end_dt = dt_util.utc_from_timestamp(end)
    try:
        result = await get_instance(hass).async_add_executor_job(
            partial(
                history.state_changes_during_period, hass, start_dt, end_dt, entity_id,
                no_attributes=True, include_start_time_state=True,
            )
        )
    except Exception:  # noqa: BLE001 - history is a bonus, never break the panel
        _LOGGER.debug("Recorder history for %s not available", entity_id, exc_info=True)
        return []
    points = []
    for state in result.get(entity_id, []):
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            continue  # unknown / unavailable
        points.append((max(state.last_updated.timestamp(), start), value))
    return downsample(points)


# ---------------------------------------------------------------------- panel
async def async_setup_panel(hass: HomeAssistant) -> None:
    if not hass.data.get(f"{DOMAIN}_static"):
        hass.data[f"{DOMAIN}_static"] = True
        websocket_api.async_register_command(hass, ws_devices)
        websocket_api.async_register_command(hass, ws_log)
        websocket_api.async_register_command(hass, ws_log_subscribe)
        websocket_api.async_register_command(hass, ws_temperature)
        path = Path(__file__).parent / "frontend"
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(path), cache_headers=False)]
        )
    if hass.data.get(f"{DOMAIN}_panel"):
        return
    hass.data[f"{DOMAIN}_panel"] = True
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="aipai-ato-panel",
        sidebar_title="Nachfüllanlage",
        sidebar_icon="mdi:water-pump",
        module_url=f"{STATIC_URL}/{PANEL_JS}?v={VERSION}",
        require_admin=False,
        config={},
    )


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    from homeassistant.components import frontend

    if hass.data.pop(f"{DOMAIN}_panel", None):
        frontend.async_remove_panel(hass, PANEL_URL)
