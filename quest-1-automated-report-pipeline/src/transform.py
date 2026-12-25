"""Transform raw daily brand traffic and FX series into weekly executive KPIs."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean, stdev
from typing import Iterable

from .config import CurrencySpec, PipelineConfig
from .extract import BrandTrafficRow, FxRateRow


@dataclass(frozen=True)
class BrandWeeklyKPI:
    brand: str
    segment: str
    current_week_views: int
    prior_week_views: int
    wow_change_pct: float
    daily_avg_current: float
    daily_avg_28d: float
    momentum_index: float
    attention_share_pct: float
    weekend_share_pct: float
    status_flag: str


@dataclass(frozen=True)
class FxWeeklyKPI:
    currency: str
    region: str
    current_avg_rate: float
    prior_avg_rate: float
    wow_change_pct: float
    week_low: float
    week_high: float
    volatility_pct: float
    weekly_exposure_usd: float
    estimated_fx_impact_usd: float
    status_flag: str


@dataclass(frozen=True)
class WeeklyReportBundle:
    as_of_date: str
    current_week_start: str
    current_week_end: str
    prior_week_start: str
    prior_week_end: str
    total_brand_views_current: int
    total_brand_views_prior: int
    total_brand_wow_pct: float
    total_fx_impact_usd: float
    brand_kpis: list[BrandWeeklyKPI]
    fx_kpis: list[FxWeeklyKPI]
    daily_brand_series: list[dict[str, object]]
    daily_fx_series: list[dict[str, object]]
    insights: list[str]


def _pct_change(current: float, prior: float) -> float:
    if prior == 0:
        return 0.0
    return ((current - prior) / prior) * 100.0


def _classify_brand_status(wow_pct: float, spike_thr: float, drop_thr: float) -> str:
    if wow_pct >= spike_thr:
        return "SURGE"
    if wow_pct <= drop_thr:
        return "DROP"
    if wow_pct >= 3.0:
        return "GROWING"
    if wow_pct <= -3.0:
        return "SOFTENING"
    return "STABLE"


def _classify_fx_status(wow_pct: float, shift_thr: float) -> str:
    if abs(wow_pct) >= shift_thr:
        return "HIGH SHIFT"
    return "NORMAL"


def _compute_brand_kpis(
    traffic_rows: Iterable[BrandTrafficRow],
    end_date: date,
    config: PipelineConfig,
) -> tuple[list[BrandWeeklyKPI], list[dict[str, object]]]:
    curr_start = end_date - timedelta(days=6)
    prior_end = curr_start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=6)
    baseline_start = end_date - timedelta(days=27)

    by_brand: dict[str, list[BrandTrafficRow]] = defaultdict(list)
    segment_by_brand: dict[str, str] = {}
    daily_rows: list[dict[str, object]] = []

    for row in traffic_rows:
        by_brand[row.brand].append(row)
        segment_by_brand[row.brand] = row.segment
        daily_rows.append(
            {
                "date": row.metric_date,
                "brand": row.brand,
                "segment": row.segment,
                "views": row.views,
            }
        )

    daily_rows.sort(key=lambda r: (str(r["date"]), str(r["brand"])))

    raw_totals: dict[str, int] = {}
    for brand_spec in config.brands:
        rows = by_brand.get(brand_spec.name, [])
        curr_views = sum(
            r.views for r in rows if curr_start.isoformat() <= r.metric_date <= end_date.isoformat()
        )
        raw_totals[brand_spec.name] = curr_views

    grand_total_curr = sum(raw_totals.values()) or 1

    kpis: list[BrandWeeklyKPI] = []
    for brand_spec in config.brands:
        rows = by_brand.get(brand_spec.name, [])
        curr_rows = [
            r for r in rows if curr_start.isoformat() <= r.metric_date <= end_date.isoformat()
        ]
        prior_rows = [
            r for r in rows if prior_start.isoformat() <= r.metric_date <= prior_end.isoformat()
        ]
        base_rows = [
            r for r in rows if baseline_start.isoformat() <= r.metric_date <= end_date.isoformat()
        ]

        curr_sum = sum(r.views for r in curr_rows)
        prior_sum = sum(r.views for r in prior_rows)
        wow_pct = _pct_change(curr_sum, prior_sum)

        daily_avg_curr = curr_sum / len(curr_rows) if curr_rows else 0.0
        daily_avg_28d = (sum(r.views for r in base_rows) / len(base_rows)) if base_rows else 0.0
        momentum = (daily_avg_curr / daily_avg_28d) if daily_avg_28d > 0 else 1.0

        weekend_views = sum(
            r.views for r in curr_rows if date.fromisoformat(r.metric_date).weekday() >= 5
        )
        weekend_share = (weekend_views / curr_sum * 100.0) if curr_sum > 0 else 0.0
        share_pct = (curr_sum / grand_total_curr) * 100.0

        kpis.append(
            BrandWeeklyKPI(
                brand=brand_spec.name,
                segment=segment_by_brand.get(brand_spec.name, brand_spec.segment),
                current_week_views=curr_sum,
                prior_week_views=prior_sum,
                wow_change_pct=round(wow_pct, 2),
                daily_avg_current=round(daily_avg_curr, 1),
                daily_avg_28d=round(daily_avg_28d, 1),
                momentum_index=round(momentum, 3),
                attention_share_pct=round(share_pct, 2),
                weekend_share_pct=round(weekend_share, 2),
                status_flag=_classify_brand_status(
                    wow_pct, config.wow_spike_threshold_pct, config.wow_drop_threshold_pct
                ),
            )
        )

    kpis.sort(key=lambda k: k.current_week_views, reverse=True)
    return kpis, daily_rows


def _compute_fx_kpis(
    fx_rows: Iterable[FxRateRow],
    end_date: date,
    config: PipelineConfig,
) -> tuple[list[FxWeeklyKPI], list[dict[str, object]]]:
    curr_start = end_date - timedelta(days=6)
    prior_end = curr_start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=6)

    by_currency: dict[str, list[FxRateRow]] = defaultdict(list)
    daily_rows: list[dict[str, object]] = []
    for row in fx_rows:
        by_currency[row.target_currency].append(row)
        daily_rows.append(
            {
                "date": row.rate_date,
                "base": row.base_currency,
                "currency": row.target_currency,
                "rate": row.rate,
            }
        )
    daily_rows.sort(key=lambda r: (str(r["date"]), str(r["currency"])))

    spec_map: dict[str, CurrencySpec] = {c.code: c for c in config.currencies}
    kpis: list[FxWeeklyKPI] = []

    for code, spec in spec_map.items():
        rows = sorted(by_currency.get(code, []), key=lambda r: r.rate_date)
        curr_rates = [
            r.rate for r in rows if curr_start.isoformat() <= r.rate_date <= end_date.isoformat()
        ]
        prior_rates = [
            r.rate for r in rows if prior_start.isoformat() <= r.rate_date <= prior_end.isoformat()
        ]

        # Fall back to the most recent observations if the calendar window lands on market holidays.
        if not curr_rates and rows:
            curr_rates = [r.rate for r in rows[-5:]]
        if not prior_rates and len(rows) > len(curr_rates):
            prior_rates = [r.rate for r in rows[max(0, len(rows) - 10) : len(rows) - len(curr_rates)]]

        curr_avg = mean(curr_rates) if curr_rates else 0.0
        prior_avg = mean(prior_rates) if prior_rates else curr_avg
        wow_pct = _pct_change(curr_avg, prior_avg)

        # Rate is foreign currency per 1 USD: higher rate = stronger USD = lower USD translation value.
        fx_impact = (
            spec.weekly_exposure_usd * ((prior_avg / curr_avg) - 1.0)
            if curr_avg > 0 and prior_avg > 0
            else 0.0
        )
        vol_pct = ((stdev(curr_rates) / curr_avg) * 100.0) if len(curr_rates) >= 2 and curr_avg > 0 else 0.0

        kpis.append(
            FxWeeklyKPI(
                currency=code,
                region=spec.region,
                current_avg_rate=round(curr_avg, 4),
                prior_avg_rate=round(prior_avg, 4),
                wow_change_pct=round(wow_pct, 2),
                week_low=round(min(curr_rates), 4) if curr_rates else 0.0,
                week_high=round(max(curr_rates), 4) if curr_rates else 0.0,
                volatility_pct=round(vol_pct, 3),
                weekly_exposure_usd=spec.weekly_exposure_usd,
                estimated_fx_impact_usd=round(fx_impact, 2),
                status_flag=_classify_fx_status(wow_pct, config.fx_shift_threshold_pct),
            )
        )

    kpis.sort(key=lambda k: abs(k.estimated_fx_impact_usd), reverse=True)
    return kpis, daily_rows


def _build_insights(
    brand_kpis: list[BrandWeeklyKPI],
    fx_kpis: list[FxWeeklyKPI],
    total_wow_pct: float,
    total_fx_impact: float,
) -> list[str]:
    insights: list[str] = []
    if brand_kpis:
        leader = brand_kpis[0]
        fastest = max(brand_kpis, key=lambda k: k.wow_change_pct)
        weakest = min(brand_kpis, key=lambda k: k.wow_change_pct)
        insights.append(
            f"Market attention leader: {leader.brand} captured {leader.attention_share_pct:.1f}% "
            f"of tracked sector traffic ({leader.current_week_views:,} weekly views, "
            f"{leader.wow_change_pct:+.1f}% WoW)."
        )
        insights.append(
            f"Strongest weekly momentum: {fastest.brand} moved {fastest.wow_change_pct:+.1f}% WoW "
            f"(momentum index {fastest.momentum_index:.2f}x vs 28-day baseline), while "
            f"{weakest.brand} trailed at {weakest.wow_change_pct:+.1f}% WoW."
        )
        insights.append(
            f"Overall sector attention shifted {total_wow_pct:+.1f}% week-over-week across "
            f"all {len(brand_kpis)} monitored e-commerce brands."
        )
    if fx_kpis:
        top_fx = fx_kpis[0]
        direction = "tailwind" if total_fx_impact >= 0 else "headwind"
        insights.append(
            f"Cross-border FX translation produced a net weekly {direction} of "
            f"${total_fx_impact:+,.0f} on the benchmark $3.4M international GMV basket, "
            f"driven primarily by USD/{top_fx.currency} ({top_fx.wow_change_pct:+.2f}% WoW)."
        )
    return insights


def build_weekly_report_bundle(
    traffic_rows: list[BrandTrafficRow],
    fx_rows: list[FxRateRow],
    end_date: date,
    config: PipelineConfig,
) -> WeeklyReportBundle:
    """Aggregate daily data into a complete weekly executive report bundle."""
    curr_start = end_date - timedelta(days=6)
    prior_end = curr_start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=6)

    brand_kpis, daily_brand_series = _compute_brand_kpis(traffic_rows, end_date, config)
    fx_kpis, daily_fx_series = _compute_fx_kpis(fx_rows, end_date, config)

    total_curr = sum(k.current_week_views for k in brand_kpis)
    total_prior = sum(k.prior_week_views for k in brand_kpis)
    total_wow = round(_pct_change(total_curr, total_prior), 2)
    total_fx_impact = round(sum(k.estimated_fx_impact_usd for k in fx_kpis), 2)

    insights = _build_insights(brand_kpis, fx_kpis, total_wow, total_fx_impact)

    return WeeklyReportBundle(
        as_of_date=end_date.isoformat(),
        current_week_start=curr_start.isoformat(),
        current_week_end=end_date.isoformat(),
        prior_week_start=prior_start.isoformat(),
        prior_week_end=prior_end.isoformat(),
        total_brand_views_current=total_curr,
        total_brand_views_prior=total_prior,
        total_brand_wow_pct=total_wow,
        total_fx_impact_usd=total_fx_impact,
        brand_kpis=brand_kpis,
        fx_kpis=fx_kpis,
        daily_brand_series=daily_brand_series,
        daily_fx_series=daily_fx_series,
        insights=insights,
    )
