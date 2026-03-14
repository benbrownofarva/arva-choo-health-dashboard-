from health_dashboard.inference.simulate import simulate_panel
from health_dashboard.inference.fit import fit_panel


def test_fraction_fallback_works_only_where_needed():
    df = simulate_panel(states=("CA", "NY"), weeks=4, include_fraction_only_state=True)
    fit, model = fit_panel(df)
    diag = model.diagnostics_frame().set_index("state")
    assert bool(diag.loc["CA", "used_ed_counts"])
    assert not bool(diag.loc["CA", "used_ed_fraction"])
    assert bool(diag.loc["NY", "used_ed_fraction"])
    assert len(fit) == len(df)
