# AIPAI Smart ATO – Home Assistant Integration

Inoffizielle Home-Assistant-Integration für die **AIPAI / DOSEEN „Smart ATO“** automatische Nachfüllanlage
für Aquarien (Modell `W01`).

![Panel](docs/panel-top.jpg)
![Statistik](docs/panel-stats.jpg)

## Funktionen

- **Automatische Erkennung** im Netzwerk (DHCP-Discovery + Netzwerk-Scan beim Hinzufügen)
- **Seitenleisten-Menü „Nachfüllanlage“** mit grafischer Bedien- und Ausleseoberfläche
- Temperaturfühler, Status, Modus (Timer/Schwimmer), Pumpzeit, Temperaturkorrektur
- Pumpe manuell schalten – mit **Sicherheitsstopp**
- **Füllstand des Vorratsbehälters** berechnet aus der Pumpenlaufzeit, inkl. **Kalibrierung** der Förderleistung
- **Nachfüll-Wächter**: Alarm bei zu häufigem Nachfüllen (hängender Sensor, Leck …)
- Statistik der Nachfüllungen (heute, gestern, Monat, letzte Stunde, 30-Tage-Diagramm)
- **Temperaturverlauf** (alle 5 Minuten, 30 Tage, Min/Max/Ø, CSV-Export)
- **Ereignis-Protokoll** zur Fehlersuche, plus *Diagnose herunterladen*

## Installation

### HACS (empfohlen)
1. HACS → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/xsiimonox/ha-aipai-ato`, Typ *Integration*.
2. „AIPAI Smart ATO“ installieren, Home Assistant neu starten.

### Manuell
Ordner `custom_components/aipai_ato` nach `<HA-config>/custom_components/` kopieren und neu starten.

### Einrichten
- Wird das Gerät per DHCP erkannt, erscheint es unter *Einstellungen → Geräte & Dienste* als **„Entdeckt“** → *Hinzufügen*.
- Sonst: *Integration hinzufügen → „AIPAI Smart ATO“ → Netzwerk automatisch durchsuchen*. Die Integration
  fragt alle Adressen im lokalen Netz nach `http://<ip>/?sta=getip` ab und listet gefundene Nachfüllanlagen.
- Alternativ IP oder Seriennummer manuell eingeben.

Danach erscheint in der Seitenleiste **„Nachfüllanlage“**.

## Protokoll & Fehlersuche

Die Seitenleiste zeigt ein **Protokoll** (Filter: Alle / Warnungen / Fehler, Download als Text). Erfasst werden u. a.:

| Ereignis | Stufe |
|---|---|
| MQTT verbunden / getrennt / wiederhergestellt, Gerät antwortet nicht / wieder | Info / Fehler |
| Statuswechsel (aktiv, Pumpe läuft, gestoppt, **Wassermangel/Pumpenfehler**) | Info / Warnung / Fehler |
| Nachfüllung erkannt, Modus- und Pumpzeit-Änderungen | Info |
| gesendete Befehle und Bestätigungen des Geräts (übersetzt) | Info |
| Temperatur außerhalb 20–30 °C, Temperatursprung ≥ 1,5 °C (Fühler prüfen?) | Warnung |
| Geräteuhr weicht > 5 min ab (bei ganzen Stunden: Hinweis auf falsche Zeitzone) | Warnung |
| Sicherheitsstopp, Nachfüll-Wächter, Behälter fast leer, Kalibrierung | Info / Warnung / Fehler |

Die letzten 1000 Einträge werden gespeichert (`.storage/aipai_ato.<SN>.log`). Für Fehlermeldungen zusätzlich:
*Einstellungen → Geräte & Dienste → AIPAI Smart ATO → ⋮ → Diagnose herunterladen* (Zugangsdaten werden geschwärzt).

**Zeitzone:** Geht die Geräteuhr genau 1 h vor oder nach (z. B. nach der Zeitumstellung), dann *Zeitzone setzen*
drücken. Damit werden die Zeitzone und die Uhrzeit von Home Assistant auf das Gerät übertragen.

## Temperaturverlauf

Ein Messwert alle 5 Minuten, 30 Tage lang gespeichert (`.storage/aipai_ato.<SN>.temperature`), unabhängig vom
Recorder. Das Panel zeigt 24 h / 7 Tage / 30 Tage mit Min/Max/Ø und bietet einen CSV-Export. Der Temperatursensor hat
zusätzlich die Attribute `min_24h`, `max_24h`, `avg_24h`. Die normale HA-Historie des Sensors gibt es weiterhin.
Für Zeiten vor der eigenen Aufzeichnung (z. B. vor der Installation von 0.3.0) holt das Panel die Werte aus der
Recorder-Historie des Temperatursensors, soweit der Recorder sie noch hat (Standard: 10 Tage).

