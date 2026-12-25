"""Automated Markdown executive report generator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .transform import WeeklyReportBundle


def generate_markdown_report(output_path: Path, bundle: WeeklyReportBundle) -> None:
    """Write a clean executive weekly report in Markdown format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "# Global E-Commerce & FX Weekly Intelligence Report",
        "",
        f"- **Reporting Period:** `{bundle.current_week_start}` to `{bundle.current_week_end}`",
        f"- **Comparison Baseline:** `{bundle.prior_week_start}` to `{bundle.prior_week_end}`",
        f"- **Last Automated Refresh:** `{generated_utc}`",
        "- **Live Data Sources:** Wikimedia REST Pageviews API & Frankfurter ECB FX API",
        "",
        "## Headline Metrics",
        "",
        "| KPI | Current Week | Prior Week | Delta |",
        "| --- | ---: | ---: | ---: |",
        (
            f"| Tracked Sector Views | {bundle.total_brand_views_current:,} | "
            f"{bundle.total_brand_views_prior:,} | {bundle.total_brand_wow_pct:+.2f}% |"
        ),
        (
            f"| Est. Weekly FX Impact (Benchmark $3.4M GMV) | "
            f"${bundle.total_fx_impact_usd:+,.2f} | — | "
            f"{'Tailwind' if bundle.total_fx_impact_usd >= 0 else 'Headwind'} |"
        ),
        "",
        "## Executive Takeaways",
        "",
    ]

    for item in bundle.insights:
        lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## Brand Attention & Momentum KPIs",
            "",
            "| Brand | Segment | Current 7d | Prior 7d | WoW % | Momentum (7d/28d) | Share % | Status |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    for b in bundle.brand_kpis:
        lines.append(
            f"| {b.brand} | {b.segment} | {b.current_week_views:,} | {b.prior_week_views:,} | "
            f"{b.wow_change_pct:+.2f}% | {b.momentum_index:.2f}x | {b.attention_share_pct:.1f}% | "
            f"`{b.status_flag}` |"
        )

    lines.extend(
        [
            "",
            "## Cross-Border FX & Margin Sensitivity",
            "",
            "| Currency | Region | Current Avg | Prior Avg | WoW % | Weekly Exposure | Est. Impact | Status |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    for fx in bundle.fx_kpis:
        lines.append(
            f"| {fx.currency} | {fx.region} | {fx.current_avg_rate:.4f} | {fx.prior_avg_rate:.4f} | "
            f"{fx.wow_change_pct:+.2f}% | ${fx.weekly_exposure_usd:,.0f} | "
            f"${fx.estimated_fx_impact_usd:+,.2f} | `{fx.status_flag}` |"
        )

    lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")
