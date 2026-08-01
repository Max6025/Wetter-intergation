"""Weather platform for the DWD Wetter (MOSMIX) integration."""
from __future__ import annotations

from homeassistant.components.weather import (
    Forecast,
    WeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import ATTRIBUTION, DOMAIN
from .coordinator import (
    DailyForecast,
    DwdMosmixDataUpdateCoordinator,
    DwdWeatherData,
    HourlyForecast,
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: DwdMosmixDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DwdWeatherEntity(coordinator, entry)])


class DwdWeatherEntity(CoordinatorEntity[DwdMosmixDataUpdateCoordinator], WeatherEntity):
    """Weather entity backed by the official DWD MOSMIX forecast."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_attribution = ATTRIBUTION
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.METERS_PER_SECOND
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS
    _attr_supported_features = (
        WeatherEntityFeature.FORECAST_DAILY | WeatherEntityFeature.FORECAST_HOURLY
    )

    def __init__(self, coordinator: DwdMosmixDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Deutscher Wetterdienst",
            model="MOSMIX_L (positionsinterpoliert)",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _data(self) -> DwdWeatherData | None:
        return self.coordinator.data

    @property
    def _current(self) -> HourlyForecast | None:
        data = self._data
        return data.current if data else None

    @property
    def condition(self) -> str | None:
        current = self._current
        return current.condition if current else None

    @property
    def native_temperature(self) -> float | None:
        current = self._current
        return current.native_temperature if current else None

    @property
    def native_dew_point(self) -> float | None:
        current = self._current
        return current.native_dew_point if current else None

    @property
    def native_pressure(self) -> float | None:
        current = self._current
        return current.native_pressure if current else None

    @property
    def humidity(self) -> float | None:
        current = self._current
        return current.humidity if current else None

    @property
    def native_wind_speed(self) -> float | None:
        current = self._current
        return current.native_wind_speed if current else None

    @property
    def native_wind_gust_speed(self) -> float | None:
        current = self._current
        return current.native_wind_gust_speed if current else None

    @property
    def wind_bearing(self) -> float | None:
        current = self._current
        return current.wind_bearing if current else None

    @property
    def cloud_coverage(self) -> float | None:
        current = self._current
        return current.cloud_coverage if current else None

    @property
    def extra_state_attributes(self) -> dict:
        data = self._data
        if not data:
            return {}
        return {
            "issue_time": data.issue_time.isoformat() if data.issue_time else None,
            "stations": [
                {
                    "station_id": s.station_id,
                    "station_name": s.station_name,
                    "distance_km": round(s.distance_km, 1),
                    "weight": round(s.weight, 3),
                }
                for s in data.stations
            ],
        }

    async def async_forecast_daily(self) -> list[Forecast] | None:
        data = self._data
        if not data:
            return None
        return [_daily_to_forecast(entry) for entry in data.daily]

    async def async_forecast_hourly(self) -> list[Forecast] | None:
        data = self._data
        if not data:
            return None
        now = dt_util.utcnow()
        return [_hourly_to_forecast(entry) for entry in data.hourly if entry.datetime >= now]


def _hourly_to_forecast(entry: HourlyForecast) -> Forecast:
    return Forecast(
        datetime=entry.datetime.isoformat(),
        condition=entry.condition,
        native_temperature=entry.native_temperature,
        native_dew_point=entry.native_dew_point,
        native_pressure=entry.native_pressure,
        native_wind_speed=entry.native_wind_speed,
        native_wind_gust_speed=entry.native_wind_gust_speed,
        wind_bearing=entry.wind_bearing,
        native_precipitation=entry.native_precipitation,
        precipitation_probability=entry.precipitation_probability,
        humidity=entry.humidity,
        cloud_coverage=entry.cloud_coverage,
    )


def _daily_to_forecast(entry: DailyForecast) -> Forecast:
    return Forecast(
        datetime=entry.datetime.isoformat(),
        condition=entry.condition,
        native_temperature=entry.native_temperature,
        native_templow=entry.native_templow,
        native_precipitation=entry.native_precipitation,
        precipitation_probability=entry.precipitation_probability,
        native_wind_speed=entry.native_wind_speed,
        wind_bearing=entry.wind_bearing,
    )
