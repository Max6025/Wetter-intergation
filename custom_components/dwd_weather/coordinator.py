"""DataUpdateCoordinator for the DWD Wetter (MOSMIX) integration.

Instead of relying on a single weather station, forecasts from several
nearby DWD MOSMIX stations are blended using inverse-distance weighting so
the result better represents the exact configured position rather than
just whichever station happens to be closest.
"""
from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.sun import is_up
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .condition import determine_condition
from .const import DEFAULT_UPDATE_INTERVAL, MAX_FORECAST_HOURS
from .interpolate import idw_weights, weighted_average, weighted_circular_average
from .mosmix import MosmixError, MosmixForecast, async_fetch_mosmix_kmz, parse_mosmix_kmz

_LOGGER = logging.getLogger(__name__)


@dataclass
class StationRef:
    """A DWD station contributing to the blended forecast for one location."""

    station_id: str
    station_name: str
    distance_km: float


@dataclass
class StationContribution:
    """A station and the weight it ended up contributing with."""

    station_id: str
    station_name: str
    distance_km: float
    weight: float


@dataclass
class HourlyForecast:
    """A single hourly (or 3-hourly, beyond ~78h) blended forecast step."""

    datetime: datetime
    condition: str
    native_temperature: float | None
    native_dew_point: float | None
    native_pressure: float | None
    native_wind_speed: float | None
    native_wind_gust_speed: float | None
    wind_bearing: float | None
    native_precipitation: float | None
    precipitation_probability: float | None
    humidity: float | None
    cloud_coverage: float | None


@dataclass
class DailyForecast:
    """A single day aggregated from blended hourly forecast steps."""

    datetime: datetime
    condition: str
    native_temperature: float | None
    native_templow: float | None
    native_precipitation: float | None
    precipitation_probability: float | None
    native_wind_speed: float | None
    wind_bearing: float | None


@dataclass
class DwdWeatherData:
    """Fully processed, position-interpolated MOSMIX forecast data."""

    stations: list[StationContribution]
    issue_time: datetime | None
    current: HourlyForecast | None
    hourly: list[HourlyForecast]
    daily: list[DailyForecast]


def _dew_point_to_humidity(temp_c: float | None, dew_point_c: float | None) -> float | None:
    """Approximate relative humidity (%) from temperature and dew point (Magnus formula)."""
    if temp_c is None or dew_point_c is None:
        return None

    def sat_vapor(t: float) -> float:
        return 6.112 * math.exp((17.62 * t) / (243.12 + t))

    try:
        humidity = 100 * sat_vapor(dew_point_c) / sat_vapor(temp_c)
    except (ZeroDivisionError, OverflowError):
        return None
    return max(0.0, min(100.0, humidity))


