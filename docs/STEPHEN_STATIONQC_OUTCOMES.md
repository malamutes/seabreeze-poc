# What Stephen wants — `dpird_stationQC` outcomes

Author / contact: **Stephen Bradshaw** (`stephen.bradshaw@dpird.wa.gov.au`)  
Repo: [github.com/stephenbradshaw82/dpird_stationQC](https://github.com/stephenbradshaw82/dpird_stationQC)

This note is **only about his intended outcomes** — what the project is trying to achieve, and the concepts behind it. It is not a BOM contribution plan.

---

## 1. One-sentence purpose

Build an **R-based quality-control (QC) sandbox** for **DPIRD Automatic Weather Stations (AWS)** so operators can:

1. spot **rainfall anomalies** (gauge vs independent estimates),  
2. derive **site–month QC thresholds**, and  
3. pilot **minute-level sensor QC** (flag/correct bad readings without destroying the raw record).

**Critical rule:** workflows **review and flag**; they do **not** overwrite source observations in the official store.

---

## 2. Glossary (read this first)

### DPIRD
**Department of Primary Industries and Regional Development** (Western Australia). Runs agricultural weather networks and APIs (`api.agric.wa.gov.au`).

### AWS (here) = Automatic Weather Station
**Not** Amazon Web Services.

An **AWS** is a fixed field station that automatically records weather (rain, temperature, humidity, wind, solar, soil temp, etc.) at fine time steps (often **1-minute**) and aggregates to hourly/daily summaries.

In this project, “AWS” usually means a station in the **DPIRD weather station network** (codes like `DA002`, `CP002`, …), accessed via the DPIRD Weather API / `weatherOz`.

### Station “source” / owner
Stations in WA can be owned/operated by different organisations, e.g.:

| Source pattern | Meaning (approx.) |
|---|---|
| **DPIRD** | DPIRD-operated AWS — **in scope** for Stephen |
| **BOM** | Bureau of Meteorology stations — **excluded** from his rainfall anomaly station set |
| **DFES** | Dept of Fire & Emergency Services — **excluded** |

So when he says he works on “AWS stations”, he means **DPIRD AWS**, not every rain gauge in WA.

### Gauge rainfall
Rain measured in a **tipping-bucket (or similar) rain gauge** at the station. This is the station’s own observation — the **anchor** for daily rainfall QC.

### Radar rainfall (QPE)
**Quantitative Precipitation Estimate** from weather radar (Rainfields / RF3 style products). Not a gauge; an estimate of rain at a location derived from radar (and sometimes merged with gauges). Stephen pulls this via the **DPIRD Radar API** as a daily mm value at the station’s lat/lon.

### SILO / DataDrill
**SILO** is a national gridded climate dataset (Qld Long Paddock / BOM-related processing). **DataDrill** is the point-extract service: given lat/lon, return daily variables (e.g. rain). Used as a **fallback** when radar is missing or unsuitable.

### Nearest-neighbour AWS
The geographically closest other DPIRD AWS stations. Their rainfall is another independent check (local weather should be similar if gauges are healthy).

### QC (quality control)
Rules and checks that label data as OK / suspect / bad / missing, and optionally produce a **corrected** series for analysis — while keeping the **raw** values.

### Anomaly (rainfall)
A period where the station gauge disagrees with the preferred comparison source (radar / SILO / neighbours) enough to warrant **human review** — e.g. stuck gauge, blocked funnel, or bad comparator.

### Minute QC vs daily anomaly review
| Layer | Time step | Main question |
|---|---|---|
| Daily rainfall anomaly (`000`) | **Day** | Does today’s **rain total** look wrong vs radar/SILO/neighbours? |
| Minute QC (`003a`) | **1 minute** | Are individual sensor samples spiked, flatlined, jumped, or physically impossible? |

---

## 3. Overall workflow he wants

Run order:

```text
000  Daily rainfall anomaly comparison data
  ↓
001  Source pilot minute data (known bad/good windows)
  ↓
002  Build site–month QC metric thresholds
  ↓
003a Pilot minute QC + validation
  ↓
003b Production minute QC   ← deferred until pilot is accepted
```

Timezone for minute work: **Australia/Perth**.  
Secrets (outside repo): `DPIRD_MASTER`, `SILO_API_KEY` in `~/.Renviron`.

---

## 4. Outcome A — Daily rainfall anomaly review

**Script:** `scripts/000_dailyRainfallAnomalyData.R`

### What success looks like
For each **DPIRD AWS × date**, he can see:

- what the **gauge** recorded (mm),  
- what **radar / SILO / neighbour AWS** said,  
- which comparator was **chosen**,  
- whether that day (or a multi-day window) looks like an **anomaly candidate**,  
- clear notes when radar/API data was **missing**,  
- plots for review.

### Inputs he relies on
1. **DPIRD AWS daily rainfall** — `weatherOz::get_dpird_summaries(interval = "daily", values = "rainfall")`  
2. **Station metadata** — location, open/closed, source/owner  
3. **DPIRD Radar API daily summaries** — `v2/radar/summaries/daily` (`RF3` / `ALL`)  
4. **SILO DataDrill rain** — fallback at station lat/lon  
5. **Nearest 3 DPIRD AWS neighbours** — distance-based

### Station universe rule
Include DPIRD-relevant AWS; **exclude** stations whose source matches **`BOM`** or **`DFES`**.

### What he produces
Under `outputs/000_rainfall_anomaly/`:

- `daily_rainfall_comparison.csv` / `.rds` — main joined table  
- `station_status.csv` — per-station health / coverage  
- `station_neighbours.csv` — neighbour map  
- `source_assignment_summary.csv` — how often radar vs SILO vs neighbour was used  
- `anomaly_station_summary.csv` / `radar_station_summary.csv`  
- `plots/` and `plots_residual/` — visual review  

### What he explicitly does **not** want here
- Overwriting official rainfall in the DPIRD database  
- Silently hiding API failures  
- Huge accidental API pulls (date windows are constrained by design)

### Plain-language outcome
> “Tell me which DPIRD rain gauges look wrong relative to radar (or SILO/neighbours), and give me tables + plots so a person can review them.”

---

## 5. Outcome B — Pilot minute data extract

**Script:** `scripts/001_sourceAnomalyData.R`

### What success looks like
Raw **1-minute** observation files for a small set of **pilot** stations and date windows (some known-bad, some known-good), saved as RDS for QC experiments.

### Inputs
- Hard-coded pilot station codes + date ranges in the script  
- `weatherOz::get_dpird_minute(values = "all")`  
- Typical fields include: air temperature, RH, soil temperature, solar, rainfall, dew point, wet bulb, wind (by height), etc.

### What he produces
```text
outputs/001_source_anomaly/raw/{station}_{start}_{end}_minute_raw.rds
```

### What he does **not** do in this step
No QC flags yet — **sourcing only**.

### Plain-language outcome
> “Give me clean raw minute dumps for pilot periods so we can develop and test QC rules.”

---

## 6. Outcome C — Site–month QC threshold tables

**Script:** `scripts/002_QCmetricThresholds.R`

### What success looks like
For each **station × month (1–12) × weather feature**, a set of envelope bounds used later for QC:

| Column | Meaning |
|---|---|
| `error_lower` / `error_upper` | Hard error-level limits |
| `suspect_lower` / `suspect_upper` | Softer “suspect” band |
| `min` / `max` | Observed / derived range context |
| `feature` / `units` | e.g. temperature °C, rainfall mm, … |

Built from:

- historical **DPIRD daily** summaries (all values), and  
- legacy **WeatherAdmin** thresholds Excel (`data/20260122_WeatherAdminThresholds.xlsx`)

### What he produces
```text
outputs/002_qc_metric_thresholds/site_month_feature_qc_envelopes.xlsx
outputs/002_qc_metric_thresholds/site_month_feature_qc_envelopes.rds
```

### Plain-language outcome
> “For each station and month, what counts as normal vs suspect vs error for each sensor metric?”

---

## 7. Outcome D — Pilot minute QC (and validation)

**Script:** `scripts/003a_minuteQC_pilot.R`  
**Helpers:** `src/minute_qc_functions.R`  
**Production:** `003b` is a **placeholder** until the pilot method is accepted.

### What success looks like
For each pilot station-period:

1. Read raw minute RDS from `001`  
2. Build a complete 1-minute time index (catch gaps/duplicates)  
3. Apply QC rules  
4. Keep **raw** columns unchanged  
5. Write **corrected** columns (`*_corrected`); if flag is `BAD` → corrected = `NA`  
6. Export events, summaries, validation (hourly/daily raw vs corrected), optional plots  
7. Show that **known-bad** periods improve and **known-good** periods are not materially harmed

### Flag values he uses
| Flag | Meaning |
|---|---|
| `OK` | Passes checks |
| `BAD` | Failed a QC rule |
| `MISSING` | No observation |
| `NOT_CHECKED` | Rule not applied for that variable |

### Reason families (examples)
- Structural: gaps, duplicates, bad timestamps  
- Physical limits (hard min/max)  
- Spike / flatline / jump (advanced; variable-dependent)

### Variable priority
- **Primary pilot focus:** `air_temperature`  
- Other variables may be scaffolded; rainfall minute QC defaults to **hard limits only** (0–5 mm/min), with spike/flatline/jump off by default  
- Wind fields are height-aware (e.g. `_3`, `_10`)

### What he produces
Under `outputs/003a_minute_qc/`:

- `qc/{station}/*_minute_qc.rds` (+ summary/events CSVs)  
- `validation/` — hourly/daily comparisons, residuals, acceptance summaries  
- optional `plots/{station}_{variable}_qc.png`

### Plain-language outcome
> “Automatically flag bad minute sensor values on pilot stations, keep an audit trail, and prove the method before any production rollout.”

---

## 8. Outcome E — Production minute QC (future)

**Script:** `scripts/003b_minuteQC_production.R` (deferred)

### What he wants later (not delivered yet)
Month-by-month / operational processing of minute QC once:

- pilot thresholds,  
- flags,  
- and validation outputs  

are **accepted**. There is also design discussion of a SQL/stored-procedure evening job — design doc exists; production runner is not validated yet.

### Plain-language outcome
> “Once the pilot is trusted, run minute QC routinely on the network — but don’t build that until the method is signed off.”

---

## 9. What “done” means for Stephen (checklist)

| # | Outcome | Done when… |
|---|---|---|
| A | Rainfall anomaly review | Tables + plots exist for DPIRD AWS; radar/SILO/neighbours joined; anomalies candidates listed; gaps visible; **no observation overwrite** |
| B | Pilot minute extract | Raw RDS files exist for chosen known-bad/good windows |
| C | QC envelopes | Site–month–feature threshold workbook/RDS complete for months 1–12 |
| D | Pilot minute QC | Flagged/corrected outputs + validation show known-bad improves and known-good is safe |
| E | Production minute QC | Explicitly **not** done yet — deferred behind D |

---

## 10. Mental model (simple diagram)

```text
DPIRD AWS gauges (anchor)
        │
        ├──────────────► 000: daily rain vs radar / SILO / neighbour AWS
        │                      → anomaly review for operators
        │
        ├──────────────► 001: pull pilot minute raw
        │                      → 003a: flag spikes/flatlines/jumps/limits
        │                      → validation vs known bad/good
        │
        └──────────────► 002: historical daily + WeatherAdmin
                               → site-month threshold envelopes
                               → (feeds future production QC thinking)
```

---

## 11. Out of scope for his stated outcomes

These are **not** what the repo is trying to deliver today:

- Replacing DPIRD’s official database values  
- A public-facing weather app / Seabreeze-style charts  
- QC of BOM-owned or DFES stations (explicitly excluded from rainfall station set)  
- A finished production minute-QC service (`003b` deferred)  
- Guaranteeing radar API perfection (gaps are recorded; month-chunked fetches preferred)

---

## 12. Where to look in his repo

| Need | Path |
|---|---|
| Runbook / outcomes | `README.md` |
| Agent/operating rules | `AGENTS.md` |
| Minute QC design notes | `PLAN.md`, `003a_minute_qc_stored_procedure_design.md` |
| Daily rainfall anomaly | `scripts/000_dailyRainfallAnomalyData.R` |
| Pilot minute pull | `scripts/001_sourceAnomalyData.R` |
| Thresholds | `scripts/002_QCmetricThresholds.R` |
| Pilot minute QC | `scripts/003a_minuteQC_pilot.R` |
| Shared QC helpers | `src/minute_qc_functions.R` |
