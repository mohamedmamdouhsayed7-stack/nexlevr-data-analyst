"""Self-contained interactive HTML dashboard generator for GitHub Pages."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .sql_analytics import PipelineHealthSummary, SqlBrandMomentumRow
from .transform import WeeklyReportBundle


def _badge_class(status: str) -> str:
    if status in ("SURGE", "GROWING"):
        return "badge-positive"
    if status in ("DROP", "SOFTENING", "HIGH SHIFT"):
        return "badge-negative"
    return "badge-neutral"


def generate_html_dashboard(
    output_path: Path,
    bundle: WeeklyReportBundle,
    sql_momentum: list[SqlBrandMomentumRow] | None = None,
    health: PipelineHealthSummary | None = None,
    digest_text: str = "",
) -> None:
    """Render a standalone interactive HTML dashboard from the weekly report bundle."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sql_rows = sql_momentum or []

    payload = {
        "brandKpis": [asdict(k) for k in bundle.brand_kpis],
        "fxKpis": [asdict(k) for k in bundle.fx_kpis],
        "dailyBrand": bundle.daily_brand_series,
        "dailyFx": bundle.daily_fx_series,
    }
    payload_json = json.dumps(payload).replace("</", "<\\/")

    brand_pills_html = "\n".join(
        f'<button type="button" class="pill active" data-brand="{html.escape(b.brand)}">{html.escape(b.brand)}</button>'
        for b in bundle.brand_kpis
    )

    brand_rows_html = "\n".join(
        f"""
        <tr>
          <td><strong>{html.escape(b.brand)}</strong></td>
          <td>{html.escape(b.segment)}</td>
          <td class="num">{b.current_week_views:,}</td>
          <td class="num">{b.prior_week_views:,}</td>
          <td class="num {'pos' if b.wow_change_pct >= 0 else 'neg'}">{b.wow_change_pct:+.2f}%</td>
          <td class="num">{b.momentum_index:.2f}x</td>
          <td class="num">{b.attention_share_pct:.1f}%</td>
          <td><span class="badge {_badge_class(b.status_flag)}">{html.escape(b.status_flag)}</span></td>
        </tr>
        """
        for b in bundle.brand_kpis
    )

    fx_rows_html = "\n".join(
        f"""
        <tr>
          <td><strong>USD/{html.escape(f.currency)}</strong></td>
          <td>{html.escape(f.region)}</td>
          <td class="num">{f.current_avg_rate:.4f}</td>
          <td class="num {'pos' if f.wow_change_pct <= 0 else 'neg'}">{f.wow_change_pct:+.2f}%</td>
          <td class="num">{f.volatility_pct:.2f}%</td>
          <td class="num">${f.weekly_exposure_usd:,.0f}</td>
          <td class="num {'pos' if f.estimated_fx_impact_usd >= 0 else 'neg'}">${f.estimated_fx_impact_usd:+,.0f}</td>
          <td><span class="badge {_badge_class(f.status_flag)}">{html.escape(f.status_flag)}</span></td>
        </tr>
        """
        for f in bundle.fx_kpis
    )

    sql_rows_html = "\n".join(
        f"""
        <tr>
          <td>#{r.momentum_rank}</td>
          <td><strong>{html.escape(r.brand)}</strong></td>
          <td class="num">{r.latest_views:,}</td>
          <td class="num">{r.rolling_7d_avg:,.1f}</td>
          <td class="num {'pos' if r.dod_change_pct >= 0 else 'neg'}">{r.dod_change_pct:+.2f}%</td>
        </tr>
        """
        for r in sql_rows
    )

    insights_html = "\n".join(f"<li>{html.escape(item)}</li>" for item in bundle.insights)
    top_brand = bundle.brand_kpis[0].brand if bundle.brand_kpis else "—"
    top_brand_share = f"{bundle.brand_kpis[0].attention_share_pct:.1f}%" if bundle.brand_kpis else "—"
    fx_direction_class = "pos" if bundle.total_fx_impact_usd >= 0 else "neg"
    wow_direction_class = "pos" if bundle.total_brand_wow_pct >= 0 else "neg"

    runs_cnt = health.total_runs if health else 1
    brand_rows_cnt = health.total_brand_rows if health else len(bundle.daily_brand_series)
    fx_rows_cnt = health.total_fx_rows if health else len(bundle.daily_fx_series)
    digest_escaped = html.escape(digest_text.strip() or "Weekly digest generated.")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Global E-Commerce & FX Weekly Intelligence Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg: #f1f5f9;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --accent: #2563eb;
      --accent-soft: #dbeafe;
      --pos: #15803d;
      --pos-bg: #dcfce7;
      --neg: #b91c1c;
      --neg-bg: #fee2e2;
      --neutral-bg: #f1f5f9;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .top-nav {{
      background: #020617;
      color: #ffffff;
      padding: 10px 24px;
      font-size: 0.86rem;
      display: flex;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
      align-items: center;
      border-bottom: 1px solid #1e293b;
    }}
    .nav-links {{ display: flex; gap: 18px; flex-wrap: wrap; align-items: center; }}
    .top-nav a {{ color: #94a3b8; text-decoration: none; font-weight: 600; transition: color 0.15s; }}
    .top-nav a:hover {{ color: #ffffff; }}
    .top-nav a.active {{ color: #60a5fa; text-decoration: underline; text-underline-offset: 4px; }}
    .status-pill {{
      background: rgba(34, 197, 94, 0.15);
      color: #4ade80;
      border: 1px solid rgba(74, 222, 128, 0.35);
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 700;
    }}
    .hero {{
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 55%, #1e3a8a 100%);
      color: #ffffff;
      padding: 32px 24px 48px;
    }}
    .hero-inner {{
      max-width: 1220px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 18px;
    }}
    .hero h1 {{ margin: 0 0 6px; font-size: 1.85rem; letter-spacing: -0.02em; }}
    .hero-sub {{ color: #cbd5e1; font-size: 0.92rem; margin: 0; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    .btn {{
      display: inline-block;
      padding: 9px 14px;
      border-radius: 8px;
      font-size: 0.84rem;
      font-weight: 600;
      text-decoration: none;
      border: 1px solid rgba(255,255,255,0.22);
      background: rgba(255,255,255,0.08);
      color: #ffffff;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .btn:hover {{ background: rgba(255,255,255,0.18); }}
    .btn-primary {{ background: #2563eb; border-color: #3b82f6; }}
    .btn-primary:hover {{ background: #1d4ed8; }}
    .container {{ max-width: 1220px; margin: -26px auto 0; padding: 0 20px 56px; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 16px;
      margin-bottom: 22px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px 22px;
      box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
      margin-bottom: 20px;
    }}
    .kpi-card {{ margin-bottom: 0; border-top: 3px solid var(--accent); }}
    .kpi-label {{ font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 6px; font-weight: 700; }}
    .kpi-value {{ font-size: 1.72rem; font-weight: 800; margin-bottom: 4px; letter-spacing: -0.02em; }}
    .kpi-sub {{ font-size: 0.84rem; color: var(--muted); }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      padding: 14px 18px;
    }}
    .control-group {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
    .control-label {{ font-size: 0.78rem; font-weight: 700; color: var(--muted); text-transform: uppercase; margin-right: 4px; }}
    .pill {{
      border: 1px solid var(--border);
      background: #f8fafc;
      color: var(--muted);
      padding: 5px 11px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .pill.active {{
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }}
    .charts-grid-3 {{
      display: grid;
      grid-template-columns: 1.7fr 1fr;
      gap: 16px;
      margin-bottom: 20px;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }}
    @media (max-width: 960px) {{ .charts-grid-3 {{ grid-template-columns: 1fr; }} }}
    .chart-box {{ position: relative; height: 310px; }}
    .section-title {{ margin: 0 0 12px; font-size: 1.08rem; font-weight: 700; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.89rem; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }}
    th {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); background: #f8fafc; }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pos {{ color: var(--pos); font-weight: 700; }}
    .neg {{ color: var(--neg); font-weight: 700; }}
    .badge {{ display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 0.72rem; font-weight: 700; }}
    .badge-positive {{ background: var(--pos-bg); color: var(--pos); }}
    .badge-negative {{ background: var(--neg-bg); color: var(--neg); }}
    .badge-neutral {{ background: var(--neutral-bg); color: var(--muted); }}
    .health-strip {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }}
    .health-item {{ background: #f8fafc; border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
    .health-item span {{ display: block; font-size: 0.74rem; color: var(--muted); text-transform: uppercase; }}
    .health-item strong {{ font-size: 1.05rem; }}
    pre.digest {{
      background: #0f172a;
      color: #e2e8f0;
      padding: 14px 16px;
      border-radius: 10px;
      font-size: 0.82rem;
      overflow-x: auto;
      white-space: pre-wrap;
      margin: 0;
    }}
    .copy-btn {{
      border: 1px solid var(--border);
      background: #ffffff;
      color: var(--text);
      padding: 5px 11px;
      border-radius: 7px;
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
    }}
    .row-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; gap: 10px; }}
    footer {{ color: var(--muted); font-size: 0.83rem; text-align: center; margin-top: 12px; }}
  </style>
</head>
<body>
  <nav class="top-nav">
    <div class="nav-links">
      <span><strong>Nexlevr Data Analyst Portfolio</strong></span>
      <a class="active" href="index.html">Quest 1: Weekly Pipeline</a>
      <a href="forecast/index.html">Quest 2: Forecast Document &amp; Simulator</a>
      <a href="forecast/slides.html">Quest 2: Owner Slides</a>
    </div>
    <span class="status-pill">&#9679; Automated Weekly Cron &bull; Quality Checks PASSED</span>
  </nav>

  <section class="hero">
    <div class="hero-inner">
      <div>
        <h1>Global E-Commerce &amp; FX Weekly Intelligence</h1>
        <p class="hero-sub">
          Reporting Window: <strong>{html.escape(bundle.current_week_start)}</strong> to <strong>{html.escape(bundle.current_week_end)}</strong>
          &bull; Last Automated Refresh: {html.escape(generated_utc)}
        </p>
      </div>
      <div class="actions">
        <a class="btn btn-primary" href="downloads/weekly_ecommerce_report.xlsx" download>Excel Report (.xlsx)</a>
        <a class="btn" href="downloads/weekly_brand_kpis.csv" download>Brand KPIs (.csv)</a>
        <a class="btn" href="downloads/weekly_fx_kpis.csv" download>FX KPIs (.csv)</a>
      </div>
    </div>
  </section>

  <div class="container">
    <section class="kpi-grid">
      <div class="card kpi-card">
        <div class="kpi-label">Sector Weekly Traffic</div>
        <div class="kpi-value">{bundle.total_brand_views_current:,}</div>
        <div class="kpi-sub">Prior week: {bundle.total_brand_views_prior:,} views</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Sector WoW Growth</div>
        <div class="kpi-value {wow_direction_class}">{bundle.total_brand_wow_pct:+.2f}%</div>
        <div class="kpi-sub">Complete 7-day comparison</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Attention Leader</div>
        <div class="kpi-value">{html.escape(top_brand)}</div>
        <div class="kpi-sub">{html.escape(top_brand_share)} share of tracked sector</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Net Weekly FX Impact</div>
        <div class="kpi-value {fx_direction_class}">${bundle.total_fx_impact_usd:+,.0f}</div>
        <div class="kpi-sub">On $3.4M benchmark intl. GMV</div>
      </div>
    </section>

    <section class="card toolbar">
      <div class="control-group">
        <span class="control-label">Window:</span>
        <button type="button" class="pill window-btn" data-days="7">7d</button>
        <button type="button" class="pill window-btn" data-days="14">14d</button>
        <button type="button" class="pill window-btn active" data-days="35">35d</button>
        <span class="control-label" style="margin-left: 10px;">Scale:</span>
        <button type="button" class="pill mode-btn active" data-mode="raw">Views</button>
        <button type="button" class="pill mode-btn" data-mode="indexed">Indexed (Base=100)</button>
      </div>
      <div class="control-group">
        <span class="control-label">Brands:</span>
        {brand_pills_html}
      </div>
    </section>

    <section class="charts-grid-3">
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Daily Brand Attention Trend</h2>
        <div class="chart-box"><canvas id="brandTrendChart"></canvas></div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Current Week Attention Share</h2>
        <div class="chart-box"><canvas id="shareDoughnutChart"></canvas></div>
      </div>
    </section>

    <section class="grid-2">
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Weekly FX Translation Impact ($ USD)</h2>
        <div class="chart-box" style="height:260px;"><canvas id="fxImpactChart"></canvas></div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Automated Executive Takeaways</h2>
        <ul style="margin:0; padding-left:18px;">
          {insights_html}
        </ul>
      </div>
    </section>

    <section class="card table-wrap">
      <h2 class="section-title">E-Commerce Brand Weekly KPIs</h2>
      <table>
        <thead>
          <tr>
            <th>Brand</th><th>Segment</th><th class="num">Current 7d</th><th class="num">Prior 7d</th>
            <th class="num">WoW %</th><th class="num">Momentum</th><th class="num">Share %</th><th>Status</th>
          </tr>
        </thead>
        <tbody>{brand_rows_html}</tbody>
      </table>
    </section>

    <section class="card table-wrap">
      <h2 class="section-title">Cross-Border FX &amp; Margin Sensitivity</h2>
      <table>
        <thead>
          <tr>
            <th>Pair</th><th>Region</th><th class="num">Current Avg</th><th class="num">WoW %</th>
            <th class="num">Volatility</th><th class="num">Exposure</th><th class="num">Est. Impact</th><th>Status</th>
          </tr>
        </thead>
        <tbody>{fx_rows_html}</tbody>
      </table>
    </section>

    <section class="grid-2">
      <div class="card table-wrap" style="margin-bottom:0;">
        <h2 class="section-title">SQL Warehouse Ranking (Window Functions)</h2>
        <table>
          <thead>
            <tr><th>Rank</th><th>Brand</th><th class="num">Latest Day</th><th class="num">7d Rolling Avg</th><th class="num">DoD %</th></tr>
          </thead>
          <tbody>{sql_rows_html}</tbody>
        </table>
      </div>
      <div class="card" style="margin-bottom:0;">
        <div class="row-head">
          <h2 class="section-title" style="margin:0;">Warehouse Health &amp; Slack/Email Digest</h2>
          <button type="button" class="copy-btn" id="copyDigestBtn">Copy Digest</button>
        </div>
        <div class="health-strip">
          <div class="health-item"><span>Pipeline Runs</span><strong>{runs_cnt}</strong></div>
          <div class="health-item"><span>Brand Rows (SQLite)</span><strong>{brand_rows_cnt:,}</strong></div>
          <div class="health-item"><span>FX Rows (SQLite)</span><strong>{fx_rows_cnt:,}</strong></div>
        </div>
        <pre class="digest" id="digestBox">{digest_escaped}</pre>
      </div>
    </section>

    <footer>
      Built with Python, SQLite Window Functions, OpenPyXL, Chart.js &amp; GitHub Actions &bull; Sources: Wikimedia REST API &amp; Frankfurter ECB FX API
    </footer>
  </div>

  <script>
    const DATA = {payload_json};
    const PALETTE = ["#2563eb", "#0f766e", "#d97706", "#7c3aed", "#db2777", "#059669", "#475569"];
    let selectedDays = 35;
    let chartMode = "raw";
    const activeBrands = new Set(DATA.brandKpis.map(b => b.brand));
    let trendChart = null;

    function renderTrendChart() {{
      if (typeof Chart === "undefined") return;
      const allDates = [...new Set(DATA.dailyBrand.map(d => d.date))].sort();
      const dates = allDates.slice(-selectedDays);
      const lookup = new Map(DATA.dailyBrand.map(d => [`${{d.brand}}|${{d.date}}`, d.views]));
      const brands = DATA.brandKpis.map(b => b.brand).filter(b => activeBrands.has(b));

      const datasets = brands.map((brand) => {{
        const colorIdx = DATA.brandKpis.findIndex(b => b.brand === brand);
        const series = dates.map(dt => lookup.get(`${{brand}}|${{dt}}`) ?? null);
        const baseVal = series.find(v => v !== null && v > 0) || 1;
        const values = chartMode === "indexed"
          ? series.map(v => v === null ? null : Number(((v / baseVal) * 100).toFixed(1)))
          : series;
        return {{
          label: brand,
          data: values,
          borderColor: PALETTE[colorIdx % PALETTE.length],
          backgroundColor: PALETTE[colorIdx % PALETTE.length] + "18",
          borderWidth: 2.2,
          pointRadius: selectedDays <= 14 ? 3 : 1.3,
          tension: 0.28,
          fill: brands.length <= 2
        }};
      }});

      if (trendChart) trendChart.destroy();
      trendChart = new Chart(document.getElementById("brandTrendChart"), {{
        type: "line",
        data: {{ labels: dates, datasets }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          interaction: {{ mode: "index", intersect: false }},
          plugins: {{ legend: {{ position: "bottom" }} }},
          scales: {{
            x: {{ ticks: {{ maxTicksLimit: 8 }} }},
            y: {{
              beginAtZero: chartMode === "raw",
              title: {{ display: true, text: chartMode === "indexed" ? "Index (Day 1 = 100)" : "Daily Views" }}
            }}
          }}
        }}
      }});
    }}

    if (typeof Chart !== "undefined") {{
      renderTrendChart();

      new Chart(document.getElementById("shareDoughnutChart"), {{
        type: "doughnut",
        data: {{
          labels: DATA.brandKpis.map(b => b.brand),
          datasets: [{{
            data: DATA.brandKpis.map(b => b.attention_share_pct),
            backgroundColor: DATA.brandKpis.map((_, i) => PALETTE[i % PALETTE.length]),
            borderWidth: 2,
            borderColor: "#ffffff"
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          cutout: "62%",
          plugins: {{
            legend: {{ position: "bottom", labels: {{ boxWidth: 12 }} }},
            tooltip: {{ callbacks: {{ label: ctx => `${{ctx.label}}: ${{ctx.parsed.toFixed(1)}}%` }} }}
          }}
        }}
      }});

      new Chart(document.getElementById("fxImpactChart"), {{
        type: "bar",
        data: {{
          labels: DATA.fxKpis.map(f => `USD/${{f.currency}}`),
          datasets: [{{
            label: "FX Impact (USD)",
            data: DATA.fxKpis.map(f => f.estimated_fx_impact_usd),
            backgroundColor: DATA.fxKpis.map(f => f.estimated_fx_impact_usd >= 0 ? "#16a34a" : "#dc2626"),
            borderRadius: 6
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{ legend: {{ display: false }} }},
          scales: {{ y: {{ ticks: {{ callback: val => `$${{Number(val).toLocaleString()}}` }} }} }}
        }}
      }});
    }}

    document.querySelectorAll(".window-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".window-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        selectedDays = Number(btn.dataset.days);
        renderTrendChart();
      }});
    }});

    document.querySelectorAll(".mode-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".mode-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        chartMode = btn.dataset.mode;
        renderTrendChart();
      }});
    }});

    document.querySelectorAll(".pill[data-brand]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const brand = btn.dataset.brand;
        if (activeBrands.has(brand) && activeBrands.size > 1) {{
          activeBrands.delete(brand);
          btn.classList.remove("active");
        }} else {{
          activeBrands.add(brand);
          btn.classList.add("active");
        }}
        renderTrendChart();
      }});
    }});

    document.getElementById("copyDigestBtn").addEventListener("click", async () => {{
      const txt = document.getElementById("digestBox").textContent;
      try {{
        await navigator.clipboard.writeText(txt);
        document.getElementById("copyDigestBtn").textContent = "Copied!";
        setTimeout(() => document.getElementById("copyDigestBtn").textContent = "Copy Digest", 1500);
      }} catch {{}}
    }});
  </script>
</body>
</html>
"""
    output_path.write_text(html_doc, encoding="utf-8")
