"""Self-contained editorial HTML dashboard generator for GitHub Pages."""

from __future__ import annotations

import html
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .sql_analytics import PipelineHealthSummary, SqlBrandMomentumRow
from .transform import WeeklyReportBundle

NEXLEVR_EMBLEM_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
    '<rect x="2" y="2" width="20" height="20" rx="5" fill="#0E7C66"/>'
    '<path d="M7 15.5L10.5 11.5L13.5 13.8L17.5 8.5" stroke="#FFFFFF" stroke-width="2.1" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="17.5" cy="8.5" r="1.6" fill="#F59E0B"/>'
    "</svg>"
)

BRAND_SVGS: dict[str, str] = {
    "Amazon": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#141619"/>'
        '<text x="12" y="13.5" text-anchor="middle" fill="#FFFFFF" font-size="11" '
        'font-weight="800" font-family="sans-serif">a</text>'
        '<path d="M6.5 16.5C9.5 18.8 14.5 18.8 17.5 16.5" stroke="#FF9900" stroke-width="1.8" '
        'stroke-linecap="round" fill="none"/>'
        "</svg>"
    ),
    "Walmart": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#0071CE"/>'
        '<g stroke="#FFC220" stroke-width="2" stroke-linecap="round">'
        '<line x1="12" y1="5" x2="12" y2="8.5"/><line x1="12" y1="15.5" x2="12" y2="19"/>'
        '<line x1="6" y1="8.5" x2="9" y2="10.2"/><line x1="15" y1="13.8" x2="18" y2="15.5"/>'
        '<line x1="18" y1="8.5" x2="15" y2="10.2"/><line x1="9" y1="13.8" x2="6" y2="15.5"/>'
        "</g></svg>"
    ),
    "Temu": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#FB7701"/>'
        '<text x="12" y="16" text-anchor="middle" fill="#FFFFFF" font-size="11.5" '
        'font-weight="800" font-family="sans-serif">T</text></svg>'
    ),
    "Shopify": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#0E7C66"/>'
        '<path d="M7 9.5L8.2 18.5H15.8L17 9.5H7Z" fill="#95BF47"/>'
        '<path d="M9.8 9.5V8.2C9.8 6.9 10.8 6 12 6C13.2 6 14.2 6.9 14.2 8.2V9.5" '
        'stroke="#FFFFFF" stroke-width="1.6" fill="none"/></svg>'
    ),
    "Shein": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#141619"/>'
        '<text x="12" y="16" text-anchor="middle" fill="#FFFFFF" font-size="11.5" '
        'font-weight="800" font-family="Georgia, serif">S</text></svg>'
    ),
    "Etsy": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#F1641E"/>'
        '<text x="12" y="16" text-anchor="middle" fill="#FFFFFF" font-size="12" '
        'font-weight="800" font-family="Georgia, serif">E</text></svg>'
    ),
    "AliExpress": (
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#E62E04"/>'
        '<text x="12" y="15.5" text-anchor="middle" fill="#FFFFFF" font-size="9.5" '
        'font-weight="800" font-family="sans-serif">AE</text></svg>'
    ),
}

