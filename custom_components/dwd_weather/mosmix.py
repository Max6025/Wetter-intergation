"""Client and parser for the official DWD MOSMIX_L per-station KMZ product."""
from __future__ import annotations

import io
import logging
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone

import aiohttp

from .const import MOSMIX_L_URL

_LOGGER = logging.getLogger(__name__)

# Fallback namespace URIs, used only if they can't be read from the document
# itself (DWD has revised the extension schema version over the years).
_DEFAULT_KML_NS = "http://www.opengis.net/kml/2.2"
_DEFAULT_DWD_NS = "https://opendata.dwd.de/weather/lib/pointforecast_dwd_extension_V1_0.xsd"

_MISSING_VALUES = {"-", "9999", "9999.0"}


class MosmixError(Exception):
    """Raised when the MOSMIX product can not be fetched or parsed."""


@dataclass
class MosmixForecast:
    """Parsed MOSMIX forecast for a single station."""

    station_id: str
    station_name: str
    issue_time: datetime | None
    timesteps: list[datetime]
    elements: dict[str, list[float | None]] = field(default_factory=dict)

    def value(self, element: str, index: int) -> float | None:
        values = self.elements.get(element)
        if values is None or index >= len(values):
            return None
        return values[index]


async def async_fetch_mosmix_kmz(session: aiohttp.ClientSession, station_id: str) -> bytes:
    """Download the MOSMIX_L KMZ product for a single station."""
    url = MOSMIX_L_URL.format(station_id=station_id)
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            resp.raise_for_status()
            return await resp.read()
    except aiohttp.ClientError as err:
        raise MosmixError(f"Error fetching DWD MOSMIX data: {err}") from err


def _extract_namespaces(kml_bytes: bytes) -> dict[str, str]:
    head = kml_bytes[:4000].decode("utf-8", errors="ignore")
    kml_match = re.search(r'xmlns="([^"]+)"', head)
    dwd_match = re.search(r'xmlns:dwd="([^"]+)"', head)
    return {
        "kml": kml_match.group(1) if kml_match else _DEFAULT_KML_NS,
        "dwd": dwd_match.group(1) if dwd_match else _DEFAULT_DWD_NS,
    }


def _parse_dt(text: str) -> datetime:
    text = text.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def parse_mosmix_kmz(raw: bytes) -> MosmixForecast:
    """Parse a MOSMIX KMZ (zipped KML) byte string into a MosmixForecast.

    Runs synchronously/CPU-bound - call via hass.async_add_executor_job.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            kml_name = next(n for n in zf.namelist() if n.lower().endswith(".kml"))
            kml_bytes = zf.read(kml_name)
    except (zipfile.BadZipFile, StopIteration) as err:
        raise MosmixError("DWD MOSMIX response is not a valid KMZ file") from err

    ns = _extract_namespaces(kml_bytes)

    def q(prefix: str, tag: str) -> str:
        return f"{{{ns[prefix]}}}{tag}"

    try:
        root = ET.fromstring(kml_bytes)
    except ET.ParseError as err:
        raise MosmixError("Unable to parse DWD MOSMIX KML") from err

    product_def = root.find(f".//{q('dwd', 'ProductDefinition')}")
    if product_def is None:
        raise MosmixError("DWD MOSMIX KML is missing ProductDefinition")

    issue_time_el = product_def.find(q("dwd", "IssueTime"))
    issue_time = (
        _parse_dt(issue_time_el.text)
        if issue_time_el is not None and issue_time_el.text
        else None
    )

    timesteps = [
        _parse_dt(el.text)
        for el in product_def.findall(f"{q('dwd', 'ForecastTimeSteps')}/{q('dwd', 'TimeStep')}")
        if el.text
    ]
    if not timesteps:
        raise MosmixError("DWD MOSMIX KML contains no forecast time steps")

    placemark = root.find(f".//{q('kml', 'Placemark')}")
    if placemark is None:
        raise MosmixError("DWD MOSMIX KML contains no station Placemark")

    name_el = placemark.find(q("kml", "name"))
    station_id = name_el.text.strip() if name_el is not None and name_el.text else "unknown"
    desc_el = placemark.find(q("kml", "description"))
    station_name = desc_el.text.strip() if desc_el is not None and desc_el.text else station_id

    elements: dict[str, list[float | None]] = {}
    for forecast_el in placemark.findall(f".//{q('dwd', 'Forecast')}"):
        element_name = forecast_el.get(q("dwd", "elementName"))
        if not element_name:
            continue
        value_el = forecast_el.find(q("dwd", "value"))
        if value_el is None or not value_el.text:
            continue
        values: list[float | None] = []
        for raw_value in value_el.text.split():
            if raw_value in _MISSING_VALUES:
                values.append(None)
                continue
            try:
                values.append(float(raw_value))
            except ValueError:
                values.append(None)
        elements[element_name] = values

    return MosmixForecast(
        station_id=station_id,
        station_name=station_name,
        issue_time=issue_time,
        timesteps=timesteps,
        elements=elements,
    )
