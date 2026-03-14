# Dashboard payload schema

See `dashboard/README.md` for the full field reference.

## v0.4.2 example record (state-level, multi-pathogen)

```json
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
}
```

## v0.4.2 example record (county-level)

```json
{
  "state": "CA",
  "county": "Los Angeles",
  "week": "2025-01-05 00:00:00",
  "population": 9757500,
  "covid_incidence": 0.0523,
  "flu_incidence": 0.0298,
  "rsv_incidence": 0.0112,
  "covid_prevalence": 0.0523,
  "flu_prevalence": 0.0298,
  "rsv_prevalence": 0.0112,
  "incidence": 0.0933,
  "active_prevalence": 0.0933,
  "incidence_interval": [0.0793, 0.1073],
  "active_prevalence_interval": [0.0793, 0.1073],
  "incidence_count": 510.2,
  "prevalence_count": 510.2,
  "ed_data_source": "counts",
  "quality_flag": "prototype_clean_rebuild"
}
```

## Key design notes

- All incidence and prevalence values are **per-capita percentages** (% of population), not raw counts.
- Raw counts are available in `incidence_count` and `prevalence_count` for display contexts that need absolute numbers.
- County records include a `county` field; state-level records do not.
- The `ed_data_source` field indicates whether the ED likelihood used binomial counts (`"counts"`), fractional fallback (`"fraction"`), or was unavailable (`"none"`).
- Per-pathogen fields (`covid_*`, `flu_*`, `rsv_*`) are present in multi-pathogen payloads. Single-pathogen legacy payloads omit them and only include the combined `incidence`/`active_prevalence` fields.
