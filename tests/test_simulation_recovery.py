from health_dashboard.inference.simulate import simulate_panel
from health_dashboard.inference.fit import fit_panel


def test_simulation_runs():
    df = simulate_panel()
    fit, model = fit_panel(df)
    assert len(fit) == len(df)
    assert (fit["incidence"] > 0).all()
    diag = model.diagnostics_frame()
    assert {"state", "used_ed_counts", "used_ed_fraction"}.issubset(diag.columns)
