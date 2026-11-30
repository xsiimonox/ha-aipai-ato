# Änderungsprotokoll

Versionsschema: MAJOR.MINOR.PATCH. Neue Funktionen erhöhen MINOR,
Fehlerkorrekturen PATCH; inkompatible Änderungen erhöhen MAJOR.

## 0.3.2

- Temperaturverlauf: Zeiten vor der eigenen Aufzeichnung (vor dem Update auf 0.3.0 oder während Home Assistant aus war) werden aus der Home-Assistant-Historie des Temperatursensors ergänzt. Vorher blieb die Anzeige nach der Installation leer („Noch zu wenige Messwerte“), obwohl der Sensor schon lange aufgezeichnet wurde.
- Klarere Hinweise im Temperaturverlauf: Ladefehler werden angezeigt statt als „zu wenige Messwerte“, und es steht dabei, wie viele Werte aus der HA-Historie stammen.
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
