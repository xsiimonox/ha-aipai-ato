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
from homeassistant.util import dt as dt_util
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
from .history import EventLog, TemperatureHistory

_LOGGER = logging.getLogger(__name__)

RESPONSE_TIMEOUT = 10
CALIBRATION_SECONDS = 10
# a manual motorStart increments the device's top-up counter by one; ignore it
# for the automatic consumption estimate for this long after the run
SWALLOW_WINDOW = 180
TEMP_RANGE = (20.0, 30.0)  # outside -> warning in the event log
TEMP_JUMP = 1.5  # °C between two readings -> warning (sensor problem?)
CLOCK_DRIFT_MIN = 5

STATUS_TEXT = {
    "running": "aktiv",
    "pumping": "Pumpe läuft",
    "stopped": "gestoppt (Automatik aus)",
    "fault": "Wassermangel oder Pumpenfehler",
    "unknown": "unbekannt",
}
# acknowledgements sent by the firmware (Chinese) -> German
ACK_TEXT = {
    "水泵已运行": "Pumpe läuft",
    "水泵已停止": "Pumpe gestoppt",
    "滤布已重置": "Automatik fortgesetzt",
    "电机已运行": "Motor läuft",
    "设备已尝试继续运行": "Gerät läuft weiter",
    "时间已校准": "Uhrzeit gestellt",
    "时区已更新": "Zeitzone gestellt",
    "设置完成": "Einstellung gespeichert",
    "成功保存到设备": "gespeichert",
    "错误指令": "unbekannter Befehl",
}
COMMAND_TEXT = {
    "motorStart": "Pumpe starten",
    "motorStop": "Pumpe stoppen / Automatik aus",
    "reFilter": "Automatik einschalten",
    "motorRecover": "Fortsetzen",
    "deviceSet": "Modus/Pumpzeit setzen",
    "timeSet": "Uhrzeit stellen",
    "tempPlus": "Temperaturkorrektur setzen",
    "timeZoneSet": "Zeitzone setzen",
}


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
        client_suffix: str = "",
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
        self.log = EventLog(hass, serial)
        self.temps = TemperatureHistory(hass, serial)
        self._online: bool | None = None
        self._mqtt_up: bool | None = None
        self._temp_out_of_range = False
        self._clock_drift_logged = False
        self._reservoir_low_logged = False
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
            # unique per HA installation: two clients with the same id kick each
            # other off the broker (seen as "MQTT disconnected" every few seconds)
            client_id=f"water-{serial}-HA{'-' + client_suffix if client_suffix else ''}",
            clean_session=True,
        )
        self._client.username_pw_set(username, password)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=2, max_delay=60)

    # ------------------------------------------------------------------ MQTT
    async def async_load_storage(self) -> None:
        await self.reservoir.async_load()
        await self.log.async_load()
        await self.temps.async_load()
        self.log.add("info", "start", "Integration gestartet",
                     broker=f"{self._broker}:{self._port}")

    async def async_start(self) -> None:
        """Load stored state and connect to the broker."""
        await self.async_load_storage()

        def _connect() -> None:
            self._client.connect_async(self._broker, self._port, keepalive=60)
            self._client.loop_start()

        await self.hass.async_add_executor_job(_connect)
        try:
            await asyncio.wait_for(self._connected.wait(), timeout=15)
        except asyncio.TimeoutError as err:
            self.log.add("error", "mqtt_connect_failed",
                         f"Keine Verbindung zum MQTT-Broker {self._broker}:{self._port}")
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
        await self.log.async_flush()
        await self.temps.async_flush()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        if reason_code.is_failure:
            _LOGGER.error("MQTT connect failed: %s", reason_code)
            self.hass.loop.call_soon_threadsafe(self._mqtt_state, False, str(reason_code))
            return
        client.subscribe(self._sub_topic, qos=0)
        self.hass.loop.call_soon_threadsafe(self._connected.set)
        self.hass.loop.call_soon_threadsafe(self._mqtt_state, True, "")

    def _on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        _LOGGER.debug("MQTT disconnected: %s", reason_code)
        self.hass.loop.call_soon_threadsafe(self._connected.clear)
        self.hass.loop.call_soon_threadsafe(self._mqtt_state, False, str(reason_code))

    @callback
    def _mqtt_state(self, up: bool, reason: str) -> None:
        if up == self._mqtt_up:
            return
        first = self._mqtt_up is None
        self._mqtt_up = up
        if up:
            self.log.add("info", "mqtt_connected",
                         "Verbunden mit MQTT-Broker" if first else "MQTT-Verbindung wiederhergestellt")
        else:
            self.log.add("error", "mqtt_disconnected", f"MQTT-Verbindung getrennt ({reason})")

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
            self._set_online(True)
            self._log_changes(old, new)
            self._account_consumption(new)
            self._check_reservoir()
            if self.guard.observe(new.get("topups_today")):
                self._guard_tripped()
            new["topups_last_hour"] = self.guard.last_hour()
            stats = self.temps.stats(24)
            new["temp_min_24h"], new["temp_max_24h"], new["temp_avg_24h"] = (
                stats["min"], stats["max"], stats["avg"])
            if self._pending and not self._pending.done():
                self._pending.set_result(new)
            else:
                self.async_set_updated_data(new)
            return

        # Any other answer: command acknowledgement ("msg" is an i18n key)
        self.last_event_type = obj.get("type")
        self.last_event = obj.get("msg")
        msg = str(obj.get("msg") or "")
        text = ACK_TEXT.get(msg, msg)
        level = "warning" if msg == "错误指令" else "info"
        self.log.add(level, "ack", f"Gerät bestätigt {obj.get('type')}: {text}", type=obj.get("type"), raw=msg)
        if self.data is not None:
            self.async_update_listeners()
        if obj.get("type") in ("motorStop", "motorStart", "motorRecover",
                               "reFilter", "deviceSet", "timeSet", "tempPlus"):
            self.hass.async_create_task(self._delayed_refresh())

    # ---------------------------------------------------------- event log
    @callback
    def _set_online(self, online: bool, reason: str = "") -> None:
        if online == self._online:
            return
        first = self._online is None
        self._online = online
        if online and not first:
            self.log.add("info", "device_online", "Gerät antwortet wieder")
        elif not online:
            self.log.add("error", "device_offline", f"Gerät antwortet nicht ({reason})")

    @callback
    def _log_changes(self, old: dict[str, Any], new: dict[str, Any]) -> None:
        log = self.log
        if old.get("status") != new.get("status"):
            status = new.get("status") or "unknown"
            level = {"fault": "error", "stopped": "warning", "unknown": "warning"}.get(status, "info")
            prev = STATUS_TEXT.get(old.get("status") or "", "–") if old else "–"
            log.add(level, "status", f"Status: {STATUS_TEXT.get(status, status)} (vorher {prev})",
                    isrun=new.get("isrun"))
        if old and old.get("water_mode") != new.get("water_mode"):
            log.add("info", "mode", f"Modus geändert: {new.get('water_mode')}")
        if old and old.get("water_time") != new.get("water_time"):
            log.add("info", "water_time", f"Pumpzeit geändert: {new.get('water_time')} s")
        a, b = old.get("topups_today"), new.get("topups_today")
        if a is not None and b is not None and b != a:
            delta = b - a if b > a else b
            if delta > 0:
                log.add("info", "topup", f"Nachfüllung erkannt (+{delta}, heute {b})", count=b)

        temp = new.get("temperature")
        if temp is not None:
            self.temps.add(temp)
            last = old.get("temperature")
            if last is not None and abs(temp - last) >= TEMP_JUMP:
                log.add("warning", "temp_jump",
                        f"Temperatursprung {last:.1f} → {temp:.1f} °C (Fühler prüfen?)")
            out = not (TEMP_RANGE[0] <= temp <= TEMP_RANGE[1])
            if out and not self._temp_out_of_range:
                log.add("warning", "temp_range",
                        f"Temperatur {temp:.1f} °C außerhalb {TEMP_RANGE[0]:.0f}–{TEMP_RANGE[1]:.0f} °C")
            elif not out and self._temp_out_of_range:
                log.add("info", "temp_range", f"Temperatur wieder im Bereich ({temp:.1f} °C)")
            self._temp_out_of_range = out

        dev = new.get("device_time")
        if dev:
            try:
                drift = abs((datetime.strptime(dev, "%Y-%m-%d %H:%M") - dt_util.now().replace(tzinfo=None)).total_seconds()) / 60
            except ValueError:
                drift = 0
            if drift > CLOCK_DRIFT_MIN and not self._clock_drift_logged:
                hours = round(drift / 60)
                if hours and abs(drift - hours * 60) <= 3:
                    text = (f"Geräteuhr weicht {hours} h ab – vermutlich falsche Zeitzone am Gerät "
                            "(Sommerzeit?) – „Zeitzone setzen“ drücken")
                else:
                    text = f"Geräteuhr weicht {drift:.0f} min ab – „Uhrzeit synchronisieren“ drücken"
                log.add("warning", "clock", text, device_time=dev)
                self._clock_drift_logged = True
            elif drift <= CLOCK_DRIFT_MIN:
                self._clock_drift_logged = False

    @callback
    def _check_reservoir(self) -> None:
        low = self.reservoir.low
        if low and not self._reservoir_low_logged:
            self.log.add("warning", "reservoir_low",
                         f"Vorratsbehälter fast leer ({self.reservoir.level_pct} %)")
        self._reservoir_low_logged = bool(low)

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
        self._check_reservoir()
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
        self.log.add("error", "guard",
                     f"Nachfüll-Wächter ausgelöst: {self.guard.tripped_value} Nachfüllungen "
                     + ("pro Tag" if self.guard.reason == "per_day" else "in der letzten Stunde")
                     + (" – Automatik wird abgeschaltet" if self.guard_auto_off else ""))
        if self.guard_auto_off:
            self._restore_auto = False
            self.hass.async_create_task(
                self.async_command({"type": "motorStop", "status": 1})
            )

    @callback
    def reset_guard(self) -> None:
        self.guard.reset()
        self.log.add("info", "guard_reset", "Nachfüll-Wächter zurückgesetzt")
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
            self.log.add("warning", "safety_stop", f"Sicherheitsstopp nach {self.max_pump_time} s")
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
            self.log.add("info", "pump_run", f"Manueller Pumpenlauf beendet ({duration:.1f} s)"
                         + (" – Kalibrierung" if self._run_is_calibration else ""), seconds=round(duration, 1))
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
        self.log.add("info", "calibration", f"Kalibrierung gestartet ({self.calibration_seconds} s)")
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
            self.log.add("error", "calibration", f"Kalibrierung fehlgeschlagen: {err}")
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
        self.log.add("info", "calibration", f"Kalibrierung gespeichert: {ml:g} ml / {self.calibration_seconds} s = {flow} ml/s")
        self.calibration = "idle"
        self.async_update_listeners()
        return flow

    @callback
    def cancel_calibration(self) -> None:
        if self._calibration_task:
            self._calibration_task.cancel()
        if self.calibration != "idle":
            self.log.add("info", "calibration", "Kalibrierung abgebrochen")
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
                {"type": "readLog", "month": dt_util.now().month}
            )
            return await asyncio.wait_for(self._pending, RESPONSE_TIMEOUT)
        except asyncio.TimeoutError as err:
            self._set_online(False, f"keine Antwort in {RESPONSE_TIMEOUT} s")
            raise UpdateFailed("Device did not answer (offline?)") from err
        except HomeAssistantError as err:
            self._set_online(False, str(err))
            raise UpdateFailed(str(err)) from err
        finally:
            self._pending = None

    async def async_set_timezone(self) -> str:
        """Send Home Assistant's current UTC offset (whole hours, like the app) and the time."""
        offset = dt_util.now().utcoffset()
        hours = offset.total_seconds() / 3600 if offset else 0
        value = str(int(hours)) if hours == int(hours) else str(hours)
        await self.async_command({"type": "timeZoneSet", "timeZone": value})
        await asyncio.sleep(1.5)
        await self.async_command({"type": "timeSet", "time": int(time.time())})
        self._clock_drift_logged = False
        return value

    async def async_command(self, payload: dict[str, Any]) -> None:
        kind = payload.get("type", "?")
        try:
            await self.async_publish(payload)
        except HomeAssistantError as err:
            self.log.add("error", "command_failed", f"Befehl {kind} nicht gesendet: {err}")
            raise
        self.log.add("info", "command", f"Befehl gesendet: {COMMAND_TEXT.get(kind, kind)}", type=kind)
