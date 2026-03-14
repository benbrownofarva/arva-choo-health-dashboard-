import pandas as pd

from health_dashboard.data.cdc_ingest import build_cdc_surveillance_panel


def test_cdc_ingest_with_counts_and_population_table():
    hospital = pd.DataFrame(
        {
            "jurisdiction": ["CA", "CA", "NY", "NY"],
            "week_ending": ["2025-01-05", "2025-01-12", "2025-01-05", "2025-01-12"],
            "hospitalizations": [100, 110, 80, 90],
        }
    )
    ed = pd.DataFrame(
        {
            "jurisdiction": ["CA", "CA", "NY", "NY"],
            "week_ending": ["2025-01-05", "2025-01-12", "2025-01-05", "2025-01-12"],
            "ed_total": [1000, 1200, 900, 1000],
            "ed_pathogen": [20, 24, 18, 20],
        }
    )
    population = pd.DataFrame({"state": ["CA", "NY"], "population": [39_500_000, 19_500_000]})

    panel, summary = build_cdc_surveillance_panel(hospital, ed, population)

    assert len(panel) == 4
    assert set(panel["ed_data_source"]) == {"counts"}
    assert summary.used_ed_counts
    assert not summary.used_ed_fraction


def test_cdc_ingest_fraction_fallback_when_counts_absent():
    hospital = pd.DataFrame(
        {
            "state": ["CA", "CA"],
            "week": ["2025-01-05", "2025-01-12"],
            "population": [39_500_000, 39_500_000],
            "hospital_admissions": [100, 110],
        }
    )
    ed = pd.DataFrame(
        {
            "state": ["CA", "CA"],
            "week": ["2025-01-05", "2025-01-12"],
            "ed_fraction": [0.02, 0.03],
        }
    )

    panel, summary = build_cdc_surveillance_panel(hospital, ed)

    assert len(panel) == 2
    assert set(panel["ed_data_source"]) == {"fraction"}
    assert not summary.used_ed_counts
    assert summary.used_ed_fraction


def test_cdc_ingest_drops_us_aggregate_by_default():
    hospital = pd.DataFrame(
        {
            "state": ["US", "CA"],
            "week": ["2025-01-05", "2025-01-05"],
            "population": [330_000_000, 39_500_000],
            "hospital_admissions": [500, 100],
        }
    )

    panel, summary = build_cdc_surveillance_panel(hospital)

    assert list(panel["state"]) == ["CA"]
    assert summary.states == ("CA",)
