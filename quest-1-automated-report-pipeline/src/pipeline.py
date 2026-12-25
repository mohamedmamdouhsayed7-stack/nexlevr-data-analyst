"""CLI orchestrator for the automated weekly e-commerce & FX report pipeline."""

from __future__ import annotations

import argparse
import shutil
from collections import Counter
from datetime import date
from pathlib import Path

from .config import PROJECT_ROOT, REPO_ROOT, PipelineConfig, load_config
from .dashboard import generate_html_dashboard
from .digest import write_and_optionally_send_digest
from .extract import BrandTrafficRow, FxRateRow, extract_all
from .report_excel import generate_excel_report
from .report_markdown import generate_markdown_report
from .sql_analytics import query_pipeline_health, query_sql_brand_momentum
from .store import export_csv_snapshots, persist_to_sqlite
from .transform import WeeklyReportBundle, build_weekly_report_bundle


def validate_extracted_data(
    traffic_rows: list[BrandTrafficRow],
    fx_rows: list[FxRateRow],
    config: PipelineConfig,
) -> None:
    """Run automated data-quality assertions before updating downstream reports."""
    if not traffic_rows:
        raise ValueError("Data quality check failed: no brand traffic rows extracted.")
    if not fx_rows:
        raise ValueError("Data quality check failed: no FX rate rows extracted.")

    brands_seen = {r.brand for r in traffic_rows}
    expected_brands = {b.name for b in config.brands}
    missing_brands = expected_brands - brands_seen
    if missing_brands:
        raise ValueError(f"Data quality check failed: missing brands {sorted(missing_brands)}")

    if any(r.views < 0 for r in traffic_rows):
        raise ValueError("Data quality check failed: negative pageview count encountered.")
    if any(r.rate <= 0 for r in fx_rows):
        raise ValueError("Data quality check failed: non-positive FX rate encountered.")


def _latest_complete_traffic_date(
    traffic_rows: list[BrandTrafficRow],
    expected_brand_count: int,
    fallback: date,
) -> date:
    """Anchor weekly windows on the latest date with complete coverage across all brands."""
    counts = Counter(r.metric_date for r in traffic_rows)
    complete_dates = [d for d, cnt in counts.items() if cnt >= expected_brand_count]
    if not complete_dates:
        return fallback
    return date.fromisoformat(max(complete_dates))


def run_pipeline(
    as_of_date: date | None = None,
    config_path: Path | None = None,
    project_root: Path | None = None,
    repo_root: Path | None = None,
) -> WeeklyReportBundle:
    """Execute extract -> validate -> transform -> store -> report end to end."""
    cfg = load_config(config_path)
    proj_dir = project_root or PROJECT_ROOT
    root_dir = repo_root or REPO_ROOT

    traffic_rows, fx_rows, _, end_date = extract_all(cfg, as_of_date=as_of_date)
    validate_extracted_data(traffic_rows, fx_rows, cfg)
    effective_end_date = (
        as_of_date
        if as_of_date is not None
        else _latest_complete_traffic_date(traffic_rows, len(cfg.brands), end_date)
    )

    bundle = build_weekly_report_bundle(traffic_rows, fx_rows, end_date=effective_end_date, config=cfg)

    data_dir = proj_dir / "data"
    latest_csv_dir = data_dir / "latest"
    reports_dir = proj_dir / "reports"
    excel_path = reports_dir / "weekly_ecommerce_report.xlsx"
    markdown_path = reports_dir / "WEEKLY_REPORT.md"

    db_path = data_dir / "market_intel.db"
    digest_path = reports_dir / "WEEKLY_DIGEST.txt"

    persist_to_sqlite(db_path, traffic_rows, fx_rows, bundle)
    export_csv_snapshots(latest_csv_dir, bundle)
    generate_excel_report(excel_path, bundle)
    generate_markdown_report(markdown_path, bundle)
    digest_text = write_and_optionally_send_digest(digest_path, bundle)
    sql_momentum = query_sql_brand_momentum(db_path)
    health = query_pipeline_health(db_path)

    # Publish dashboard and downloadable artifacts to both project docs/ and repo-root docs/ for GitHub Pages.
    for docs_dir in (proj_dir / "docs", root_dir / "docs"):
        generate_html_dashboard(
            docs_dir / "index.html",
            bundle,
            sql_momentum=sql_momentum,
            health=health,
            digest_text=digest_text,
        )
        downloads_dir = docs_dir / "downloads"
        downloads_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(excel_path, downloads_dir / excel_path.name)
        for csv_name in ("weekly_brand_kpis.csv", "weekly_fx_kpis.csv"):
            shutil.copy2(latest_csv_dir / csv_name, downloads_dir / csv_name)

    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the weekly e-commerce & FX reporting pipeline.")
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=None,
        help="Optional ISO end date (YYYY-MM-DD). Defaults to yesterday UTC.",
    )
    args = parser.parse_args()
    bundle = run_pipeline(as_of_date=args.as_of)
    print(
        f"Pipeline completed for {bundle.current_week_start}..{bundle.current_week_end} | "
        f"Sector views: {bundle.total_brand_views_current:,} ({bundle.total_brand_wow_pct:+.2f}% WoW) | "
        f"FX impact: ${bundle.total_fx_impact_usd:+,.2f}"
    )


if __name__ == "__main__":
    main()
