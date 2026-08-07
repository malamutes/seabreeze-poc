"""Fetch Perth coastal forecast data for Seabreeze-style chart mockups.

Primary source for this PoC: Open-Meteo (free, CC BY 4.0, no API key).
BOM note: the bom704 products_list under Desktop/bom-ftp is radar-only (IDR*),
so it cannot feed these wind/wave/tide/temp/rain charts. See README.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openmeteo_requests
import pandas as pd
import requests_cache
from openmeteo_sdk.Model import Model
from retry_requests import retry

# Perth Metro for land weather; slightly offshore for marine grids.
PERTH_LAT = -31.95
PERTH_LON = 115.86
PERTH_COASTAL_LAT = -31.95
PERTH_COASTAL_LON = 115.50  # west of coast so wave models have ocean cells
FREMANTLE_LAT = -32.05
FREMANTLE_LON = 115.74

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
ECMWF_IFS_MODEL = "ecmwf_ifs"
ECMWF_WAM_MODEL = "ecmwf_wam"
CACHE_PATH = Path(__file__).resolve().parent / ".cache"


@dataclass
class ForecastBundle:
    weather_hourly: pd.DataFrame
    weather_daily: pd.DataFrame
    marine_hourly: pd.DataFrame
    meta: dict[str, Any]


def _openmeteo_client() -> openmeteo_requests.Client:
    """Create the cache-and-retry client from Open-Meteo's Python example."""
    cache_session = requests_cache.CachedSession(str(CACHE_PATH), expire_after=3600)
    retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
    return openmeteo_requests.Client(session=retry_session)


def _fetch_model_response(
    url: str,
    params: dict[str, Any],
    *,
    expected_model: str,
    expected_model_number: int,
) -> tuple[Any, dict[str, Any]]:
    """Fetch one documented SDK response and prove its returned model enum.

    Open-Meteo's Python client requests FlatBuffers rather than JSON. Unlike the
    JSON API response, each FlatBuffers response exposes `Model()`, so provenance
    is verified from the API response itself as well as the explicit selector.
    """
    responses = _openmeteo_client().weather_api(url, params=params)
    if len(responses) != 1:
        raise RuntimeError(f"Expected one Open-Meteo response, got {len(responses)}")

    response = responses[0]
    returned_model_number = response.Model()
    if returned_model_number != expected_model_number:
        raise RuntimeError(
            f"Expected Open-Meteo model {expected_model} ({expected_model_number}), "
            f"got model number {returned_model_number}"
        )

    return response, {
        "endpoint": url,
        "requested_model": expected_model,
        "returned_model_number": returned_model_number,
        "returned_model_name": expected_model,
        "verification": "Open-Meteo FlatBuffers response.Model() matched the expected SDK model enum.",
    }


def _time_index(block: Any, response: Any) -> pd.DatetimeIndex:
    """Convert the SDK's UTC epoch fields to naive Australia/Perth chart times."""
    return pd.date_range(
        start=pd.to_datetime(block.Time(), unit="s", utc=True).tz_convert("Australia/Perth").tz_localize(None),
        end=pd.to_datetime(block.TimeEnd(), unit="s", utc=True).tz_convert("Australia/Perth").tz_localize(None),
        freq=pd.Timedelta(seconds=block.Interval()),
        inclusive="left",
    )


def _block_dataframe(response: Any, block_name: str, variables: list[str]) -> pd.DataFrame:
    """Follow Open-Meteo's documented positional variable extraction pattern."""
    block = getattr(response, block_name)()
    if block is None:
        raise RuntimeError(f"Open-Meteo response did not include {block_name} data")
    if block.VariablesLength() != len(variables):
        raise RuntimeError(
            f"Expected {len(variables)} {block_name} variables, got {block.VariablesLength()}"
        )

    data: dict[str, Any] = {"time": _time_index(block, response)}
    for index, name in enumerate(variables):
        data[name] = block.Variables(index).ValuesAsNumpy()
    return pd.DataFrame(data)


