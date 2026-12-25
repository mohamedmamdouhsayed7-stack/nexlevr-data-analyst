"""SQLite warehouse persistence and CSV snapshot exports."""

from __future__ import annotations

import contextlib
import csv
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .extract import BrandTrafficRow, FxRateRow
from .transform import WeeklyReportBundle

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS brand_traffic_daily (
    metric_date TEXT NOT NULL,
    brand TEXT NOT NULL,
    segment TEXT NOT NULL,
    article TEXT NOT NULL,
    views INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (metric_date, brand)
);

CREATE TABLE IF NOT EXISTS fx_rates_daily (
    rate_date TEXT NOT NULL,
    base_currency TEXT NOT NULL,
    target_currency TEXT NOT NULL,
    rate REAL NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (rate_date, base_currency, target_currency)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp_utc TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    brand_rows_upserted INTEGER NOT NULL,
    fx_rows_upserted INTEGER NOT NULL,
    total_brand_views_current INTEGER NOT NULL,
    total_brand_wow_pct REAL NOT NULL,
    total_fx_impact_usd REAL NOT NULL
);
"""


def persist_to_sqlite(
    db_path: Path,
    traffic_rows: list[BrandTrafficRow],
    fx_rows: list[FxRateRow],
    bundle: WeeklyReportBundle,
) -> None:
    """Idempotently upsert extracted records and log the pipeline run in SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    now_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.executescript(SCHEMA_SQL)
            conn.executemany(
                """
                INSERT INTO brand_traffic_daily (metric_date, brand, segment, article, views, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(metric_date, brand) DO UPDATE SET
                    segment = excluded.segment,
                    article = excluded.article,
                    views = excluded.views,
                    updated_at = excluded.updated_at
                """,
                [
                    (r.metric_date, r.brand, r.segment, r.article, r.views, now_utc)
                    for r in traffic_rows
                ],
            )
            conn.executemany(
                """
                INSERT INTO fx_rates_daily (rate_date, base_currency, target_currency, rate, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(rate_date, base_currency, target_currency) DO UPDATE SET
                    rate = excluded.rate,
                    updated_at = excluded.updated_at
                """,
                [
                    (r.rate_date, r.base_currency, r.target_currency, r.rate, now_utc)
                    for r in fx_rows
                ],
            )
            conn.execute(
                """
                INSERT INTO pipeline_runs (
                    run_timestamp_utc, as_of_date, brand_rows_upserted, fx_rows_upserted,
                    total_brand_views_current, total_brand_wow_pct, total_fx_impact_usd
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now_utc,
                    bundle.as_of_date,
                    len(traffic_rows),
                    len(fx_rows),
                    bundle.total_brand_views_current,
                    bundle.total_brand_wow_pct,
                    bundle.total_fx_impact_usd,
                ),
            )


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def export_csv_snapshots(output_dir: Path, bundle: WeeklyReportBundle) -> None:
    """Export latest daily and weekly KPI tables as clean CSVs."""
    _write_csv(
        output_dir / "weekly_brand_kpis.csv",
        [
            "brand",
            "segment",
            "current_week_views",
            "prior_week_views",
            "wow_change_pct",
            "daily_avg_current",
            "daily_avg_28d",
            "momentum_index",
            "attention_share_pct",
            "weekend_share_pct",
            "status_flag",
        ],
        [asdict(k) for k in bundle.brand_kpis],
    )
    _write_csv(
        output_dir / "weekly_fx_kpis.csv",
        [
            "currency",
            "region",
            "current_avg_rate",
            "prior_avg_rate",
            "wow_change_pct",
            "week_low",
            "week_high",
            "volatility_pct",
            "weekly_exposure_usd",
            "estimated_fx_impact_usd",
            "status_flag",
        ],
        [asdict(k) for k in bundle.fx_kpis],
    )
    _write_csv(
        output_dir / "brand_traffic_daily.csv",
        ["date", "brand", "segment", "views"],
        bundle.daily_brand_series,
    )
    _write_csv(
        output_dir / "fx_rates_daily.csv",
        ["date", "base", "currency", "rate"],
        bundle.daily_fx_series,
    )
