"""Fetch Perth coastal forecast data for Seabreeze-style chart mockups.

Primary source for this PoC: Open-Meteo (free, CC BY 4.0, no API key).
BOM note: the bom704 products_list under Desktop/bom-ftp is radar-only (IDR*),
so it cannot feed these wind/wave/tide/temp/rain charts. See README.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd
import requests

# Perth Metro for land weather; slightly offshore for marine grids.
PERTH_LAT = -31.95
PERTH_LON = 115.86
PERTH_COASTAL_LAT = -31.95
PERTH_COASTAL_LON = 115.50  # west of coast so wave models have ocean cells
FREMANTLE_LAT = -32.05
FREMANTLE_LON = 115.74

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"


@dataclass
class ForecastBundle:
    weather_hourly: pd.DataFrame
    weather_daily: pd.DataFrame
    marine_hourly: pd.DataFrame
    meta: dict[str, Any]


def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    resp = requests.get(url, params=params, timeout=60)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("error"):
        raise RuntimeError(payload.get("reason", "API error"))
    return payload


def fetch_weather(forecast_days: int = 7) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    params = {
        "latitude": PERTH_LAT,
        "longitude": PERTH_LON,
        "hourly": ",".join(
            [
                "temperature_2m",
                "precipitation_probability",
                "precipitation",
                "wind_speed_10m",
                "wind_direction_10m",
                "weather_code",
            ]
        ),
        "daily": ",".join(
            [
                "temperature_2m_max",
                "temperature_2m_min",
                "sunrise",
                "sunset",
                "weather_code",
            ]
        ),
        "timezone": "Australia/Perth",
        "forecast_days": forecast_days,
        "wind_speed_unit": "kn",
    }
    payload = _get_json(WEATHER_URL, params)
    hourly = pd.DataFrame(payload["hourly"])
    hourly["time"] = pd.to_datetime(hourly["time"])
    daily = pd.DataFrame(payload["daily"])
    daily["time"] = pd.to_datetime(daily["time"])
    return hourly, daily, payload


def fetch_marine(forecast_days: int = 7) -> tuple[pd.DataFrame, dict[str, Any]]:
    # Default marine model works for Perth coastal ocean points.
    # Explicit ncep_gfswave016 returned no data for this location when tested.
    params = {
        "latitude": PERTH_COASTAL_LAT,
        "longitude": PERTH_COASTAL_LON,
        "hourly": ",".join(
            [
                "wave_height",
                "wave_direction",
                "wave_period",
                "sea_level_height_msl",
            ]
        ),
        "timezone": "Australia/Perth",
        "forecast_days": forecast_days,
    }
    payload = _get_json(MARINE_URL, params)
    hourly = pd.DataFrame(payload["hourly"])
    hourly["time"] = pd.to_datetime(hourly["time"])
    return hourly, payload


def fetch_all(forecast_days: int = 7) -> ForecastBundle:
    weather_hourly, weather_daily, weather_meta = fetch_weather(forecast_days)
    marine_hourly, marine_meta = fetch_marine(forecast_days)
    return ForecastBundle(
        weather_hourly=weather_hourly,
        weather_daily=weather_daily,
        marine_hourly=marine_hourly,
        meta={
            "weather": {
                "latitude": weather_meta.get("latitude"),
                "longitude": weather_meta.get("longitude"),
                "timezone": weather_meta.get("timezone"),
            },
            "marine": {
                "latitude": marine_meta.get("latitude"),
                "longitude": marine_meta.get("longitude"),
                "timezone": marine_meta.get("timezone"),
            },
            "attribution": "Weather & marine data: Open-Meteo (CC BY 4.0). Chart style inspired by Seabreeze.",
        },
    )
