# Seabreeze-style Perth coastal charts (PoC)

Standalone proof-of-concept: recreate [Seabreeze Perth wind forecast](https://www.seabreeze.com.au/weather/wind-forecast/perth) chart types using **ECMWF IFS/WAM data delivered by Open-Meteo**, then decide whether to port them into the weather app.

## Current forecast source

The code explicitly requests **ECMWF IFS HRES** (`models=ecmwf_ifs`) for land weather and tide-display sea level, and **ECMWF WAM** (`models=ecmwf_wam`) for waves. It uses Open-Meteo's documented Python client with a one-hour cache and retries. The client receives FlatBuffers responses, whose `response.Model()` enum is checked against the SDK's `ecmwf_ifs` / `ecmwf_wam` model enums at runtime. That response-backed verification is retained in `ForecastBundle.meta["provenance"]` and printed by `generate_charts.py`.

## Verify the Open-Meteo model source

The browser-facing Open-Meteo API returns JSON forecast values, but JSON does not contain a model identifier. The documented Python client requests the FlatBuffers format, where each response includes `response.Model()`: an integer enum defined by Open-Meteo's `openmeteo_sdk.Model` package.

| Chart input | Requested selector | Required `response.Model()` | SDK enum |
|---|---|---:|---|
| Perth weather, temperature and rain | `ecmwf_ifs` | `30` | `Model.ecmwf_ifs` |
| Perth offshore waves | `ecmwf_wam` | `112` | `Model.ecmwf_wam` |
| Fremantle sea-level display | `ecmwf_ifs` | `30` | `Model.ecmwf_ifs` |

`data_sources.py` fails rather than plotting if the model number returned by Open-Meteo does not match the required SDK enum. For example, `ecmwf_ifs025` is the separate 0.25° IFS model and would be rejected where the PoC requires the 9 km `ecmwf_ifs` model.

### Inspect the raw JSON in a browser

These are live forecasts and will change over time.

**Weather (ECMWF IFS HRES):**

https://api.open-meteo.com/v1/forecast?latitude=-31.95&longitude=115.86&hourly=temperature_2m,precipitation_probability,precipitation,wind_speed_10m,wind_direction_10m,weather_code&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset,weather_code&timezone=Australia%2FPerth&forecast_days=7&wind_speed_unit=kn&models=ecmwf_ifs

**Waves (ECMWF WAM):**

https://marine-api.open-meteo.com/v1/marine?latitude=-31.95&longitude=115.5&hourly=wave_height,wave_direction,wave_period&timezone=Australia%2FPerth&forecast_days=7&models=ecmwf_wam

### Inspect Open-Meteo's returned model enum in the terminal

Run this from the repository root after creating the virtual environment and installing `requirements.txt`:

```zsh
.venv/bin/python - <<'PY'
import openmeteo_requests
import requests_cache
from retry_requests import retry
from openmeteo_sdk.Model import Model

cache = requests_cache.CachedSession(".cache", expire_after=3600)
client = openmeteo_requests.Client(
    session=retry(cache, retries=5, backoff_factor=0.2)
)

checks = [
    (
        "Weather",
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": -31.95,
            "longitude": 115.86,
            "hourly": ["temperature_2m", "wind_speed_10m"],
            "timezone": "Australia/Perth",
            "models": ["ecmwf_ifs"],
        },
        Model.ecmwf_ifs,
    ),
    (
        "Marine",
        "https://marine-api.open-meteo.com/v1/marine",
        {
            "latitude": -31.95,
            "longitude": 115.50,
            "hourly": ["wave_height", "wave_direction", "wave_period"],
            "timezone": "Australia/Perth",
            "models": ["ecmwf_wam"],
        },
        Model.ecmwf_wam,
    ),
]

for name, url, params, expected in checks:
    response = client.weather_api(url, params=params)[0]
    print(f"{name}: response.Model()={response.Model()}, expected={expected}")
    print(f"  Grid point: {response.Latitude():.5f}, {response.Longitude():.5f}")
PY
```

Expected model proof:

```text
Weather: response.Model()=30, expected=30
Marine: response.Model()=112, expected=112
```

To list all model-number mappings installed with the Open-Meteo SDK:

```zsh
.venv/bin/python - <<'PY'
from openmeteo_sdk.Model import Model

for name, value in vars(Model).items():
    if not name.startswith("_") and isinstance(value, int):
        print(f"{value:>3}  {name}")
PY
```

## Verdict (short)

| Seabreeze chart | Free PoC? | Open-Meteo fidelity | BOM path for “real” match |
|---|---|---|---|
| Wind arrows + wave height | Yes (UI) | Rough — different model + coastal vs offshore point | ADFD / ACCESS + AUSWAVE |
| Wave height / dir / period | Yes (UI) | Often too high / timing off vs Seabreeze | **AUSWAVE-R** (hourly coastal) |
| Tide highs/lows | Partial | Shape OK; heights ≠ BOM LAT tables | **IDBZ0019** tides and/or **IDY09003** aggregate sea level |
| Temperature max/min | Yes | Usually close enough for PoC | ADFD / ACCESS-C Perth |
| Rain % + mm | Yes | Directionally OK | ADFD / IMPROVER |

### Why charts don’t match Seabreeze

This is expected with Open-Meteo:

1. **Different models** — Seabreeze is widely understood to lean on BOM-class marine/NWP products; we use global Open-Meteo weather + marine grids.
2. **Different points** — PoC marine extract is offshore (~115.5°E) so wave models return ocean cells; Seabreeze “Perth (Coastal)” is a curated coastal product.
3. **Arrow density was a UI choice** — Open-Meteo already returns **hourly** wind. Early charts thinned to ~8 arrows/day; Seabreeze shows ~hourly (~12–16+/day). Charts now plot **every hour**.
4. **Your BOM704 catalog cannot fix this** — `products_list.txt` is almost entirely `IDR*` radar. That package does not include AUSWAVE/ACCESS/ADFD forecast grids.

Hourly Open-Meteo is about as dense as Seabreeze’s arrow ribbon. Going denser than hourly needs a source that actually publishes sub-hourly forecast steps (rare for 7-day wind charts). Matching *values* needs BOM registered products below.

## BOM packages to look at

**Catalogue / charges (product matrix):**  
https://reg.bom.gov.au/other/charges.shtml

**Registered user overview:**  
https://reg.bom.gov.au/reguser/reguser.shtml

**Anonymous public FTP listing (not your paid bundle):**  
https://www.bom.gov.au/catalogue/anon-ftp.shtml

**Model docs:**  
- AUSWAVE: https://reg.bom.gov.au/nwp/doc/auswave/data.shtml  
- ACCESS NWP: https://www.bom.gov.au/nwp/doc/access/NWPData.shtml  

### Recommended for Seabreeze-like charts

| Need | Product to request | Why |
|---|---|---|
| Wind / temp / rain grids (7-day, hourly) | **IDB_0003** ADFD Weather Grids – State (WA) or **IDBZ0003** Australia | Official forecast fields Seabreeze-style land/coast weather |
| Wave height / period / direction | **IDBY0005** AUSWAVE-R & AUSWAVE-G Australian subdomain (or **IDBY0004** full) | AUSWAVE-R is **hourly to +3 days**; G is 3-hourly to 10 days |
| High-res Perth wind (short range) | ACCESS-C Perth surface (`IDY25423` / ACCESS-C surface bundles) | ~1.5 km city domain, hourly to ~36 h |
| Longer-range NWP wind | ACCESS-G Australian subdomain – surface | Hourly out much further than ACCESS-C |
| Official tides | **IDBZ0019** Australian Tide Prediction Bundle | High/low + minute predictions (Fremantle etc.) |
| Sea-level / surge context | **IDY09003** Aggregate sea level forecasts | Bias-corrected sea level at tide gauges |
| Optional wave obs check | **IDY69104** Wave buoy observations | Validate model vs buoys |

**Minimum set for a serious app port:** ADFD WA (**IDB_0003**) + AUSWAVE Australian (**IDBY0005**) + Tide predictions (**IDBZ0019**).  
Add ACCESS-C Perth if you want sharper near-term wind than ADFD alone.

Email for subscriptions: `webreg@bom.gov.au` (per registered-user page).

## Charts mocked

1. Wind speed/direction arrows + wave height area (**hourly arrows**)  
2. Wave height + period/direction arrows (**hourly**)  
3. Tide area with high/low labels  
4. Temperature with daily max/min markers  
5. Rain chance (%) line + rainfall (mm) bars  

## Setup

```powershell
cd "$env:USERPROFILE\OneDrive\Desktop\dpird-apps\seabreeze-charts-poc"
.\.venv\Scripts\Activate.ps1
python generate_charts.py
```

Outputs: `charts/*.png`. Notebook: `seabreeze_charts.ipynb`.

## Licence note

Open-Meteo data is CC BY 4.0 — attribute Open-Meteo. Seabreeze branding/layout is proprietary; this PoC only imitates chart *ideas* for internal prototyping.
