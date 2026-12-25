"""Publication-grade matplotlib charts synced to the Editorial Analytics palette."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

from .forecaster import BusinessForecastBundle

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#E7E5DF",
        "axes.linewidth": 0.9,
        "grid.color": "#ECEAE4",
        "grid.linestyle": "--",
        "grid.linewidth": 0.65,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
    }
)


def _short_month_labels(months: list[str]) -> list[str]:
    return [f"{m[2:4]}-{m[5:7]}" for m in months]


def generate_forecast_charts(charts_dir: Path, bundle: BusinessForecastBundle) -> dict[str, Path]:
    """Render four polished charts and return their file paths."""
    charts_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # 1. Total Revenue History + 6-Month Scenario Band
    hist_m = bundle.history_months
    fc_m = bundle.forecast_months
    all_m = hist_m + fc_m
    x_hist = list(range(len(hist_m)))
    x_fc = list(range(len(hist_m) - 1, len(all_m)))

    last_actual = bundle.history_total_revenue[-1]
    fc_base = [last_actual] + [m.base_revenue for m in bundle.monthly_totals]
    fc_cons = [last_actual] + [m.conservative_revenue for m in bundle.monthly_totals]
    fc_up = [last_actual] + [m.upside_revenue for m in bundle.monthly_totals]

    fig, ax = plt.subplots(figsize=(9.8, 4.5), dpi=220)
    ax.axvspan(len(hist_m) - 0.5, len(all_m) - 0.5, color="#F7F6F3", alpha=0.95)
    ax.plot(x_hist, bundle.history_total_revenue, color="#141619", linewidth=2.4, marker="o", markersize=3.8, label="Actual Sales (24m)")
    ax.plot(x_fc, fc_base, color="#0E7C66", linewidth=2.7, linestyle="--", marker="o", markersize=5, label="Expected Forecast (Base)")
    ax.fill_between(x_fc, fc_cons, fc_up, color="#0E7C66", alpha=0.16, label="Conservative – Upside Range")

    ax.axvline(x=len(hist_m) - 0.5, color="#9CA3AF", linestyle=":", linewidth=1.3)
    top_y = max(max(bundle.history_total_revenue), max(fc_up)) * 1.14
    ax.text(len(hist_m) + 0.4, top_y * 0.93, "6-MONTH FORECAST →", fontsize=8.5, fontweight="bold", color="#0E7C66")

    ax.annotate(
        f"${last_actual:,.0f}",
        xy=(x_hist[-1], last_actual),
        xytext=(-46, 10),
        textcoords="offset points",
        fontsize=8,
        fontweight="bold",
        color="#141619",
    )
    ax.annotate(
        f"${fc_base[-1]:,.0f}",
        xy=(x_fc[-1], fc_base[-1]),
        xytext=(-26, 11),
        textcoords="offset points",
        fontsize=8.5,
        fontweight="bold",
        color="#0E7C66",
    )

    ax.set_ylim(0, top_y)
    ax.set_title(f"{bundle.business_name}: 24-Month Sales History & 6-Month Forecast", fontsize=12.2, fontweight="bold", pad=12, color="#141619")
    ax.set_ylabel("Monthly Revenue ($)", fontsize=10, color="#646873")
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    tick_idx = list(range(0, len(all_m), 3))
    if (len(all_m) - 1) not in tick_idx:
        tick_idx.append(len(all_m) - 1)
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([_short_month_labels(all_m)[i] for i in tick_idx], fontsize=8.5, color="#646873")
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E7E5DF", framealpha=0.96, fontsize=8.5)
    fig.tight_layout()
    p1 = charts_dir / "total_revenue_forecast.png"
    fig.savefig(p1)
    plt.close(fig)
    paths["revenue_forecast"] = p1

    # 2. Holdout Accuracy Check (Actual vs Model Prediction)
    bt_m = [p.month for p in bundle.backtest_points]
    bt_act = [p.actual_revenue for p in bundle.backtest_points]
    bt_pred = [p.predicted_revenue for p in bundle.backtest_points]
    x = list(range(len(bt_m)))
    width = 0.36

    fig, ax = plt.subplots(figsize=(7.8, 3.9), dpi=220)
    b1 = ax.bar([i - width / 2 for i in x], bt_act, width=width, color="#141619", label="Actual Revenue")
    b2 = ax.bar([i + width / 2 for i in x], bt_pred, width=width, color="#0E7C66", label="Model Forecast")
    ax.bar_label(b1, labels=[f"${v/1000:.1f}k" for v in bt_act], padding=3, fontsize=7.8, color="#141619")
    ax.bar_label(b2, labels=[f"${v/1000:.1f}k" for v in bt_pred], padding=3, fontsize=7.8, color="#0E7C66", fontweight="bold")

    ax.set_ylim(0, max(max(bt_act), max(bt_pred)) * 1.18)
    ax.set_title(
        f"Accuracy Check on Last {len(bt_m)} Months (Avg Error: ±{bundle.backtest_mape_pct:.1f}%)",
        fontsize=11.3,
        fontweight="bold",
        pad=10,
        color="#141619",
    )
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_xticks(x)
    ax.set_xticklabels(bt_m, fontsize=9, color="#646873")
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E7E5DF", fontsize=8.5)
    fig.tight_layout()
    p2 = charts_dir / "backtest_accuracy.png"
    fig.savefig(p2)
    plt.close(fig)
    paths["backtest"] = p2

    # 3. Next 6 Months Revenue by Sales Channel
    ch_names = [c.channel for c in bundle.channel_summaries]
    last_6 = [c.last_6m_revenue for c in bundle.channel_summaries]
    next_6 = [c.next_6m_base_revenue for c in bundle.channel_summaries]
    cx = list(range(len(ch_names)))

    fig, ax = plt.subplots(figsize=(7.8, 3.9), dpi=220)
    c1 = ax.bar([i - width / 2 for i in cx], last_6, width=width, color="#B8B4AA", label="Last 6 Months Actual")
    c2 = ax.bar([i + width / 2 for i in cx], next_6, width=width, color="#B45309", label="Next 6 Months Forecast")
    ax.bar_label(c1, labels=[f"${v/1000:.0f}k" for v in last_6], padding=3, fontsize=8, color="#646873")
    ax.bar_label(c2, labels=[f"${v/1000:.0f}k" for v in next_6], padding=3, fontsize=8, fontweight="bold", color="#92400E")

    ax.set_ylim(0, max(max(last_6), max(next_6)) * 1.18)
    ax.set_title("6-Month Channel Outlook (Actual vs Forecast)", fontsize=11.3, fontweight="bold", pad=10, color="#141619")
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_xticks(cx)
    ax.set_xticklabels(ch_names, fontsize=9.5, color="#141619")
    ax.grid(True, axis="y")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E7E5DF", fontsize=8.5)
    fig.tight_layout()
    p3 = charts_dir / "channel_demand_outlook.png"
    fig.savefig(p3)
    plt.close(fig)
    paths["channels"] = p3

    # 4. Model Benchmark Comparison (Lower MAPE % = Better)
    bm_sorted = sorted(bundle.model_benchmarks, key=lambda b: b.mape_pct, reverse=True)
    bm_names = [b.model_name for b in bm_sorted]
    bm_mapes = [b.mape_pct for b in bm_sorted]
    bm_colors = ["#0E7C66" if b.is_selected else "#B8B4AA" for b in bm_sorted]

    fig, ax = plt.subplots(figsize=(7.8, 3.3), dpi=220)
    bars = ax.barh(bm_names, bm_mapes, color=bm_colors, height=0.52)
    ax.bar_label(bars, labels=[f"±{v:.1f}% error" for v in bm_mapes], padding=6, fontsize=9, fontweight="bold", color="#141619")
    ax.set_xlim(0, max(bm_mapes) * 1.32)
    ax.set_title("Forecast Error by Method (Lower = More Accurate)", fontsize=10.8, fontweight="bold", pad=10, color="#141619", loc="left")
    ax.set_xlabel("Average Monthly Error (%)", fontsize=9.5, color="#646873")
    ax.grid(True, axis="x")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    p4 = charts_dir / "model_benchmark.png"
    fig.savefig(p4)
    plt.close(fig)
    paths["benchmark"] = p4

    return paths
