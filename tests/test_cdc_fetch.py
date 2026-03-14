from health_dashboard.data.cdc_fetch import build_socrata_fetch_spec, source_inventory_frame
from health_dashboard.data.cdc_sources import get_cdc_source


def test_build_socrata_fetch_spec_uses_known_dataset_id_and_filters():
    spec = build_socrata_fetch_spec(
        "nssp_ed_trajectories",
        pathogen="Influenza",
        geography="California",
        limit=2500,
    )
    assert spec.csv_url.endswith("/resource/rdmq-nq56.csv")
    assert spec.query_params["$limit"] == "2500"
    assert "influenza" in spec.full_url.lower()
    assert "california" in spec.full_url.lower()


def test_source_inventory_contains_public_and_external_sources():
    inv = source_inventory_frame()
    assert {"nssp_ed_trajectories", "nhsn_hospital_respiratory"}.issubset(set(inv["key"]))
    nhsn_row = inv.loc[inv["key"] == "nhsn_hospital_respiratory"].iloc[0]
    assert nhsn_row["endpoint_kind"] == "external"


def test_known_source_urls_are_constructed_from_registry():
    source = get_cdc_source("ari_activity_state")
    assert source.api_views_url.endswith("/api/views/f3zz-zga5")
    assert source.csv_url.endswith("/resource/f3zz-zga5.csv")
