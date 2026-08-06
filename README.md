# Seabreeze-style Perth coastal charts (PoC)

Standalone proof-of-concept: recreate [Seabreeze Perth wind forecast](https://www.seabreeze.com.au/weather/wind-forecast/perth) chart types using **free open data**, then decide whether to port them into the weather app.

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
