from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd

from .cdc_ingest import _normalize_state_values, _normalize_week_values


@dataclass(frozen=True)
class AdapterResult:
    frame: pd.DataFrame
    metadata: dict[str, object]


def _rename_by_alias(df: pd.DataFrame, alias_map: dict[str, tuple[str, ...]]) -> pd.DataFrame:
    rename: dict[str, str] = {}
    normalized = {c: str(c).strip().lower().replace(" ", "_") for c in df.columns}
    for target, aliases in alias_map.items():
        for original, norm in normalized.items():
            if norm in aliases and original not in rename:
                rename[original] = target
                break
    return df.rename(columns=rename).copy()


def _require_columns(df: pd.DataFrame, required: Iterable[str], label: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{label} missing required columns: {missing}")


def _filter_pathogen(df: pd.DataFrame, pathogen: str | None) -> pd.DataFrame:
    if pathogen is None:
        return df.copy()
    normalized_pathogen = pathogen.strip().lower()
    for col in ("pathogen", "virus", "disease", "metric", "condition", "illness"):
        if col in df.columns:
            mask = df[col].astype(str).str.strip().str.lower() == normalized_pathogen
            filtered = df.loc[mask].copy()
            if not filtered.empty:
                return filtered
    raise ValueError(f"Could not filter to pathogen={pathogen!r}; no matching pathogen-like column/value found")


def adapt_nssp_ed_trajectories(df: pd.DataFrame, *, pathogen: str | None = None) -> AdapterResult:
    alias_map = {
        "state": ("state", "jurisdiction", "geography", "region"),
        "week": ("week_ending", "week_end", "week", "date", "weekendingdate"),
        "ed_fraction": (
            "ed_fraction",
            "percent",
            "pct",
            "percentage",
            "percent_of_visits",
            "percent_ed_visits",
            "percent_visits",
            "data_value",
            "value",
        ),
        "pathogen": ("pathogen", "virus", "disease", "metric", "condition", "illness"),
    }
    out = _rename_by_alias(df, alias_map)
    out = _filter_pathogen(out, pathogen)
    _require_columns(out, ["state", "week", "ed_fraction"], "NSSP trajectories adapter")
    out["state"] = _normalize_state_values(out["state"])
    out["week"] = _normalize_week_values(out["week"])
    out["ed_fraction"] = pd.to_numeric(out["ed_fraction"], errors="coerce")
    # Public trajectories are commonly percentages; if values exceed 1, interpret as percent.
    out["ed_fraction"] = out["ed_fraction"].where(out["ed_fraction"] <= 1.0, out["ed_fraction"] / 100.0)
    out = (
        out[["state", "week", "ed_fraction"]]
        .dropna(subset=["state", "week", "ed_fraction"])
        .groupby(["state", "week"], as_index=False)["ed_fraction"]
        .mean()
        .sort_values(["state", "week"])
        .reset_index(drop=True)
    )
    return AdapterResult(
        frame=out,
        metadata={"source_adapter": "nssp_ed_trajectories", "rows": len(out), "uses_counts": False, "uses_fraction": True},
    )


def adapt_nssp_ed_respiratory_daily(df: pd.DataFrame, *, pathogen: str | None = None) -> AdapterResult:
    alias_map = {
        "state": ("state", "jurisdiction", "geography", "region"),
        "date": ("date", "week_end", "week_ending", "day"),
        "ed_visits_total": (
            "ed_visits_total",
            "total_visits",
            "total_ed_visits",
            "all_ed_visits",
            "num_ed_visits",
        ),
        "ed_visits_pathogen": (
            "ed_visits_pathogen",
            "pathogen_visits",
            "disease_visits",
            "respiratory_visits",
            "num_pathogen_visits",
            "visits",
            "count",
        ),
        "ed_fraction": ("ed_fraction", "percent", "pct", "percentage", "data_value", "value"),
        "pathogen": ("pathogen", "virus", "disease", "metric", "condition", "illness"),
    }
    out = _rename_by_alias(df, alias_map)
    out = _filter_pathogen(out, pathogen)
    _require_columns(out, ["state", "date"], "NSSP daily adapter")
    out["state"] = _normalize_state_values(out["state"])
    out["week"] = _normalize_week_values(out["date"])

    has_counts = {"ed_visits_total", "ed_visits_pathogen"}.issubset(out.columns)
    if has_counts:
        out["ed_visits_total"] = pd.to_numeric(out["ed_visits_total"], errors="coerce")
        out["ed_visits_pathogen"] = pd.to_numeric(out["ed_visits_pathogen"], errors="coerce")
        weekly = (
            out[["state", "week", "ed_visits_total", "ed_visits_pathogen"]]
            .dropna(subset=["ed_visits_total", "ed_visits_pathogen"])
            .groupby(["state", "week"], as_index=False)
            .sum()
            .sort_values(["state", "week"])
            .reset_index(drop=True)
        )
        return AdapterResult(
            frame=weekly,
            metadata={"source_adapter": "nssp_ed_respiratory_daily", "rows": len(weekly), "uses_counts": True, "uses_fraction": False},
        )

    if "ed_fraction" not in out.columns:
        raise ValueError("NSSP daily adapter needs either count columns or an ed_fraction/value column")
    out["ed_fraction"] = pd.to_numeric(out["ed_fraction"], errors="coerce")
    out["ed_fraction"] = out["ed_fraction"].where(out["ed_fraction"] <= 1.0, out["ed_fraction"] / 100.0)
    weekly = (
        out[["state", "week", "ed_fraction"]]
        .dropna(subset=["ed_fraction"])
        .groupby(["state", "week"], as_index=False)["ed_fraction"]
        .mean()
        .sort_values(["state", "week"])
        .reset_index(drop=True)
    )
    return AdapterResult(
        frame=weekly,
        metadata={"source_adapter": "nssp_ed_respiratory_daily", "rows": len(weekly), "uses_counts": False, "uses_fraction": True},
    )


def adapt_nhsn_hrd_metrics_by_jurisdiction(df: pd.DataFrame, *, pathogen: str) -> AdapterResult:
    pathogen_key = pathogen.strip().lower()
    admission_aliases = {
        "covid": ("totalconfnewadm", "totalconfc19newadm", "totalconfcovidnewadm", "covid_new_admissions"),
        "influenza": ("totalconfflunewadm", "influenza_new_admissions", "flu_new_admissions"),
        "flu": ("totalconfflunewadm", "influenza_new_admissions", "flu_new_admissions"),
        "rsv": ("totalconfrsvnewadm", "rsv_new_admissions"),
    }
    if pathogen_key not in admission_aliases:
        raise ValueError("pathogen must be one of: covid, influenza, flu, rsv")

    normalized = {c: str(c).strip().lower().replace(" ", "_") for c in df.columns}
    rename: dict[str, str] = {}
    for original, norm in normalized.items():
        if norm in {"jurisdiction", "state", "region", "geography"}:
            rename[original] = "state"
        elif norm in {"weekendingdate", "week_ending", "week_end", "date", "end_date"}:
            rename[original] = "week"
        elif norm in admission_aliases[pathogen_key]:
            rename[original] = "hospital_admissions"
    out = df.rename(columns=rename).copy()
    _require_columns(out, ["state", "week", "hospital_admissions"], "NHSN HRD metrics adapter")
    out["state"] = _normalize_state_values(out["state"])
    out["week"] = _normalize_week_values(out["week"])
    out["hospital_admissions"] = pd.to_numeric(out["hospital_admissions"], errors="coerce")
    out = (
        out[["state", "week", "hospital_admissions"]]
        .dropna(subset=["hospital_admissions"])
        .groupby(["state", "week"], as_index=False)["hospital_admissions"]
        .sum()
        .sort_values(["state", "week"])
        .reset_index(drop=True)
    )
    return AdapterResult(
        frame=out,
        metadata={"source_adapter": "nhsn_hrd_metrics_by_jurisdiction", "rows": len(out), "pathogen": pathogen_key},
    )
