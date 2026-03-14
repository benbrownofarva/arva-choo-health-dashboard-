import pandas as pd

from health_dashboard.data.build_panel import build_panel
from health_dashboard.inference.fit import fit_panel


def test_missing_fraction_column_does_not_activate_fraction_path():
    df = pd.DataFrame(
        {
            "state": ["CA", "CA"],
            "week": ["2025-01-05", "2025-01-12"],
            "population": [1000, 1000],
            "hospital_admissions": [1, 2],
        }
    )
    panel = build_panel(df)
    assert (panel["ed_data_source"] == "none").all()
    fit, model = fit_panel(df)
    diag = model.diagnostics_frame().iloc[0]
    assert not bool(diag["used_ed_counts"])
    assert not bool(diag["used_ed_fraction"])
    assert len(fit) == 2
