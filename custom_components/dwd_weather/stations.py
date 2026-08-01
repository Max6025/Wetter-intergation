"""Fetching and parsing of the official DWD MOSMIX station catalog."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

import aiohttp

from .const import STATION_CATALOG_URL

_LOGGER = logging.getLogger(__name__)

_EARTH_RADIUS_KM = 6371.0088


@dataclass
class DwdStation:
    """A single DWD MOSMIX forecast station."""

    station_id: str
    icao: str
    name: str
    latitude: float
    longitude: float
    elevation: float | None = None
    distance_km: float | None = None


class StationCatalogError(Exception):
    """Raised when the DWD station catalog can not be fetched or parsed."""


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(p1) * cos(p2) * sin(dlambda / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * asin(sqrt(a))


def _column_spans(separator_line: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"-+", separator_line)]


def parse_station_catalog(raw_text: str) -> list[DwdStation]:
    """Parse the fixed-width DWD MOSMIX station catalog text file.

    The exact column set/order has changed over the years, so the column
    layout is derived from the '----' separator/header lines instead of
    being hard-coded, and columns are matched by (partial) header name.
    """
    lines = raw_text.splitlines()

    sep_index: int | None = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped and set(stripped) <= {"-", " "} and "-" in stripped:
            sep_index = i
            break

    if sep_index is None or sep_index == 0:
        raise StationCatalogError("Unrecognized DWD station catalog format")

    spans = _column_spans(lines[sep_index])
    if not spans:
        raise StationCatalogError("Unable to determine DWD station catalog columns")

    # Header labels aren't always exactly aligned with the dashes below them,
    # so match whole header words to whichever dash-span they overlap instead
    # of slicing the header line at the exact dash column boundaries.
    header_line = lines[sep_index - 1]
    header_tokens = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", header_line)]
    headers = [
        " ".join(tok for ts, te, tok in header_tokens if ts < end and te > start).upper()
        for start, end in spans
    ]

    def col_index(*names: str) -> int | None:
        for name in names:
            for i, header in enumerate(headers):
                if name in header:
                    return i
        return None

    id_idx = col_index("ID")
    icao_idx = col_index("ICAO")
    name_idx = col_index("NAME")
    lat_idx = col_index("BREITE", "LAT")
    lon_idx = col_index("LÄNGE", "LANGE", "LON")
    elev_idx = col_index("HÖHE", "HOHE", "ELEV")

    if id_idx is None or name_idx is None or lat_idx is None or lon_idx is None:
        raise StationCatalogError("Unable to determine DWD station catalog columns")

    stations: list[DwdStation] = []
    for line in lines[sep_index + 1 :]:
        if not line.strip():
            continue
        cells = []
        for idx, (start, end) in enumerate(spans):
            cell_end = end if idx < len(spans) - 1 else len(line)
            cells.append(line[start:cell_end].strip())

        if len(cells) <= max(id_idx, name_idx, lat_idx, lon_idx):
            continue

        station_id = cells[id_idx]
        if not station_id:
            continue

        try:
            lat = float(cells[lat_idx].replace(",", "."))
            lon = float(cells[lon_idx].replace(",", "."))
        except ValueError:
            continue

        elevation: float | None = None
        if elev_idx is not None and elev_idx < len(cells):
            try:
                elevation = float(cells[elev_idx].replace(",", "."))
            except ValueError:
                elevation = None

        stations.append(
            DwdStation(
                station_id=station_id,
                icao=cells[icao_idx] if icao_idx is not None and icao_idx < len(cells) else "",
                name=cells[name_idx] if name_idx < len(cells) else station_id,
                latitude=lat,
                longitude=lon,
                elevation=elevation,
            )
        )

    if not stations:
        raise StationCatalogError("DWD station catalog did not contain any usable rows")

    return stations


async def async_fetch_station_catalog(session: aiohttp.ClientSession) -> list[DwdStation]:
    """Download and parse the official DWD MOSMIX station catalog."""
    try:
        async with session.get(
            STATION_CATALOG_URL, timeout=aiohttp.ClientTimeout(total=30)
        ) as resp:
            resp.raise_for_status()
            raw = await resp.read()
    except aiohttp.ClientError as err:
        raise StationCatalogError(f"Error fetching DWD station catalog: {err}") from err

    text = raw.decode("latin-1", errors="replace")
    return parse_station_catalog(text)


def nearest_stations(
    stations: list[DwdStation], latitude: float, longitude: float, limit: int = 5
) -> list[DwdStation]:
    """Return the `limit` stations closest to the given coordinates."""
    scored = [
        DwdStation(
            station_id=station.station_id,
            icao=station.icao,
            name=station.name,
            latitude=station.latitude,
            longitude=station.longitude,
            elevation=station.elevation,
            distance_km=_haversine_km(latitude, longitude, station.latitude, station.longitude),
        )
        for station in stations
    ]
    scored.sort(key=lambda s: s.distance_km)
    return scored[:limit]