## Vorratsbehälter-Füllstand & Kalibrierung

Die Anlage hat keinen Sensor im Vorratsbehälter. Die Integration rechnet deshalb mit:

```
Inhalt = Behältergröße − Pumpenlaufzeit × Förderleistung (ml/s)
```

1. **Behältergröße** in Litern eintragen (Panel oder `number.…_behaltergrosse`). Beim ersten Eintragen gilt der Behälter als voll.
2. **Kalibrieren**: Schlauchende in einen Messbecher halten → *Kalibrierung starten*. Die Pumpe läuft **genau
   10 Sekunden**. Danach die geförderte Menge in **Millilitern** eingeben → Förderleistung = ml / 10 s.
   Die Kalibriermenge wird vom Behälter abgezogen.
3. Nach dem Auffüllen des Behälters *Behälter aufgefüllt* drücken (oder den Inhalt direkt setzen).

Wie die Laufzeit bestimmt wird:
- **Timer-Modus**: jede Nachfüllung (Zähler +1) = eingestellte Pumpzeit. → genau.
- **Manuell aus Home Assistant** (Pumpe/Kalibrierung): gemessene Zeit zwischen Start und Stopp. Der Zähler-Schritt,
  den das Gerät dafür zusätzlich macht, wird nicht doppelt gezählt.
- **Schwimmer-Modus**: Das Gerät zählt hier nicht mit. Die Laufzeit wird nur aus den Abfragen geschätzt, bei denen
  „Pumpe läuft“ gemeldet wird → ungenau. Für die Füllstandsberechnung Timer-Modus verwenden.
- Pumpenläufe, die in der Hersteller-App gestartet werden, werden als normale Nachfüllung gezählt.

`binary_sensor.…_behalter_fast_leer` geht an, wenn der Füllstand die Warnschwelle (Standard 15 %) erreicht.
Werte werden in `.storage/aipai_ato.<Seriennummer>` gespeichert und überstehen Neustarts.

## Entitäten

| Entität | Funktion |
|---|---|
| `sensor.…_temperatur` | Temperaturfühler (inkl. Korrektur) |
| `sensor.…_status` | Aktiv / Pumpe läuft / Gestoppt / Wassermangel-Pumpenfehler |
| `binary_sensor.…_nachfullung_erkannt_wasserstand_niedrig` | an, wenn die Pumpe läuft oder der Zähler gestiegen ist (siehe unten) |
| `binary_sensor.…_vorrat_leer_pumpenfehler` | Fehlerzustand der Firmware |
| `binary_sensor.…_zu_haufiges_nachfullen` | Nachfüll-Wächter |
| `sensor.…_behalter_fullstand` / `…_behalter_inhalt` | berechneter Füllstand (%) / Inhalt (L) |
| `binary_sensor.…_behalter_fast_leer` | Füllstand ≤ Warnschwelle |
| `sensor.…_nachfullungen_heute / gestern / monat / letzte_stunde` | Zähler |
| `switch.…_pumpe` | Pumpe an/aus, Sicherheitsstopp nach *Max. Pumpzeit manuell* (Standard 30 s) |
| `switch.…_automatisches_nachfullen` | Automatik an/aus (aus z. B. beim Wasserwechsel) |
| `select.…_modus`, `number.…_pumpzeit_pro_nachfullung` | Timer/Schwimmer, 5–60 s |
| `number.…_behaltergrosse`, `…_behalter_inhalt_setzen`, `…_forderleistung_pumpe`, `…_warnschwelle_behalter` | Behälter-Einstellungen |
| `button.…_behalter_aufgefullt`, `…_kalibrierung_starten_10_s_pumpen`, `…_kalibrierung_abbrechen` | Behälter / Kalibrierung |
| `button.…_fortsetzen`, `…_uhrzeit_synchronisieren`, `…_zeitzone_setzen`, `…_nachfull_wachter_zurucksetzen` | Gerät / Wächter |

### Dienste

| Dienst | Daten |
|---|---|
| `aipai_ato.start_calibration` | – |
| `aipai_ato.finish_calibration` | `ml` (gibt `flow_ml_s` zurück) |
| `aipai_ato.set_reservoir` | `capacity_l`, `content_l`, `flow_ml_s`, `refill` (alle optional) |
| `aipai_ato.pump_run` | `seconds` (1–600) |
| `aipai_ato.clear_log` | – |

Bei mehreren Geräten zusätzlich `serial` angeben.

