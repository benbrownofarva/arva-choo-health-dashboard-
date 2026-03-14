from __future__ import annotations

import argparse
from pathlib import Path

from health_dashboard.data.cdc_fetch import build_socrata_fetch_spec, fetch_socrata_csv, source_inventory_frame
from health_dashboard.data.cdc_sources import get_cdc_source


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch public CDC/Data.CDC.gov source tables into local CSV files")
    parser.add_argument("--source", help="Registry key, e.g. nssp_ed_trajectories")
    parser.add_argument("--pathogen", help="Optional pathogen filter for Socrata sources")
    parser.add_argument("--geography", help="Optional geography filter for Socrata sources")
    parser.add_argument("--limit", type=int, help="Optional Socrata row limit")
    parser.add_argument("--where", help="Optional raw Socrata $where clause")
    parser.add_argument("--select", help="Optional raw Socrata $select clause")
    parser.add_argument("--order-by", help="Optional raw Socrata $order clause")
    parser.add_argument("--out", help="Output CSV path")
    parser.add_argument("--list", action="store_true", help="List the built-in CDC source registry and exit")
    args = parser.parse_args()

    if args.list:
        inv = source_inventory_frame()
        print(inv.to_csv(index=False))
        return

    if not args.source:
        raise SystemExit("--source is required unless --list is used")

    source = get_cdc_source(args.source)
    if source.endpoint_kind != "socrata":
        raise SystemExit(
            f"Source {source.key} does not have a public Socrata CSV endpoint in this repo. Use a local CSV/API export and the ingestion CLI instead."
        )

    spec = build_socrata_fetch_spec(
        args.source,
        pathogen=args.pathogen,
        geography=args.geography,
        limit=args.limit,
        order_by=args.order_by,
        select=args.select,
        where=args.where,
    )
    out = Path(args.out) if args.out else Path("data/raw") / f"{source.key}.csv"
    fetch_socrata_csv(spec, output_path=out)
    print(f"Fetched {source.title} to {out}")
    print(spec.full_url)


if __name__ == "__main__":
    main()
