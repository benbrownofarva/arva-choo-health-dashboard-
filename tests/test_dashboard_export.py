from health_dashboard.inference.simulate import simulate_panel
from health_dashboard.inference.fit import fit_panel
from health_dashboard.outputs.export_dashboard_json import to_dashboard_payload


def test_dashboard_payload_has_records():
    df = simulate_panel(states=("CA",), weeks=3)
    fit, _ = fit_panel(df)
    payload = to_dashboard_payload(fit)
    assert "records" in payload
    assert len(payload["records"]) == 3
