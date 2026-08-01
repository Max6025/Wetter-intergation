"""Distance-weighted interpolation helpers for blending nearby DWD stations."""
from __future__ import annotations

import math

# Inverse-distance weighting: weight = 1 / distance^IDW_POWER.  Only the
# horizontal distance is used - no elevation/lapse-rate correction is applied.
IDW_POWER = 2
_MIN_DISTANCE_KM = 0.1


def idw_weights(distances_km: list[float]) -> list[float]:
    """Normalized inverse-distance weights for a list of station distances."""
    raw = [1 / (max(distance, _MIN_DISTANCE_KM) ** IDW_POWER) for distance in distances_km]
    total = sum(raw)
    return [w / total for w in raw]


def weighted_average(values: list[float | None], weights: list[float]) -> float | None:
    """Weighted average of values, ignoring stations with a missing value."""
    pairs = [(value, weight) for value, weight in zip(values, weights) if value is not None]
    if not pairs:
        return None
    weight_sum = sum(weight for _, weight in pairs)
    if weight_sum <= 0:
        return None
    return sum(value * weight for value, weight in pairs) / weight_sum


def weighted_circular_average(
    degrees: list[float | None], weights: list[float]
) -> float | None:
    """Weighted average of a compass bearing (0-360°), e.g. wind direction."""
    pairs = [(degree, weight) for degree, weight in zip(degrees, weights) if degree is not None]
    if not pairs:
        return None
    weight_sum = sum(weight for _, weight in pairs)
    if weight_sum <= 0:
        return None
    sin_sum = sum(weight * math.sin(math.radians(degree)) for degree, weight in pairs)
    cos_sum = sum(weight * math.cos(math.radians(degree)) for degree, weight in pairs)
    if sin_sum == 0 and cos_sum == 0:
        return None
    return math.degrees(math.atan2(sin_sum, cos_sum)) % 360
