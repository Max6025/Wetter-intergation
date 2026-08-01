"""The DWD Wetter (MOSMIX) integration."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_DISTANCE_KM,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_STATIONS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DOMAIN,
    PLATFORMS,
)
from .coordinator import DwdMosmixDataUpdateCoordinator, StationRef


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    update_minutes = entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_MINUTES)
    stations = [
        StationRef(
            station_id=station[CONF_STATION_ID],
            station_name=station[CONF_STATION_NAME],
            distance_km=station[CONF_DISTANCE_KM],
        )
        for station in entry.data[CONF_STATIONS]
    ]

    coordinator = DwdMosmixDataUpdateCoordinator(
        hass,
        stations=stations,
        update_interval=timedelta(minutes=update_minutes),
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
