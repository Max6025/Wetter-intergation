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
    CONF_DISTANCE_KM,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_STATIONS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DOMAIN,
    STATION_COUNT,
)
from .stations import StationCatalogError, async_fetch_station_catalog, nearest_stations

_LOGGER = logging.getLogger(__name__)


class DwdWeatherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up by picking a location; nearby DWD stations are resolved automatically."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            location = user_input["location"]
            latitude = location["latitude"]
            longitude = location["longitude"]
            name = user_input.get("name") or DEFAULT_NAME

            unique_id = f"{round(latitude, 4)}_{round(longitude, 4)}"
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            try:
                catalog = await async_fetch_station_catalog(session)
            except StationCatalogError:
                _LOGGER.exception("Failed to fetch DWD station catalog")
                errors["base"] = "cannot_connect"
            else:
                nearby = nearest_stations(catalog, latitude, longitude, STATION_COUNT)
                if not nearby:
                    errors["base"] = "no_stations_found"
                else:
                    return self.async_create_entry(
                        title=name,
                        data={
                            CONF_LATITUDE: latitude,
                            CONF_LONGITUDE: longitude,
                            CONF_STATIONS: [
                                {
                                    CONF_STATION_ID: station.station_id,
                                    CONF_STATION_NAME: station.name,
                                    CONF_DISTANCE_KM: station.distance_km,
                                }
                                for station in nearby
                            ],
                        },
                    )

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
