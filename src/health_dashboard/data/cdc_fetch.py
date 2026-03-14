from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd

from .cdc_sources import CDC_SOURCE_REGISTRY, get_cdc_source


@dataclass(frozen=True)
class SocrataFetchSpec:
    source_key: str
    csv_url: str
    query_params: dict[str, str]

    @property
    def full_url(self) -> str:
        if not self.query_params:
            return self.csv_url
        return f"{self.csv_url}?{urlencode(self.query_params)}"


_PATHOGEN_FILTER_FIELDS = (
    "pathogen",
    "pathogen_name",
    "virus",
    "illness",
    "metric",
    "condition",
)

_GEOGRAPHY_FIELDS = (
    "geography",
    "jurisdiction",
    "state",
    "region",
)

_DATE_FIELDS = (
    "week_end",
    "week_ending",
    "weekendingdate",
    "date",
)


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def build_socrata_fetch_spec(
    source_key: str,
    *,
    pathogen: str | None = None,
    geography: str | None = None,
    limit: int | None = None,
    order_by: str | None = None,
    select: str | None = None,
    where: str | None = None,
) -> SocrataFetchSpec:
    source = get_cdc_source(source_key)
    if source.endpoint_kind != "socrata" or source.csv_url is None:
        raise ValueError(f"Source {source_key} does not expose a Socrata CSV endpoint")

    clauses: list[str] = []
    if where:
        clauses.append(where)
    if pathogen:
        p = pathogen.strip()
        clauses.append("(" + " OR ".join(f"lower({field}) = lower({_quote(p)})" for field in _PATHOGEN_FILTER_FIELDS) + ")")
    if geography:
        g = geography.strip()
        clauses.append("(" + " OR ".join(f"lower({field}) = lower({_quote(g)})" for field in _GEOGRAPHY_FIELDS) + ")")

    params: dict[str, str] = {}
    if clauses:
        params["$where"] = " AND ".join(clauses)
    if limit is not None:
        params["$limit"] = str(int(limit))
    if order_by:
        params["$order"] = order_by
    elif source.cadence == "daily":
        params["$order"] = f"{_DATE_FIELDS[0]} DESC"
    else:
        params["$order"] = f"{_DATE_FIELDS[0]} ASC"
    if select:
        params["$select"] = select
    return SocrataFetchSpec(source_key=source_key, csv_url=source.csv_url, query_params=params)


def fetch_socrata_csv(spec: SocrataFetchSpec, *, output_path: str | Path | None = None, **read_csv_kwargs: Any) -> pd.DataFrame:
    df = pd.read_csv(spec.full_url, **read_csv_kwargs)
    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
    return df


def source_inventory_frame() -> pd.DataFrame:
    rows = []
    for key in sorted(CDC_SOURCE_REGISTRY):
        source = get_cdc_source(key)
        rows.append({
            "key": source.key,
            "title": source.title,
            "cadence": source.cadence,
            "endpoint_kind": source.endpoint_kind,
            "dataset_id": source.dataset_id,
            "csv_url": source.csv_url,
            "api_views_url": source.api_views_url,
            "description": source.description,
        })
    return pd.DataFrame(rows)
