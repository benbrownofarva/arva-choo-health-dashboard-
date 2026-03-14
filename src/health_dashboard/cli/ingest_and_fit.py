from __future__ import annotations

import argparse
import json
from pathlib import Path

from health_dashboard.data.cdc_ingest import build_cdc_surveillance_panel
from health_dashboard.inference.fit import fit_panel, load_config
from health_dashboard.outputs.export_dashboard_json import write_dashboard_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest CDC-style surveillance tables and fit the clean dashboard model")
    parser.add_argument("--hospital", required=True, help="CSV or parquet with hospital admissions")
    parser.add_argument("--ed", help="CSV or parquet with ED counts or ED fraction")
    parser.add_argument("--population", help="Optional CSV/parquet with state populations")
    parser.add_argument("--config", required=True, help="YAML config path")
    parser.add_argument("--outdir", default="artifacts/run", help="Directory for fit outputs")
    args = parser.parse_args()

    panel, summary = build_cdc_surveillance_panel(
        hospital_input=args.hospital,
        ed_input=args.ed,
        population_input=args.population,
    )
    config = load_config(args.config)
    fit_df, model = fit_panel(panel, config)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    panel.to_csv(outdir / "panel.csv", index=False)
    fit_df.to_csv(outdir / "fit.csv", index=False)
    model.diagnostics_frame().to_csv(outdir / "diagnostics.csv", index=False)
    write_dashboard_payload(fit_df, outdir / "dashboard_payload.json")
    with (outdir / "ingestion_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary.__dict__, f, indent=2)
    print(f"Wrote artifacts to {outdir}")


if __name__ == "__main__":
    main()