class DwdMosmixDataUpdateCoordinator(DataUpdateCoordinator[DwdWeatherData]):
    """Fetches MOSMIX_L data for several nearby stations and blends them."""

    def __init__(
        self,
        hass: HomeAssistant,
        stations: list[StationRef],
        update_interval: timedelta = DEFAULT_UPDATE_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="DWD MOSMIX",
            update_interval=update_interval,
        )
        self.stations = stations

    async def _async_update_data(self) -> DwdWeatherData:
        session = async_get_clientsession(self.hass)

        async def fetch_one(station: StationRef) -> MosmixForecast | None:
            try:
                raw = await async_fetch_mosmix_kmz(session, station.station_id)
                return await self.hass.async_add_executor_job(parse_mosmix_kmz, raw)
            except MosmixError as err:
                _LOGGER.warning(
                    "Skipping DWD station %s (%s): %s",
                    station.station_id,
                    station.station_name,
                    err,
                )
                return None

        results = await asyncio.gather(*(fetch_one(station) for station in self.stations))
        successful = [
            (station, forecast)
            for station, forecast in zip(self.stations, results)
            if forecast is not None
        ]
        if not successful:
            raise UpdateFailed("Unable to fetch forecast data from any nearby DWD station")

        stations_used = [station for station, _ in successful]
        forecasts = [forecast for _, forecast in successful]
        weights = idw_weights([station.distance_km for station in stations_used])

        return self._build_weather_data(stations_used, forecasts, weights)

    def _build_weather_data(
        self,
        stations: list[StationRef],
        forecasts: list[MosmixForecast],
        weights: list[float],
    ) -> DwdWeatherData:
        index_maps = [{ts: i for i, ts in enumerate(f.timesteps)} for f in forecasts]
        all_timesteps = sorted({ts for f in forecasts for ts in f.timesteps})[:MAX_FORECAST_HOURS]

        def station_values(element: str, ts: datetime) -> list[float | None]:
            values = []
            for forecast, index_map in zip(forecasts, index_maps):
                idx = index_map.get(ts)
                values.append(forecast.value(element, idx) if idx is not None else None)
            return values

        hourly: list[HourlyForecast] = []
        for ts in all_timesteps:
            temp_k = weighted_average(station_values("TTT", ts), weights)
            temp_c = temp_k - 273.15 if temp_k is not None else None
            dew_k = weighted_average(station_values("Td", ts), weights)
            dew_c = dew_k - 273.15 if dew_k is not None else None
            pressure_pa = weighted_average(station_values("PPPP", ts), weights)
            pressure_hpa = pressure_pa / 100 if pressure_pa is not None else None
            wind_speed = weighted_average(station_values("FF", ts), weights)
            gust_values = station_values("FX1", ts)
            if all(v is None for v in gust_values):
                gust_values = station_values("FXh", ts)
            wind_gust = weighted_average(gust_values, weights)
            wind_bearing = weighted_circular_average(station_values("DD", ts), weights)
            cloud_cover = weighted_average(station_values("Neff", ts), weights)
            if cloud_cover is None:
                cloud_cover = weighted_average(station_values("N", ts), weights)
            precipitation = weighted_average(station_values("RR1c", ts), weights)
            if precipitation is None:
                precipitation = weighted_average(station_values("RRS1c", ts), weights)
            precip_probability = weighted_average(station_values("R101", ts), weights)
            if precip_probability is None:
                precip_probability = weighted_average(station_values("wwP", ts), weights)
            humidity = weighted_average(station_values("Rh", ts), weights)
            if humidity is None:
                humidity = _dew_point_to_humidity(temp_c, dew_c)

            # "ww" is a categorical significant-weather code, not a physical
            # quantity - numerically blending it would produce a meaningless
            # code, so it is taken from the nearest station that reports one
            # for this timestep instead (stations/forecasts are nearest-first).
            ww = next((v for v in station_values("ww", ts) if v is not None), None)

            condition = determine_condition(ww, cloud_cover, is_up(self.hass, ts))

            hourly.append(
                HourlyForecast(
                    datetime=ts,
                    condition=condition,
                    native_temperature=temp_c,
                    native_dew_point=dew_c,
                    native_pressure=pressure_hpa,
                    native_wind_speed=wind_speed,
                    native_wind_gust_speed=wind_gust,
                    wind_bearing=wind_bearing,
                    native_precipitation=precipitation,
                    precipitation_probability=precip_probability,
                    humidity=humidity,
                    cloud_coverage=cloud_cover,
                )
            )

        current = self._pick_current(hourly, dt_util.utcnow())
        daily = self._build_daily(hourly)

        contributions = [
            StationContribution(
                station_id=station.station_id,
                station_name=station.station_name,
                distance_km=station.distance_km,
                weight=weight,
            )
            for station, weight in zip(stations, weights)
        ]

        return DwdWeatherData(
            stations=contributions,
            issue_time=forecasts[0].issue_time,
            current=current,
            hourly=hourly,
            daily=daily,
        )

    @staticmethod
    def _pick_current(hourly: list[HourlyForecast], now: datetime) -> HourlyForecast | None:
        if not hourly:
            return None
        past = [entry for entry in hourly if entry.datetime <= now]
        return past[-1] if past else hourly[0]

    @staticmethod
    def _build_daily(hourly: list[HourlyForecast]) -> list[DailyForecast]:
        by_date: dict[str, list[HourlyForecast]] = {}
        for entry in hourly:
            local_date = dt_util.as_local(entry.datetime).date().isoformat()
            by_date.setdefault(local_date, []).append(entry)

        daily: list[DailyForecast] = []
        for _date_str, entries in sorted(by_date.items()):
            entries.sort(key=lambda e: e.datetime)
            temps = [e.native_temperature for e in entries if e.native_temperature is not None]
            precs = [e.native_precipitation for e in entries if e.native_precipitation is not None]
            probs = [
                e.precipitation_probability
                for e in entries
                if e.precipitation_probability is not None
            ]
            winds = [e.native_wind_speed for e in entries if e.native_wind_speed is not None]

            noon_entry = min(
                entries,
                key=lambda e: abs(dt_util.as_local(e.datetime).hour * 60 - 12 * 60),
            )

            daily.append(
                DailyForecast(
                    datetime=entries[0].datetime,
                    condition=noon_entry.condition,
                    native_temperature=max(temps) if temps else None,
                    native_templow=min(temps) if temps else None,
                    native_precipitation=sum(precs) if precs else None,
                    precipitation_probability=max(probs) if probs else None,
                    native_wind_speed=max(winds) if winds else None,
                    wind_bearing=noon_entry.wind_bearing,
                )
            )
        return daily
