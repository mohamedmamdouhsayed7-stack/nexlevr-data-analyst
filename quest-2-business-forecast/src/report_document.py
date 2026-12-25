"""Plain-language business owner forecast document (Markdown, editorial HTML, and PDF)."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

import pymupdf

from .forecaster import BusinessForecastBundle

NEXLEVR_EMBLEM_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
    '<rect x="2" y="2" width="20" height="20" rx="5" fill="#0E7C66"/>'
    '<path d="M7 15.5L10.5 11.5L13.5 13.8L17.5 8.5" stroke="#FFFFFF" stroke-width="2.1" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="17.5" cy="8.5" r="1.6" fill="#F59E0B"/>'
    "</svg>"
)

CEDAR_BEAN_LOGO_SVG = (
    '<svg width="42" height="42" viewBox="0 0 44 44" fill="none" aria-hidden="true">'
    '<rect width="44" height="44" rx="11" fill="#141619"/>'
    '<ellipse cx="18.5" cy="23" rx="7.5" ry="10.5" transform="rotate(-18 18.5 23)" fill="#B45309"/>'
    '<path d="M16 14.5C18.5 19.5 18.2 25.5 21 31" stroke="#F7F6F3" stroke-width="1.8" stroke-linecap="round"/>'
    '<path d="M24 29L29 22.5L32.5 25L37 16.5" stroke="#6EE7B7" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="37" cy="16.5" r="2" fill="#6EE7B7"/>'
    "</svg>"
)

CHANNEL_SVGS: dict[str, str] = {
    "Online Store": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#E6F4F0"/>'
        '<circle cx="12" cy="12" r="5.5" stroke="#0E7C66" stroke-width="1.8"/>'
        '<path d="M6.5 12H17.5M12 6.5C13.8 8.3 13.8 15.7 12 17.5" stroke="#0E7C66" stroke-width="1.5"/></svg>'
    ),
    "Retail Shop": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#FEF3C7"/>'
        '<path d="M6 10L7.5 6.5H16.5L18 10V17.5H6V10Z" stroke="#B45309" stroke-width="1.7" stroke-linejoin="round"/></svg>'
    ),
    "Subscriptions": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#DBEAFE"/>'
        '<path d="M7.5 10.5C8.5 8 11 7 13.5 7.5C15.5 8 17 9.8 17 12M16.5 13.5C15.5 16 13 17 10.5 16.5C8.5 16 7 14.2 7 12" '
        'stroke="#1D4ED8" stroke-width="1.8" stroke-linecap="round"/></svg>'
    ),
}


def _sparkline_svg(values: list[float], color: str) -> str:
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    pts = []
    for idx, val in enumerate(values):
        x = 2.0 + (idx / (len(values) - 1)) * 96.0
        y = 23.0 - ((val - lo) / span) * 19.0
        pts.append(f"{x:.1f},{y:.1f}")
    poly = " ".join(pts)
    last_x, last_y = pts[-1].split(",")
    return (
        f'<svg width="100" height="26" viewBox="0 0 100 26" aria-hidden="true">'
        f'<polyline fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" '
        f'stroke-linejoin="round" points="{poly}"/>'
        f'<circle cx="{last_x}" cy="{last_y}" r="2.4" fill="{color}"/></svg>'
    )


def generate_markdown_document(output_path: Path, bundle: BusinessForecastBundle) -> None:
    """Write a jargon-free Markdown forecast report tailored for a business owner."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        f"# {bundle.business_name} — 6-Month Sales & Demand Forecast",
        "",
        f"*Prepared in plain language for the Business Owner ({bundle.industry})*",
        "",
        "## 1. The Short Answer (Executive Summary)",
        "",
        (
            f"Over the next **6 months ({bundle.forecast_months[0]} to {bundle.forecast_months[-1]})**, "
            f"**{bundle.business_name}** is on track to generate **${bundle.next_6m_base_revenue:,.0f}** in revenue "
            f"(**{bundle.next_6m_growth_pct:+.1f}%** compared to the same 6 months last year)."
        ),
        "",
        "- **Conservative Floor (Safe Budget):** "
        f"`${bundle.next_6m_conservative_revenue:,.0f}` — Use this number to plan fixed costs like rent and payroll.",
        "- **Expected Plan (Base Case):** "
        f"`${bundle.next_6m_base_revenue:,.0f}` — Our most realistic month-by-month expectation.",
        "- **Upside Potential (Stretch Case):** "
        f"`${bundle.next_6m_upside_revenue:,.0f}` — Achievable if spring promotions and repeat orders stay strong.",
        "",
        "### Key Findings",
        "",
    ]
    for item in bundle.owner_takeaways:
        lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "![24-Month History and 6-Month Forecast](charts/total_revenue_forecast.png)",
            "",
            "## 2. Month-by-Month Sales & Inventory Plan",
            "",
            "Because January and February are naturally quieter right after the holiday rush, ordering the same stock "
            "you ordered in November–December would tie up cash unnecessarily. The table below shows expected unit "
            "sales plus a **12% safety buffer** so you never run out of bestsellers.",
            "",
            "| Month | Expected Units | Recommended Stock | Conservative Sales | Expected Sales | Upside Sales | vs Prior Year |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for m in bundle.monthly_totals:
        lines.append(
            f"| {m.month} | {m.base_units:,} | {m.recommended_stock_units:,} | "
            f"${m.conservative_revenue:,.0f} | **${m.base_revenue:,.0f}** | ${m.upside_revenue:,.0f} | "
            f"{m.yoy_vs_prior_year_pct:+.1f}% |"
        )

    lines.extend(
        [
            "",
            "## 3. Where Growth Comes From (Channel Outlook)",
            "",
            "![Channel Demand Outlook](charts/channel_demand_outlook.png)",
            "",
            "| Channel | Last 6m Sales | Next 6m Forecast | Change | Share of Sales | Expected Units |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for c in bundle.channel_summaries:
        lines.append(
            f"| {c.channel} | ${c.last_6m_revenue:,.0f} | ${c.next_6m_base_revenue:,.0f} | "
            f"{c.expected_growth_pct:+.1f}% | {c.share_of_forecast_pct:.1f}% | {c.next_6m_base_units:,} |"
        )

    lines.extend(
        [
            "",
            "## 4. Can You Trust This Forecast? (Accuracy & Method Benchmark)",
            "",
            f"Before forecasting the next 6 months, we hid the last **{len(bundle.backtest_points)} months** of real sales "
            "and tested three forecasting methods on them. Our **Seasonal-Trend model** stayed within "
            f"**±{bundle.backtest_mape_pct:.1f}%** (**±${bundle.backtest_mae_usd:,.0f}/month**), beating simpler rules of thumb.",
            "",
            "![Model Benchmark](charts/model_benchmark.png)",
            "",
            "| Method | Avg Error (%) | Avg Error ($/mo) | Why / Plain Note |",
            "| --- | ---: | ---: | --- |",
        ]
    )

    for bm in bundle.model_benchmarks:
        lines.append(
            f"| {'**' + bm.model_name + '**' if bm.is_selected else bm.model_name} | "
            f"±{bm.mape_pct:.1f}% | ±${bm.mae_usd:,.0f} | {bm.plain_note} |"
        )

    lines.extend(
        [
            "",
            "![Accuracy Check](charts/backtest_accuracy.png)",
            "",
            "## 5. Practical Action Plan for the Owner",
            "",
            "| Focus Area | Timing | Recommended Action |",
            "| --- | --- | --- |",
        ]
    )

    for act in bundle.action_plan:
        lines.append(f"| **{act['area']}** | {act['when']} | {act['recommendation']} |")

    lines.extend(
        [
            "",
            "---",
            "*Methodology note: Built using seasonal-trend decomposition on 24 months of historical channel sales, "
            "benchmarked against Seasonal Naive and Moving Average baselines.*",
            "",
        ]
    )
    output_path.write_text("\n".join(lines), encoding="utf-8")


def generate_pdf_document(
    output_path: Path,
    bundle: BusinessForecastBundle,
    chart_paths: dict[str, Path],
) -> None:
    """Render a crisp multi-page A4 executive PDF report using PyMuPDF Story."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    month_rows = "".join(
        f"""
        <tr>
          <td>{html.escape(m.month)}</td>
          <td class="num">{m.base_units:,}</td>
          <td class="num">{m.recommended_stock_units:,}</td>
          <td class="num">${m.conservative_revenue:,.0f}</td>
          <td class="num"><b>${m.base_revenue:,.0f}</b></td>
          <td class="num">${m.upside_revenue:,.0f}</td>
          <td class="num">{m.yoy_vs_prior_year_pct:+.1f}%</td>
        </tr>
        """
        for m in bundle.monthly_totals
    )

    channel_rows = "".join(
        f"""
        <tr>
          <td><b>{html.escape(c.channel)}</b></td>
          <td class="num">${c.last_6m_revenue:,.0f}</td>
          <td class="num">${c.next_6m_base_revenue:,.0f}</td>
          <td class="num">{c.expected_growth_pct:+.1f}%</td>
          <td class="num">{c.share_of_forecast_pct:.1f}%</td>
        </tr>
        """
        for c in bundle.channel_summaries
    )

    benchmark_rows = "".join(
        f"""
        <tr>
          <td><b>{html.escape(bm.model_name)}</b></td>
          <td class="num">&plusmn;{bm.mape_pct:.1f}%</td>
          <td class="num">&plusmn;${bm.mae_usd:,.0f}</td>
          <td>{html.escape(bm.plain_note)}</td>
        </tr>
        """
        for bm in bundle.model_benchmarks
    )

    takeaways_li = "".join(f"<li>{html.escape(t)}</li>" for t in bundle.owner_takeaways)
    actions_li = "".join(
        f"<li><b>{html.escape(a['area'])} ({html.escape(a['when'])}):</b> {html.escape(a['recommendation'])}</li>"
        for a in bundle.action_plan
    )

    html_content = f"""
    <html>
    <head>
      <style>
        body {{ font-family: sans-serif; color: #141619; font-size: 9.6pt; line-height: 1.45; }}
        .brand-bar {{ background-color: #141619; color: #ffffff; padding: 10pt 14pt; margin-bottom: 10pt; }}
        .brand-bar h1 {{ font-size: 16pt; color: #ffffff; margin: 0 0 2pt; }}
        .brand-bar .sub {{ color: #d1d5db; font-size: 9pt; margin: 0; }}
        h2 {{ font-size: 12pt; color: #0E7C66; border-bottom: 1px solid #E7E5DF; padding-bottom: 3pt; margin-top: 13pt; }}
        .kpi-table {{ width: 100%; border-collapse: collapse; margin: 8pt 0; }}
        .kpi-box {{ border: 1px solid #E7E5DF; background-color: #F7F6F3; padding: 8pt; width: 25%; }}
        .kpi-lbl {{ font-size: 7.5pt; color: #646873; text-transform: uppercase; }}
        .kpi-val {{ font-size: 13pt; font-weight: bold; color: #141619; margin-top: 2pt; }}
        table.data {{ width: 100%; border-collapse: collapse; margin: 7pt 0 11pt; font-size: 8.7pt; }}
        table.data th {{ background-color: #141619; color: #ffffff; padding: 5pt; text-align: left; }}
        table.data td {{ border-bottom: 1px solid #E7E5DF; padding: 4.5pt 5pt; }}
        table.data th.num, table.data td.num {{ text-align: right; }}
        ul {{ margin: 5pt 0 9pt 14pt; padding: 0; }}
        li {{ margin-bottom: 4pt; }}
        img {{ width: 100%; margin: 5pt 0; }}
      </style>
    </head>
    <body>
      <div class="brand-bar">
        <h1>{html.escape(bundle.business_name)} &mdash; 6-Month Sales &amp; Demand Forecast</h1>
        <p class="sub">Plain-Language Owner Report &bull; {html.escape(bundle.industry)} &bull; {html.escape(bundle.forecast_months[0])} to {html.escape(bundle.forecast_months[-1])}</p>
      </div>

      <table class="kpi-table">
        <tr>
          <td class="kpi-box"><div class="kpi-lbl">Expected 6m Sales</div><div class="kpi-val">${bundle.next_6m_base_revenue:,.0f}</div></td>
          <td class="kpi-box"><div class="kpi-lbl">Conservative Floor</div><div class="kpi-val">${bundle.next_6m_conservative_revenue:,.0f}</div></td>
          <td class="kpi-box"><div class="kpi-lbl">Upside Potential</div><div class="kpi-val">${bundle.next_6m_upside_revenue:,.0f}</div></td>
          <td class="kpi-box"><div class="kpi-lbl">Model Accuracy</div><div class="kpi-val">&plusmn;{bundle.backtest_mape_pct:.1f}%</div></td>
        </tr>
      </table>

      <h2>1. What This Forecast Means for Your Business</h2>
      <ul>{takeaways_li}</ul>
      <img src="{chart_paths['revenue_forecast'].name}" />

      <h2>2. Month-by-Month Sales &amp; Inventory Plan</h2>
      <p>Use <b>Recommended Stock</b> (expected demand + 12% safety buffer) for purchasing, and <b>Conservative</b> sales for fixed expense budgeting.</p>
      <table class="data">
        <thead>
          <tr>
            <th>Month</th><th class="num">Expected Units</th><th class="num">Rec. Stock</th>
            <th class="num">Conservative</th><th class="num">Expected Sales</th>
            <th class="num">Upside</th><th class="num">vs Prior Year</th>
          </tr>
        </thead>
        <tbody>{month_rows}</tbody>
      </table>

      <h2>3. Channel Performance &amp; Method Benchmark</h2>
      <img src="{chart_paths['channels'].name}" />
      <table class="data">
        <thead>
          <tr>
            <th>Channel</th><th class="num">Last 6m Actual</th><th class="num">Next 6m Forecast</th>
            <th class="num">Change</th><th class="num">Share</th>
          </tr>
        </thead>
        <tbody>{channel_rows}</tbody>
      </table>
      <img src="{chart_paths['benchmark'].name}" />
      <table class="data">
        <thead>
          <tr><th>Method</th><th class="num">Avg Error %</th><th class="num">Avg Error $</th><th>Plain Note</th></tr>
        </thead>
        <tbody>{benchmark_rows}</tbody>
      </table>

      <h2>4. Holdout Accuracy Check &amp; Action Plan</h2>
      <img src="{chart_paths['backtest'].name}" />
      <ul>{actions_li}</ul>
    </body>
    </html>
    """

    archive = pymupdf.Archive(str(chart_paths["revenue_forecast"].parent))
    story = pymupdf.Story(html=html_content, archive=archive)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)

    writer = pymupdf.DocumentWriter(str(output_path))
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev, None)
        writer.end_page()
    writer.close()


def generate_html_document(output_path: Path, bundle: BusinessForecastBundle) -> None:
    """Write a bespoke editorial interactive web forecast report with What-If simulator & CSV upload."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "businessName": bundle.business_name,
        "historyMonths": bundle.history_months,
        "historyRevenue": bundle.history_total_revenue,
        "historyUnits": bundle.history_total_units,
        "forecastMonths": bundle.forecast_months,
        "monthlyTotals": [asdict(m) for m in bundle.monthly_totals],
        "channelForecasts": [asdict(c) for c in bundle.channel_forecasts],
        "channelSummaries": [asdict(c) for c in bundle.channel_summaries],
        "backtestPoints": [asdict(b) for b in bundle.backtest_points],
        "benchmarks": [asdict(bm) for bm in bundle.model_benchmarks],
    }
    payload_json = json.dumps(payload).replace("</", "<\\/")

    hist_spark = _sparkline_svg(bundle.history_total_revenue[-12:], "#0E7C66")
    fc_spark = _sparkline_svg([m.base_revenue for m in bundle.monthly_totals], "#B45309")

    channel_rows = "\n".join(
        f"""
        <tr>
          <td><div class="entity-cell">{CHANNEL_SVGS.get(c.channel, '')}<strong>{html.escape(c.channel)}</strong></div></td>
          <td class="num mono muted">${c.last_6m_revenue:,.0f}</td>
          <td class="num mono"><strong>${c.next_6m_base_revenue:,.0f}</strong></td>
          <td class="num mono {'pos' if c.expected_growth_pct >= 0 else 'neg'}">{'▲' if c.expected_growth_pct >= 0 else '▼'} {c.expected_growth_pct:+.1f}%</td>
          <td class="num">
            <div class="share-cell">
              <span class="mono">{c.share_of_forecast_pct:.1f}%</span>
              <div class="mini-bar-track"><div class="mini-bar" style="width:{min(100, c.share_of_forecast_pct * 1.6):.0f}%"></div></div>
            </div>
          </td>
          <td class="num mono">{c.next_6m_base_units:,}</td>
        </tr>
        """
        for c in bundle.channel_summaries
    )

    benchmark_rows = "\n".join(
        f"""
        <tr class="{'selected-row' if bm.is_selected else ''}">
          <td>
            <strong>{html.escape(bm.model_name)}</strong>
            {'<span class="win-badge">WINNER</span>' if bm.is_selected else ''}
          </td>
          <td class="num mono">&plusmn;{bm.mape_pct:.1f}%</td>
          <td class="num mono">&plusmn;${bm.mae_usd:,.0f}</td>
          <td class="muted">{html.escape(bm.plain_note)}</td>
        </tr>
        """
        for bm in bundle.model_benchmarks
    )

    takeaways_html = "\n".join(f"<li>{html.escape(t)}</li>" for t in bundle.owner_takeaways)
    actions_html = "\n".join(
        f"""
        <div class="action-card">
          <div class="action-tag">{html.escape(a['when'])}</div>
          <h3>{html.escape(a['area'])}</h3>
          <p>{html.escape(a['recommendation'])}</p>
        </div>
        """
        for a in bundle.action_plan
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(bundle.business_name)} — Interactive Business Owner Forecast</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg: #F7F6F3;
      --surface: #FFFFFF;
      --surface-soft: #FAF9F6;
      --border: #E7E5DF;
      --ink: #141619;
      --muted: #646873;
      --accent: #0E7C66;
      --amber: #B45309;
      --pos: #0E7C66;
      --pos-bg: #E6F4F0;
      --neg: #C2410C;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }}
    .mono {{ font-family: "JetBrains Mono", ui-monospace, monospace; font-variant-numeric: tabular-nums; }}
    .nav {{
      background: #141619;
      color: #F7F6F3;
      padding: 11px 24px;
      font-size: 0.85rem;
      display: flex;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
      align-items: center;
      border-bottom: 1px solid #26292E;
    }}
    .brand-lockup {{ display: flex; align-items: center; gap: 9px; font-weight: 700; color: #FFFFFF; }}
    .nav-links {{ display: flex; gap: 20px; flex-wrap: wrap; align-items: center; }}
    .nav a {{ color: #A1A6B3; text-decoration: none; font-weight: 600; font-size: 0.84rem; }}
    .nav a:hover {{ color: #FFFFFF; }}
    .nav a.active {{ color: #FFFFFF; border-bottom: 2px solid #0E7C66; padding-bottom: 2px; }}
    .masthead {{
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 28px 24px 26px;
      background-image: radial-gradient(#E2DFD7 1px, transparent 1px);
      background-size: 20px 20px;
    }}
    .masthead-inner {{
      max-width: 1180px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      flex-wrap: wrap;
      gap: 18px;
    }}
    .title-group {{ display: flex; align-items: center; gap: 15px; }}
    .eyebrow {{
      display: inline-block;
      font-size: 0.72rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--amber);
      background: #FEF3C7;
      padding: 2px 8px;
      border-radius: 6px;
      margin-bottom: 5px;
    }}
    h1 {{ margin: 0 0 4px; font-size: 1.82rem; letter-spacing: -0.03em; font-weight: 800; }}
    .subtitle {{ margin: 0; color: var(--muted); font-size: 0.9rem; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 9px; }}
    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 9px 14px;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      text-decoration: none;
      font-weight: 700;
      font-size: 0.83rem;
      cursor: pointer;
    }}
    .btn:hover {{ background: var(--surface-soft); border-color: #C7C3B8; }}
    .btn-primary {{ background: var(--ink); border-color: var(--ink); color: #FFFFFF; }}
    .btn-primary:hover {{ background: #26292E; }}
    .container {{ max-width: 1180px; margin: 22px auto 0; padding: 0 20px 56px; }}
    .bento-top {{ display: grid; grid-template-columns: 1.25fr 1fr 1fr 1fr; gap: 14px; margin-bottom: 18px; }}
    @media (max-width: 1020px) {{ .bento-top {{ grid-template-columns: repeat(2, 1fr); }} }}
    @media (max-width: 600px) {{ .bento-top {{ grid-template-columns: 1fr; }} }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
      margin-bottom: 18px;
      box-shadow: 0 1px 3px rgba(20, 22, 25, 0.04);
    }}
    .kpi-card {{ margin-bottom: 0; display: flex; flex-direction: column; justify-content: space-between; }}
    .kpi-featured {{ background: #141619; color: #FFFFFF; border-color: #141619; }}
    .kpi-featured .kpi-lbl, .kpi-featured .kpi-sub {{ color: #A1A6B3; }}
    .kpi-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }}
    .kpi-lbl {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 6px; font-weight: 700; }}
    .kpi-val {{ font-size: 1.62rem; font-weight: 800; margin-bottom: 4px; letter-spacing: -0.025em; }}
    .kpi-sub {{ font-size: 0.81rem; color: var(--muted); }}
    .delta-pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.73rem; font-weight: 700; background: var(--pos-bg); color: var(--pos); }}
    h2 {{ margin: 0 0 12px; font-size: 1.06rem; font-weight: 800; letter-spacing: -0.01em; }}
    .sim-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; align-items: end; }}
    .sim-field label {{ display: block; font-size: 0.78rem; font-weight: 700; color: var(--muted); margin-bottom: 6px; text-transform: uppercase; letter-spacing: 0.03em; }}
    .sim-field select, .sim-field input[type="range"], .sim-field input[type="file"] {{ width: 100%; accent-color: #0E7C66; }}
    .sim-field select {{ padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px; font-size: 0.89rem; background: var(--surface-soft); font-family: inherit; }}
    .sim-note {{ font-size: 0.82rem; color: var(--muted); margin-top: 10px; }}
    .chart-box {{ position: relative; height: 320px; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; margin-bottom: 18px; }}
    img.chart {{ width: 100%; height: auto; border-radius: 8px; border: 1px solid var(--border); }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }}
    th {{ background: var(--surface-soft); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); font-weight: 700; }}
    tbody tr:hover {{ background: var(--surface-soft); }}
    tr.selected-row {{ background: #F0FAF7; }}
    th.num, td.num {{ text-align: right; }}
    .muted {{ color: var(--muted); }}
    .pos {{ color: var(--pos); font-weight: 700; }}
    .neg {{ color: var(--neg); font-weight: 700; }}
    .entity-cell {{ display: flex; align-items: center; gap: 8px; }}
    .share-cell {{ display: inline-flex; flex-direction: column; align-items: flex-end; gap: 4px; min-width: 72px; }}
    .mini-bar-track {{ width: 68px; height: 5px; background: #EFECE5; border-radius: 999px; overflow: hidden; }}
    .mini-bar {{ height: 100%; border-radius: 999px; background: #0E7C66; }}
    .win-badge {{ display: inline-block; margin-left: 6px; padding: 2px 7px; border-radius: 999px; font-size: 0.68rem; font-weight: 800; background: #0E7C66; color: #FFFFFF; }}
    .action-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }}
    .action-card {{ border: 1px solid var(--border); border-radius: 11px; padding: 15px 17px; background: var(--surface-soft); }}
    .action-card h3 {{ margin: 7px 0; font-size: 0.98rem; }}
    .action-card p {{ margin: 0; font-size: 0.89rem; color: var(--muted); }}
    .action-tag {{ display: inline-block; font-size: 0.72rem; font-weight: 800; color: var(--amber); background: #FEF3C7; padding: 2px 8px; border-radius: 999px; }}
    .pill-btn {{ padding: 7px 12px; border-radius: 8px; border: 1px solid var(--border); background: var(--surface-soft); font-weight: 700; font-size: 0.81rem; cursor: pointer; font-family: inherit; }}
    .pill-btn:hover {{ background: #ECEAE4; }}
  </style>
</head>
<body>
  <nav class="nav">
    <div class="nav-links">
      <span class="brand-lockup">{NEXLEVR_EMBLEM_SVG} Nexlevr Analytics</span>
      <a href="../index.html">Quest 1: Weekly Pipeline</a>
      <a class="active" href="index.html">Quest 2: Business Forecast</a>
      <a href="slides.html">Quest 2: Owner Slides</a>
    </div>
  </nav>

  <section class="masthead">
    <div class="masthead-inner">
      <div class="title-group">
        {CEDAR_BEAN_LOGO_SVG}
        <div>
          <span class="eyebrow">Business Owner Forecast &bull; Quest 2</span>
          <h1 id="pageTitle">{html.escape(bundle.business_name)} &mdash; 6-Month Outlook</h1>
          <p class="subtitle">Plain-language sales, inventory &amp; What-If planning simulator (<span class="mono">{html.escape(bundle.forecast_months[0])}</span> to <span class="mono">{html.escape(bundle.forecast_months[-1])}</span>)</p>
        </div>
      </div>
      <div class="actions">
        <a class="btn btn-primary" href="slides.html">Open Owner Slides &rarr;</a>
        <a class="btn" href="downloads/Business_Owner_Forecast_Report.pdf" download>Report (.pdf)</a>
        <a class="btn" href="downloads/Business_Owner_Forecast_Slides.pdf" download>Slides (.pdf)</a>
        <a class="btn" href="downloads/sales_demand_forecast.xlsx" download>Excel (.xlsx)</a>
      </div>
    </div>
  </section>

  <div class="container">
    <section class="bento-top">
      <div class="card kpi-card kpi-featured">
        <div>
          <div class="kpi-lbl">Simulated 6-Month Sales</div>
          <div class="kpi-val mono" id="kpiBase">${bundle.next_6m_base_revenue:,.0f}</div>
        </div>
        <div class="kpi-sub">
          <span class="delta-pill" id="kpiSub">&#9650; {bundle.next_6m_growth_pct:+.1f}% vs same 6m last year</span>
        </div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-top">
          <div>
            <div class="kpi-lbl">Conservative Budget Floor</div>
            <div class="kpi-val mono" id="kpiCons">${bundle.next_6m_conservative_revenue:,.0f}</div>
          </div>
          {hist_spark}
        </div>
        <div class="kpi-sub">Safe baseline for fixed expenses</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-top">
          <div>
            <div class="kpi-lbl">Upside Potential</div>
            <div class="kpi-val mono" id="kpiUp">${bundle.next_6m_upside_revenue:,.0f}</div>
          </div>
          {fc_spark}
        </div>
        <div class="kpi-sub">If spring demand outperforms</div>
      </div>
      <div class="card kpi-card">
        <div>
          <div class="kpi-lbl">Backtest Accuracy</div>
          <div class="kpi-val mono pos" id="kpiMape">&plusmn;{bundle.backtest_mape_pct:.1f}%</div>
        </div>
        <div class="kpi-sub">Beat naive baselines on 4m holdout</div>
      </div>
    </section>

    <section class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <h2 style="margin:0;">Interactive What-If Business Simulator &amp; Custom CSV Tester</h2>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button type="button" class="pill-btn" id="downloadTemplateBtn">Download CSV Template</button>
          <button type="button" class="pill-btn" id="resetSimBtn">Reset Defaults</button>
        </div>
      </div>
      <div class="sim-grid">
        <div class="sim-field">
          <label for="channelSelect">Sales Channel Filter</label>
          <select id="channelSelect">
            <option value="ALL">All Channels Combined</option>
            <option value="Online Store">Online Store</option>
            <option value="Retail Shop">Retail Shop</option>
            <option value="Subscriptions">Subscriptions</option>
          </select>
        </div>
        <div class="sim-field">
          <label for="growthSlider">Promo / Growth Adjustment: <strong class="mono" id="growthVal">+0%</strong></label>
          <input id="growthSlider" type="range" min="-15" max="25" step="1" value="0" />
        </div>
        <div class="sim-field">
          <label for="bufferSlider">Inventory Safety Buffer: <strong class="mono" id="bufferVal">12%</strong></label>
          <input id="bufferSlider" type="range" min="5" max="25" step="1" value="12" />
        </div>
        <div class="sim-field">
          <label for="csvUpload">Try Your Own CSV (month, revenue_usd, units_sold)</label>
          <input id="csvUpload" type="file" accept=".csv" />
        </div>
      </div>
      <div class="sim-note" id="simStatus">Showing Cedar &amp; Bean Roastery forecast. Move any slider or upload your own CSV to recalculate live.</div>
    </section>

    <section class="card">
      <h2>24-Month History &amp; 6-Month Forecast Fan</h2>
      <div class="chart-box"><canvas id="liveForecastChart"></canvas></div>
    </section>

    <section class="card table-wrap">
      <h2>Month-by-Month Sales &amp; Stock Plan (Live Simulator Output)</h2>
      <table>
        <thead>
          <tr>
            <th>Month</th><th class="num">Expected Units</th><th class="num" id="stockColHead">Rec. Stock (+12%)</th>
            <th class="num">Conservative</th><th class="num">Expected Sales</th><th class="num">Upside</th>
          </tr>
        </thead>
        <tbody id="monthlyTableBody"></tbody>
      </table>
    </section>

    <section class="card">
      <h2>What This Means in Plain English</h2>
      <ul style="margin:0;padding-left:18px;">{takeaways_html}</ul>
    </section>

    <section class="grid-2">
      <div class="card" style="margin-bottom:0;">
        <h2>Channel Growth Outlook</h2>
        <img class="chart" src="charts/channel_demand_outlook.png" alt="Channel Demand Outlook" />
      </div>
      <div class="card" style="margin-bottom:0;">
        <h2>Why We Chose This Method</h2>
        <img class="chart" src="charts/model_benchmark.png" alt="Model Benchmark Comparison" />
      </div>
    </section>

    <section class="grid-2">
      <div class="card table-wrap" style="margin-bottom:0;">
        <h2>6-Month Channel Breakdown</h2>
        <table>
          <thead>
            <tr>
              <th>Channel</th><th class="num">Last 6m</th><th class="num">Next 6m</th>
              <th class="num">Change</th><th class="num">Share</th><th class="num">Units</th>
            </tr>
          </thead>
          <tbody>{channel_rows}</tbody>
        </table>
      </div>
      <div class="card table-wrap" style="margin-bottom:0;">
        <h2>Method Accuracy Comparison (4m Holdout)</h2>
        <table>
          <thead>
            <tr><th>Method</th><th class="num">Avg Error %</th><th class="num">Avg Error $</th><th>Plain Explanation</th></tr>
          </thead>
          <tbody>{benchmark_rows}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Practical Action Plan for the Owner</h2>
      <div class="action-grid">{actions_html}</div>
    </section>
  </div>

  <script>
    const BASE_DATA = {payload_json};
    let customMode = false;
    let customHistoryMonths = [];
    let customHistoryRev = [];
    let customForecast = [];
    let forecastChart = null;

    const DARK_TOOLTIP = {{
      backgroundColor: "#141619",
      titleColor: "#FFFFFF",
      bodyColor: "#E7E5DF",
      padding: 10,
      cornerRadius: 8
    }};

    function fmtUsd(v) {{ return "$" + Math.round(v).toLocaleString(); }}

    function computeActiveForecast() {{
      const ch = document.getElementById("channelSelect").value;
      const growthMult = 1 + Number(document.getElementById("growthSlider").value) / 100;
      const bufferMult = 1 + Number(document.getElementById("bufferSlider").value) / 100;

      if (customMode) {{
        const rows = customForecast.map(r => {{
          const baseRev = r.base_revenue * growthMult;
          const consRev = r.conservative_revenue * growthMult;
          const upRev = r.upside_revenue * growthMult;
          const units = Math.max(1, Math.round(r.base_units * growthMult));
          return {{
            month: r.month,
            base_units: units,
            recommended_stock_units: Math.round(units * bufferMult),
            conservative_revenue: consRev,
            base_revenue: baseRev,
            upside_revenue: upRev
          }};
        }});
        return {{ histMonths: customHistoryMonths, histRev: customHistoryRev, rows }};
      }}

      let rows;
      if (ch === "ALL") {{
        rows = BASE_DATA.monthlyTotals.map(m => {{
          const units = Math.max(1, Math.round(m.base_units * growthMult));
          return {{
            month: m.month,
            base_units: units,
            recommended_stock_units: Math.round(units * bufferMult),
            conservative_revenue: m.conservative_revenue * growthMult,
            base_revenue: m.base_revenue * growthMult,
            upside_revenue: m.upside_revenue * growthMult
          }};
        }});
      }} else {{
        rows = BASE_DATA.channelForecasts
          .filter(c => c.channel === ch)
          .map(c => {{
            const units = Math.max(1, Math.round(c.base_units * growthMult));
            return {{
              month: c.month,
              base_units: units,
              recommended_stock_units: Math.round(units * bufferMult),
              conservative_revenue: c.conservative_revenue * growthMult,
              base_revenue: c.base_revenue * growthMult,
              upside_revenue: c.upside_revenue * growthMult
            }};
          }});
      }}
      return {{ histMonths: BASE_DATA.historyMonths, histRev: BASE_DATA.historyRevenue, rows }};
    }}

    function renderSimulator() {{
      const gVal = Number(document.getElementById("growthSlider").value);
      const bVal = Number(document.getElementById("bufferSlider").value);
      document.getElementById("growthVal").textContent = `${{gVal >= 0 ? "+" : ""}}${{gVal}}%`;
      document.getElementById("bufferVal").textContent = `${{bVal}}%`;
      document.getElementById("stockColHead").textContent = `Rec. Stock (+${{bVal}}%)`;

      const {{ histMonths, histRev, rows }} = computeActiveForecast();
      const totBase = rows.reduce((s, r) => s + r.base_revenue, 0);
      const totCons = rows.reduce((s, r) => s + r.conservative_revenue, 0);
      const totUp = rows.reduce((s, r) => s + r.upside_revenue, 0);

      document.getElementById("kpiBase").textContent = fmtUsd(totBase);
      document.getElementById("kpiCons").textContent = fmtUsd(totCons);
      document.getElementById("kpiUp").textContent = fmtUsd(totUp);

      document.getElementById("monthlyTableBody").innerHTML = rows.map(r => `
        <tr>
          <td><strong class="mono">${{r.month}}</strong></td>
          <td class="num mono">${{r.base_units.toLocaleString()}}</td>
          <td class="num mono">${{r.recommended_stock_units.toLocaleString()}}</td>
          <td class="num mono muted">${{fmtUsd(r.conservative_revenue)}}</td>
          <td class="num mono"><strong>${{fmtUsd(r.base_revenue)}}</strong></td>
          <td class="num mono">${{fmtUsd(r.upside_revenue)}}</td>
        </tr>
      `).join("");

      if (typeof Chart !== "undefined") {{
        const ch = document.getElementById("channelSelect").value;
        const showHist = (customMode || ch === "ALL");
        const labels = showHist ? [...histMonths, ...rows.map(r => r.month)] : rows.map(r => r.month);
        const histPad = showHist ? [...histRev, ...rows.map(() => null)] : [];
        const prefixNulls = showHist ? histMonths.slice(0, -1).map(() => null) : [];
        const anchor = showHist ? [histRev[histRev.length - 1]] : [];

        const baseSeries = [...prefixNulls, ...anchor, ...rows.map(r => Math.round(r.base_revenue))];
        const consSeries = [...prefixNulls, ...anchor, ...rows.map(r => Math.round(r.conservative_revenue))];
        const upSeries = [...prefixNulls, ...anchor, ...rows.map(r => Math.round(r.upside_revenue))];

        const datasets = [];
        if (showHist) {{
          datasets.push({{
            label: "Actual Sales",
            data: histPad,
            borderColor: "#141619",
            backgroundColor: "#141619",
            borderWidth: 2.3,
            pointRadius: 2.5,
            tension: 0.2
          }});
        }}
        datasets.push(
          {{
            label: "Upside Range",
            data: upSeries,
            borderColor: "rgba(14, 124, 102, 0.25)",
            backgroundColor: "rgba(14, 124, 102, 0.14)",
            borderWidth: 1,
            pointRadius: 0,
            fill: "+1",
            tension: 0.25
          }},
          {{
            label: "Conservative Floor",
            data: consSeries,
            borderColor: "rgba(14, 124, 102, 0.25)",
            borderWidth: 1,
            pointRadius: 0,
            fill: false,
            tension: 0.25
          }},
          {{
            label: "Expected Forecast",
            data: baseSeries,
            borderColor: "#0E7C66",
            borderDash: [6, 4],
            borderWidth: 2.7,
            pointRadius: 4,
            tension: 0.25
          }}
        );

        if (forecastChart) forecastChart.destroy();
        forecastChart = new Chart(document.getElementById("liveForecastChart"), {{
          type: "line",
          data: {{ labels, datasets }},
          options: {{
            responsive: true,
            maintainAspectRatio: false,
            interaction: {{ mode: "index", intersect: false }},
            plugins: {{ legend: {{ position: "bottom", labels: {{ usePointStyle: true, boxWidth: 8 }} }}, tooltip: DARK_TOOLTIP }},
            scales: {{
              x: {{ grid: {{ display: false }} }},
              y: {{
                beginAtZero: true,
                border: {{ display: false }},
                grid: {{ color: "#ECEAE4" }},
                ticks: {{ callback: v => `$${{Number(v).toLocaleString()}}` }}
              }}
            }}
          }}
        }});
      }}
    }}

    function parseAndForecastCsv(csvText) {{
      const lines = csvText.trim().split(/\\r?\\n/).filter(Boolean);
      if (lines.length < 7) throw new Error("Please provide at least 6 monthly rows.");
      const headers = lines[0].split(",").map(h => h.trim().toLowerCase());
      const mIdx = headers.indexOf("month");
      const rIdx = headers.indexOf("revenue_usd");
      const uIdx = headers.indexOf("units_sold");
      if (mIdx === -1 || rIdx === -1) throw new Error("CSV must include 'month' and 'revenue_usd' columns.");

      const byMonth = new Map();
      for (let i = 1; i < lines.length; i++) {{
        const cols = lines[i].split(",").map(c => c.trim());
        const m = cols[mIdx];
        const rev = parseFloat(cols[rIdx]);
        const units = uIdx !== -1 ? parseFloat(cols[uIdx]) : Math.max(1, rev / 30);
        if (!m || isNaN(rev)) continue;
        const prev = byMonth.get(m) || {{ rev: 0, units: 0 }};
        byMonth.set(m, {{ rev: prev.rev + rev, units: prev.units + (isNaN(units) ? 0 : units) }});
      }}
      const months = Array.from(byMonth.keys()).sort();
      if (months.length < 6) throw new Error("Need at least 6 distinct months in CSV.");

      const revs = months.map(m => byMonth.get(m).rev);
      const units = months.map(m => byMonth.get(m).units);
      const n = months.length;
      const meanX = (n - 1) / 2;
      const meanY = revs.reduce((a, b) => a + b, 0) / n;
      const meanU = units.reduce((a, b) => a + b, 0) / n;
      let num = 0, den = 0, numU = 0;
      for (let i = 0; i < n; i++) {{
        num += (i - meanX) * (revs[i] - meanY);
        numU += (i - meanX) * (units[i] - meanU);
        den += (i - meanX) * (i - meanX);
      }}
      const slope = den > 0 ? num / den : 0;
      const intercept = meanY - slope * meanX;
      const slopeU = den > 0 ? numU / den : 0;
      const interceptU = meanU - slopeU * meanX;

      const seas = new Map();
      months.forEach((m, i) => {{
        const cal = Number(m.split("-")[1]);
        const tr = Math.max(1, intercept + slope * i);
        const arr = seas.get(cal) || [];
        arr.push(revs[i] / tr);
        seas.set(cal, arr);
      }});
      const idxMap = new Map();
      for (let c = 1; c <= 12; c++) {{
        const arr = seas.get(c);
        idxMap.set(c, arr ? arr.reduce((a, b) => a + b, 0) / arr.length : 1);
      }}

      const [lastY, lastM] = months[n - 1].split("-").map(Number);
      const fcRows = [];
      for (let h = 1; h <= 6; h++) {{
        const totM = lastY * 12 + (lastM - 1) + h;
        const ny = Math.floor(totM / 12);
        const nm = (totM % 12) + 1;
        const ym = `${{ny}}-${{String(nm).padStart(2, "0")}}`;
        const sFactor = idxMap.get(nm) || 1;
        const predRev = Math.max(1, (intercept + slope * (n - 1 + h)) * sFactor);
        const predUnits = Math.max(1, Math.round((interceptU + slopeU * (n - 1 + h)) * sFactor));
        fcRows.push({{
          month: ym,
          base_units: predUnits,
          base_revenue: predRev,
          conservative_revenue: predRev * 0.92,
          upside_revenue: predRev * 1.08
        }});
      }}

      customMode = true;
      customHistoryMonths = months;
      customHistoryRev = revs;
      customForecast = fcRows;
      document.getElementById("channelSelect").disabled = true;
      document.getElementById("simStatus").textContent = `Custom CSV loaded (${{months.length}} months: ${{months[0]}} to ${{months[n - 1]}}). Forecast updated live!`;
      renderSimulator();
    }}

    ["channelSelect", "growthSlider", "bufferSlider"].forEach(id => {{
      document.getElementById(id).addEventListener("input", renderSimulator);
    }});

    document.getElementById("resetSimBtn").addEventListener("click", () => {{
      customMode = false;
      document.getElementById("channelSelect").disabled = false;
      document.getElementById("channelSelect").value = "ALL";
      document.getElementById("growthSlider").value = "0";
      document.getElementById("bufferSlider").value = "12";
      document.getElementById("csvUpload").value = "";
      document.getElementById("simStatus").textContent = "Showing Cedar & Bean Roastery forecast. Move any slider or upload your own CSV to recalculate live.";
      renderSimulator();
    }});

    document.getElementById("downloadTemplateBtn").addEventListener("click", () => {{
      const rows = ["month,revenue_usd,units_sold"];
      BASE_DATA.historyMonths.forEach((m, i) => rows.push(`${{m}},${{BASE_DATA.historyRevenue[i]}},${{BASE_DATA.historyUnits[i]}}`));
      const blob = new Blob([rows.join("\\n")], {{ type: "text/csv" }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "forecast_template.csv";
      a.click();
      URL.revokeObjectURL(url);
    }});

    document.getElementById("csvUpload").addEventListener("change", (e) => {{
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {{
        try {{
          parseAndForecastCsv(String(reader.result));
        }} catch (err) {{
          document.getElementById("simStatus").textContent = "CSV error: " + err.message;
        }}
      }};
      reader.readAsText(file);
    }});

    renderSimulator();
  </script>
</body>
</html>
"""
    output_path.write_text(page, encoding="utf-8")
