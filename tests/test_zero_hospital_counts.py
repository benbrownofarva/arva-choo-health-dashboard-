import pandas as pd
from health_dashboard.inference.fit import fit_panel


def test_zero_hospital_counts_are_allowed():
    df = pd.DataFrame(
        {
            "state": ["CA", "CA", "CA"],
            "week": ["2025-01-05", "2025-01-12", "2025-01-19"],
            "population": [1000000, 1000000, 1000000],
            "hospital_admissions": [0, 1, 0],
            "ed_fraction": [0.01, 0.02, 0.01],
        }
    )
    fit, _ = fit_panel(df)
    assert len(fit) == 3
