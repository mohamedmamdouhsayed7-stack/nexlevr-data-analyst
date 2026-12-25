"""Unit and integration tests for the automated weekly report pipeline."""

from __future__ import annotations

import contextlib
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from src.config import load_config
from src.extract import BrandTrafficRow, FxRateRow
from src.pipeline import _latest_complete_traffic_date, run_pipeline, validate_extracted_data
from src.transform import build_weekly_report_bundle


def _sample_data(end_date: date):
    cfg = load_config()
    traffic_rows: list[BrandTrafficRow] = []
    fx_rows: list[FxRateRow] = []

    for offset in range(35):
        day = (end_date - timedelta(days=34 - offset)).isoformat()
        is_current_week = offset >= 28
        for idx, brand in enumerate(cfg.brands):
            base_views = (idx + 1) * 100
            # Give the first brand a 25% WoW surge in the current week.
            multiplier = 1.25 if (idx == 0 and is_current_week) else 1.0
            traffic_rows.append(
                BrandTrafficRow(
                    metric_date=day,
                    brand=brand.name,
                    segment=brand.segment,
                    article=brand.article,
                    views=int(base_views * multiplier),
                )
            )
        for c_idx, cur in enumerate(cfg.currencies):
            base_rate = 0.90 + (c_idx * 0.1)
            # Weaken EUR slightly vs USD in current week to test negative FX impact, strengthen others.
            shift = 0.02 if (c_idx == 0 and is_current_week) else 0.0
            fx_rows.append(
                FxRateRow(
                    rate_date=day,
                    base_currency="USD",
                    target_currency=cur.code,
                    rate=round(base_rate + shift, 4),
                )
            )
    return cfg, traffic_rows, fx_rows


class PipelineTests(unittest.TestCase):
    def test_kpi_transform_calculates_wow_surge_and_fx_impact(self) -> None:
        end = date(2026, 12, 16)
        cfg, traffic, fx = _sample_data(end)
        bundle = build_weekly_report_bundle(traffic, fx, end_date=end, config=cfg)

        first_brand = next(b for b in bundle.brand_kpis if b.brand == cfg.brands[0].name)
        self.assertAlmostEqual(first_brand.wow_change_pct, 25.0, places=1)
        self.assertEqual(first_brand.status_flag, "SURGE")
        self.assertGreater(first_brand.momentum_index, 1.0)

        eur_kpi = next(f for f in bundle.fx_kpis if f.currency == "EUR")
        self.assertGreater(eur_kpi.wow_change_pct, 0.0)
        self.assertLess(eur_kpi.estimated_fx_impact_usd, 0.0)

    def test_validate_rejects_negative_views(self) -> None:
        end = date(2026, 12, 16)
        cfg, traffic, fx = _sample_data(end)
        bad_traffic = [
            BrandTrafficRow(
                metric_date=traffic[0].metric_date,
                brand=traffic[0].brand,
                segment=traffic[0].segment,
                article=traffic[0].article,
                views=-5,
            )
        ] + traffic[1:]
        with self.assertRaises(ValueError):
            validate_extracted_data(bad_traffic, fx, cfg)

    def test_latest_complete_traffic_date_ignores_partial_day(self) -> None:
        rows = [
            BrandTrafficRow("2026-12-15", "Amazon", "Marketplace", "Amazon_(company)", 5000),
            BrandTrafficRow("2026-12-15", "Shopify", "Commerce SaaS", "Shopify", 700),
            BrandTrafficRow("2026-12-16", "Amazon", "Marketplace", "Amazon_(company)", 5100),
        ]
        resolved = _latest_complete_traffic_date(rows, expected_brand_count=2, fallback=date(2026, 12, 16))
        self.assertEqual(resolved, date(2026, 12, 15))

    def test_end_to_end_pipeline_outputs_and_idempotency(self) -> None:
        end = date(2026, 12, 16)
        cfg, traffic, fx = _sample_data(end)
        start = end - timedelta(days=cfg.lookback_days - 1)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj_dir = tmp_path / "proj"
            repo_dir = tmp_path / "repo"
            with patch(
                "src.pipeline.extract_all",
                return_value=(traffic, fx, start, end),
            ):
                run_pipeline(as_of_date=end, project_root=proj_dir, repo_root=repo_dir)
                # Run twice to verify SQLite primary-key upserts prevent duplicate daily rows.
                run_pipeline(as_of_date=end, project_root=proj_dir, repo_root=repo_dir)

            db_path = proj_dir / "data" / "market_intel.db"
            self.assertTrue(db_path.exists())
            with contextlib.closing(sqlite3.connect(db_path)) as conn:
                brand_count = conn.execute("SELECT COUNT(*) FROM brand_traffic_daily").fetchone()[0]
                run_count = conn.execute("SELECT COUNT(*) FROM pipeline_runs").fetchone()[0]
            self.assertEqual(brand_count, len(traffic))
            self.assertEqual(run_count, 2)

            excel_path = proj_dir / "reports" / "weekly_ecommerce_report.xlsx"
            self.assertTrue(excel_path.exists())
            wb = load_workbook(excel_path)
            self.assertEqual(
                wb.sheetnames,
                [
                    "Executive Summary",
                    "Brand Weekly KPIs",
                    "FX & Margin Impact",
                    "Daily Brand Traffic",
                    "Daily FX Rates",
                ],
            )

            md_text = (proj_dir / "reports" / "WEEKLY_REPORT.md").read_text(encoding="utf-8")
            self.assertIn("Global E-Commerce & FX Weekly Intelligence Report", md_text)

            html_text = (repo_dir / "docs" / "index.html").read_text(encoding="utf-8")
            self.assertIn("Global E-Commerce &amp; FX Weekly Intelligence", html_text)
            self.assertIn("SQL Warehouse Ranking", html_text)
            self.assertTrue((proj_dir / "reports" / "WEEKLY_DIGEST.txt").exists())
            self.assertTrue((repo_dir / "docs" / "downloads" / "weekly_ecommerce_report.xlsx").exists())


if __name__ == "__main__":
    unittest.main()
