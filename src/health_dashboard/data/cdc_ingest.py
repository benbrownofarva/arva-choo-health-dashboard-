from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

from .build_panel import build_panel

STATE_ALIASES = {
    "jurisdiction": "state",
    "region": "state",
    "area": "state",
    "week_ending": "week",
    "week_end": "week",
    "date": "week",
    "weekend": "week",
    "end_date": "week",
    "hospitalizations": "hospital_admissions",
    "hospital_admits": "hospital_admissions",
    "weekly_hospital_admissions": "hospital_admissions",
    "hosp_admissions": "hospital_admissions",
    "population_total": "population",
    "state_population": "population",
    "ed_total": "ed_visits_total",
    "all_ed_visits": "ed_visits_total",
    "ed_pathogen": "ed_visits_pathogen",
    "pathogen_ed_visits": "ed_visits_pathogen",
    "ed_percent": "ed_fraction",
    "ed_pct": "ed_fraction",
    "pathogen_ed_fraction": "ed_fraction",
}


@dataclass(frozen=True)
class IngestionSummary:
    rows_input_hospital: int
    rows_input_ed: int
    rows_output_panel: int
    states: tuple[str, ...]
    week_min: str
    week_max: str
    used_ed_counts: bool
    used_ed_fraction: bool


def _read_table(obj: str | Path | pd.DataFrame) -> pd.DataFrame:
    if isinstance(obj, pd.DataFrame):
        return obj.copy()
    path = Path(obj)
    if path.suffix.lower() in {".csv", ".txt"}:
        return pd.read_csv(path)
    if path.suffix.lower() in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    raise ValueError(f"Unsupported input format for {path}")


def _normalize_columns(df: pd.DataFrame, explicit_map: dict[str, str] | None = None) -> pd.DataFrame:
    mapping: dict[str, str] = {}
    for col in df.columns:
        key = str(col).strip()
        norm = key.lower().replace(" ", "_")
        mapping[col] = STATE_ALIASES.get(norm, norm)
    if explicit_map:
        mapping.update(explicit_map)
    out = df.rename(columns=mapping).copy()
    return out


def _ensure_required(df: pd.DataFrame, required: Iterable[str], label: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{label} input missing required columns: {missing}")


def _normalize_state_values(s: pd.Series) -> pd.Series:
    out = s.astype(str).str.strip().str.upper()
    out = out.replace({"UNITED STATES": "US", "USA": "US"})
    return out


def _normalize_week_values(s: pd.Series) -> pd.Series:
    dt = pd.to_datetime(s, errors="coerce")
    if dt.isna().any():
        raise ValueError("week column contains unparsable values")
    return dt.dt.to_period("W-SUN").dt.end_time.dt.normalize()


def _coalesce_population(
    hospital_df: pd.DataFrame,
    population_df: pd.DataFrame | None,
) -> pd.DataFrame:
    out = hospital_df.copy()
    if "population" in out.columns and out["population"].notna().any():
        out["population"] = pd.to_numeric(out["population"], errors="coerce")
    if population_df is None:
        if "population" not in out.columns or out["population"].isna().any():
            raise ValueError("population values are required either in hospital input or population table")
        return out

    pop = _normalize_columns(population_df)
    _ensure_required(pop, ["state", "population"], "population")
    pop["state"] = _normalize_state_values(pop["state"])
    pop["population"] = pd.to_numeric(pop["population"], errors="raise")
    pop = pop[["state", "population"]].drop_duplicates(subset=["state"], keep="last")

    if "population" not in out.columns:
        out["population"] = pd.NA
    out = out.drop(columns=["population"]).merge(pop, on="state", how="left")
    if out["population"].isna().any():
        missing_states = sorted(out.loc[out["population"].isna(), "state"].unique().tolist())
        raise ValueError(f"population missing for states: {missing_states}")
    return out


def build_cdc_surveillance_panel(
    hospital_input: str | Path | pd.DataFrame,
    ed_input: str | Path | pd.DataFrame | None = None,
    population_input: str | Path | pd.DataFrame | None = None,
    hospital_column_map: dict[str, str] | None = None,
    ed_column_map: dict[str, str] | None = None,
    drop_us_aggregate: bool = True,
) -> tuple[pd.DataFrame, IngestionSummary]:
    hospital = _normalize_columns(_read_table(hospital_input), hospital_column_map)
    _ensure_required(hospital, ["state", "week", "hospital_admissions"], "hospital")
    hospital["state"] = _normalize_state_values(hospital["state"])
    hospital["week"] = _normalize_week_values(hospital["week"])
    hospital["hospital_admissions"] = pd.to_numeric(hospital["hospital_admissions"], errors="raise")

    population_df = _read_table(population_input) if population_input is not None else None
    hospital = _coalesce_population(hospital, population_df)

    hospital = (
        hospital[["state", "week", "population", "hospital_admissions"]]
        .groupby(["state", "week"], as_index=False)
        .agg({"population": "max", "hospital_admissions": "sum"})
    )

    ed_rows = 0
    if ed_input is not None:
        ed = _normalize_columns(_read_table(ed_input), ed_column_map)
        _ensure_required(ed, ["state", "week"], "ed")
        ed["state"] = _normalize_state_values(ed["state"])
        ed["week"] = _normalize_week_values(ed["week"])
        ed_rows = len(ed)

        keep = ["state", "week"]
        aggregations: dict[str, str] = {}
        if {"ed_visits_total", "ed_visits_pathogen"}.issubset(ed.columns):
            ed["ed_visits_total"] = pd.to_numeric(ed["ed_visits_total"], errors="coerce")
            ed["ed_visits_pathogen"] = pd.to_numeric(ed["ed_visits_pathogen"], errors="coerce")
            keep += ["ed_visits_total", "ed_visits_pathogen"]
            aggregations["ed_visits_total"] = "sum"
            aggregations["ed_visits_pathogen"] = "sum"
        if "ed_fraction" in ed.columns:
            ed["ed_fraction"] = pd.to_numeric(ed["ed_fraction"], errors="coerce")
            keep.append("ed_fraction")
            aggregations["ed_fraction"] = "mean"
        if not aggregations:
            raise ValueError("ed input must provide counts or ed_fraction")
        ed = ed[keep].groupby(["state", "week"], as_index=False).agg(aggregations)
        merged = hospital.merge(ed, on=["state", "week"], how="left")
    else:
        merged = hospital.copy()

    if drop_us_aggregate:
        merged = merged.loc[merged["state"] != "US"].copy()

    panel = build_panel(merged)
    summary = IngestionSummary(
        rows_input_hospital=len(hospital),
        rows_input_ed=ed_rows,
        rows_output_panel=len(panel),
        states=tuple(sorted(panel["state"].astype(str).unique().tolist())),
        week_min=str(panel["week"].min().date()),
        week_max=str(panel["week"].max().date()),
        used_ed_counts=bool((panel["ed_data_source"] == "counts").any()),
        used_ed_fraction=bool((panel["ed_data_source"] == "fraction").any()),
    )
    return panel, summary
