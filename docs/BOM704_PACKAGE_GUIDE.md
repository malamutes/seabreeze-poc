# BOM704 FTP package — comprehensive guide

Account inspected: **bom704** on `ftp.bom.gov.au`  
Remote root: `/register/bom704/`  
Local catalogue copy: `Desktop/bom-ftp/products_list.txt`  
Related QC project: [stephenbradshaw82/dpird_stationQC](https://github.com/stephenbradshaw82/dpird_stationQC)

---

## 1. Executive summary

| Question | Answer |
|---|---|
| What is this package? | **Radar + Rainfields3** delivery for registered user **bom704** |
| Are there NetCDFs? | **Yes** — Rainfields3 quantitative precip grids (`*.RF3.*.nc`) |
| Are NetCDFs “512 km”? | **Mixed.** Grids are always **512×512 cells**. Geographic span differs: Serpentine single-site Rainfields ≈ **±128 km (~256 km box)**; WA mosaic **IDR317** ≈ **±256 km (~512 km box)**. Classic reflectivity **images** separately offer **512 / 256 / 128 / 64 km** PNG/GIF products |
| Useful for Seabreeze wind/wave charts? | **No** |
| Useful for Stephen’s station rainfall QC? | **Yes (partially)** — Rainfields NetCDF can replace/supplement the DPIRD Radar API daily point rainfall used in `000_dailyRainfallAnomalyData.R` |
| Retention on FTP | Short — many products delete in **1.2–24 hours**. This is a **rolling near-real-time** feed, not a multi-year archive |

Snapshot when inventoried (~2026-08-06): ~**9–10k** files under `radar/` — roughly **PNG ~6.1k**, **NetCDF ~2.6k**, **GIF ~0.25k**, **HTML ~9**.

---

## 2. Account layout

```text
/register/bom704/
├── ftp-bom704-usage.yml     # usage stats only
├── products_list.txt        # 661 product definitions (catalogue)
└── radar/                   # ALL delivered files live here (flat directory)
    ├── IDR701.T.*.png|gif   # reflectivity imagery
    ├── IDR70A1.RF3.*.nc     # Rainfields3 NetCDF
    └── …
```

`products_list.txt` columns:  
`PRODUCT_ID # PRODUCT_TYPE_ID # DESCRIPTION # DATE_ADDED_SUBS # DELETE_TIME(HRS)`

Catalogue types: **Radar ≈ 660**, **Observation = 1** (`IDR00004` national mosaic).  
The catalogue text does **not** always say “NetCDF”, but FTP delivery for Rainfields products is **`.nc`** (Rainfields 3.x). Legacy Rainfields imagery still appears as PNG/GIF for some codes (`IDR70A/B/C/D`, reflectivity `IDR70[1-4]`, Doppler `IDR70I`).

---

## 3. Two different “512” meanings (important)

### 3.1 Reflectivity *images* (PNG/GIF) — range in kilometres

BOM naming (last digit of classic reflectivity IDs):

| Code pattern | Domain | Example Perth Serpentine |
|---|---|---|
| `…1` | **512 km × 512 km** | `IDR701` |
| `…2` | **256 km × 256 km** | `IDR702` |
| `…3` | **128 km × 128 km** | `IDR703` |
| `…4` | **64 km × 64 km** | `IDR704` |

Perth A/P equivalents: `IDR261`–`IDR264`.  
These are **display imagery**, not rain totals in mm. Not suitable as a numeric gauge comparator without separate QPE products.

### 3.2 Rainfields *NetCDF* — 512×512 grid cells

Inspected samples (Rainfields **3.4.4**, CF-1.7):

| Product | Title | Grid | `x`/`y` extent (km) | ≈ geographic box | Cell size |
|---|---|---|---|---|---|
| `IDR70A1` / `IDR70M1` / `IDR70AD` / `IDR70MD` | Serpentine calibrated/merged accumulations | **512×512** | ≈ **±128 km** | **~256 km** across | ≈ **0.5 km** |
| `IDR317A1` (WA mosaic) | Bias-corrected 1 h accumulation | **512×512** | ≈ **±256 km** | **~512 km** across | ≈ **1.0 km** |

Projection (from `proj` variable): **Albers conical equal area**, `x`/`y` in **km**.  
Serpentine origin ≈ lon **115.8669**, lat **−32.3917**.  
WA mosaic origin ≈ lon **117.55**, lat **−32.95**; contributing sites include `[31, 38, 58, 70, 79]`.

Variable of interest: `precipitation` (`kg m-2` ≡ **mm** for liquid water).

**Bottom line:**  
- Want “512 km *image* coverage”? → reflectivity `IDR701` / `IDR261`.  
- Want “512×512 *numeric* rain grid covering ~512 km WA mosaic”? → Rainfields `IDR317*`.  
- Want higher-res numeric rain around Perth? → Serpentine `IDR70*` Rainfields (~256 km box, 0.5 km cells).

---

## 4. NetCDF products present (Rainfields3)

Filename pattern:

```text
{PRODUCT_ID}.RF3.{YYYYMMDDHHMMSS}.nc
e.g. IDR70MD.RF3.20260806010000.nc
```

### 4.1 Perth Serpentine (`IDR70…`) — primary for SW WA stations

| ID | Description (from catalogue) | Typical FTP format | Delete (h) |
|---|---|---|---|
| IDR70A | Rainfields — 6 min | PNG/GIF (legacy image) | 1.2 |
| IDR70A1 | Calibrated accumulation **60 min** | **NetCDF** | 3 |
| IDR70A9 | Calibrated accumulation **since 9am** | **NetCDF** | 3 |
| IDR70AD | Calibrated accumulation **24 h** (9am–9am LT) | **NetCDF** | 24 |
| IDR70AR | Calibrated accumulation **5 min** | **NetCDF** | 3 |
| IDR70B | Rainfields — 1 hour | PNG/GIF | 1.2 |
| IDR70C | Rainfields — since 9am | PNG/GIF | 10 |
| IDR70D | Rainfields — 24 hour | PNG/GIF | 240 |
| IDR70E | Forecast ensemble **120 min** | **NetCDF** | 3 |
| IDR70FA | Forecast accumulation mean **120 min** | **NetCDF** | 3 |
| IDR70I | Doppler velocity | PNG/GIF | 1.2 |
| IDR70M | Merged accumulation **30 min** | **NetCDF** | 3 |
| IDR70M1 | Merged accumulation **60 min** | **NetCDF** | 3 |
| IDR70M3 | Merged accumulation **180 min** | **NetCDF** | 3 |
| IDR70M9 | Merged accumulation **since 9am** | **NetCDF** | 3 |
| IDR70MD | Merged accumulation **24 h** (9am–9am) | **NetCDF** | 24 |
| IDR70MQ | Merged accumulation **15 min** | **NetCDF** | 3 |
| IDR70P | Probabilistic forecasts **60 min** | **NetCDF** | 3 |

**Best match for daily gauge QC (Stephen’s `000` script):**  
`IDR70MD` (merged daily 9am–9am) or `IDR70AD` (calibrated daily). Merged includes gauge+radar blend — often closest to “RF3 / ALL” style products DPIRD API exposes.

### 4.2 WA mosaic (`IDR317…`) — statewide coverage

Same suffix family (`A1`, `A9`, `AD`, `AR`, `M*`, `EA`, `EN`, `PA`, …) for Western Australia mosaic. Use when stations sit outside Serpentine’s ~128 km radius.

### 4.3 Other radars with NetCDF on this account

Also delivering RF3 NetCDF for other Australian sites (non-exhaustive):  
`IDR06`, `IDR15`, `IDR16`, `IDR17`, `IDR31`, `IDR32`, `IDR38`, `IDR48`, `IDR58`, `IDR79`, `IDR111`, `IDR114`, …  
Same Rainfields suffix grammar.

### 4.4 What is **not** in bom704

- AUSWAVE / ACCESS / ADFD forecast grids  
- Tide predictions  
- Station observation JSON/XML bundles  
- Multi-year historical archive (FTP is rolling delete)  
- Volumetric HDF5 / full Rainfields “all Australia” commercial bundles beyond subscribed IDs  

---

## 5. Reflectivity / Doppler imagery (PNG/GIF)

Nationwide suite of `IDR###` reflectivity composites at 512/256/128/64 km, plus Doppler where available.  
Perth:

- Serpentine: `IDR701`–`IDR704`, Doppler `IDR70I`  
- Perth A/P: `IDR261`–`IDR264`  
- National mosaic observation: `IDR00004`

Useful for **visual** QC / ops dashboards; **not** for mm totals vs AWS gauges.

---

## 6. Retention / ops constraints

- Rainfields 60-min / 5-min products often **`DELETE_TIME ≈ 3 h`** → must sync frequently (e.g. every 5–15 min) if you want a local archive.  
- Daily `*D` products **`≈ 24 h`**.  
- Reflectivity images often **`≈ 1.2 h`**.  
- Usage YAML (Sep 2024 sample) showed heavy historical download volume — treat bandwidth/quota seriously if mirroring everything. Prefer **product whitelist** (Perth + WA mosaic only).

---

## 7. Mapping to `dpird_stationQC`

Stephen’s repo ([dpird_stationQC](https://github.com/stephenbradshaw82/dpird_stationQC)) is an **R** QC sandbox:

| Script | Role | Radar input today |
|---|---|---|
| `000_dailyRainfallAnomalyData.R` | AWS daily rain vs radar / SILO / neighbours | **DPIRD API** `v2/radar/summaries/daily` (`RF3` / `ALL`) |
| `001` / `003a` | Minute sensor QC | DPIRD minute API — **no BOM needed** |
| `002` | Site–month thresholds | Historical daily + Excel — **no BOM needed** |
| `PLAN.md` (aspirational) | THREDDS/NetCDF daily radar | **Not implemented** in the cloned repo |

### What bom704 can replace / feed

| stationQC need | bom704 source | How |
|---|---|---|
| Daily radar rainfall at station lat/lon | `IDR70MD` / `IDR70AD` (or `IDR317MD` if outside Serpentine) | Extract `precipitation` at nearest grid cell after Albers transform; use `valid_time` / 9am–9am comment as day key |
| Sub-daily / event deep-dives | `IDR70M1`, `IDR70MQ`, `IDR70AR`, … | Same point extract, aggregate to hour/day |
| Visual “was the radar up?” | `IDR701`–`IDR704` PNG/GIF | Optional ops plots |
| Minute temp/RH/wind QC (`003a`) | — | **Cannot** come from bom704 |

### Gaps vs current API path

1. **No multi-year history on FTP** — you must **archive NetCDF yourself** (or keep using DPIRD API / THREDDS for history).  
2. **Projection math** required (Albers km → lat/lon); API already returns point mm.  
3. **Station → radar choice**: Serpentine vs mosaic vs other WA radars — need a distance/coverage lookup (Stephen’s PLAN mentioned this).  
4. **Licence**: BOM registered-user terms apply; DPIRD API may already be the licensed redistributed product for internal apps.

---

## 8. Recommended pipeline (bom704 → stationQC-like daily table)

```text
┌─────────────────┐     whitelist sync      ┌──────────────────┐
│ BOM FTP bom704  │ ──────────────────────► │ local archive    │
│ /radar/*.RF3.nc │   (every 5–15 min)      │ rainfields/IDR70 │
└─────────────────┘                         └────────┬─────────┘
                                                     │
                                                     ▼
                                            extract point mm
                                            (lat/lon → Albers)
                                                     │
                                                     ▼
┌─────────────────┐     join on date        ┌──────────────────┐
│ DPIRD AWS daily │ ◄─────────────────────► │ radar_daily.csv  │
│ (weatherOz / API)│                         │ station,date,mm  │
└────────┬────────┘                         └────────┬─────────┘
         │                                           │
         └──────────────┬────────────────────────────┘
                        ▼
              anomaly flags / plots
         (same logic as scripts/000_*.R)
```

Implemented helpers in this folder:

| Script | Purpose |
|---|---|
| `bom_ftp.py` | Login via Desktop `bom-ftp/bom704pngcfg`; list/tree |
| `sync_rainfields.py` | Download whitelisted `IDR70*` / `IDR317*` NetCDF only |
| `extract_station_radar_daily.py` | Sample NetCDF precip at station lat/lon → CSV |
| `inspect_rainfields_nc.py` | Dump NetCDF metadata for debugging |

---

## 9. Practical product picks for WA AWS QC

**Minimum whitelist**

1. `IDR70MD` — Serpentine merged daily (best single-site daily comparator near Perth)  
2. `IDR70AD` — calibrated daily (cross-check)  
3. `IDR317MD` or `IDR317AD` — WA mosaic for stations far from Serpentine  
4. Optional: `IDR70M1` / `IDR70MQ` for sub-daily diagnostics  

**Skip for QC totals:** reflectivity PNG/GIF, Doppler, forecast ensemble (`E`/`FA`/`P`) unless you explicitly want QPF experiments.

---

## 10. Connect without exposing credentials

```powershell
cd $env:USERPROFILE\OneDrive\Desktop\bom-ftp
ftp -n -s:bom704pngcfg ftp.bom.gov.au
```

Or from this PoC (reads the same cfg; never prints password):

```powershell
cd $env:USERPROFILE\OneDrive\Desktop\dpird-apps\seabreeze-charts-poc
.\.venv\Scripts\Activate.ps1
python bom_ftp.py tree /register/bom704
python sync_rainfields.py
python extract_station_radar_daily.py --lat -31.95 --lon 115.86 --station DEMO
```

---

## 11. References

- Local catalogue: `Desktop/bom-ftp/products_list.txt`  
- Registered user product matrix (other paid packages): https://reg.bom.gov.au/other/charges.shtml  
- stationQC: https://github.com/stephenbradshaw82/dpird_stationQC  
- Sample NetCDFs inspected under `ftp_downloads/samples/`