### Optionen
Abfrageintervall (Standard 30 s), max. Pumpzeit manuell (30 s), Wächter-Grenzen (10/Stunde, 100/Tag, 0 = aus),
Automatik bei Wächter-Alarm abschalten (an), MQTT-Broker.

## Nachfüll-Wächter

Die Firmware hat nur ihren eigenen Fehlerzustand („Vorrat leer / Pumpenfehler“). Wann sie den auslöst, ist nicht
bekannt, und einstellen kann man es nicht. Der Wächter der Integration beobachtet deshalb den Nachfüllzähler:
- Grenze überschritten → `binary_sensor.…_zu_haufiges_nachfullen` geht an und **bleibt an**, bis er zurückgesetzt wird.
- Event `aipai_ato_guard_tripped` (`serial`, `reason` = `per_hour`/`per_day`, `value`, `auto_off`).
- Optional wird das automatische Nachfüllen abgeschaltet.

```yaml
automation:
  - alias: ATO Wächter
    triggers:
      - trigger: event
        event_type: aipai_ato_guard_tripped
    actions:
      - action: notify.mobile_app_dein_handy
        data:
          title: "Aquarium: zu häufiges Nachfüllen!"
          message: "{{ trigger.event.data.value }} Nachfüllungen ({{ trigger.event.data.reason }})."
```

## Wasserstand high/low im Aquarium

Die Firmware meldet den Zustand des Wasserstandssensors **nicht** direkt, auch die Hersteller-App kennt ihn nicht.
`Nachfüllung erkannt (Wasserstand niedrig)` ist an, solange das Gerät „Pumpe läuft“ meldet oder nachdem der
Nachfüllzähler gestiegen ist (für die Pumpzeit, mindestens ein Abfrageintervall).

## Protokoll

Ermittelt aus der Hersteller-App „AIPAI“ 3.1.93 und durch Tests:

- Der lokale HTTP-Server beantwortet nur `GET /?sta=getip` → `<ip>,<seriennummer>,<flag>,W01`. Alles andere liefert `A+`.
- Steuerung ausschließlich über MQTT am Hersteller-Broker `mqtt.doseen.com:1883`, mit Zugangsdaten, die in der App
  fest hinterlegt sind (Standardwerte der Integration). Befehle → `water/<SN>/mob`, Antworten ← `water/<SN>/dev`.
- Das Gerät sendet nicht von selbst, es antwortet nur, deshalb fragt die Integration regelmäßig `{"type":"readLog"}` ab.

| `readLog`-Feld | Bedeutung |
|---|---|
| `temp`, `tempPlus` | Temperatur (°C), Korrektur (nur neuere Firmware) |
| `isrun` | 1 aktiv · 0 gestoppt/Wasserwechsel · 2 Vorrat leer oder Pumpenfehler · **3 Pumpe läuft** (die App kennt diesen Wert nicht) |
| `waterMode`, `waterTime` | 1 Timer / 0 Schwimmer, Pumpzeit in ms |
| `msg` | Nachfüllungen pro Tag je Monat (`{"m11":"34,28,..."}`) |

Befehle: `motorStart` (läuft **endlos** bis `motorStop`!), `motorStop` (schaltet auch die Automatik aus),
`reFilter` (Automatik wieder an), `motorRecover`, `deviceSet`, `timeSet`, `timeZoneSet`, `tempPlus`.
`reSet` (Werksreset) und `update` (Firmware) sind bewusst nicht eingebaut.

### Ohne Cloud (optional, ungetestet)
Mosquitto-Add-on mit den Zugangsdaten aus der Hersteller-App einrichten, `mqtt.doseen.com` im DNS (AdGuard/Pi-hole)
auf Home Assistant umleiten, in den Optionen den Broker auf die HA-IP setzen. Die Hersteller-App funktioniert dann nicht mehr.

## Entwicklung

```bash
pip install pytest-homeassistant-custom-component paho-mqtt
pytest                                                  # Offline-Tests
AIPAI_LIVE=1 AIPAI_HOST=<ip> pytest tests/test_live.py -s   # nur lesender Test gegen ein echtes Gerät
```

Dieses Projekt steht in keiner Verbindung zu AIPAI oder DOSEEN.

## Gestaltung

Die Seitenleiste nutzt die gemeinsame **Aquarium-Designsprache 0.2.0** (wie AiPai Studio, Vectra Studio, Jebao Studio, Sicce Studio und CaperPlus): türkiser Akzent, helle und dunkle Darstellung passend zum Home-Assistant-Theme und mindestens 44 Pixel hohe Bedienelemente. Die Designquellen liegen in `design/`; `python3 tools/validate_design.py` prüft, dass die eingebettete Panelquelle damit übereinstimmt.
