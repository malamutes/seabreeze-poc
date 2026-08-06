# Outcomes Stephen wants (`dpird_stationQC`) and how bom704 can help

Reference repo: [stephenbradshaw82/dpird_stationQC](https://github.com/stephenbradshaw82/dpird_stationQC)  
BOM package: registered user **bom704** (`/register/bom704/`) — Rainfields3 + reflectivity  
Local package guide: [BOM704_PACKAGE_GUIDE.md](BOM704_PACKAGE_GUIDE.md) · pipeline notes: [STATIONQC_BOM704_WORKFLOW.md](STATIONQC_BOM704_WORKFLOW.md)

---

## 1. What outcomes is he looking for?

Stephen’s project is an **R QC sandbox for DPIRD Automatic Weather Stations (AWS)**. It does **not** overwrite observations; it flags, compares, and produces review artefacts.

### Outcome A — Daily rainfall anomaly review (`scripts/000_…`)

**Goal:** For each DPIRD AWS station-day, decide whether gauge rainfall looks suspicious by comparing it to independent rainfall estimates.

**He wants:**

| Deliverable | Why |
|---|---|
| AWS daily rainfall as the **anchor** | Source of truth for “what the station said” |
| A **comparison rainfall** series (radar preferred, else SILO, else neighbour AWS) | Independent check |
| Assigned `comparison_source` per station-day | Transparent which comparator was used |
| Anomaly / step-change **candidate windows** | Operators know where to look |
| Status tables (API gaps, missing radar, etc.) | Failures visible, not silent |
| Comparison + residual **plots** | Human review |

**Radar input today:** DPIRD API  
`https://api.agric.wa.gov.au/v2/radar/summaries/daily` with `dataSet` = `RF3` / `ALL`  
(That API is effectively a **licensed BOM Rainfields wrapper** at point lat/lon.)

**Station filter:** exclude sources matching `BOM` or `DFES` — focus on DPIRD AWS, not BoM gauges.

### Outcome B — Pilot minute data extract (`scripts/001_…`)

**Goal:** Pull known-bad / known-good minute windows for pilot stations into RDS files.

**He wants:** reproducible raw minute archives for QC method development.  
**BOM bom704 role:** none (needs DPIRD minute API).

### Outcome C — Site–month QC envelopes (`scripts/002_…`)

**Goal:** Build climatological / legacy threshold tables (suspect/error bounds by station–month–feature).

**He wants:** `site_month_feature_qc_envelopes.xlsx/.rds` for later minute QC.  
**BOM bom704 role:** none (needs historical daily AWS + WeatherAdmin Excel).

### Outcome D — Pilot minute QC (`scripts/003a_…`; `003b` deferred)

**Goal:** Flag/correct bad minute observations (structure, physical limits, spikes, flatlines, jumps), starting with air temperature; keep raw values; set `*_corrected = NA` when `BAD`.

**He wants:** QC RDS/CSV/events + validation that known-bad improves and known-good is not harmed.  
**BOM bom704 role:** none directly (station sensors, not radar).

### Outcome E — (Planned, not implemented) Offline NetCDF radar path

`PLAN.md` still mentions THREDDS / NetCDF daily radar (`prcp-m15`, station–radar lookup). **Not present** in the current clone — live API is what `000` actually uses.

**This is the main place bom704 can contribute.**

---

## 2. How the DPIRD APIs relate to BOM

| DPIRD surface | Underlying data | bom704 equivalent? |
|---|---|---|
| Weather / station summaries & minute | **DPIRD AWS network** | No |
| Radar daily/monthly summaries (`RF3`) | **BOM Rainfields3** (under licence) | Yes — raw `*.RF3.*.nc` grids |
| SILO (via weatherOz) | BOM/Qld gridded climate | No (different product; not on bom704) |

So: contributing bom704 helps the **radar comparator** arm of Outcome A (and Outcome E). It does not replace station APIs.

---

## 3. How we can contribute with bom704

### High value — support Outcome A / E

Use bom704 Rainfields NetCDF as an **independent or backup RF3 source** (or to validate the DPIRD radar API).

| Contribution | bom704 product | What Stephen gets |
|---|---|---|
| Daily radar mm at AWS lat/lon | `IDR70MD` (Serpentine merged daily 9am–9am) | Drop-in competitor to API `RF3` daily for SW WA |
| Same, calibrated-only cross-check | `IDR70AD` | Second opinion (no gauge merge) |
| Stations outside Serpentine range | `IDR317MD` / `IDR317AD` (WA mosaic) | Statewide coverage (~512 km box, 512×512 grid) |
| Sub-daily event deep-dives | `IDR70M1`, `IDR70MQ`, `IDR70AR`, … | Diagnose “which hours broke the day total?” |
| Local archive of RF3 grids | Sync whitelist on a schedule | Fills the missing THREDDS/NetCDF plan; FTP only keeps hours–days |
| API vs BOM grid audit | Same day, same lat/lon: API point vs NetCDF nearest cell | Trust / bias check of the wrapper |

**Grid facts (so expectations stay clear):**

- Rainfields NetCDF = **512×512 cells**, precip in mm (`kg m-2`).
- Serpentine (`IDR70*`) ≈ **±128 km** domain (~0.5 km cells) — **not** a 512 km domain.
- WA mosaic (`IDR317*`) ≈ **±256 km** domain (~1 km cells) — ~512 km across.
- Reflectivity `IDR701` **is** 512 km **imagery** — useful for ops visuals, **not** for mm vs gauge.

### Medium value — ops / diagnostics

| Contribution | Product | Use |
|---|---|---|
| “Was radar up / storm visible?” | `IDR701`–`IDR704` PNG/GIF | Optional plot alongside anomaly windows |
| Doppler context | `IDR70I` | Niche; not needed for daily mm QC |

### Low / no value for his stated outcomes

| bom704 content | Why not |
|---|---|
| Non-WA radars (unless stations expand) | Out of scope for WA AWS QC |
| Forecast Rainfields (`IDR70E`, `FA`, `P`, …) | QPF ≠ gauge QC comparator |
| Full-mirror of all PNG/NC on FTP | Bandwidth + short delete times; whitelist instead |

### Cannot contribute (wrong data type)

- Minute temperature / RH / wind spike QC (`001`/`003a`)
- WeatherAdmin-derived threshold tables (`002`)
- Replacing DPIRD AWS daily rainfall itself

---

## 4. Concrete contribution package (what we can hand him)

Already scaffolded under `dpird-apps/seabreeze-charts-poc/`:

1. **Docs** — this file + `BOM704_PACKAGE_GUIDE.md` + `STATIONQC_BOM704_WORKFLOW.md`
2. **`sync_rainfields.py`** — FTP sync whitelist (`IDR70MD`, `IDR70AD`, `IDR317MD`, …) via local `bom704pngcfg` (no secrets in git/chat)
3. **`extract_station_radar_daily.py`** — Albers point sample → CSV (`station`, `date`, `radar_rainfall_mm`, `product_id`)
4. **Join sketch** — left-join that CSV into his `000` pipeline as an alternate `comparison_source = "bom704_rf3"` (or validate against API `RF3`)

Suggested next PR/contribution to *his* repo (if he wants it):

```text
resources/bom704/
  README.md                 # point at these docs
  sync notes / cron example
outputs/000_rainfall_anomaly/
  optional column or sibling table:
    radar_bom704_mm
    radar_api_mm
    radar_api_minus_bom704_mm
```

---

## 5. Recommended contribution priority

1. **Archive `IDR70MD` + `IDR317MD`** on a timer (FTP retention is short).  
2. **Produce daily point extracts** for the same station set `000` uses.  
3. **Parallel-run** vs DPIRD radar API for a month → report bias/gaps.  
4. Only then wire bom704 as a fallback `comparison_source` when the API is missing.  
5. Optionally add reflectivity thumbnails for flagged anomaly days.

That sequence matches his outcomes: better rainfall anomaly review first; minute QC stays on DPIRD station APIs.
