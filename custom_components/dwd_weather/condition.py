"""Mapping from DWD MOSMIX 'ww' significant weather codes to HA conditions."""
from __future__ import annotations

from homeassistant.components.weather import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_EXCEPTIONAL,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_HAIL,
    ATTR_CONDITION_LIGHTNING,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_WINDY,
)

# Ranges follow WMO significant-weather code table 4677/4680, as used for the
# DWD MOSMIX "ww" element. Codes 0-3 (no significant weather) are resolved
# separately from effective cloud cover ("Neff"/"N") instead of being mapped
# here directly.
_WW_CONDITION_RANGES: list[tuple[range, str]] = [
    (range(4, 10), ATTR_CONDITION_FOG),  # haze / smoke / dust in suspension
    (range(10, 13), ATTR_CONDITION_FOG),  # mist / shallow fog patches
    (range(13, 18), ATTR_CONDITION_LIGHTNING),  # lightning/thunder seen or heard nearby
    (range(18, 19), ATTR_CONDITION_WINDY),  # squalls
    (range(19, 20), ATTR_CONDITION_EXCEPTIONAL),  # funnel cloud / tornado
    (range(20, 26), ATTR_CONDITION_RAINY),  # recent drizzle/rain/snow
    (range(26, 27), ATTR_CONDITION_SNOWY),  # recent snow
    (range(27, 28), ATTR_CONDITION_HAIL),  # recent hail
    (range(28, 30), ATTR_CONDITION_FOG),  # recent fog / duststorm
    (range(30, 40), ATTR_CONDITION_EXCEPTIONAL),  # duststorm / sandstorm / drifting snow
    (range(40, 50), ATTR_CONDITION_FOG),  # fog / ice fog
    (range(50, 58), ATTR_CONDITION_RAINY),  # drizzle
    (range(58, 60), ATTR_CONDITION_SNOWY_RAINY),  # drizzle and rain
    (range(60, 66), ATTR_CONDITION_RAINY),  # rain, not freezing
    (range(66, 68), ATTR_CONDITION_RAINY),  # freezing rain
    (range(68, 70), ATTR_CONDITION_SNOWY_RAINY),  # rain/snow mixed, sleet
    (range(70, 76), ATTR_CONDITION_SNOWY),  # snow
    (range(76, 80), ATTR_CONDITION_SNOWY),  # ice needles / snow grains
    (range(80, 83), ATTR_CONDITION_RAINY),  # rain showers, slight/moderate
    (range(83, 85), ATTR_CONDITION_POURING),  # rain showers, violent / heavy
    (range(85, 87), ATTR_CONDITION_SNOWY),  # snow showers
    (range(87, 91), ATTR_CONDITION_HAIL),  # showers of hail / soft hail
    (range(91, 95), ATTR_CONDITION_RAINY),  # thunderstorm during preceding hour, now clearing
    (range(95, 100), ATTR_CONDITION_LIGHTNING_RAINY),  # thunderstorm, with or without hail
]


def condition_from_cloud_cover(cloud_cover: float | None, is_daytime: bool) -> str:
    """Map effective cloud cover (%) to a clear/partlycloudy/cloudy condition."""
    clear = ATTR_CONDITION_SUNNY if is_daytime else ATTR_CONDITION_CLEAR_NIGHT
    if cloud_cover is None:
        return clear
    if cloud_cover <= 10:
        return clear
    if cloud_cover <= 85:
        return ATTR_CONDITION_PARTLYCLOUDY
    return ATTR_CONDITION_CLOUDY


def determine_condition(ww: float | None, cloud_cover: float | None, is_daytime: bool) -> str:
    """Determine the HA weather condition from MOSMIX 'ww' and cloud cover."""
    if ww is not None:
        code = int(round(ww))
        if code >= 4:
            for code_range, condition in _WW_CONDITION_RANGES:
                if code in code_range:
                    return condition
    return condition_from_cloud_cover(cloud_cover, is_daytime)