def fetch_weather(forecast_days: int = 7) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    params = {
        "latitude": PERTH_LAT,
        "longitude": PERTH_LON,
        "hourly": [
            "temperature_2m",
            "precipitation_probability",
            "precipitation",
            "wind_speed_10m",
            "wind_direction_10m",
            "weather_code",
        ],
        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "sunrise",
            "sunset",
            "weather_code",
        ],
        "timezone": "Australia/Perth",
        "forecast_days": forecast_days,
        "wind_speed_unit": "kn",
        "models": ECMWF_IFS_MODEL,
    }
    response, provenance = _fetch_model_response(
        WEATHER_URL,
        params,
        expected_model=ECMWF_IFS_MODEL,
        expected_model_number=Model.ecmwf_ifs,
    )
    hourly = _block_dataframe(response, "Hourly", params["hourly"])
    daily = _block_dataframe(response, "Daily", params["daily"])
    return hourly, daily, {
        "latitude": response.Latitude(),
        "longitude": response.Longitude(),
        "timezone": response.Timezone().decode(),
        "_provenance": provenance,
    }


def fetch_marine(forecast_days: int = 7) -> tuple[pd.DataFrame, dict[str, Any]]:
    # Pin ECMWF WAM instead of Open-Meteo's changing "best match" selection.
    params = {
        "latitude": PERTH_COASTAL_LAT,
        "longitude": PERTH_COASTAL_LON,
        "hourly": ["wave_height", "wave_direction", "wave_period"],
        "timezone": "Australia/Perth",
        "forecast_days": forecast_days,
        "models": ECMWF_WAM_MODEL,
    }
    response, provenance = _fetch_model_response(
        MARINE_URL,
        params,
        expected_model=ECMWF_WAM_MODEL,
        expected_model_number=Model.ecmwf_wam,
    )
    hourly = _block_dataframe(response, "Hourly", params["hourly"])
    return hourly, {
        "latitude": response.Latitude(),
        "longitude": response.Longitude(),
        "timezone": response.Timezone().decode(),
        "_provenance": provenance,
    }


def fetch_sea_level(forecast_days: int = 7) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Fetch ECMWF IFS sea level for the tide-display chart.

    ECMWF WAM provides the wave fields but not `sea_level_height_msl`, so this
    must be requested separately from the ECMWF IFS forecast. It remains a
    mean-sea-level model field, not an official tide-table datum.
    """
    params = {
        "latitude": FREMANTLE_LAT,
        "longitude": FREMANTLE_LON,
        "hourly": ["sea_level_height_msl"],
        "timezone": "Australia/Perth",
        "forecast_days": forecast_days,
        "cell_selection": "sea",
        "models": ECMWF_IFS_MODEL,
    }
    response, provenance = _fetch_model_response(
        WEATHER_URL,
        params,
        expected_model=ECMWF_IFS_MODEL,
        expected_model_number=Model.ecmwf_ifs,
    )
    hourly = _block_dataframe(response, "Hourly", params["hourly"])
    return hourly, {
        "latitude": response.Latitude(),
        "longitude": response.Longitude(),
        "timezone": response.Timezone().decode(),
        "_provenance": provenance,
    }


def fetch_all(forecast_days: int = 7) -> ForecastBundle:
    weather_hourly, weather_daily, weather_meta = fetch_weather(forecast_days)
    marine_hourly, marine_meta = fetch_marine(forecast_days)
    sea_level_hourly, sea_level_meta = fetch_sea_level(forecast_days)
    marine_hourly = pd.merge_asof(
        marine_hourly.sort_values("time"),
        sea_level_hourly.sort_values("time"),
        on="time",
        direction="nearest",
    )
    return ForecastBundle(
        weather_hourly=weather_hourly,
        weather_daily=weather_daily,
        marine_hourly=marine_hourly,
        meta={
            "weather": {
                "model": "ECMWF IFS HRES via Open-Meteo",
                "latitude": weather_meta.get("latitude"),
                "longitude": weather_meta.get("longitude"),
                "timezone": weather_meta.get("timezone"),
            },
            "marine": {
                "model": "ECMWF WAM via Open-Meteo",
                "latitude": marine_meta.get("latitude"),
                "longitude": marine_meta.get("longitude"),
                "timezone": marine_meta.get("timezone"),
            },
            "sea_level": {
                "model": "ECMWF IFS via Open-Meteo",
                "latitude": sea_level_meta.get("latitude"),
                "longitude": sea_level_meta.get("longitude"),
                "timezone": sea_level_meta.get("timezone"),
            },
            "provenance": {
                "weather": weather_meta["_provenance"],
                "marine": marine_meta["_provenance"],
                "sea_level": sea_level_meta["_provenance"],
            },
            "plot_attribution": "ECMWF IFS + WAM via Open-Meteo",
            "attribution": (
                "Weather: ECMWF IFS; waves: ECMWF WAM; delivery: Open-Meteo. "
                "Chart style inspired by Seabreeze."
            ),
        },
    )
