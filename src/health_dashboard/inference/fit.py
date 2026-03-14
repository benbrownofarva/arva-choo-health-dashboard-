from __future__ import annotations

from pathlib import Path
import yaml

from health_dashboard.data.build_panel import build_panel
from health_dashboard.models.pooled_map_model import PooledMAPModel


def load_config(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fit_panel(df, config: dict | None = None):
    panel = build_panel(df)
    config = config or {}
    model = PooledMAPModel(**{k: v for k, v in config.items() if k != "pathogen"})
    fit = model.fit(panel)
    return fit, model
