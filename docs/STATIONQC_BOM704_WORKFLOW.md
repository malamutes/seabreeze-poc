# Workflow: bom704 Rainfields → dpird_stationQC-style daily radar comparator

## Goal

Reproduce the **radar arm** of [`dpird_stationQC`](https://github.com/stephenbradshaw82/dpird_stationQC) `scripts/000_dailyRainfallAnomalyData.R` using **bom704 Rainfields3 NetCDF**, without pasting FTP credentials into chat.

Stephen’s script already gets AWS + SILO + neighbours from APIs. This workflow only replaces:

`DPIRD /v2/radar/summaries/daily`  →  `IDR70MD` / `IDR317MD` point extracts.

Minute QC (`001`/`003a`) and threshold tables (`002`) stay on DPIRD APIs — bom704 cannot supply those.

## Prerequisites

- Local cfg: `Desktop/bom-ftp/bom704pngcfg`
- Python venv in this folder (`.venv`) with `requirements.txt`
- Optional: station list CSV `station,lat,lon`

## Steps

### 1. Sync Rainfields NetCDF (rolling FTP → local archive)

```powershell
cd $env:USERPROFILE\OneDrive\Desktop\dpird-apps\seabreeze-charts-poc
.\.venv\Scripts\Activate.ps1
python sync_rainfields.py --products IDR70MD,IDR70AD,IDR317MD,IDR317AD
```

Schedule every 10–15 minutes (Task Scheduler). FTP deletes many files within hours.

### 2. Extract radar mm at AWS coordinates

```powershell
python extract_station_radar_daily.py `
  --stations-csv path\to\stations.csv `
  --products IDR70MD,IDR317MD `
  --out ftp_downloads\station_radar_extract.csv
```

Or a single point:

```powershell
python extract_station_radar_daily.py --lat -31.95 --lon 115.86 --station DEMO
```

Output columns include `station`, `product_id`, `valid_date_perth`, `radar_rainfall_mm`.

### 3. Join to AWS daily rainfall (same as Stephen’s 000)

In R (sketch):

```r
library(dplyr)
library(readr)
library(weatherOz)

radar <- read_csv("ftp_downloads/station_radar_extract.csv") |>
  filter(product_id == "IDR70MD") |>
  transmute(station_code = station,
            date = as.Date(valid_date_perth),
            radar_rainfall_mm)

aws <- get_dpird_summaries(..., values = "rainfall", interval = "daily")

comparison <- aws |>
  left_join(radar, by = c("station_code", "date")) |>
  mutate(radar_minus_aws_mm = radar_rainfall_mm - rainfall)
```

Then reuse Stephen’s anomaly window / plotting logic from `000_dailyRainfallAnomalyData.R`.

### 4. Product choice rules

| Station location | Prefer |
|---|---|
| Within ~120 km of Serpentine radar | `IDR70MD` (merged daily) |
| Elsewhere in WA mosaic coverage | `IDR317MD` |
| Cross-check | `IDR70AD` / `IDR317AD` (calibrated-only) |

Grid facts:

- Serpentine Rainfields: **512×512 cells**, ≈ **±128 km** (not 512 km domain)
- WA mosaic IDR317: **512×512 cells**, ≈ **±256 km** (~512 km box)
- Reflectivity `IDR701` **is** the 512 km *image* — do not use for mm totals

## What this does **not** replace

| stationQC piece | Still needs |
|---|---|
| AWS daily / minute observations | DPIRD API / `weatherOz` |
| SILO fallback | `SILO_API_KEY` |
| Neighbour AWS comparison | station metadata + geosphere |
| Minute spike/flatline QC | `003a` on minute RDS |

## Full package reference

See [BOM704_PACKAGE_GUIDE.md](BOM704_PACKAGE_GUIDE.md).