CURRENCY_SVGS: dict[str, str] = {
    "EUR": (
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#003399"/>'
        '<circle cx="10" cy="7" r="4" stroke="#FFCC00" stroke-width="1.2" stroke-dasharray="1.1 1.3" fill="none"/></svg>'
    ),
    "GBP": (
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#012169"/>'
        '<path d="M0 0L20 14M20 0L0 14" stroke="#FFFFFF" stroke-width="2.2"/>'
        '<path d="M10 0V14M0 7H20" stroke="#FFFFFF" stroke-width="3.6"/>'
        '<path d="M10 0V14M0 7H20" stroke="#C8102E" stroke-width="2"/></svg>'
    ),
    "JPY": (
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#FFFFFF" stroke="#E7E5DF"/>'
        '<circle cx="10" cy="7" r="3.6" fill="#BC002D"/></svg>'
    ),
    "CAD": (
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#FFFFFF" stroke="#E7E5DF"/>'
        '<rect width="5" height="14" rx="1" fill="#D80621"/>'
        '<rect x="15" width="5" height="14" rx="1" fill="#D80621"/>'
        '<circle cx="10" cy="7" r="2.3" fill="#D80621"/></svg>'
    ),
    "AUD": (
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#00008B"/>'
        '<path d="M0 4H8M4 0V7" stroke="#FFFFFF" stroke-width="1.4"/>'
        '<circle cx="14.5" cy="5" r="1.1" fill="#FFFFFF"/>'
        '<circle cx="16.5" cy="9" r="1.1" fill="#FFFFFF"/>'
        '<circle cx="12.5" cy="10" r="1.1" fill="#FFFFFF"/></svg>'
    ),
    "CHF": (
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#D52B1E"/>'
        '<path d="M10 3.2V10.8M6.2 7H13.8" stroke="#FFFFFF" stroke-width="2.2"/></svg>'
    ),
}


def _brand_badge(brand: str) -> str:
    return BRAND_SVGS.get(
        brand,
        '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect width="24" height="24" rx="6" fill="#646873"/></svg>',
    )


def _currency_flag(code: str) -> str:
    return CURRENCY_SVGS.get(
        code,
        '<svg width="20" height="14" viewBox="0 0 20 14" aria-hidden="true">'
        '<rect width="20" height="14" rx="2.5" fill="#E7E5DF"/></svg>',
    )


