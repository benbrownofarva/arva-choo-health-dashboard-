import pandas as pd
from health_dashboard.data.build_panel import build_panel


def test_build_panel_fraction_column():
    df = pd.DataFrame(
        {
            "state": ["CA"],
            "week": ["2025-01-05"],
            "population": [100],
            "hospital_admissions": [1],
            "ed_fraction": [0.05],
        }
    )
    out = build_panel(df)
    assert float(out.loc[0, "ed_fraction_observed"]) == 0.05
    assert out.loc[0, "ed_data_source"] == "fraction"


def test_counts_override_fraction_when_both_present():
    df = pd.DataFrame(
        {
            "state": ["CA"],
            "week": ["2025-01-05"],
            "population": [100],
            "hospital_admissions": [1],
            "ed_visits_total": [1000],
            "ed_visits_pathogen": [10],
            "ed_fraction": [0.4],
        }
    )
    out = build_panel(df)
    assert abs(float(out.loc[0, "ed_fraction_observed"]) - 0.01) < 1e-12
    assert out.loc[0, "ed_data_source"] == "counts"
