"""Unit and integration tests for the business sales & demand forecast."""

from __future__ import annotations

import html
import tempfile
import unittest
from pathlib import Path

import pymupdf
from openpyxl import load_workbook

from src.data_loader import generate_realistic_sales_csv, load_forecast_config, load_sales_history
from src.forecaster import build_business_forecast
from src.run_forecast import run_forecast_pipeline


class ForecastTests(unittest.TestCase):
    def test_backtest_and_scenario_ordering(self) -> None:
        cfg = load_forecast_config()
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = generate_realistic_sales_csv(Path(tmp) / "sales.csv", seed=42)
            records = load_sales_history(csv_path)
            bundle = build_business_forecast(records, cfg)

        self.assertEqual(len(bundle.forecast_months), cfg.horizon_months)
        self.assertEqual(len(bundle.backtest_points), cfg.holdout_months)
        self.assertEqual(len(bundle.model_benchmarks), 3)
        self.assertLess(bundle.backtest_mape_pct, 10.0)
        self.assertGreater(bundle.next_6m_base_revenue, bundle.next_6m_conservative_revenue)
        self.assertGreater(bundle.next_6m_upside_revenue, bundle.next_6m_base_revenue)
        for m in bundle.monthly_totals:
            self.assertGreater(m.recommended_stock_units, m.base_units)

    def test_end_to_end_forecast_generates_doc_slides_excel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj_dir = tmp_path / "quest2"
            repo_dir = tmp_path / "repo"
            bundle = run_forecast_pipeline(project_root=proj_dir, repo_root=repo_dir)

            self.assertTrue((proj_dir / "data" / "historical_sales.csv").exists())
            self.assertTrue((proj_dir / "reports" / "BUSINESS_OWNER_FORECAST_REPORT.md").exists())

            doc_pdf = proj_dir / "reports" / "Business_Owner_Forecast_Report.pdf"
            slides_pdf = proj_dir / "reports" / "Business_Owner_Forecast_Slides.pdf"
            self.assertTrue(doc_pdf.exists())
            self.assertTrue(slides_pdf.exists())

            with pymupdf.open(slides_pdf) as pdf:
                self.assertEqual(len(pdf), 7)

            wb = load_workbook(proj_dir / "reports" / "sales_demand_forecast.xlsx")
            self.assertEqual(
                wb.sheetnames,
                ["Owner Summary", "Monthly Forecast", "Channel Forecast", "Accuracy Check", "Historical Sales"],
            )

            html_doc = (repo_dir / "docs" / "forecast" / "index.html").read_text(encoding="utf-8")
            html_slides = (repo_dir / "docs" / "forecast" / "slides.html").read_text(encoding="utf-8")
            self.assertIn(html.escape(bundle.business_name), html_doc)
            self.assertIn("Interactive What-If Business Simulator", html_doc)
            self.assertIn("Slide 1 of 7", html_slides)
            self.assertTrue((repo_dir / "docs" / "forecast" / "downloads" / "Business_Owner_Forecast_Report.pdf").exists())


if __name__ == "__main__":
    unittest.main()
