"""Execute curated SQL analytics queries on the SQLite warehouse."""

from __future__ import annotations

import contextlib
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SqlBrandMomentumRow:
    brand: str
    segment: str
    metric_date: str
    latest_views: int
    rolling_7d_avg: float
    dod_change_pct: float
    momentum_rank: int


@dataclass(frozen=True)
class PipelineHealthSummary:
    total_runs: int
    last_run_utc: str
    total_brand_rows: int
    total_fx_rows: int
    latest_traffic_date: str
    latest_fx_date: str


def query_sql_brand_momentum(db_path: Path) -> list[SqlBrandMomentumRow]:
    """Run window-function SQL query on SQLite to compute latest 7d rolling rank."""
    sql = """
    WITH ordered_traffic AS (
        SELECT
            brand,
            segment,
            metric_date,
            views,
            LAG(views) OVER (PARTITION BY brand ORDER BY metric_date) AS prev_day_views,
            ROUND(
                AVG(views) OVER (
                    PARTITION BY brand
                    ORDER BY metric_date
                    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
                ),
                1
            ) AS rolling_7d_avg
        FROM brand_traffic_daily
    ),
    latest_date AS (
        SELECT MAX(metric_date) AS max_date FROM brand_traffic_daily
    )
    SELECT
        o.brand,
        o.segment,
        o.metric_date,
        o.views AS latest_views,
        o.rolling_7d_avg,
        ROUND(
            CASE WHEN o.prev_day_views > 0
                 THEN ((o.views - o.prev_day_views) * 100.0 / o.prev_day_views)
                 ELSE 0.0
            END,
            2
        ) AS dod_change_pct,
        RANK() OVER (ORDER BY o.rolling_7d_avg DESC) AS momentum_rank
    FROM ordered_traffic o
    JOIN latest_date l ON o.metric_date = l.max_date
    ORDER BY momentum_rank ASC;
    """
    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute(sql).fetchall()

    return [
        SqlBrandMomentumRow(
            brand=str(r[0]),
            segment=str(r[1]),
            metric_date=str(r[2]),
            latest_views=int(r[3]),
            rolling_7d_avg=float(r[4]),
            dod_change_pct=float(r[5]),
            momentum_rank=int(r[6]),
        )
        for r in rows
    ]


def query_pipeline_health(db_path: Path) -> PipelineHealthSummary:
    """Summarize historical warehouse counts and latest refresh metadata."""
    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        total_runs, last_run = conn.execute(
            "SELECT COUNT(*), COALESCE(MAX(run_timestamp_utc), '—') FROM pipeline_runs"
        ).fetchone()
        total_brand_rows, latest_traffic = conn.execute(
            "SELECT COUNT(*), COALESCE(MAX(metric_date), '—') FROM brand_traffic_daily"
        ).fetchone()
        total_fx_rows, latest_fx = conn.execute(
            "SELECT COUNT(*), COALESCE(MAX(rate_date), '—') FROM fx_rates_daily"
        ).fetchone()

    return PipelineHealthSummary(
        total_runs=int(total_runs),
        last_run_utc=str(last_run),
        total_brand_rows=int(total_brand_rows),
        total_fx_rows=int(total_fx_rows),
        latest_traffic_date=str(latest_traffic),
        latest_fx_date=str(latest_fx),
    )
