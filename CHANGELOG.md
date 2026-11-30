# Änderungsprotokoll

Versionsschema: MAJOR.MINOR.PATCH. Neue Funktionen erhöhen MINOR,
Fehlerkorrekturen PATCH; inkompatible Änderungen erhöhen MAJOR.

## Unreleased

- Broker-Zugang, Topics und MQTT-Client kommen aus dem gemeinsamen Modul `doseen_mqtt.py` (identisch mit AiPai Studio). Verhalten unverändert.

## 0.3.1

- Gemeinsame Aquarium-Designsprache 0.2.0 in der Seitenleiste „Nachfüllanlage“; hell und dunkel passend zum Home-Assistant-Theme.
- Live-Aktualisierung (z. B. Kalibrierungs-Countdown) läuft nach erneutem Öffnen der Seitenleiste weiter.
- Gerätenamen und Fehlertexte werden sicher dargestellt.
- Fehler von Aktionen erscheinen als Home-Assistant-Hinweis statt als Browser-Popup.
- Protokoll auf dem Smartphone lesbar.

## 0.3.0

- Ereignis-Protokoll, Temperaturverlauf (5 Minuten, 30 Tage, CSV-Export), Diagnose und Zeitzonen-Taste.

## 0.2.0

- Erste Version: Erkennung im Netzwerk, Seitenleiste, Füllstand mit Kalibrierung, Nachfüll-Wächter und Statistik.
