from __future__ import annotations

import argparse
import json
from pathlib import Path

from health_dashboard.data.cdc_fetch import build_socrata_fetch_spec, fetch_socrata_csv
from health_dashboard.data.cdc_ingest import build_cdc_surveillance_panel
from health_dashboard.data.pathogen_adapters import (
    adapt_nhsn_hrd_metrics_by_jurisdiction,
    adapt_nssp_ed_respiratory_daily,
    adapt_nssp_ed_trajectories,
)
from health_dashboard.inference.fit import fit_panel, load_config
from health_dashboard.outputs.export_dashboard_json import write_dashboard_payload


def main() -> None:
    parser = argparse.ArgumentParser(description='Fetch/adapt pathogen-specific CDC feeds and fit the clean dashboard model')
    parser.add_argument('--ed-source', choices=['nssp_ed_trajectories', 'nssp_ed_respiratory_daily'], required=True)
    parser.add_argument('--hospital-source', choices=['nhsn_hrd_metrics_by_jurisdiction', 'local_csv'], required=True)
    parser.add_argument('--pathogen', required=True, help='covid, influenza/flu, or rsv')
    parser.add_argument('--config', required=True)
    parser.add_argument('--population', required=True, help='CSV/parquet with state,population')
    parser.add_argument('--outdir', default='artifacts/live_run')
    parser.add_argument('--hospital-input', help='Required when --hospital-source local_csv')
    parser.add_argument('--ed-input', help='Optional local donor CSV instead of live fetch')
    args = parser.parse_args()

    outdir = Path(args.outdir)
    rawdir = outdir / 'raw'
    rawdir.mkdir(parents=True, exist_ok=True)

    if args.ed_input:
        import pandas as pd
        ed_raw = pd.read_csv(args.ed_input)
    else:
        ed_spec = build_socrata_fetch_spec(args.ed_source, pathogen=args.pathogen)
        ed_raw = fetch_socrata_csv(ed_spec, output_path=rawdir / f'{args.ed_source}_{args.pathogen}.csv')

    if args.ed_source == 'nssp_ed_trajectories':
        ed_result = adapt_nssp_ed_trajectories(ed_raw, pathogen=args.pathogen)
    else:
        ed_result = adapt_nssp_ed_respiratory_daily(ed_raw, pathogen=args.pathogen)

    if args.hospital_source == 'nhsn_hrd_metrics_by_jurisdiction':
        hosp_spec = build_socrata_fetch_spec('nhsn_hrd_metrics_by_jurisdiction')
        hosp_raw = fetch_socrata_csv(hosp_spec, output_path=rawdir / f'nhsn_hrd_metrics_by_jurisdiction_{args.pathogen}.csv')
        hosp_result = adapt_nhsn_hrd_metrics_by_jurisdiction(hosp_raw, pathogen=args.pathogen)
    else:
        if not args.hospital_input:
            raise SystemExit('--hospital-input is required when --hospital-source local_csv')
        import pandas as pd
        hosp_raw = pd.read_csv(args.hospital_input)
        hosp_result = adapt_nhsn_hrd_metrics_by_jurisdiction(hosp_raw, pathogen=args.pathogen)

    panel, summary = build_cdc_surveillance_panel(
        hospital_input=hosp_result.frame,
        ed_input=ed_result.frame,
        population_input=args.population,
    )
    config = load_config(args.config)
    fit_df, model = fit_panel(panel, config)

    outdir.mkdir(parents=True, exist_ok=True)
    panel.to_csv(outdir / 'panel.csv', index=False)
    fit_df.to_csv(outdir / 'fit.csv', index=False)
    model.diagnostics_frame().to_csv(outdir / 'diagnostics.csv', index=False)
    write_dashboard_payload(fit_df, outdir / 'dashboard_payload.json')
    with (outdir / 'adapter_summary.json').open('w', encoding='utf-8') as f:
        json.dump({
            'ed_adapter': ed_result.metadata,
            'hospital_adapter': hosp_result.metadata,
            'ingestion_summary': summary.__dict__,
        }, f, indent=2, default=str)
    print(f'Wrote artifacts to {outdir}')


if __name__ == '__main__':
    main()
