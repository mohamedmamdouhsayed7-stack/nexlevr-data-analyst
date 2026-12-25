"""CLI orchestrator for Quest 2: plain-language business forecast report & slides."""

from __future__ import annotations

import shutil
from pathlib import Path

from .charts import generate_forecast_charts
from .data_loader import DEFAULT_DATA_PATH, PROJECT_ROOT, REPO_ROOT, load_forecast_config, load_sales_history
from .forecaster import BusinessForecastBundle, build_business_forecast
from .report_document import generate_html_document, generate_markdown_document, generate_pdf_document
from .report_excel import generate_forecast_excel
from .report_slides import generate_html_slides, generate_pdf_slides


def run_forecast_pipeline(
    config_path: Path | None = None,
    data_path: Path | None = None,
    project_root: Path | None = None,
    repo_root: Path | None = None,
) -> BusinessForecastBundle:
    """Generate all forecast artifacts (charts, Excel, Document, Slides) end to end."""
    cfg = load_forecast_config(config_path)
    proj_dir = project_root or PROJECT_ROOT
    root_dir = repo_root or REPO_ROOT
    csv_path = data_path or (proj_dir / "data" / DEFAULT_DATA_PATH.name)

    records = load_sales_history(csv_path)
    bundle = build_business_forecast(records, cfg)

    reports_dir = proj_dir / "reports"
    charts_dir = reports_dir / "charts"
    chart_paths = generate_forecast_charts(charts_dir, bundle)

    excel_path = reports_dir / "sales_demand_forecast.xlsx"
    md_path = reports_dir / "BUSINESS_OWNER_FORECAST_REPORT.md"
    pdf_doc_path = reports_dir / "Business_Owner_Forecast_Report.pdf"
    pdf_slides_path = reports_dir / "Business_Owner_Forecast_Slides.pdf"

    generate_forecast_excel(excel_path, bundle, records)
    generate_markdown_document(md_path, bundle)
    generate_pdf_document(pdf_doc_path, bundle, chart_paths)
    generate_pdf_slides(pdf_slides_path, bundle, chart_paths)

    # Publish web Document + interactive Slides + downloadable files to both project docs/ and repo-root docs/forecast/.
    for docs_dir in (proj_dir / "docs", root_dir / "docs" / "forecast"):
        generate_html_document(docs_dir / "index.html", bundle)
        generate_html_slides(docs_dir / "slides.html", bundle)

        web_charts = docs_dir / "charts"
        web_charts.mkdir(parents=True, exist_ok=True)
        for chart_file in chart_paths.values():
            shutil.copy2(chart_file, web_charts / chart_file.name)

        downloads = docs_dir / "downloads"
        downloads.mkdir(parents=True, exist_ok=True)
        for artifact in (excel_path, pdf_doc_path, pdf_slides_path):
            shutil.copy2(artifact, downloads / artifact.name)

    return bundle


def main() -> None:
    bundle = run_forecast_pipeline()
    print(
        f"Forecast complete for {bundle.business_name} ({bundle.forecast_months[0]}..{bundle.forecast_months[-1]}) | "
        f"Base 6m Revenue: ${bundle.next_6m_base_revenue:,.0f} ({bundle.next_6m_growth_pct:+.1f}% YoY) | "
        f"Backtest MAPE: ±{bundle.backtest_mape_pct:.1f}%"
    )


if __name__ == "__main__":
    main()
