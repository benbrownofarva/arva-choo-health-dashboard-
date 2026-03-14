# ACHOO — Clean Health Dashboard v0.4.2

**Arva Comprehensive Health Operations Outreach (ACHOO)**

This repository is a careful rebuild of the health-burden dashboard around a **weekly latent-incidence** target.

## What changed
The legacy prototype estimated prevalence by algebraically inverting ED fractions and tying same-week hospitalizations directly to prevalence. That stock/flow shortcut is intentionally left behind here.

This clean rebuild uses:
- weekly latent incidence as the fitted state
- an explicit hospital delay kernel
- a negative-binomial hospital likelihood, including valid zero counts
- ED binomial likelihood when numerator/denominator counts exist
- ED fraction fallback only when counts are absent and non-null fraction observations exist
- derived active prevalence as a downstream summary, never as the latent fitted state

## Repository layout
- `src/health_dashboard/`: clean estimator package
- `dashboard/static/`: browser dashboard shell reading the clean JSON schema
- `legacy_calibration/`: quarantined legacy estimator retained for reference only
- `tests/`: anti-regression tests against the old bug pattern
- `configs/`: per-pathogen YAML configuration (covid, flu, rsv)
- `data/examples_raw/`: sample input CSVs for local testing

## Quick start
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
python -m health_dashboard.inference.run_demo
open dashboard/static/index.html
```

The demo fits three pathogens (COVID-19, influenza, RSV) across all 50 US states + DC with county-level breakdowns, then writes a snapshot that the dashboard loads instantly — no server required.

### What the demo produces

| Output | Path |
|--------|------|
| JSON payload | `dashboard/static/data/dashboard_payload.json` |
| Inline JS snapshot | `dashboard/static/data/snapshot.js` |

The dashboard loads the inline `snapshot.js` first (works from `file://` with no server), falling back to `fetch()` of the JSON payload when served over HTTP.

## Multi-pathogen estimation

The demo runs the latent-incidence model independently for each pathogen:

| Pathogen | Seed | Share | Seasonal profile |
|----------|------|-------|------------------|
| COVID-19 | 7 | 1.0 (original baseline) | Flat — no modulation |
| Influenza | 107 | 0.6 × baseline | Peaks early winter, declines through season |
| RSV | 207 | 0.2 × baseline | Early-season peak, rapid decline |

**COVID estimates are invariant** — adding flu and RSV does not change COVID values. Flu and RSV are fitted as additive pathogens with their own seasonal envelopes and independent random seeds.

The dashboard payload includes per-pathogen fields (`covid_incidence`, `flu_incidence`, `rsv_incidence` and corresponding prevalence fields) alongside combined totals. All values are expressed as **per-capita percentages** (% of state/county population).

## 50-state simulation with county data

The demo simulates realistic data for all 50 states + DC:
- State populations use approximate 2024 Census estimates
- Incidence correlates by Census region (Northeast, Midwest, South, West)
- Each state has 3–6 named counties with population-proportional shares (234 unique counties total, ~2,340 county-level records)
- County incidence tracks the parent state's trend with county-specific noise
- Three states (NY, GA, MN) use the ED fraction fallback path to exercise that code

### Dashboard features
- **Choropleth map**: all 50 states + DC colored by estimated prevalence
- **Pathogen toggle**: switch between Combined / COVID / Flu / RSV views
- **State detail panel**: click any state to see per-pathogen trend charts and county-level breakdown table
- **Instant load**: pre-computed snapshot embedded as inline JS — no API calls, no server, no CORS issues

## CDC-style ingestion path
The clean rebuild includes a disciplined ingestion boundary that maps CDC-style surveillance tables into the estimator panel without changing the latent-incidence model contract.

Accepted hospital columns include variants such as:
- `state`, `jurisdiction`
- `week`, `week_ending`, `week_end`
- `hospital_admissions`, `hospitalizations`
- `population` (or provide a separate population table)

