# Dashboard shell

This directory contains the browser-facing dashboard shell.

## Important boundary
The dashboard does **not** compute burden estimates. It only reads the pre-computed estimator output. No live API calls are required.

## How it loads data

The dashboard uses an **inline snapshot** strategy for instant loading:

1. `data/snapshot.js` — a `<script>` that sets `const DASHBOARD_SNAPSHOT = {...}` with the full payload. Loaded synchronously before `app.js`. Works from `file://` with no server, no CORS issues.
2. `data/geojson.js` — a `<script>` that sets `const US_STATES_GEOJSON = {...}` with the US state boundaries. Same inline strategy.
3. Fallback: if the inline variables are missing, `app.js` and `map-view.js` fall back to `fetch()` of the JSON files (requires HTTP server).

## Generating the snapshot

```bash
python -m health_dashboard.inference.run_demo
```

This writes both `dashboard_payload.json` and `snapshot.js` to `dashboard/static/data/`.

Then open `dashboard/static/index.html` directly in a browser.

## Dashboard payload schema (v0.4.2)

Each record in the `records` array represents one state (or county) for one week:

```json
{
  "schema_version": "0.4.2",
  "records": [
    {
      "state": "CA",
      "week": "2025-01-05 00:00:00",
      "population": 39030000,
      "covid_incidence": 0.0498,
      "flu_incidence": 0.0312,
      "rsv_incidence": 0.0105,
      "covid_prevalence": 0.0498,
      "flu_prevalence": 0.0312,
      "rsv_prevalence": 0.0105,
      "incidence": 0.0915,
      "active_prevalence": 0.0915,
      "incidence_interval": [0.0778, 0.1052],
      "active_prevalence_interval": [0.0778, 0.1052],
      "incidence_count": 3572.1,
      "prevalence_count": 3572.1,
      "ed_data_source": "counts",
      "quality_flag": "prototype_clean_rebuild"
    },
    {
      "state": "CA",
      "county": "Los Angeles",
      "week": "2025-01-05 00:00:00",
      "...": "same fields as above, at county level"
    }
  ]
}
```

### Field reference

| Field | Type | Description |
|-------|------|-------------|
| `state` | string | Two-letter state abbreviation |
| `county` | string (optional) | County name; absent for state-level records |
| `week` | string | Week-ending timestamp |
| `population` | integer | Population of the state or county |
| `covid_incidence` | float | COVID-19 weekly incidence (% of population) |
| `flu_incidence` | float | Influenza weekly incidence (% of population) |
| `rsv_incidence` | float | RSV weekly incidence (% of population) |
| `covid_prevalence` | float | COVID-19 active prevalence (% of population) |
| `flu_prevalence` | float | Influenza active prevalence (% of population) |
| `rsv_prevalence` | float | RSV active prevalence (% of population) |
| `incidence` | float | Combined incidence across all three pathogens (%) |
| `active_prevalence` | float | Combined active prevalence across all three pathogens (%) |
| `incidence_interval` | [float, float] | 85th-percentile interval for combined incidence |
| `active_prevalence_interval` | [float, float] | 85th-percentile interval for combined prevalence |
| `incidence_count` | float | Combined incidence as raw case count |
| `prevalence_count` | float | Combined prevalence as raw case count |
| `ed_data_source` | string | `"counts"`, `"fraction"`, or `"none"` |
| `quality_flag` | string | Data quality marker |

### State vs county records
- **State records** have no `county` field. There is one per state per week.
- **County records** include a `county` field. There are 3–6 per state per week (major counties only; an "Other" bucket aggregates remaining population).

### How the dashboard uses these fields
- **Map choropleth**: `covid_prevalence`, `flu_prevalence`, `rsv_prevalence`, or `active_prevalence` (combined), depending on the selected metric toggle.
- **Scorecard cards**: national average of per-pathogen prevalence across all states.
- **Trend charts**: per-pathogen incidence and prevalence over time for the selected state.
- **County table**: per-pathogen prevalence for the latest week, sorted by descending combined prevalence.
