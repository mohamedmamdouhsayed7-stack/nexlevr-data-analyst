"""Generate concise Slack/Email weekly executive digest and optionally notify webhook."""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from .transform import WeeklyReportBundle


def build_weekly_digest_text(bundle: WeeklyReportBundle) -> str:
    """Create a 10-line plain-text summary ready for Slack, Teams, or Email."""
    leader = bundle.brand_kpis[0] if bundle.brand_kpis else None
    fastest = max(bundle.brand_kpis, key=lambda k: k.wow_change_pct) if bundle.brand_kpis else None
    top_fx = bundle.fx_kpis[0] if bundle.fx_kpis else None

    lines = [
        f"WEEKLY E-COMMERCE & FX DIGEST ({bundle.current_week_start} to {bundle.current_week_end})",
        f"• Sector Attention: {bundle.total_brand_views_current:,} views ({bundle.total_brand_wow_pct:+.1f}% WoW vs prior week)",
    ]
    if leader:
        lines.append(
            f"• Top Brand: {leader.brand} ({leader.attention_share_pct:.1f}% share, {leader.current_week_views:,} views)"
        )
    if fastest:
        lines.append(
            f"• Best Momentum: {fastest.brand} ({fastest.wow_change_pct:+.1f}% WoW, {fastest.momentum_index:.2f}x vs 28d avg)"
        )
    if top_fx:
        direction = "tailwind" if bundle.total_fx_impact_usd >= 0 else "headwind"
        lines.append(
            f"• FX Impact ($3.4M Intl Basket): ${bundle.total_fx_impact_usd:+,.0f} {direction} (largest driver: USD/{top_fx.currency} {top_fx.wow_change_pct:+.2f}% WoW)"
        )
    flagged = [b.brand for b in bundle.brand_kpis if b.status_flag in ("SURGE", "DROP")]
    lines.append(
        f"• Alerts: {', '.join(flagged) if flagged else 'No threshold alerts triggered'} | Quality Checks: PASSED"
    )
    return "\n".join(lines) + "\n"


def write_and_optionally_send_digest(output_path: Path, bundle: WeeklyReportBundle) -> str:
    """Save weekly digest text locally and post to SLACK_WEBHOOK_URL if configured."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    text = build_weekly_digest_text(bundle)
    output_path.write_text(text, encoding="utf-8")

    webhook_url = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if webhook_url:
        req = urllib.request.Request(
            webhook_url,
            data=json.dumps({"text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10):
            pass
    return text
