"""Config flow for the DWD Wetter (MOSMIX) integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_UPDATE_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DOMAIN,
)
from .stations import DwdStation, StationCatalogError, async_fetch_station_catalog, nearest_stations

_LOGGER = logging.getLogger(__name__)

STATION_CANDIDATE_COUNT = 5


class DwdWeatherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup: user picks a location, we find the nearest DWD station."""

    VERSION = 1

    def __init__(self) -> None:
        self._name: str = DEFAULT_NAME
        self._candidates: list[DwdStation] = []

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            location = user_input["location"]
            latitude = location["latitude"]
            longitude = location["longitude"]
            self._name = user_input.get("name") or DEFAULT_NAME

            session = async_get_clientsession(self.hass)
            try:
                stations = await async_fetch_station_catalog(session)
            except StationCatalogError:
                _LOGGER.exception("Failed to fetch DWD station catalog")
                errors["base"] = "cannot_connect"
            else:
                self._candidates = nearest_stations(
                    stations, latitude, longitude, STATION_CANDIDATE_COUNT
                )
                if not self._candidates:
                    errors["base"] = "no_stations_found"
                else:
                    return await self.async_step_station()

        schema = vol.Schema(
            {
                vol.Required(
                    "location",
                    default={
                        "latitude": self.hass.config.latitude,
                        "longitude": self.hass.config.longitude,
                    },
                ): selector.LocationSelector(selector.LocationSelectorConfig()),
                vol.Optional("name", default=DEFAULT_NAME): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_station(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if user_input is not None:
            station_id = user_input["station_id"]
            station = next((s for s in self._candidates if s.station_id == station_id), None)

            await self.async_set_unique_id(station_id)
            self._abort_if_unique_id_configured()

            station_name = station.name if station else station_id
            return self.async_create_entry(
                title=f"{self._name} ({station_name})",
                data={
                    CONF_STATION_ID: station_id,
                    CONF_STATION_NAME: station_name,
                },
            )

        options = [
            selector.SelectOptionDict(
                value=station.station_id,
                label=f"{station.name} ({station.station_id}) – {station.distance_km:.1f} km",
            )
            for station in self._candidates
        ]
        schema = vol.Schema(
            {
                vol.Required(
                    "station_id", default=options[0]["value"]
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=options, mode=selector.SelectSelectorMode.LIST
                    )
                )
            }
        )
        return self.async_show_form(step_id="station", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> DwdWeatherOptionsFlow:
        return DwdWeatherOptionsFlow(config_entry)


class DwdWeatherOptionsFlow(config_entries.OptionsFlow):
    """Let the user change the update interval after setup."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current = self._config_entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_MINUTES
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_UPDATE_INTERVAL, default=current): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=15, max=360, step=15, mode=selector.NumberSelectorMode.BOX
                    )
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
