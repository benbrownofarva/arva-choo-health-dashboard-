from __future__ import annotations

import pandas as pd

from health_dashboard.data.cdc_ingest import build_cdc_surveillance_panel
from health_dashboard.data.pathogen_adapters import (
    adapt_nhsn_hrd_metrics_by_jurisdiction,
    adapt_nssp_ed_trajectories,
)


def test_pathogen_adapters_flow_into_clean_panel() -> None:
    hosp_raw = pd.DataFrame({
        'jurisdiction': ['CA'],
        'weekendingdate': ['2026-01-10'],
        'totalconfflunewadm': [12],
    })
    ed_raw = pd.DataFrame({
        'jurisdiction': ['CA'],
        'week_ending': ['2026-01-10'],
        'pathogen': ['Influenza'],
        'data_value': [3.0],
    })
    pop = pd.DataFrame({'state': ['CA'], 'population': [39000000]})

    hosp = adapt_nhsn_hrd_metrics_by_jurisdiction(hosp_raw, pathogen='influenza').frame
    ed = adapt_nssp_ed_trajectories(ed_raw, pathogen='Influenza').frame
    panel, summary = build_cdc_surveillance_panel(hospital_input=hosp, ed_input=ed, population_input=pop)

    assert len(panel) == 1
    assert panel.iloc[0]['ed_data_source'] == 'fraction'
    assert summary.used_ed_fraction is True
