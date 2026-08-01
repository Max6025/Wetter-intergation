"""Constants for the DWD Wetter (MOSMIX) integration."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "dwd_weather"
PLATFORMS = [Platform.WEATHER]

CONF_STATION_ID = "station_id"
CONF_STATION_NAME = "station_name"
CONF_UPDATE_INTERVAL = "update_interval_minutes"

DEFAULT_NAME = "DWD Wetter"
DEFAULT_UPDATE_INTERVAL_MINUTES = 60
DEFAULT_UPDATE_INTERVAL = timedelta(minutes=DEFAULT_UPDATE_INTERVAL_MINUTES)

# Official DWD Open Data MOSMIX_L single-station product (KMZ, hourly steps
# for ~78h then 3-hourly out to 240h). Updated by DWD roughly every 6 hours.
MOSMIX_L_URL = (
    "https://opendata.dwd.de/weather/local_forecasts/mos/MOSMIX_L/"
    "single_stations/{station_id}/kml/MOSMIX_L_LATEST_{station_id}.kmz"
)

# Official DWD MOSMIX station catalog (fixed-width text).
STATION_CATALOG_URL = (
    "https://www.dwd.de/DE/leistungen/met_verfahren_mosmix/"
    "mosmix_stationskatalog.cfg?view=nasPublication"
)

ATTRIBUTION = "Datenquelle: Deutscher Wetterdienst (DWD), opendata.dwd.de (MOSMIX)"

MAX_FORECAST_HOURS = 240
