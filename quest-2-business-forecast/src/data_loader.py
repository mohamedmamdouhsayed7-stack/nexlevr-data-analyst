"""Load, validate, and optionally seed 24 months of multi-channel sales history."""

from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_ROOT.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "forecast_config.yaml"
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "historical_sales.csv"


@dataclass(frozen=True)
class ForecastConfig:
    business_name: str
    industry: str
    currency: str
    prepared_for: str
    horizon_months: int
    holdout_months: int
    planning_band_z: float
    safety_stock_pct: float


@dataclass(frozen=True)
class MonthlyChannelSale:
    month: str  # YYYY-MM
    channel: str
    orders: int
    units_sold: int
    revenue_usd: float
    avg_order_value_usd: float


def load_forecast_config(config_path: Path | None = None) -> ForecastConfig:
    """Load forecast configuration from YAML."""
    path = config_path or DEFAULT_CONFIG_PATH
    with path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh)
    biz = raw["business"]
    fc = raw["forecast"]
    return ForecastConfig(
        business_name=str(biz["name"]),
        industry=str(biz["industry"]),
        currency=str(biz["currency"]),
        prepared_for=str(biz["prepared_for"]),
        horizon_months=int(fc["horizon_months"]),
        holdout_months=int(fc["holdout_months"]),
        planning_band_z=float(fc["planning_band_z"]),
        safety_stock_pct=float(fc["safety_stock_pct"]),
    )


def generate_realistic_sales_csv(output_path: Path = DEFAULT_DATA_PATH, seed: int = 42) -> Path:
    """Create a deterministic 24-month (2025-01..2026-12) retail & e-commerce dataset."""
    rng = random.Random(seed)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Monthly seasonal index reflecting specialty retail demand (Jan/Feb dip, Nov/Dec holiday peak).
    seasonal = {
        1: 0.88,
        2: 0.85,
        3: 0.94,
        4: 0.98,
        5: 1.01,
        6: 0.97,
        7: 0.95,
        8: 0.99,
        9: 1.05,
        10: 1.08,
        11: 1.18,
        12: 1.28,
    }

    channels = [
        # (name, base_monthly_units, monthly_growth_units, unit_price_usd, units_per_order)
        ("Online Store", 620, 18.0, 34.50, 1.85),
        ("Retail Shop", 880, 7.5, 21.00, 1.45),
        ("Subscriptions", 310, 14.0, 29.00, 1.25),
    ]

    rows: list[dict[str, object]] = []
    for idx in range(24):
        year = 2025 + (idx // 12)
        month_num = (idx % 12) + 1
        month_str = f"{year}-{month_num:02d}"
        s_factor = seasonal[month_num]

        for ch_name, base_units, slope, unit_price, upo in channels:
            # Subscriptions are steadier across seasons than walk-in retail or gift orders.
            ch_season = 1.0 + (s_factor - 1.0) * (0.45 if ch_name == "Subscriptions" else 1.0)
            noise = 1.0 + rng.uniform(-0.032, 0.032)
            # Mild spring promotion bump in April 2026 for Online Store.
            promo = 1.05 if (year == 2026 and month_num == 4 and ch_name == "Online Store") else 1.0

            units = max(1, round((base_units + slope * idx) * ch_season * noise * promo))
            orders = max(1, round(units / upo))
            # Slight annual inflation / bundle mix shift (+0.15% per month on unit price).
            effective_price = unit_price * (1.0 + 0.0015 * idx)
            revenue = round(units * effective_price, 2)
            aov = round(revenue / orders, 2)

            rows.append(
                {
                    "month": month_str,
                    "channel": ch_name,
                    "orders": orders,
                    "units_sold": units,
                    "revenue_usd": f"{revenue:.2f}",
                    "avg_order_value_usd": f"{aov:.2f}",
                }
            )

    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["month", "channel", "orders", "units_sold", "revenue_usd", "avg_order_value_usd"],
        )
        writer.writeheader()
        writer.writerows(rows)

    return output_path


def load_sales_history(csv_path: Path = DEFAULT_DATA_PATH) -> list[MonthlyChannelSale]:
    """Read and validate historical monthly sales from CSV."""
    if not csv_path.exists():
        generate_realistic_sales_csv(csv_path)

    records: list[MonthlyChannelSale] = []
    with csv_path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            month_str = str(row["month"]).strip()
            # Validate YYYY-MM format cleanly.
            date.fromisoformat(f"{month_str}-01")
            orders = int(row["orders"])
            units = int(row["units_sold"])
            rev = float(row["revenue_usd"])
            aov = float(row["avg_order_value_usd"])
            if orders <= 0 or units <= 0 or rev <= 0:
                raise ValueError(f"Invalid non-positive sales row for {month_str} {row['channel']}")
            records.append(
                MonthlyChannelSale(
                    month=month_str,
                    channel=str(row["channel"]).strip(),
                    orders=orders,
                    units_sold=units,
                    revenue_usd=rev,
                    avg_order_value_usd=aov,
                )
            )

    if len({r.month for r in records}) < 12:
        raise ValueError("At least 12 months of history are required to estimate seasonality.")

    records.sort(key=lambda r: (r.month, r.channel))
    return records
