from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from health_dashboard.inference.fit import fit_panel
from health_dashboard.inference.simulate import simulate_panel
from health_dashboard.outputs.export_dashboard_json import write_dashboard_payload


# Pathogen-specific seasonal profiles (relative weight by week index 0–9)
# COVID uses the original demo parameters (share=1.0, seed=7, flat seasonal)
# so that its estimates are unchanged from the single-pathogen run.
# Flu and RSV are additive pathogens on top of the COVID baseline.
PATHOGEN_PROFILES = {
    "covid": {
        "base_share": 1.0,    # unchanged from original single-pathogen demo
        "seasonal": None,     # flat — no seasonal modulation
        "seed_offset": 0,     # seed=7, same as original
    },
    "flu": {
        "base_share": 0.6,    # flu ILI above COVID, peaks early winter
        "seasonal": np.array([1.0, 1.1, 1.2, 1.1, 1.0, 0.9, 0.8, 0.7, 0.6, 0.5]),
        "seed_offset": 100,
    },
    "rsv": {
        "base_share": 0.2,    # smaller RSV burden
        "seasonal": np.array([1.2, 1.1, 1.0, 0.9, 0.7, 0.6, 0.5, 0.4, 0.4, 0.3]),
        "seed_offset": 200,
    },
}


def main() -> None:
    out_path = Path(__file__).resolve().parents[3] / "dashboard" / "static" / "data" / "dashboard_payload.json"

    pathogen_fits = {}

    for pathogen, profile in PATHOGEN_PROFILES.items():
        print(f"Simulating and fitting {pathogen}...")
        df = simulate_panel(
            include_fraction_only_state=True,
            include_counties=True,
            seed=7 + profile["seed_offset"],
            pathogen_share=profile["base_share"],
            seasonal_weights=profile["seasonal"],
        )

        # Split state vs county
        has_county = df["county"].notna() if "county" in df.columns else pd.Series(False, index=df.index)
        state_df = df[~has_county].drop(columns=["county"], errors="ignore")
        county_df = df[has_county].copy() if has_county.any() else pd.DataFrame()

        # Fit state-level
        fit, model = fit_panel(state_df)

        # Fit county-level
        county_fits = []
        if len(county_df) > 0:
            for (state, county), cdf in county_df.groupby(["state", "county"], sort=False):
                cdf_input = cdf.drop(columns=["county"])
                try:
                    cfit, _ = fit_panel(cdf_input)
                    cfit["county"] = county
                    county_fits.append(cfit)
                except Exception:
                    pass

        if county_fits:
            all_fit = pd.concat([fit] + county_fits, ignore_index=True)
        else:
            all_fit = fit

        pathogen_fits[pathogen] = all_fit
        print(f"  {pathogen}: {fit['state'].nunique()} states, {sum(len(c) for c in county_fits)} county records")

    # Merge pathogen fits into multi-pathogen records
    merged = merge_pathogen_fits(pathogen_fits)
    write_dashboard_payload(merged, out_path)
    print(f"\nWrote {out_path}")
    state_count = merged[merged.get("county", pd.Series(dtype=str)).isna()]["state"].nunique() if "county" in merged.columns else merged["state"].nunique()
    print(f"Total records: {len(merged)}, States: {state_count}")


def merge_pathogen_fits(pathogen_fits: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Merge per-pathogen fit DataFrames into a single DataFrame with per-pathogen columns."""
    # Use covid as the base (it has state, week, county, population)
    base = pathogen_fits["covid"].copy()

    # Rename incidence/prevalence columns to covid-specific
    base.rename(columns={
        "incidence": "covid_incidence",
        "active_prevalence": "covid_prevalence",
        "incidence_lower": "covid_incidence_lower",
        "incidence_upper": "covid_incidence_upper",
        "prevalence_lower": "covid_prevalence_lower",
        "prevalence_upper": "covid_prevalence_upper",
    }, inplace=True)

    # Build join keys
    join_cols = ["state", "week"]
    if "county" in base.columns:
        join_cols.append("county")

    for pathogen in ["flu", "rsv"]:
        pdf = pathogen_fits[pathogen][join_cols + [
            "incidence", "active_prevalence",
            "incidence_lower", "incidence_upper",
            "prevalence_lower", "prevalence_upper",
        ]].copy()
        pdf.rename(columns={
            "incidence": f"{pathogen}_incidence",
            "active_prevalence": f"{pathogen}_prevalence",
            "incidence_lower": f"{pathogen}_incidence_lower",
            "incidence_upper": f"{pathogen}_incidence_upper",
            "prevalence_lower": f"{pathogen}_prevalence_lower",
            "prevalence_upper": f"{pathogen}_prevalence_upper",
        }, inplace=True)

        # Fill NaN county for join compatibility
        if "county" in join_cols:
            base["county"] = base["county"].fillna("__STATE__")
            pdf["county"] = pdf["county"].fillna("__STATE__")

        base = base.merge(pdf, on=join_cols, how="left")

        if "county" in join_cols:
            base["county"] = base["county"].replace("__STATE__", pd.NA)

    # Compute combined totals
    for suffix in ["incidence", "prevalence"]:
        base[suffix] = (
            base[f"covid_{suffix}"].fillna(0) +
            base[f"flu_{suffix}"].fillna(0) +
            base[f"rsv_{suffix}"].fillna(0)
        )
    base["incidence_lower"] = base["covid_incidence_lower"].fillna(0) + base["flu_incidence_lower"].fillna(0) + base["rsv_incidence_lower"].fillna(0)
    base["incidence_upper"] = base["covid_incidence_upper"].fillna(0) + base["flu_incidence_upper"].fillna(0) + base["rsv_incidence_upper"].fillna(0)
    base["prevalence_lower"] = base["covid_prevalence_lower"].fillna(0) + base["flu_prevalence_lower"].fillna(0) + base["rsv_prevalence_lower"].fillna(0)
    base["prevalence_upper"] = base["covid_prevalence_upper"].fillna(0) + base["flu_prevalence_upper"].fillna(0) + base["rsv_prevalence_upper"].fillna(0)

    # Rename active_prevalence alias
    base["active_prevalence"] = base["prevalence"]

    return base


if __name__ == "__main__":
    main()
