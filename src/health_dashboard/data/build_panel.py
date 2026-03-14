from __future__ import annotations

import pandas as pd

REQUIRED_COLUMNS = {"state", "week", "population", "hospital_admissions"}
OPTIONAL_ED_COUNT_COLUMNS = {"ed_visits_pathogen", "ed_visits_total"}


def _has_valid_count_data(df: pd.DataFrame) -> pd.Series:
    if not OPTIONAL_ED_COUNT_COLUMNS.issubset(df.columns):
        return pd.Series(False, index=df.index)
    total = pd.to_numeric(df["ed_visits_total"], errors="coerce")
    path = pd.to_numeric(df["ed_visits_pathogen"], errors="coerce")
    return total.notna() & path.notna() & (total >= 0) & (path >= 0) & (path <= total)


def _fraction_series(df: pd.DataFrame) -> pd.Series:
    if "ed_fraction" not in df.columns:
        return pd.Series(pd.NA, index=df.index, dtype="Float64")
    frac = pd.to_numeric(df["ed_fraction"], errors="coerce").clip(lower=0.0, upper=1.0)
    return frac.astype("Float64")


def build_panel(df: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    out = df.copy()
    out["week"] = pd.to_datetime(out["week"])
    out["population"] = pd.to_numeric(out["population"], errors="raise")
    out["hospital_admissions"] = pd.to_numeric(out["hospital_admissions"], errors="raise")
    out = out.sort_values(["state", "week"]).reset_index(drop=True)

    valid_counts = _has_valid_count_data(out)
    out["ed_data_source"] = "none"
    out.loc[valid_counts, "ed_data_source"] = "counts"

    if OPTIONAL_ED_COUNT_COLUMNS.issubset(out.columns):
        total = pd.to_numeric(out["ed_visits_total"], errors="coerce")
        path = pd.to_numeric(out["ed_visits_pathogen"], errors="coerce")
        obs = (path / total.where(total > 0)).astype("Float64")
    else:
        obs = pd.Series(pd.NA, index=out.index, dtype="Float64")

    fraction = _fraction_series(out)
    use_fraction = (~valid_counts) & fraction.notna()
    out.loc[use_fraction, "ed_data_source"] = "fraction"
    out["ed_fraction_observed"] = obs.where(valid_counts, fraction)

    return out
