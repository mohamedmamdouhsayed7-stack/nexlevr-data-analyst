"""Interactive browser slide deck (HTML) and 16:9 PDF presentation generator."""

from __future__ import annotations

import html
from pathlib import Path

import pymupdf

from .forecaster import BusinessForecastBundle


def _build_slide_sections(bundle: BusinessForecastBundle) -> list[tuple[str, str]]:
    """Return ordered (title, body_html) pairs shared across HTML and PDF slides."""
    month_rows = "".join(
        f"""
        <tr>
          <td><b>{html.escape(m.month)}</b></td>
          <td class="num">{m.base_units:,}</td>
          <td class="num">{m.recommended_stock_units:,}</td>
          <td class="num">${m.conservative_revenue:,.0f}</td>
          <td class="num"><b>${m.base_revenue:,.0f}</b></td>
          <td class="num">${m.upside_revenue:,.0f}</td>
        </tr>
        """
        for m in bundle.monthly_totals
    )

    ch_rows = "".join(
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

    bm_rows = "".join(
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

    actions_list = "".join(
        f"<li><b>{html.escape(a['area'])} ({html.escape(a['when'])}):</b> {html.escape(a['recommendation'])}</li>"
        for a in bundle.action_plan
    )

    return [
        (
            f"{bundle.business_name}: 6-Month Sales & Demand Forecast",
            f"""
            <p class="lead">Plain-language sales outlook, inventory guide, and cash-flow planning range for <b>{html.escape(bundle.forecast_months[0])} – {html.escape(bundle.forecast_months[-1])}</b>.</p>
            <div class="kpi-row">
              <div class="kpi-box"><div class="lbl">Expected 6m Sales</div><div class="val">${bundle.next_6m_base_revenue:,.0f}</div><div class="sub">{bundle.next_6m_growth_pct:+.1f}% vs last year</div></div>
              <div class="kpi-box"><div class="lbl">Conservative Floor</div><div class="val">${bundle.next_6m_conservative_revenue:,.0f}</div><div class="sub">Safe fixed-cost budget</div></div>
              <div class="kpi-box"><div class="lbl">Upside Potential</div><div class="val">${bundle.next_6m_upside_revenue:,.0f}</div><div class="sub">Strong spring promo case</div></div>
              <div class="kpi-box"><div class="lbl">Model Accuracy</div><div class="val">&plusmn;{bundle.backtest_mape_pct:.1f}%</div><div class="sub">Tested on last {len(bundle.backtest_points)} months</div></div>
            </div>
            """,
        ),
        (
            "What Changed Over the Last 24 Months",
            f"""
            <ul>
              <li>Steady underlying growth of <b>{bundle.monthly_growth_rate_pct:+.1f}% per month</b> across all channels.</li>
              <li>Clear seasonal pattern: <b>{html.escape(bundle.peak_month_label)}</b> peaks at <b>{bundle.peak_month_lift_pct:+.1f}%</b> above average, while <b>{html.escape(bundle.low_month_label)}</b> dips to <b>{bundle.low_month_dip_pct:+.1f}%</b>.</li>
              <li>Why it matters: Q1 budgets should follow seasonal demand—not December holiday volume.</li>
            </ul>
            <img class="slide-chart" src="charts/total_revenue_forecast.png" alt="Sales History and Forecast" />
            """,
        ),
        (
            "Can You Trust This Forecast? (Real-World Check)",
            f"""
            <p>We hid the last <b>{len(bundle.backtest_points)} months</b> of actual sales and tested whether the model could predict them blindly.</p>
            <ul>
              <li>Average monthly accuracy: within <b>&plusmn;{bundle.backtest_mape_pct:.1f}%</b> (about <b>&plusmn;${bundle.backtest_mae_usd:,.0f}</b> per month).</li>
              <li>This gives us a reliable planning band for inventory and cash budgeting.</li>
            </ul>
            <img class="slide-chart" src="charts/backtest_accuracy.png" alt="Accuracy Backtest" />
            """,
        ),
        (
            "Why This Method Beat Simpler Rules of Thumb",
            f"""
            <p>We tested three methods on the exact same 4-month holdout period. Selecting Seasonal-Trend cut forecast error cleanly:</p>
            <table>
              <thead><tr><th>Method</th><th class="num">Avg Error %</th><th class="num">Avg Error $</th><th>Plain Takeaway</th></tr></thead>
              <tbody>{bm_rows}</tbody>
            </table>
            <img class="slide-chart" src="charts/model_benchmark.png" alt="Model Benchmark" />
            """,
        ),
        (
            "Month-by-Month Sales & Inventory Numbers",
            f"""
            <p>Order <b>Recommended Stock</b> (expected units + 12% safety buffer) and budget fixed expenses around the <b>Conservative</b> column.</p>
            <table>
              <thead>
                <tr><th>Month</th><th class="num">Expected Units</th><th class="num">Rec. Stock (+12%)</th><th class="num">Conservative</th><th class="num">Expected Sales</th><th class="num">Upside</th></tr>
              </thead>
              <tbody>{month_rows}</tbody>
            </table>
            """,
        ),
        (
            "Where Growth Comes From (By Sales Channel)",
            f"""
            <div class="two-col">
              <div>
                <table>
                  <thead><tr><th>Channel</th><th class="num">Last 6m</th><th class="num">Next 6m</th><th class="num">Change</th><th class="num">Share</th></tr></thead>
                  <tbody>{ch_rows}</tbody>
                </table>
              </div>
              <div>
                <img class="slide-chart" src="charts/channel_demand_outlook.png" alt="Channel Outlook" />
              </div>
            </div>
            """,
        ),
        (
            "Three Practical Decisions for the Next 6 Months",
            f"""
            <ul class="big-list">{actions_list}</ul>
            <p class="footer-note">Prepared from 24 months of sales history &bull; Try interactive What-If scenarios in the Forecast Document tab.</p>
            """,
        ),
    ]


def generate_html_slides(output_path: Path, bundle: BusinessForecastBundle) -> None:
    """Write a responsive keyboard-navigable HTML slide deck with progress bar and dots."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    slides = _build_slide_sections(bundle)

    slides_html = "\n".join(
        f"""
        <section class="slide {'active' if idx == 0 else ''}" data-idx="{idx}">
          <div class="slide-header">
            <span class="slide-tag">Slide {idx + 1} of {len(slides)}</span>
            <h2>{title}</h2>
          </div>
          <div class="slide-body">{body}</div>
        </section>
        """
        for idx, (title, body) in enumerate(slides)
    )

    dots_html = "".join(
        f'<button type="button" class="dot {"active" if i == 0 else ""}" data-slide="{i}" aria-label="Slide {i + 1}"></button>'
        for i in range(len(slides))
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(bundle.business_name)} — Owner Forecast Slides</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: radial-gradient(circle at top, #1e293b 0%, #020617 100%);
      color: #0f172a;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }}
    .topbar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 10px 24px;
      color: #e2e8f0;
      font-size: 0.86rem;
      border-bottom: 1px solid #1e293b;
      flex-wrap: wrap;
      gap: 10px;
    }}
    .topbar a {{ color: #93c5fd; text-decoration: none; font-weight: 600; margin-right: 14px; }}
    .progress-track {{ height: 3px; background: #1e293b; width: 100%; }}
    .progress-fill {{ height: 100%; background: #3b82f6; width: {100 / len(slides):.2f}%; transition: width 0.25s ease; }}
    .stage {{
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }}
    .slide {{
      display: none;
      width: 100%;
      max-width: 1060px;
      min-height: 590px;
      background: #ffffff;
      border-radius: 18px;
      padding: 36px 44px;
      box-shadow: 0 28px 70px rgba(0, 0, 0, 0.5);
      flex-direction: column;
      justify-content: space-between;
    }}
    .slide.active {{ display: flex; }}
    .slide-tag {{
      display: inline-block;
      font-size: 0.74rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: #2563eb;
      background: #dbeafe;
      padding: 3px 9px;
      border-radius: 999px;
      margin-bottom: 8px;
    }}
    h2 {{ margin: 0 0 16px; font-size: 1.75rem; color: #0f172a; letter-spacing: -0.02em; }}
    .slide-body {{ flex: 1; font-size: 1rem; line-height: 1.55; }}
    .lead {{ font-size: 1.12rem; color: #334155; margin-bottom: 24px; }}
    .kpi-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 16px; margin-top: 20px; }}
    .kpi-box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-top: 3px solid #2563eb; border-radius: 12px; padding: 18px; }}
    .kpi-box .lbl {{ font-size: 0.75rem; text-transform: uppercase; color: #64748b; font-weight: 700; }}
    .kpi-box .val {{ font-size: 1.68rem; font-weight: 800; margin: 6px 0 4px; color: #0f172a; }}
    .kpi-box .sub {{ font-size: 0.84rem; color: #475569; }}
    .slide-chart {{ width: 100%; max-height: 295px; object-fit: contain; margin-top: 10px; border: 1px solid #e2e8f0; border-radius: 8px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; margin-top: 10px; }}
    th, td {{ padding: 8px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; }}
    th {{ background: #f8fafc; font-size: 0.76rem; text-transform: uppercase; color: #475569; }}
    th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: center; }}
    @media (max-width: 820px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
    .big-list li {{ margin-bottom: 16px; font-size: 1.05rem; }}
    .footer-note {{ margin-top: 24px; color: #64748b; font-size: 0.88rem; }}
    .controls {{
      display: flex;
      justify-content: center;
      align-items: center;
      gap: 14px;
      padding: 12px 20px 22px;
      flex-wrap: wrap;
    }}
    .nav-btn {{
      padding: 9px 18px;
      border-radius: 8px;
      border: 1px solid #334155;
      background: #1e293b;
      color: #ffffff;
      font-weight: 600;
      cursor: pointer;
    }}
    .nav-btn:hover {{ background: #2563eb; border-color: #2563eb; }}
    .dots {{ display: flex; gap: 8px; align-items: center; }}
    .dot {{ width: 10px; height: 10px; border-radius: 999px; border: none; background: #475569; cursor: pointer; padding: 0; }}
    .dot.active {{ background: #60a5fa; width: 22px; }}
    #counter {{ color: #cbd5e1; font-size: 0.88rem; }}
  </style>
</head>
<body>
  <div class="topbar">
    <div>
      <a href="../index.html">Quest 1: Weekly Pipeline</a>
      <a href="index.html">Quest 2: Forecast Document &amp; Simulator</a>
      <a href="downloads/Business_Owner_Forecast_Slides.pdf" download>Download Slides (.pdf)</a>
    </div>
    <span>Use &larr; / &rarr; arrow keys or dots to navigate</span>
  </div>
  <div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>
  <main class="stage">
    {slides_html}
  </main>
  <div class="controls">
    <button id="prevBtn" class="nav-btn" type="button">&larr; Previous</button>
    <div class="dots">{dots_html}</div>
    <span id="counter">1 / {len(slides)}</span>
    <button id="nextBtn" class="nav-btn" type="button">Next &rarr;</button>
  </div>
  <script>
    const slides = Array.from(document.querySelectorAll(".slide"));
    const dots = Array.from(document.querySelectorAll(".dot"));
    let current = 0;
    function show(idx) {{
      current = Math.max(0, Math.min(slides.length - 1, idx));
      slides.forEach((s, i) => s.classList.toggle("active", i === current));
      dots.forEach((d, i) => d.classList.toggle("active", i === current));
      document.getElementById("counter").textContent = `${{current + 1}} / ${{slides.length}}`;
      document.getElementById("progressFill").style.width = `${{((current + 1) / slides.length) * 100}}%`;
    }}
    document.getElementById("prevBtn").addEventListener("click", () => show(current - 1));
    document.getElementById("nextBtn").addEventListener("click", () => show(current + 1));
    dots.forEach(d => d.addEventListener("click", () => show(Number(d.dataset.slide))));
    document.addEventListener("keydown", e => {{
      if (e.key === "ArrowRight" || e.key === " ") show(current + 1);
      if (e.key === "ArrowLeft") show(current - 1);
    }});
  </script>
</body>
</html>
"""
    output_path.write_text(doc, encoding="utf-8")


def generate_pdf_slides(
    output_path: Path,
    bundle: BusinessForecastBundle,
    chart_paths: dict[str, Path],
) -> None:
    """Render a 16:9 widescreen PDF presentation deck (one slide per page)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    slides = _build_slide_sections(bundle)
    mediabox = pymupdf.Rect(0, 0, 842, 474)
    where = mediabox + (36, 26, -36, -26)
    archive = pymupdf.Archive(str(chart_paths["revenue_forecast"].parent))

    writer = pymupdf.DocumentWriter(str(output_path))
    for idx, (title, body) in enumerate(slides, start=1):
        body_for_pdf = body.replace('src="charts/', 'src="')
        slide_html = f"""
        <html>
        <head>
          <style>
            body {{ font-family: sans-serif; color: #0f172a; font-size: 10.5pt; line-height: 1.4; }}
            .tag {{ font-size: 8.5pt; color: #2563eb; font-weight: bold; text-transform: uppercase; }}
            h2 {{ font-size: 17pt; margin: 3pt 0 9pt; color: #0f172a; border-bottom: 1.5pt solid #cbd5e1; padding-bottom: 4pt; }}
            .lead {{ font-size: 11pt; color: #334155; margin-bottom: 12pt; }}
            .kpi-row {{ display: table; width: 100%; border-spacing: 8pt 0; margin-top: 10pt; }}
            .kpi-box {{ display: table-cell; width: 25%; border: 1px solid #cbd5e1; background-color: #f8fafc; padding: 10pt; }}
            .lbl {{ font-size: 8pt; color: #64748b; text-transform: uppercase; }}
            .val {{ font-size: 15pt; font-weight: bold; color: #0f172a; margin: 4pt 0; }}
            .sub {{ font-size: 8.5pt; color: #475569; }}
            img {{ width: 72%; margin-top: 5pt; }}
            table {{ width: 100%; border-collapse: collapse; font-size: 9pt; margin-top: 6pt; }}
            th {{ background-color: #0f172a; color: #ffffff; padding: 5.5pt; text-align: left; }}
            td {{ border-bottom: 1px solid #e2e8f0; padding: 5pt 5.5pt; }}
            th.num, td.num {{ text-align: right; }}
            ul {{ margin: 5pt 0 8pt 16pt; padding: 0; }}
            li {{ margin-bottom: 5pt; }}
            .footer-note {{ color: #64748b; font-size: 9pt; margin-top: 12pt; }}
          </style>
        </head>
        <body>
          <div class="tag">Slide {idx} of {len(slides)} &bull; {html.escape(bundle.business_name)}</div>
          <h2>{title}</h2>
          {body_for_pdf}
        </body>
        </html>
        """
        story = pymupdf.Story(html=slide_html, archive=archive)
        dev = writer.begin_page(mediabox)
        story.place(where)
        story.draw(dev, None)
        writer.end_page()
    writer.close()