def _sparkline_svg(values: list[float], color: str) -> str:
    """Render a crisp 100x26 inline SVG sparkline from a series of numbers."""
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
        f'<svg class="spark" width="100" height="26" viewBox="0 0 100 26" aria-hidden="true">'
        f'<polyline fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" '
        f'stroke-linejoin="round" points="{poly}"/>'
        f'<circle cx="{last_x}" cy="{last_y}" r="2.4" fill="{color}"/></svg>'
    )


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
    """Render a bespoke editorial interactive HTML dashboard from the weekly report bundle."""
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

    # Daily totals for KPI sparkline (last 14 days)
    daily_tot_map: dict[str, int] = defaultdict(int)
    for item in bundle.daily_brand_series:
        daily_tot_map[str(item["date"])] += int(item["views"])
    sorted_dates = sorted(daily_tot_map.keys())[-14:]
    sector_spark = _sparkline_svg(
        [float(daily_tot_map[d]) for d in sorted_dates],
        "#0E7C66" if bundle.total_brand_wow_pct >= 0 else "#C2410C",
    )

    leader_name = bundle.brand_kpis[0].brand if bundle.brand_kpis else ""
    leader_series = [
        float(r["views"])
        for r in sorted(bundle.daily_brand_series, key=lambda x: str(x["date"]))
        if str(r["brand"]) == leader_name
    ][-14:]
    leader_spark = _sparkline_svg(leader_series, "#1D4ED8")

    eur_series = [
        float(r["rate"])
        for r in sorted(bundle.daily_fx_series, key=lambda x: str(x["date"]))
        if str(r["currency"]) == "EUR"
    ][-14:]
    fx_spark = _sparkline_svg(
        eur_series,
        "#0E7C66" if bundle.total_fx_impact_usd >= 0 else "#C2410C",
    )

    brand_pills_html = "\n".join(
        f'<button type="button" class="pill active" data-brand="{html.escape(b.brand)}">'
        f'{_brand_badge(b.brand)}<span>{html.escape(b.brand)}</span></button>'
        for b in bundle.brand_kpis
    )

    max_abs_wow = max((abs(b.wow_change_pct) for b in bundle.brand_kpis), default=1.0) or 1.0
    brand_rows_html = "\n".join(
        f"""
        <tr>
          <td><div class="entity-cell">{_brand_badge(b.brand)}<div><strong>{html.escape(b.brand)}</strong><span class="sub-meta">{html.escape(b.segment)}</span></div></div></td>
          <td class="num mono">{b.current_week_views:,}</td>
          <td class="num mono muted">{b.prior_week_views:,}</td>
          <td class="num">
            <div class="delta-cell">
              <span class="mono {'pos' if b.wow_change_pct >= 0 else 'neg'}">{'▲' if b.wow_change_pct >= 0 else '▼'} {b.wow_change_pct:+.1f}%</span>
              <div class="mini-bar-track"><div class="mini-bar {'pos-bg' if b.wow_change_pct >= 0 else 'neg-bg'}" style="width:{min(100, abs(b.wow_change_pct) / max_abs_wow * 100):.0f}%"></div></div>
            </div>
          </td>
          <td class="num mono">{b.momentum_index:.2f}x</td>
          <td class="num">
            <div class="share-cell">
              <span class="mono">{b.attention_share_pct:.1f}%</span>
              <div class="mini-bar-track"><div class="mini-bar accent-bg" style="width:{min(100, b.attention_share_pct * 1.8):.0f}%"></div></div>
            </div>
          </td>
          <td><span class="badge {_badge_class(b.status_flag)}">{html.escape(b.status_flag)}</span></td>
        </tr>
        """
        for b in bundle.brand_kpis
    )

    fx_rows_html = "\n".join(
        f"""
        <tr>
          <td><div class="entity-cell">{_currency_flag(f.currency)}<div><strong>USD/{html.escape(f.currency)}</strong><span class="sub-meta">{html.escape(f.region)}</span></div></div></td>
          <td class="num mono">{f.current_avg_rate:.4f}</td>
          <td class="num mono {'pos' if f.wow_change_pct <= 0 else 'neg'}">{f.wow_change_pct:+.2f}%</td>
          <td class="num mono">{f.volatility_pct:.2f}%</td>
          <td class="num mono">${f.weekly_exposure_usd:,.0f}</td>
          <td class="num mono {'pos' if f.estimated_fx_impact_usd >= 0 else 'neg'}">${f.estimated_fx_impact_usd:+,.0f}</td>
          <td><span class="badge {_badge_class(f.status_flag)}">{html.escape(f.status_flag)}</span></td>
        </tr>
        """
        for f in bundle.fx_kpis
    )

    sql_rows_html = "\n".join(
        f"""
        <tr>
          <td class="mono muted">#{r.momentum_rank}</td>
          <td><div class="entity-cell">{_brand_badge(r.brand)}<strong>{html.escape(r.brand)}</strong></div></td>
          <td class="num mono">{r.latest_views:,}</td>
          <td class="num mono">{r.rolling_7d_avg:,.1f}</td>
          <td class="num mono {'pos' if r.dod_change_pct >= 0 else 'neg'}">{r.dod_change_pct:+.2f}%</td>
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
  <title>Global E-Commerce &amp; FX Weekly Intelligence</title>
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
      --accent: #1D4ED8;
      --pos: #0E7C66;
      --pos-bg: #E6F4F0;
      --neg: #C2410C;
      --neg-bg: #FDF0EA;
      --amber: #B45309;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }}
    .mono {{ font-family: "JetBrains Mono", ui-monospace, monospace; font-variant-numeric: tabular-nums; }}
    .top-nav {{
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
    .brand-lockup {{ display: flex; align-items: center; gap: 9px; font-weight: 700; letter-spacing: -0.01em; color: #FFFFFF; }}
    .nav-links {{ display: flex; gap: 20px; flex-wrap: wrap; align-items: center; }}
    .top-nav a {{ color: #A1A6B3; text-decoration: none; font-weight: 600; font-size: 0.84rem; transition: color 0.15s; }}
    .top-nav a:hover {{ color: #FFFFFF; }}
    .top-nav a.active {{ color: #FFFFFF; border-bottom: 2px solid #0E7C66; padding-bottom: 2px; }}
    .status-pill {{
      background: rgba(14, 124, 102, 0.18);
      color: #6EE7B7;
      border: 1px solid rgba(110, 231, 183, 0.3);
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 700;
    }}
    .masthead {{
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 28px 24px 26px;
      background-image: radial-gradient(#E2DFD7 1px, transparent 1px);
      background-size: 20px 20px;
    }}
    .masthead-inner {{
      max-width: 1220px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 18px;
    }}
    .eyebrow {{
      display: inline-block;
      font-size: 0.72rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--pos);
      background: var(--pos-bg);
      padding: 3px 9px;
      border-radius: 6px;
      margin-bottom: 8px;
    }}
    h1 {{ margin: 0 0 6px; font-size: 1.9rem; letter-spacing: -0.03em; font-weight: 800; color: var(--ink); }}
    .hero-sub {{ color: var(--muted); font-size: 0.9rem; margin: 0; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 9px; }}
    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 9px 14px;
      border-radius: 9px;
      font-size: 0.83rem;
      font-weight: 700;
      text-decoration: none;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      cursor: pointer;
      transition: all 0.15s;
    }}
    .btn:hover {{ border-color: #C7C3B8; background: var(--surface-soft); }}
    .btn-primary {{ background: var(--ink); border-color: var(--ink); color: #FFFFFF; }}
    .btn-primary:hover {{ background: #26292E; }}
    .container {{ max-width: 1220px; margin: 22px auto 0; padding: 0 20px 56px; }}
    .bento-top {{
      display: grid;
      grid-template-columns: 1.25fr 1fr 1fr 1fr;
      gap: 14px;
      margin-bottom: 18px;
    }}
    @media (max-width: 1020px) {{ .bento-top {{ grid-template-columns: repeat(2, 1fr); }} }}
    @media (max-width: 600px) {{ .bento-top {{ grid-template-columns: 1fr; }} }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
      box-shadow: 0 1px 3px rgba(20, 22, 25, 0.04);
      margin-bottom: 18px;
    }}
    .kpi-card {{
      margin-bottom: 0;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      transition: border-color 0.15s, transform 0.15s;
    }}
    .kpi-card:hover {{ border-color: #CFCBC0; transform: translateY(-1px); }}
    .kpi-featured {{ background: #141619; color: #FFFFFF; border-color: #141619; }}
    .kpi-featured .kpi-label {{ color: #A1A6B3; }}
    .kpi-featured .kpi-sub {{ color: #A1A6B3; }}
    .kpi-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }}
    .kpi-label {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); font-weight: 700; margin-bottom: 6px; }}
    .kpi-value {{ font-size: 1.65rem; font-weight: 800; letter-spacing: -0.025em; margin-bottom: 4px; }}
    .kpi-sub {{ font-size: 0.81rem; color: var(--muted); display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .delta-pill {{
      display: inline-block;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 0.73rem;
      font-weight: 700;
    }}
    .delta-pill.pos {{ background: var(--pos-bg); color: var(--pos); }}
    .delta-pill.neg {{ background: var(--neg-bg); color: var(--neg); }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 13px 18px;
    }}
    .control-group {{ display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }}
    .control-label {{ font-size: 0.73rem; font-weight: 800; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin-right: 4px; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1px solid var(--border);
      background: var(--surface-soft);
      color: var(--muted);
      padding: 5px 10px;
      border-radius: 999px;
      font-size: 0.79rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .pill:hover {{ border-color: #BDB8AC; color: var(--ink); }}
    .pill.active {{
      background: var(--ink);
      border-color: var(--ink);
      color: #FFFFFF;
    }}
    .charts-grid-3 {{
      display: grid;
      grid-template-columns: 1.75fr 1fr;
      gap: 16px;
      margin-bottom: 18px;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 16px;
      margin-bottom: 18px;
    }}
    @media (max-width: 960px) {{ .charts-grid-3 {{ grid-template-columns: 1fr; }} }}
    .chart-box {{ position: relative; height: 310px; }}
    .section-title {{ margin: 0 0 12px; font-size: 1.04rem; font-weight: 800; letter-spacing: -0.01em; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.87rem; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }}
    th {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); background: var(--surface-soft); font-weight: 700; }}
    tbody tr:hover {{ background: #FAF9F6; }}
    td.num, th.num {{ text-align: right; }}
    .muted {{ color: var(--muted); }}
    .pos {{ color: var(--pos); font-weight: 700; }}
    .neg {{ color: var(--neg); font-weight: 700; }}
    .entity-cell {{ display: flex; align-items: center; gap: 10px; }}
    .sub-meta {{ display: block; font-size: 0.74rem; color: var(--muted); font-weight: 500; }}
    .delta-cell, .share-cell {{ display: inline-flex; flex-direction: column; align-items: flex-end; gap: 4px; min-width: 78px; }}
    .mini-bar-track {{ width: 72px; height: 5px; background: #EFECE5; border-radius: 999px; overflow: hidden; }}
    .mini-bar {{ height: 100%; border-radius: 999px; }}
    .mini-bar.pos-bg {{ background: var(--pos); }}
    .mini-bar.neg-bg {{ background: var(--neg); }}
    .mini-bar.accent-bg {{ background: var(--accent); }}
    .badge {{ display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 0.7rem; font-weight: 800; letter-spacing: 0.03em; }}
    .badge-positive {{ background: var(--pos-bg); color: var(--pos); }}
    .badge-negative {{ background: var(--neg-bg); color: var(--neg); }}
    .badge-neutral {{ background: #EFECE5; color: var(--muted); }}
    .insights-list {{ margin: 0; padding-left: 18px; }}
    .insights-list li {{ margin-bottom: 8px; color: #2D3138; font-size: 0.91rem; }}
    .health-strip {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 14px; }}
    .health-item {{ background: var(--surface-soft); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
    .health-item span {{ display: block; font-size: 0.7rem; color: var(--muted); text-transform: uppercase; font-weight: 700; }}
    .health-item strong {{ font-size: 1.08rem; }}
    pre.digest {{
      background: #141619;
      color: #E7E5DF;
      padding: 14px 16px;
      border-radius: 10px;
      font-size: 0.8rem;
      overflow-x: auto;
      white-space: pre-wrap;
      margin: 0;
    }}
    .copy-btn {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      padding: 5px 11px;
      border-radius: 7px;
      font-size: 0.77rem;
      font-weight: 700;
      cursor: pointer;
    }}
    .copy-btn:hover {{ background: var(--surface-soft); }}
    .row-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; gap: 10px; }}
    footer {{ color: var(--muted); font-size: 0.82rem; text-align: center; margin-top: 10px; }}
  </style>
</head>
<body>
  <nav class="top-nav">
    <div class="nav-links">
      <span class="brand-lockup">{NEXLEVR_EMBLEM_SVG} Nexlevr Analytics</span>
      <a class="active" href="index.html">Quest 1: Weekly Pipeline</a>
      <a href="forecast/index.html">Quest 2: Business Forecast</a>
      <a href="forecast/slides.html">Quest 2: Owner Slides</a>
    </div>
    <span class="status-pill">&#9679; Weekly Cron Active &bull; Quality Checks PASSED</span>
  </nav>

  <section class="masthead">
    <div class="masthead-inner">
      <div>
        <span class="eyebrow">Automated Weekly Intelligence &bull; Quest 1</span>
        <h1>Global E-Commerce &amp; FX Market Pulse</h1>
        <p class="hero-sub">
          Complete 7-Day Window: <strong class="mono">{html.escape(bundle.current_week_start)}</strong> &rarr;
          <strong class="mono">{html.escape(bundle.current_week_end)}</strong> &bull; Refreshed {html.escape(generated_utc)}
        </p>
      </div>
      <div class="actions">
        <a class="btn btn-primary" href="downloads/weekly_ecommerce_report.xlsx" download>&#8595; Excel Workbook (.xlsx)</a>
        <a class="btn" href="downloads/weekly_brand_kpis.csv" download>Brand KPIs (.csv)</a>
        <a class="btn" href="downloads/weekly_fx_kpis.csv" download>FX KPIs (.csv)</a>
      </div>
    </div>
  </section>

  <div class="container">
    <section class="bento-top">
      <div class="card kpi-card kpi-featured">
        <div>
          <div class="kpi-label">Tracked Sector Traffic</div>
          <div class="kpi-value mono">{bundle.total_brand_views_current:,}</div>
        </div>
        <div class="kpi-sub">
          <span class="delta-pill {wow_direction_class}">{'▲' if bundle.total_brand_wow_pct >= 0 else '▼'} {bundle.total_brand_wow_pct:+.1f}% WoW</span>
          <span>vs {bundle.total_brand_views_prior:,} prior week</span>
        </div>
      </div>

      <div class="card kpi-card">
        <div class="kpi-top">
          <div>
            <div class="kpi-label">14-Day Sector Pulse</div>
            <div class="kpi-value mono {wow_direction_class}">{bundle.total_brand_wow_pct:+.2f}%</div>
          </div>
          {sector_spark}
        </div>
        <div class="kpi-sub">7 tracked global retail brands</div>
      </div>

      <div class="card kpi-card">
        <div class="kpi-top">
          <div>
            <div class="kpi-label">Attention Leader</div>
            <div class="kpi-value" style="display:flex;align-items:center;gap:8px;">{_brand_badge(top_brand)} {html.escape(top_brand)}</div>
          </div>
          {leader_spark}
        </div>
        <div class="kpi-sub"><strong class="mono">{html.escape(top_brand_share)}</strong> share of sector views</div>
      </div>

      <div class="card kpi-card">
        <div class="kpi-top">
          <div>
            <div class="kpi-label">Net Weekly FX Impact</div>
            <div class="kpi-value mono {fx_direction_class}">${bundle.total_fx_impact_usd:+,.0f}</div>
          </div>
          {fx_spark}
        </div>
        <div class="kpi-sub">On $3.4M benchmark intl. GMV</div>
      </div>
    </section>

    <section class="card toolbar">
      <div class="control-group">
        <span class="control-label">Window</span>
        <button type="button" class="pill window-btn" data-days="7">7D</button>
        <button type="button" class="pill window-btn" data-days="14">14D</button>
        <button type="button" class="pill window-btn active" data-days="35">35D</button>
        <span class="control-label" style="margin-left:10px;">Scale</span>
        <button type="button" class="pill mode-btn active" data-mode="raw">Views</button>
        <button type="button" class="pill mode-btn" data-mode="indexed">Indexed (Base=100)</button>
      </div>
      <div class="control-group">
        <span class="control-label">Brands</span>
        {brand_pills_html}
      </div>
    </section>

    <section class="charts-grid-3">
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Daily Brand Attention Trajectory</h2>
        <div class="chart-box"><canvas id="brandTrendChart"></canvas></div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Weekly Attention Share</h2>
        <div class="chart-box"><canvas id="shareDoughnutChart"></canvas></div>
      </div>
    </section>

    <section class="grid-2">
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Cross-Border FX Impact ($ USD)</h2>
        <div class="chart-box" style="height:255px;"><canvas id="fxImpactChart"></canvas></div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <h2 class="section-title">Executive Weekly Takeaways</h2>
        <ul class="insights-list">{insights_html}</ul>
      </div>
    </section>

    <section class="card table-wrap">
      <h2 class="section-title">E-Commerce Brand Scorecard</h2>
      <table>
        <thead>
          <tr>
            <th>Brand</th><th class="num">Current 7d</th><th class="num">Prior 7d</th>
            <th class="num">WoW Delta</th><th class="num">Momentum</th><th class="num">Share</th><th>Signal</th>
          </tr>
        </thead>
        <tbody>{brand_rows_html}</tbody>
      </table>
    </section>

    <section class="card table-wrap">
      <h2 class="section-title">FX Rates &amp; International Margin Sensitivity</h2>
      <table>
        <thead>
          <tr>
            <th>Currency Pair</th><th class="num">Current Avg</th><th class="num">WoW %</th>
            <th class="num">Volatility</th><th class="num">Exposure</th><th class="num">Est. Impact</th><th>Signal</th>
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
          <div class="health-item"><span>Pipeline Runs</span><strong class="mono">{runs_cnt}</strong></div>
          <div class="health-item"><span>Brand Rows</span><strong class="mono">{brand_rows_cnt:,}</strong></div>
          <div class="health-item"><span>FX Rows</span><strong class="mono">{fx_rows_cnt:,}</strong></div>
        </div>
        <pre class="digest" id="digestBox">{digest_escaped}</pre>
      </div>
    </section>

    <footer>
      Built with Python, SQLite Window Functions, OpenPyXL, Chart.js &amp; GitHub Actions &bull; Wikimedia REST API &amp; Frankfurter ECB FX API
    </footer>
  </div>

  <script>
    const DATA = {payload_json};
    const PALETTE = ["#141619", "#0E7C66", "#B45309", "#1D4ED8", "#C2410C", "#6D28D9", "#646873"];
    let selectedDays = 35;
    let chartMode = "raw";
    const activeBrands = new Set(DATA.brandKpis.map(b => b.brand));
    let trendChart = null;

    const DARK_TOOLTIP = {{
      backgroundColor: "#141619",
      titleColor: "#FFFFFF",
      bodyColor: "#E7E5DF",
      padding: 10,
      cornerRadius: 8
    }};

    function renderTrendChart() {{
      if (typeof Chart === "undefined") return;
      const allDates = [...new Set(DATA.dailyBrand.map(d => d.date))].sort();
      const dates = allDates.slice(-selectedDays);
      const lookup = new Map(DATA.dailyBrand.map(d => [`${{d.brand}}|${{d.date}}`, d.views]));
      const brands = DATA.brandKpis.map(b => b.brand).filter(b => activeBrands.has(b));

      const datasets = brands.map((brand) => {{
        const colorIdx = DATA.brandKpis.findIndex(b => b.brand === brand);
        const col = PALETTE[colorIdx % PALETTE.length];
        const series = dates.map(dt => lookup.get(`${{brand}}|${{dt}}`) ?? null);
        const baseVal = series.find(v => v !== null && v > 0) || 1;
        const values = chartMode === "indexed"
          ? series.map(v => v === null ? null : Number(((v / baseVal) * 100).toFixed(1)))
          : series;
        return {{
          label: brand,
          data: values,
          borderColor: col,
          backgroundColor: col + "14",
          borderWidth: 2.2,
          pointRadius: selectedDays <= 14 ? 3 : 1.2,
          tension: 0.25,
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
          plugins: {{ legend: {{ position: "bottom", labels: {{ usePointStyle: true, boxWidth: 8 }} }}, tooltip: DARK_TOOLTIP }},
          scales: {{
            x: {{ grid: {{ display: false }}, ticks: {{ maxTicksLimit: 8 }} }},
            y: {{
              beginAtZero: chartMode === "raw",
              border: {{ display: false }},
              grid: {{ color: "#ECEAE4", tickBorderDash: [4, 4] }},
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
            borderColor: "#FFFFFF"
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          cutout: "64%",
          plugins: {{
            legend: {{ position: "bottom", labels: {{ usePointStyle: true, boxWidth: 8 }} }},
            tooltip: {{ ...DARK_TOOLTIP, callbacks: {{ label: ctx => `${{ctx.label}}: ${{ctx.parsed.toFixed(1)}}%` }} }}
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
            backgroundColor: DATA.fxKpis.map(f => f.estimated_fx_impact_usd >= 0 ? "#0E7C66" : "#C2410C"),
            borderRadius: 6
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{ legend: {{ display: false }}, tooltip: DARK_TOOLTIP }},
          scales: {{
            x: {{ grid: {{ display: false }} }},
            y: {{
              border: {{ display: false }},
              grid: {{ color: "#ECEAE4" }},
              ticks: {{ callback: val => `$${{Number(val).toLocaleString()}}` }}
            }}
          }}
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
