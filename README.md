# DWD Wetter (MOSMIX) – Home Assistant Custom Integration

Eine Home-Assistant-Custom-Integration, die Wettervorhersagen direkt von der
**offiziellen DWD-Open-Data-Schnittstelle** (MOSMIX) bezieht – ohne Umweg über
Drittanbieter-APIs.

## Funktionen

- Einrichtung über den Standard-Config-Flow: **Standort auf der Karte wählen**,
  die nächstgelegene DWD-Vorhersagestation wird automatisch ermittelt (mit
  Auswahlmöglichkeit unter den 5 nächsten Stationen).
- `weather`-Entity mit aktuellem Zustand sowie stündlicher und täglicher
  Vorhersage (Temperatur, Niederschlag, Niederschlagswahrscheinlichkeit, Wind,
  Luftdruck, Luftfeuchte, Bewölkung).
- Nutzt das MOSMIX_L-Produkt (Stationsvorhersage, ca. 10 Tage) direkt von
  `opendata.dwd.de`.
- Aktualisierungsintervall über die Optionen der Integration einstellbar.

## Installation

### Über HACS (empfohlen)

1. HACS → Integrationen → Menü (⋮) → „Benutzerdefinierte Repositories“.
2. Repository-URL dieses Projekts hinzufügen, Kategorie „Integration“.
3. „DWD Wetter (MOSMIX)“ installieren und Home Assistant neu starten.

### Manuell

1. Den Ordner `custom_components/dwd_weather` in das `custom_components`-
   Verzeichnis deiner Home-Assistant-Konfiguration kopieren.
2. Home Assistant neu starten.

## Einrichtung

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen** → „DWD
   Wetter (MOSMIX)“ suchen.
2. Standort auf der Karte auswählen (voreingestellt ist der in Home Assistant
   konfigurierte Standort).
3. Aus den nächstgelegenen DWD-Stationen die passende auswählen.

Pro DWD-Station kann nur eine Integration eingerichtet werden; für mehrere
Standorte einfach den Einrichtungsvorgang mehrfach wiederholen.

## Datenquelle

Die Daten stammen von den offenen Daten des Deutschen Wetterdienstes
([opendata.dwd.de](https://opendata.dwd.de)), Produkt MOSMIX_L. Es gelten die
Nutzungsbedingungen des DWD für Open Data.

## Hinweis

Die Integration setzt eine funktionierende Internetverbindung zu
`opendata.dwd.de` und `www.dwd.de` voraus. Sollte der DWD sein Datenformat
ändern, kann das Parsing der Vorhersagedaten fehlschlagen – bitte in diesem
Fall ein Issue im Repository erstellen.
