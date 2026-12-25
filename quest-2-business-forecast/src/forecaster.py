"""Explainable seasonal-trend forecasting and holdout backtesting engine."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np

from .data_loader import ForecastConfig, MonthlyChannelSale


@dataclass(frozen=True)
class BacktestPoint:
    month: str
    actual_revenue: float
    predicted_revenue: float
    abs_pct_error: float


@dataclass(frozen=True)
class ModelBenchmark:
    model_name: str
    mape_pct: float
    mae_usd: float
    is_selected: bool
    plain_note: str


@dataclass(frozen=True)
class ChannelForecastPoint:
    month: str
    channel: str
    base_units: int
    recommended_stock_units: int
    base_revenue: float
    conservative_revenue: float
    upside_revenue: float


@dataclass(frozen=True)
class MonthlyTotalForecast:
    month: str
    base_units: int
    recommended_stock_units: int
    base_revenue: float
    conservative_revenue: float
    upside_revenue: float
    yoy_vs_prior_year_pct: float


@dataclass(frozen=True)
class ChannelSummary:
    channel: str
    last_6m_revenue: float
    next_6m_base_revenue: float
    expected_growth_pct: float
    next_6m_base_units: int
    share_of_forecast_pct: float


@dataclass(frozen=True)
class BusinessForecastBundle:
    business_name: str
    industry: str
    history_months: list[str]
    history_total_revenue: list[float]
    history_total_units: list[int]
    forecast_months: list[str]
    monthly_totals: list[MonthlyTotalForecast]
    channel_forecasts: list[ChannelForecastPoint]
    channel_summaries: list[ChannelSummary]
    backtest_points: list[BacktestPoint]
    model_benchmarks: list[ModelBenchmark]
    backtest_mape_pct: float
    backtest_mae_usd: float
    monthly_growth_rate_pct: float
    peak_month_label: str
    peak_month_lift_pct: float
    low_month_label: str
    low_month_dip_pct: float
    last_6m_total_revenue: float
    next_6m_base_revenue: float
    next_6m_conservative_revenue: float
    next_6m_upside_revenue: float
    next_6m_growth_pct: float
    owner_takeaways: list[str]
    action_plan: list[dict[str, str]]


def _add_months(ym: str, delta: int) -> str:
    year, month = map(int, ym.split("-"))
    total_months = year * 12 + (month - 1) + delta
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    return f"{new_year:04d}-{new_month:02d}"


def _month_name(ym_or_num: str | int) -> str:
    month_num = int(ym_or_num.split("-")[1]) if isinstance(ym_or_num, str) else int(ym_or_num)
    return date(2026, month_num, 1).strftime("%B")


def _fit_seasonal_trend(
    months: list[str],
    values: list[float],
) -> tuple[float, float, dict[int, float], float]:
    """Fit OLS linear trend + normalized multiplicative monthly seasonal indices."""
    t = np.arange(len(values), dtype=float)
    y = np.array(values, dtype=float)

    slope, intercept = np.polyfit(t, y, 1)
    trend = np.maximum(intercept + slope * t, 1.0)
    ratios = y / trend

    by_cal_month: dict[int, list[float]] = defaultdict(list)
    for ym, ratio in zip(months, ratios):
        cal_m = int(ym.split("-")[1])
        by_cal_month[cal_m].append(float(ratio))

    raw_indices = {m: float(np.mean(by_cal_month[m])) if m in by_cal_month else 1.0 for m in range(1, 13)}
    mean_index = float(np.mean(list(raw_indices.values()))) or 1.0
    norm_indices = {m: val / mean_index for m, val in raw_indices.items()}

    fitted = np.array([
        max(1.0, (intercept + slope * idx) * norm_indices[int(ym.split("-")[1])])
        for idx, ym in enumerate(months)
    ])
    rel_errors = np.abs(y - fitted) / np.maximum(y, 1.0)
    sigma_rel = float(np.std(rel_errors))
    return float(intercept), float(slope), norm_indices, max(sigma_rel, 0.03)


def _predict_series(
    start_index: int,
    future_months: list[str],
    intercept: float,
    slope: float,
    seasonal_indices: dict[int, float],
) -> list[float]:
    preds: list[float] = []
    for step, ym in enumerate(future_months):
        t_val = start_index + step
        cal_m = int(ym.split("-")[1])
        level = max(1.0, intercept + slope * t_val)
        preds.append(level * seasonal_indices[cal_m])
    return preds


def build_business_forecast(
    records: list[MonthlyChannelSale],
    config: ForecastConfig,
) -> BusinessForecastBundle:
    """Run holdout validation and produce a 6-month multi-channel forecast."""
    months = sorted({r.month for r in records})
    channels = sorted({r.channel for r in records})
    lookup = {(r.month, r.channel): r for r in records}

    history_total_rev = [
        round(sum(lookup[(m, c)].revenue_usd for c in channels if (m, c) in lookup), 2)
        for m in months
    ]
    history_total_units = [
        sum(lookup[(m, c)].units_sold for c in channels if (m, c) in lookup)
        for m in months
    ]

    # 1. Holdout Backtest on total revenue over the last N months.
    holdout = min(config.holdout_months, max(1, len(months) - 12))
    train_months = months[:-holdout]
    test_months = months[-holdout:]
    train_rev = history_total_rev[:-holdout]
    test_rev = history_total_rev[-holdout:]

    bt_intercept, bt_slope, bt_season, _ = _fit_seasonal_trend(train_months, train_rev)
    bt_preds = _predict_series(len(train_months), test_months, bt_intercept, bt_slope, bt_season)

    backtest_points: list[BacktestPoint] = []
    for ym, actual, pred in zip(test_months, test_rev, bt_preds):
        ape = abs(actual - pred) / actual * 100.0
        backtest_points.append(
            BacktestPoint(
                month=ym,
                actual_revenue=round(actual, 2),
                predicted_revenue=round(pred, 2),
                abs_pct_error=round(ape, 2),
            )
        )

    mape = round(float(np.mean([p.abs_pct_error for p in backtest_points])), 2)
    mae = round(float(np.mean([abs(p.actual_revenue - p.predicted_revenue) for p in backtest_points])), 2)

    # Benchmark against simpler owner heuristics on the exact same holdout months.
    # Baseline A: Same month last year (Seasonal Naive)
    hist_lookup = dict(zip(months, history_total_rev))
    naive_errs = []
    naive_abs = []
    for ym, actual in zip(test_months, test_rev):
        prev_yr_val = hist_lookup.get(_add_months(ym, -12), float(np.mean(train_rev)))
        naive_errs.append(abs(actual - prev_yr_val) / actual * 100.0)
        naive_abs.append(abs(actual - prev_yr_val))

    # Baseline B: Trailing 3-month moving average
    ma_val = float(np.mean(train_rev[-3:]))
    ma_errs = [abs(actual - ma_val) / actual * 100.0 for actual in test_rev]
    ma_abs = [abs(actual - ma_val) for actual in test_rev]

    model_benchmarks = [
        ModelBenchmark(
            model_name="Seasonal-Trend (Selected)",
            mape_pct=mape,
            mae_usd=mae,
            is_selected=True,
            plain_note="Captures both your monthly growth trend and holiday peaks.",
        ),
        ModelBenchmark(
            model_name="3-Month Moving Avg",
            mape_pct=round(float(np.mean(ma_errs)), 2),
            mae_usd=round(float(np.mean(ma_abs)), 2),
            is_selected=False,
            plain_note="Misses recurring seasonal spikes like Nov–Dec holidays.",
        ),
        ModelBenchmark(
            model_name="Same Month Last Year",
            mape_pct=round(float(np.mean(naive_errs)), 2),
            mae_usd=round(float(np.mean(naive_abs)), 2),
            is_selected=False,
            plain_note="Captures seasonality but ignores year-over-year business growth.",
        ),
    ]

    # 2. Full-history fit for total business seasonality & growth diagnostics.
    tot_intercept, tot_slope, tot_season, _ = _fit_seasonal_trend(months, history_total_rev)
    avg_hist_rev = float(np.mean(history_total_rev))
    monthly_growth_pct = round((tot_slope / avg_hist_rev) * 100.0, 2) if avg_hist_rev > 0 else 0.0

    peak_m = max(tot_season, key=lambda m: tot_season[m])
    low_m = min(tot_season, key=lambda m: tot_season[m])
    peak_lift_pct = round((tot_season[peak_m] - 1.0) * 100.0, 1)
    low_dip_pct = round((tot_season[low_m] - 1.0) * 100.0, 1)

    # 3. Per-channel 6-month forecast.
    future_months = [_add_months(months[-1], i + 1) for i in range(config.horizon_months)]
    channel_forecasts: list[ChannelForecastPoint] = []
    channel_summaries: list[ChannelSummary] = []

    # Uncertainty band grows mildly with horizon using empirical backtest error floor.
    base_rel_error = max(mape / 100.0, 0.04)

    for ch in channels:
        ch_rev = [lookup[(m, ch)].revenue_usd for m in months]
        ch_units = [float(lookup[(m, ch)].units_sold) for m in months]

        r_int, r_slope, r_seas, r_sig = _fit_seasonal_trend(months, ch_rev)
        u_int, u_slope, u_seas, _ = _fit_seasonal_trend(months, ch_units)

        pred_rev = _predict_series(len(months), future_months, r_int, r_slope, r_seas)
        pred_units = _predict_series(len(months), future_months, u_int, u_slope, u_seas)

        ch_rel_band = max(base_rel_error, r_sig) * config.planning_band_z
        ch_next_6_rev = 0.0
        ch_next_6_units = 0

        for step, (ym, rev_val, unit_val) in enumerate(zip(future_months, pred_rev, pred_units)):
            horizon_scale = 1.0 + 0.08 * step
            band = min(0.20, ch_rel_band * horizon_scale)
            units_int = max(1, round(unit_val))
            stock_units = round(units_int * (1.0 + config.safety_stock_pct / 100.0))

            channel_forecasts.append(
                ChannelForecastPoint(
                    month=ym,
                    channel=ch,
                    base_units=units_int,
                    recommended_stock_units=stock_units,
                    base_revenue=round(rev_val, 2),
                    conservative_revenue=round(rev_val * (1.0 - band), 2),
                    upside_revenue=round(rev_val * (1.0 + band), 2),
                )
            )
            ch_next_6_rev += rev_val
            ch_next_6_units += units_int

        last_6_ch_rev = sum(ch_rev[-6:])
        growth_pct = ((ch_next_6_rev - last_6_ch_rev) / last_6_ch_rev * 100.0) if last_6_ch_rev > 0 else 0.0
        channel_summaries.append(
            ChannelSummary(
                channel=ch,
                last_6m_revenue=round(last_6_ch_rev, 2),
                next_6m_base_revenue=round(ch_next_6_rev, 2),
                expected_growth_pct=round(growth_pct, 1),
                next_6m_base_units=ch_next_6_units,
                share_of_forecast_pct=0.0,  # filled once total is summed
            )
        )

    total_next_6_base = sum(s.next_6m_base_revenue for s in channel_summaries) or 1.0
    channel_summaries = [
        ChannelSummary(
            channel=s.channel,
            last_6m_revenue=s.last_6m_revenue,
            next_6m_base_revenue=s.next_6m_base_revenue,
            expected_growth_pct=s.expected_growth_pct,
            next_6m_base_units=s.next_6m_base_units,
            share_of_forecast_pct=round(s.next_6m_base_revenue / total_next_6_base * 100.0, 1),
        )
        for s in sorted(channel_summaries, key=lambda x: x.next_6m_base_revenue, reverse=True)
    ]

    # Aggregate monthly totals across channels.
    rev_by_month = dict(zip(months, history_total_rev))
    monthly_totals: list[MonthlyTotalForecast] = []
    for ym in future_months:
        pts = [p for p in channel_forecasts if p.month == ym]
        base_rev = round(sum(p.base_revenue for p in pts), 2)
        cons_rev = round(sum(p.conservative_revenue for p in pts), 2)
        up_rev = round(sum(p.upside_revenue for p in pts), 2)
        base_u = sum(p.base_units for p in pts)
        stock_u = sum(p.recommended_stock_units for p in pts)
        prior_yr_ym = _add_months(ym, -12)
        prior_yr_rev = rev_by_month.get(prior_yr_ym, 0.0)
        yoy_pct = round(((base_rev - prior_yr_rev) / prior_yr_rev * 100.0), 1) if prior_yr_rev > 0 else 0.0

        monthly_totals.append(
            MonthlyTotalForecast(
                month=ym,
                base_units=base_u,
                recommended_stock_units=stock_u,
                base_revenue=base_rev,
                conservative_revenue=cons_rev,
                upside_revenue=up_rev,
                yoy_vs_prior_year_pct=yoy_pct,
            )
        )

    last_6m_rev = round(sum(history_total_rev[-6:]), 2)
    next_6m_base = round(sum(m.base_revenue for m in monthly_totals), 2)
    next_6m_cons = round(sum(m.conservative_revenue for m in monthly_totals), 2)
    next_6m_up = round(sum(m.upside_revenue for m in monthly_totals), 2)

    # Compare H1 2027 forecast against H1 2026 actuals (same seasonal half-year) for fair comparison.
    same_period_last_year = round(sum(rev_by_month[_add_months(ym, -12)] for ym in future_months if _add_months(ym, -12) in rev_by_month), 2)
    yoy_6m_growth = round(((next_6m_base - same_period_last_year) / same_period_last_year * 100.0), 1) if same_period_last_year > 0 else 0.0

    fastest_ch = max(channel_summaries, key=lambda c: c.expected_growth_pct)
    top_ch = channel_summaries[0]
    first_fc = monthly_totals[0]
    last_fc = monthly_totals[-1]

    owner_takeaways = [
        (
            f"Expected 6-month revenue is ${next_6m_base:,.0f} (planning range: "
            f"${next_6m_cons:,.0f} conservative to ${next_6m_up:,.0f} upside), representing "
            f"{yoy_6m_growth:+.1f}% growth compared to the same 6 months last year."
        ),
        (
            f"Forecast reliability check: when tested on the last {len(backtest_points)} months of actual sales, "
            f"the model stayed within ±{mape:.1f}% on average (~${mae:,.0f} per month)."
        ),
        (
            f"Seasonal rhythm to plan around: {_month_name(low_m)} is typically your quietest month "
            f"({low_dip_pct:+.1f}% vs annual average), while {_month_name(peak_m)} is your biggest surge "
            f"({peak_lift_pct:+.1f}%). Expect a natural post-holiday dip in {_month_name(first_fc.month)} "
            f"(${first_fc.base_revenue:,.0f}) followed by steady recovery to ${last_fc.base_revenue:,.0f} by "
            f"{_month_name(last_fc.month)}."
        ),
        (
            f"Channel momentum: {top_ch.channel} drives the largest share ({top_ch.share_of_forecast_pct:.1f}% of revenue), "
            f"while {fastest_ch.channel} is growing fastest ({fastest_ch.expected_growth_pct:+.1f}% vs the last 6 months)."
        ),
    ]

    total_stock_q1 = sum(m.recommended_stock_units for m in monthly_totals[:3])
    total_base_q1 = sum(m.base_units for m in monthly_totals[:3])
    action_plan = [
        {
            "area": "Inventory & Purchasing",
            "when": "January – March",
            "recommendation": (
                f"Order {total_stock_q1:,} total units for Q1 ({total_base_q1:,} expected sales + "
                f"{config.safety_stock_pct:.0f}% safety buffer) instead of matching December holiday volume, "
                "preventing excess cash tied up during the Jan–Feb dip."
            ),
        },
        {
            "area": "Cash Flow Budgeting",
            "when": "Monthly",
            "recommendation": (
                f"Anchor fixed operating costs (rent, payroll, software) to the Conservative plan "
                f"(${next_6m_cons / config.horizon_months:,.0f}/mo average) so the business stays cash-positive even in a slower month."
            ),
        },
        {
            "area": "Growth Focus",
            "when": "Spring (March – May)",
            "recommendation": (
                f"Lean marketing budget into {fastest_ch.channel} and bundle offers ahead of the spring rebound "
                f"to capture the Upside scenario (${next_6m_up - next_6m_base:+,.0f} potential incremental revenue)."
            ),
        },
    ]

    return BusinessForecastBundle(
        business_name=config.business_name,
        industry=config.industry,
        history_months=months,
        history_total_revenue=history_total_rev,
        history_total_units=history_total_units,
        forecast_months=future_months,
        monthly_totals=monthly_totals,
        channel_forecasts=channel_forecasts,
        channel_summaries=channel_summaries,
        backtest_points=backtest_points,
        model_benchmarks=model_benchmarks,
        backtest_mape_pct=mape,
        backtest_mae_usd=mae,
        monthly_growth_rate_pct=monthly_growth_pct,
        peak_month_label=_month_name(peak_m),
        peak_month_lift_pct=peak_lift_pct,
        low_month_label=_month_name(low_m),
        low_month_dip_pct=low_dip_pct,
        last_6m_total_revenue=last_6m_rev,
        next_6m_base_revenue=next_6m_base,
        next_6m_conservative_revenue=next_6m_cons,
        next_6m_upside_revenue=next_6m_up,
        next_6m_growth_pct=yoy_6m_growth,
        owner_takeaways=owner_takeaways,
        action_plan=action_plan,
    )