Accepted ED columns include either:
- counts: `ed_visits_total` / `ed_visits_pathogen` (or aliases such as `ed_total` / `ed_pathogen`)
- fraction fallback: `ed_fraction` (or aliases such as `ed_pct` / `ed_percent`)

Example run:
```bash
python -m health_dashboard.cli.ingest_and_fit \
  --hospital data/examples_raw/hospital_example.csv \
  --ed data/examples_raw/ed_example.csv \
  --config configs/flu.yaml \
  --outdir artifacts/example_run
```

This writes:
- `panel.csv`
- `fit.csv`
- `diagnostics.csv`
- `dashboard_payload.json`
- `ingestion_summary.json`

## Safety rules
- Do not reintroduce prevalence-as-latent fitting.
- Do not infer prevalence from ED fractions by deterministic inversion.
- Do not collapse hospital observations to same-week prevalence × severity.
- Do not use the ED fraction fallback when ED counts are present.
- Do not use the ED fraction fallback when the fraction column exists but is fully missing.


## Public CDC source registry and fetch helpers
The repo includes a source registry for public CDC/Data.CDC.gov respiratory-surveillance feeds plus a fetch CLI that can pull raw CSVs on a machine with internet access, while leaving the latent-incidence estimator unchanged.

Built-in registry keys currently include:
- `nssp_ed_trajectories` → dataset id `rdmq-nq56`
- `nssp_ed_respiratory_daily` → dataset id `vjzj-u7u8`
- `ari_activity_state` → dataset id `f3zz-zga5`
- `resp_lens` → dataset id `ch5i-63ve`
- `nhsn_hospital_respiratory` → documented as a hospital source, but in this repo treated as a local CSV/API export that you map into the clean hospital schema

List the registry:
```bash
python -m health_dashboard.cli.fetch_cdc_sources --list
```

Fetch a public ED feed locally:
```bash
python -m health_dashboard.cli.fetch_cdc_sources \
  --source nssp_ed_trajectories \
  --pathogen Influenza \
  --out data/raw/nssp_ed_trajectories_influenza.csv
```

Then feed the resulting CSV into the clean ingestion/fitting path together with your hospital table:
```bash
python -m health_dashboard.cli.ingest_and_fit \
  --hospital data/raw/nhsn_weekly_export.csv \
  --ed data/raw/nssp_ed_trajectories_influenza.csv \
  --config configs/flu.yaml \
  --outdir artifacts/flu_run
```

This is intentionally conservative: public CDC feeds are fetched as raw donor tables, then normalized into the existing clean panel schema. The estimator still refuses the old prevalence-inversion shortcut.


## Pathogen-specific live adapters
The repo includes pathogen-aware adapters that sit between live/public CDC donor feeds and the normalized panel schema.

Supported adapter flow:
- ED trajectories (`rdmq-nq56`) → weekly `ed_fraction`
- NSSP ED respiratory daily (`vjzj-u7u8`) → weekly ED counts when available, otherwise weekly fraction fallback
- Weekly NHSN HRD metrics by jurisdiction (`ua7e-t2fy`) → weekly `hospital_admissions` for COVID, influenza/flu, or RSV

End-to-end example on a live machine:
```bash
python -m health_dashboard.cli.fetch_and_build_pathogen_panel \
  --ed-source nssp_ed_trajectories \
  --hospital-source nhsn_hrd_metrics_by_jurisdiction \
  --pathogen flu \
  --population data/state_population.csv \
  --config configs/flu.yaml \
  --outdir artifacts/flu_live
```

This writes raw donor tables under `artifacts/flu_live/raw/`, adapts them into the clean panel, fits the latent-incidence model, and exports the dashboard payload.

The admissions side is aligned with CDC/NHSN's weekly hospital respiratory reporting framework, while the ED side is aligned with CDC's public NSSP respiratory donor tables.
