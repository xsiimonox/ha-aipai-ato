"""MQTT client + data coordinator for the AIPAI Smart ATO.

The device does not offer a local control API (its HTTP server only answers
``?sta=getip`` for provisioning). The vendor app talks to it through the
vendor MQTT broker:

  publish   water/<SN>/mob   (commands from app)
  subscribe water/<SN>/dev   (answers from device)

The device only answers requests; it does not push state by itself, so the
coordinator polls with ``{"type": "readLog"}``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Any

import paho.mqtt.client as mqtt

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    ISRUN_STOPPED,
    MODE_TIMER,
    EVENT_GUARD_TRIPPED,
    ISRUN_FAULT,
    ISRUN_PUMPING,
    ISRUN_RUNNING,
    MODE_MAP,
    STATUS_MAP,
)
from .guard import TopupGuard
from .reservoir import ReservoirTracker

_LOGGER = logging.getLogger(__name__)

RESPONSE_TIMEOUT = 10
CALIBRATION_SECONDS = 10
# a manual motorStart increments the device's top-up counter by one; ignore it
# for the automatic consumption estimate for this long after the run
SWALLOW_WINDOW = 180


def parse_read_log(obj: dict[str, Any]) -> dict[str, Any]:
    """Turn a ``readLog`` answer into a flat state dict."""
    data: dict[str, Any] = {}

    try:
        temp_raw = float(obj.get("temp"))
    except (TypeError, ValueError):
        temp_raw = None
    offset = obj.get("tempPlus")
    try:
        offset = float(offset) if offset is not None else None
    except (TypeError, ValueError):
        offset = None
    data["temperature_raw"] = temp_raw
    data["temperature_offset"] = offset
    if temp_raw is not None:
        data["temperature"] = round(temp_raw + (offset or 0.0), 1)
    else:
        data["temperature"] = None

    isrun = obj.get("isrun")
    data["isrun"] = isrun
    data["status"] = STATUS_MAP.get(isrun, "unknown")
    data["running"] = isrun == ISRUN_RUNNING
    data["pumping"] = isrun == ISRUN_PUMPING
    data["fault"] = isrun == ISRUN_FAULT

    mode = obj.get("waterMode")
    data["water_mode"] = MODE_MAP.get(mode)
    data["water_mode_raw"] = mode
    wt = obj.get("waterTime")
    data["water_time"] = int(wt) // 1000 if isinstance(wt, (int, float)) else None

    try:
        dev_dt = datetime(
            int(obj["year"]), int(obj["month"]), int(obj["day"]),
            int(obj["hour"]), int(obj["minute"]),
        )
    except (KeyError, TypeError, ValueError):
        dev_dt = None
    data["device_time"] = dev_dt.strftime("%Y-%m-%d %H:%M") if dev_dt else None

    # msg: {"m6": "0,0,...,0,", ...} -> per-day top-up counts for each month
    log: dict[int, list[int]] = {}
    try:
        raw_log = json.loads(obj.get("msg") or "{}")
        for key, val in raw_log.items():
            month = int(str(key).lstrip("m"))
            log[month] = [int(x) for x in str(val).split(",") if x.strip() != ""]
    except (ValueError, TypeError):
        _LOGGER.debug("Could not parse log: %s", obj.get("msg"))

    data["topups_today"] = None
    data["topups_yesterday"] = None
    data["topups_month"] = None
    if dev_dt and dev_dt.month in log:
        days = log[dev_dt.month]
        if len(days) >= dev_dt.day:
            data["topups_today"] = days[dev_dt.day - 1]
        data["topups_month"] = sum(days)
        yday = dev_dt - timedelta(days=1)
        ydays = log.get(yday.month, [])
        if len(ydays) >= yday.day:
            data["topups_yesterday"] = ydays[yday.day - 1]
    data["log"] = {f"m{k}": v for k, v in sorted(log.items())}
    return data


class AipaiAtoCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Keeps an MQTT connection to the ATO and exposes its state."""

    def __init__(
        self,
        hass: HomeAssistant,
        serial: str,
        broker: str,
        port: int,
        username: str,
        password: str,
        poll_interval: int,
        max_pump_time: int = 30,
        guard_max_per_hour: int = 0,
        guard_max_per_day: int = 0,
        guard_auto_off: bool = False,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{serial}",
            update_interval=timedelta(seconds=poll_interval),
        )
        self.serial = serial
        self.max_pump_time = max_pump_time
        self.guard = TopupGuard(guard_max_per_hour, guard_max_per_day)
        self.guard_auto_off = guard_auto_off
        self.reservoir = ReservoirTracker(hass, serial)
        self._broker = broker
        self._port = port
        self._sub_topic = f"water/{serial}/dev"
        self._pub_topic = f"water/{serial}/mob"
        self._connected = asyncio.Event()
        self._pending: asyncio.Future | None = None
        self.last_event: str | None = None
        self.last_event_type: str | None = None
        # derived pump activity (see binary_sensor)
        self.topup_detected_at: float | None = None

        # manual pump runs started from Home Assistant
        self._run_started: float | None = None
        self._run_is_calibration = False
        self._restore_auto = False
        self._safety_unsub: CALLBACK_TYPE | None = None
        self._swallow = 0
        self._swallow_until = 0.0
        self._last_count: int | None = None
        self._last_poll: float | None = None
        # calibration: idle | running | waiting
        self.calibration = "idle"
        self.calibration_seconds = CALIBRATION_SECONDS
        self._calibration_task: asyncio.Task | None = None

        self._client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"water-{serial}-HA",
            clean_session=True,
        )
        self._client.username_pw_set(username, password)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=2, max_delay=60)

    # ------------------------------------------------------------------ MQTT
    async def async_start(self) -> None:
        """Load stored state and connect to the broker."""
        await self.reservoir.async_load()

        def _connect() -> None:
            self._client.connect_async(self._broker, self._port, keepalive=60)
            self._client.loop_start()

        await self.hass.async_add_executor_job(_connect)
        try:
            await asyncio.wait_for(self._connected.wait(), timeout=15)
        except asyncio.TimeoutError as err:
            await self.async_stop()
            raise UpdateFailed(
                f"Cannot connect to MQTT broker {self._broker}:{self._port}"
            ) from err

    async def async_stop(self) -> None:
        if self._calibration_task:
            self._calibration_task.cancel()
        if self._run_started is not None:
            # never leave the pump running when the integration unloads
            try:
                await self.async_pump_stop()
            except HomeAssistantError:
                pass

        def _stop() -> None:
            self._client.disconnect()
            self._client.loop_stop()

        await self.hass.async_add_executor_job(_stop)

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        if reason_code.is_failure:
            _LOGGER.error("MQTT connect failed: %s", reason_code)
            return
        client.subscribe(self._sub_topic, qos=0)
        self.hass.loop.call_soon_threadsafe(self._connected.set)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        _LOGGER.debug("MQTT disconnected: %s", reason_code)
        self.hass.loop.call_soon_threadsafe(self._connected.clear)

    def _on_message(self, client, userdata, msg):
        try:
            obj = json.loads(msg.payload)
        except ValueError:
            _LOGGER.debug("Non-JSON payload on %s: %s", msg.topic, msg.payload)
            return
        self.hass.loop.call_soon_threadsafe(self._handle_message, obj)

    @callback
    def _handle_message(self, obj: dict[str, Any]) -> None:
        _LOGGER.debug("Received: %s", obj)
        if obj.get("type") == "readLog":
            new = parse_read_log(obj)
            old = self.data or {}
            if (
                old.get("topups_today") is not None
                and new.get("topups_today") is not None
                and new["topups_today"] > old["topups_today"]
            ):
                self.topup_detected_at = time.monotonic()
            self._account_consumption(new)
            if self.guard.observe(new.get("topups_today")):
                self._guard_tripped()
            new["topups_last_hour"] = self.guard.last_hour()
            if self._pending and not self._pending.done():
                self._pending.set_result(new)
            else:
                self.async_set_updated_data(new)
            return

        # Any other answer: command acknowledgement ("msg" is an i18n key)
        self.last_event_type = obj.get("type")
        self.last_event = obj.get("msg")
        if self.data is not None:
            self.async_update_listeners()
        if obj.get("type") in ("motorStop", "motorStart", "motorRecover",
                               "reFilter", "deviceSet", "timeSet", "tempPlus"):
            self.hass.async_create_task(self._delayed_refresh())

    # ---------------------------------------------------- reservoir estimate
    @callback
    def _account_consumption(self, new: dict[str, Any]) -> None:
        """Subtract automatic top-ups from the reservoir estimate.

        Timer mode: every counter increment = ``waterTime`` seconds of pumping.
        Traditional mode: the device does not count top-ups; pumping time is
        estimated from polls that report ``isrun == 3``.
        Manual runs from Home Assistant are measured exactly elsewhere.
        """
        now = time.monotonic()
        count = new.get("topups_today")
        delta = 0
        if count is not None:
            if self._last_count is not None:
                delta = count - self._last_count if count >= self._last_count else count
            self._last_count = count
        if self._swallow and now > self._swallow_until and self._run_started is None:
            self._swallow = 0
        if delta > 0 and self._swallow:
            used = min(delta, self._swallow)
            delta -= used
            self._swallow -= used

        seconds = 0.0
        if new.get("water_mode_raw") == MODE_TIMER:
            if delta > 0 and new.get("water_time"):
                seconds = delta * new["water_time"]
        elif new.get("pumping") and self._run_started is None and self._last_poll:
            interval = self.update_interval.total_seconds()
            seconds = min(now - self._last_poll, interval * 1.5)
        self._last_poll = now
        if seconds:
            self.reservoir.add_pump_time(seconds)

    @callback
    def reservoir_changed(self) -> None:
        if self.data is not None:
            self.async_update_listeners()

    # ------------------------------------------------------------ guard
    @callback
    def _guard_tripped(self) -> None:
        _LOGGER.warning(
            "Top-up guard tripped (%s: %s top-ups)%s",
            self.guard.reason, self.guard.tripped_value,
            ", switching automatic top-up off" if self.guard_auto_off else "",
        )
        self.hass.bus.async_fire(
            EVENT_GUARD_TRIPPED,
            {
                "serial": self.serial,
                "reason": self.guard.reason,
                "value": self.guard.tripped_value,
                "auto_off": self.guard_auto_off,
            },
        )
        if self.guard_auto_off:
            self._restore_auto = False
            self.hass.async_create_task(
                self.async_command({"type": "motorStop", "status": 1})
            )

    @callback
    def reset_guard(self) -> None:
        self.guard.reset()
        if self.data is not None:
            self.data["topups_last_hour"] = self.guard.last_hour()
            self.async_update_listeners()

    # ------------------------------------------------------------ manual pump
    @property
    def manual_run_active(self) -> bool:
        return self._run_started is not None

    async def async_pump_start(self, max_seconds: float | None = None, *, calibration: bool = False) -> None:
        """Start the pump (``motorStart`` runs until ``motorStop``!)."""
        if self.calibration == "running" and not calibration:
            raise HomeAssistantError("Calibration in progress")
        if self._run_started is None:
            isrun = (self.data or {}).get("isrun")
            self._restore_auto = isrun not in (None, ISRUN_STOPPED)
        await self.async_command({"type": "motorStart", "status": 1})
        if self._run_started is None:
            self._run_started = time.monotonic()
            self._run_is_calibration = calibration
            self._swallow += 1
        if self._safety_unsub:
            self._safety_unsub()
        limit = max_seconds if max_seconds is not None else self.max_pump_time
        self._safety_unsub = async_call_later(self.hass, limit, self._safety_stop)
        self.async_update_listeners()

    async def _safety_stop(self, _now) -> None:
        self._safety_unsub = None
        if self._run_started is not None and not self._run_is_calibration:
            _LOGGER.info("Safety stop after %s s", self.max_pump_time)
            await self.async_pump_stop()

    async def async_pump_stop(self) -> float:
        """Stop the pump; returns the measured run time of a manual run."""
        if self._safety_unsub:
            self._safety_unsub()
            self._safety_unsub = None
        await self.async_command({"type": "motorStop", "status": 1})
        duration = 0.0
        if self._run_started is not None:
            duration = time.monotonic() - self._run_started
            if not self._run_is_calibration:
                self.reservoir.add_pump_time(duration)
            self._run_started = None
            self._swallow_until = time.monotonic() + SWALLOW_WINDOW
        if self._restore_auto and not self.guard.tripped:
            self._restore_auto = False
            await asyncio.sleep(1.5)
            await self.async_command({"type": "reFilter"})
        self.async_update_listeners()
        return duration

    # ------------------------------------------------------------ calibration
    async def async_start_calibration(self) -> None:
        if self.calibration == "running":
            raise HomeAssistantError("Calibration already running")
        if (self.data or {}).get("pumping") or self._run_started is not None:
            raise HomeAssistantError("Pump is already running")
        self.calibration = "running"
        self.async_update_listeners()
        self._calibration_task = self.hass.async_create_task(self._run_calibration())

    async def _run_calibration(self) -> None:
        try:
            await self.async_pump_start(self.calibration_seconds + 10, calibration=True)
            await asyncio.sleep(self.calibration_seconds)
            await self.async_pump_stop()
            self.calibration = "waiting"
        except asyncio.CancelledError:
            await self.async_pump_stop()
            self.calibration = "idle"
            raise
        except HomeAssistantError as err:
            _LOGGER.error("Calibration failed: %s", err)
            self.calibration = "idle"
        finally:
            self._calibration_task = None
            self.async_update_listeners()

    @callback
    def finish_calibration(self, ml: float) -> float:
        if ml <= 0:
            raise HomeAssistantError("Volume must be > 0 ml")
        flow = round(ml / self.calibration_seconds, 3)
        self.reservoir.set_flow(flow)
        self.reservoir.consume_ml(ml)
        self.calibration = "idle"
        self.async_update_listeners()
        return flow

    @callback
    def cancel_calibration(self) -> None:
        if self._calibration_task:
            self._calibration_task.cancel()
        self.calibration = "idle"
        self.async_update_listeners()

    # ------------------------------------------------------------ transport
    async def _delayed_refresh(self) -> None:
        await asyncio.sleep(1.5)
        await self.async_request_refresh()

    async def async_publish(self, payload: dict[str, Any]) -> None:
        if not self._connected.is_set():
            raise HomeAssistantError("MQTT broker not connected")
        data = json.dumps(payload)
        _LOGGER.debug("Publishing to %s: %s", self._pub_topic, data)
        await self.hass.async_add_executor_job(
            self._client.publish, self._pub_topic, data
        )

    async def _async_update_data(self) -> dict[str, Any]:
        if not self._connected.is_set():
            raise UpdateFailed("MQTT broker not connected")
        loop = asyncio.get_running_loop()
        self._pending = loop.create_future()
        try:
            await self.async_publish(
                {"type": "readLog", "month": datetime.now().month}
            )
            return await asyncio.wait_for(self._pending, RESPONSE_TIMEOUT)
        except asyncio.TimeoutError as err:
            raise UpdateFailed("Device did not answer (offline?)") from err
        except HomeAssistantError as err:
            raise UpdateFailed(str(err)) from err
        finally:
            self._pending = None

    async def async_command(self, payload: dict[str, Any]) -> None:
        await self.async_publish(payload)
