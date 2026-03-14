from __future__ import annotations

import json
import math
from pathlib import Path


def _is_valid_str(val) -> bool:
    """Check if a value is a non-empty, non-NaN string."""
    if val is None:
        return False
    if isinstance(val, float) and math.isnan(val):
        return False
    return bool(str(val).strip())


def _safe_float(val, default=0.0):
    """Safely convert to float, returning default for NaN/None."""
    if val is None:
        return default
    v = float(val)
    return default if math.isnan(v) else v


def _pct(count, pop):
    """Convert count to percentage of population."""
    return 100.0 * count / pop if pop > 0 else 0.0


def to_dashboard_payload(df):
    records = []
    has_pathogen_cols = "covid_incidence" in df.columns

    for row in df.to_dict(orient="records"):
        pop = _safe_float(row.get("population", 1), 1)

        if has_pathogen_cols:
            # Multi-pathogen payload
            covid_inc = _safe_float(row.get("covid_incidence"))
            flu_inc = _safe_float(row.get("flu_incidence"))
            rsv_inc = _safe_float(row.get("rsv_incidence"))
            covid_prev = _safe_float(row.get("covid_prevalence"))
            flu_prev = _safe_float(row.get("flu_prevalence"))
            rsv_prev = _safe_float(row.get("rsv_prevalence"))
            total_inc = _safe_float(row.get("incidence"))
            total_prev = _safe_float(row.get("active_prevalence"))

            rec = {
                "state": row["state"],
                "week": str(row["week"]),
                "population": int(pop),
                # Per-pathogen incidence (% of population)
                "covid_incidence": round(_pct(covid_inc, pop), 4),
                "flu_incidence": round(_pct(flu_inc, pop), 4),
                "rsv_incidence": round(_pct(rsv_inc, pop), 4),
                # Per-pathogen prevalence (% of population)
                "covid_prevalence": round(_pct(covid_prev, pop), 4),
                "flu_prevalence": round(_pct(flu_prev, pop), 4),
                "rsv_prevalence": round(_pct(rsv_prev, pop), 4),
                # Combined totals
                "incidence": round(_pct(total_inc, pop), 4),
                "active_prevalence": round(_pct(total_prev, pop), 4),
                "incidence_interval": [
                    round(_pct(_safe_float(row.get("incidence_lower")), pop), 4),
                    round(_pct(_safe_float(row.get("incidence_upper")), pop), 4),
                ],
                "active_prevalence_interval": [
                    round(_pct(_safe_float(row.get("prevalence_lower")), pop), 4),
                    round(_pct(_safe_float(row.get("prevalence_upper")), pop), 4),
                ],
                # Raw counts
                "incidence_count": round(total_inc, 1),
                "prevalence_count": round(total_prev, 1),
                "ed_data_source": row.get("ed_data_source", "none"),
                "quality_flag": "prototype_clean_rebuild",
            }
        else:
            # Single-pathogen fallback (legacy)
            inc = _safe_float(row.get("incidence"))
            prev = _safe_float(row.get("active_prevalence"))
            rec = {
                "state": row["state"],
                "week": str(row["week"]),
                "population": int(pop),
                "incidence": round(_pct(inc, pop), 4),
                "active_prevalence": round(_pct(prev, pop), 4),
                "incidence_interval": [
                    round(_pct(_safe_float(row.get("incidence_lower")), pop), 4),
                    round(_pct(_safe_float(row.get("incidence_upper")), pop), 4),
                ],
                "active_prevalence_interval": [
                    round(_pct(_safe_float(row.get("prevalence_lower")), pop), 4),
                    round(_pct(_safe_float(row.get("prevalence_upper")), pop), 4),
                ],
                "incidence_count": round(inc, 1),
                "prevalence_count": round(prev, 1),
                "ed_data_source": row.get("ed_data_source", "none"),
                "quality_flag": "prototype_clean_rebuild",
            }

        if "county" in row and _is_valid_str(row["county"]):
            rec["county"] = str(row["county"])
        records.append(rec)

    return {"schema_version": "0.4.2", "records": records}


def write_dashboard_payload(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = to_dashboard_payload(df)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    # Also write an inline-loadable JS snapshot (works without a server)
    snapshot_path = path.parent / "snapshot.js"
    with snapshot_path.open("w", encoding="utf-8") as f:
        f.write("// Auto-generated snapshot — do not edit\n")
        f.write("const DASHBOARD_SNAPSHOT = ")
        json.dump(payload, f)
        f.write(";\n")
