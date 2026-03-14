from __future__ import annotations

import pandas as pd

from health_dashboard.data.pathogen_adapters import (
    adapt_nhsn_hrd_metrics_by_jurisdiction,
    adapt_nssp_ed_respiratory_daily,
    adapt_nssp_ed_trajectories,
)


def test_adapt_nssp_ed_trajectories_percentage_to_fraction() -> None:
    df = pd.DataFrame({
        'Jurisdiction': ['CA', 'CA', 'NV'],
        'Week_Ending': ['2026-01-10', '2026-01-10', '2026-01-10'],
        'Pathogen': ['Influenza', 'Influenza', 'Influenza'],
        'Data_Value': [3.5, 4.5, 2.0],
    })
    result = adapt_nssp_ed_trajectories(df, pathogen='Influenza')
    ca = result.frame.loc[result.frame['state'] == 'CA', 'ed_fraction'].iloc[0]
    assert abs(ca - 0.04) < 1e-9
    assert result.metadata['uses_fraction'] is True


def test_adapt_nssp_ed_respiratory_daily_aggregates_counts_to_week() -> None:
    df = pd.DataFrame({
        'state': ['CA', 'CA'],
        'date': ['2026-01-05', '2026-01-06'],
        'pathogen': ['RSV', 'RSV'],
        'total_visits': [100, 120],
        'pathogen_visits': [5, 6],
    })
    result = adapt_nssp_ed_respiratory_daily(df, pathogen='RSV')
    row = result.frame.iloc[0]
    assert row['ed_visits_total'] == 220
    assert row['ed_visits_pathogen'] == 11
    assert result.metadata['uses_counts'] is True


def test_adapt_nhsn_hrd_metrics_by_jurisdiction_picks_pathogen_column() -> None:
    df = pd.DataFrame({
        'jurisdiction': ['CA', 'CA'],
        'weekendingdate': ['2026-01-10', '2026-01-10'],
        'totalconfflunewadm': [10, 2],
        'totalconfrsvnewadm': [1, 1],
    })
    result = adapt_nhsn_hrd_metrics_by_jurisdiction(df, pathogen='flu')
    row = result.frame.iloc[0]
    assert row['hospital_admissions'] == 12
