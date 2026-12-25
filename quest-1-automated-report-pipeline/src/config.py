"""Configuration loading and path resolution for the weekly report pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_ROOT.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "pipeline_config.yaml"


@dataclass(frozen=True)
class BrandSpec:
    name: str
    article: str
    segment: str


@dataclass(frozen=True)
class CurrencySpec:
    code: str
    region: str
    weekly_exposure_usd: float


@dataclass(frozen=True)
class PipelineConfig:
    project_name: str
    lookback_days: int
    user_agent: str
    brands: tuple[BrandSpec, ...]
    base_currency: str
    currencies: tuple[CurrencySpec, ...]
    wow_spike_threshold_pct: float
    wow_drop_threshold_pct: float
    fx_shift_threshold_pct: float


def load_config(config_path: Path | None = None) -> PipelineConfig:
    """Load and validate pipeline configuration from YAML."""
    path = config_path or DEFAULT_CONFIG_PATH
    with path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh)

    project = raw["project"]
    alerts = raw["alerts"]
    fx = raw["fx"]

    brands = tuple(
        BrandSpec(name=b["name"], article=b["article"], segment=b["segment"])
        for b in raw["brands"]
    )
    currencies = tuple(
        CurrencySpec(
            code=c["code"],
            region=c["region"],
            weekly_exposure_usd=float(c["weekly_exposure_usd"]),
        )
        for c in fx["currencies"]
    )

    lookback_days = int(project["lookback_days"])
    if lookback_days < 14:
        raise ValueError("lookback_days must be at least 14 to support WoW comparisons.")

    return PipelineConfig(
        project_name=str(project["name"]),
        lookback_days=lookback_days,
        user_agent=str(project["user_agent"]),
        brands=brands,
        base_currency=str(fx["base_currency"]),
        currencies=currencies,
        wow_spike_threshold_pct=float(alerts["wow_spike_threshold_pct"]),
        wow_drop_threshold_pct=float(alerts["wow_drop_threshold_pct"]),
        fx_shift_threshold_pct=float(alerts["fx_shift_threshold_pct"]),
    )
