# Quest 1 — Automated Weekly Report Pipeline

**Nexlevr Data Analyst (Advanced Track)**
*A weekly executive report & interactive dashboard that builds and publishes itself.*

## Business Problem
E-commerce growth and finance teams spend hours every Monday pulling brand traffic metrics and foreign-exchange rates into spreadsheets. This pipeline eliminates manual reporting by automatically extracting live market data, validating quality, persisting historical snapshots, and publishing:
1. A formatted multi-tab **Excel workbook** (`reports/weekly_ecommerce_report.xlsx`)
2. Clean **CSV snapshots** + an idempotent **SQLite warehouse** (`data/market_intel.db`)
3. An automated **Executive Markdown Brief** (`reports/WEEKLY_REPORT.md`)
4. A live **Interactive HTML Dashboard** (`docs/index.html`) published via GitHub Pages

## Architecture

```text
Wikimedia REST API (Brand Traffic) ─┐
                                    ├──▶ Validate & Transform (Python)
Frankfurter ECB API (Daily FX)     ─┘          │
                                               ├──▶ SQLite Warehouse (data/market_intel.db)
                                               ├──▶ CSV Snapshots (data/latest/*.csv)
                                               ├──▶ Multi-Sheet Excel (.xlsx)
                                               ├──▶ Weekly Executive Brief (WEEKLY_REPORT.md)
                                               └──▶ Interactive Dashboard (docs/index.html)
```

## Live Data Sources (Zero API Keys Required)
- **Wikimedia Pageviews REST API**: Daily consumer attention across 7 global e-commerce & retail brands (`Amazon`, `Walmart`, `Temu`, `Shopify`, `Shein`, `Etsy`, `AliExpress`) over a rolling 35-day window.
- **Frankfurter ECB FX API**: Daily European Central Bank reference exchange rates (`USD` vs `EUR`, `GBP`, `JPY`, `CAD`, `AUD`, `CHF`) used to quantify weekly currency volatility and translation impact on a benchmark `$3.4M/week` international GMV basket.

## Weekly KPIs Computed
- **Brand Attention**: Current 7d vs prior 7d views, **WoW %**, **Momentum Index** (7d avg / 28d avg), **Attention Share %**, **Weekend Share %**, and automated status flags (`SURGE`, `GROWING`, `STABLE`, `SOFTENING`, `DROP`).
- **FX & Margin Sensitivity**: Weekly average rate, **WoW %**, 7-day range, realized volatility, and **Estimated Weekly FX Impact ($ USD)** per currency region.

## Quickstart (Local)

```bash
cd quest-1-automated-report-pipeline
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m src.pipeline
```

## Weekly Automation (GitHub Actions + GitHub Pages)
- Scheduled via [`.github/workflows/weekly_report.yml`](../.github/workflows/weekly_report.yml) every **Monday at 08:00 UTC** (`cron: "0 8 * * 1"`) with manual `workflow_dispatch` support.
- Automatically commits refreshed data, Excel spreadsheets, Markdown brief, and dashboard HTML back to the repository.
- Enable **GitHub Pages** (`Settings → Pages → Deploy from a branch → main /docs`) to host the live interactive dashboard.
