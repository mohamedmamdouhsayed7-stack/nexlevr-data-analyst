"""Multi-sheet Excel workbook for the 6-month sales and demand forecast."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .data_loader import MonthlyChannelSale
from .forecaster import BusinessForecastBundle

HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="0F172A")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
THIN_BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)


def _style_header(ws, row_idx: int, col_count: int) -> None:
    for col in range(1, col_count + 1):
        c = ws.cell(row=row_idx, column=col)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def _autofit(ws, min_w: int = 12, max_w: int = 52) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        longest = max(len(str(c.value or "")) for c in col_cells)
        ws.column_dimensions[col_letter].width = max(min_w, min(longest + 4, max_w))


def generate_forecast_excel(
    output_path: Path,
    bundle: BusinessForecastBundle,
    records: list[MonthlyChannelSale],
) -> None:
    """Create the business owner Excel forecast workbook."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    # Sheet 1: Executive Summary
    ws = wb.active
    ws.title = "Owner Summary"
    ws["A1"] = f"{bundle.business_name} — 6-Month Sales & Demand Forecast"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Industry: {bundle.industry} | Horizon: {bundle.forecast_months[0]} to {bundle.forecast_months[-1]}"
    ws["A2"].font = SUBTITLE_FONT

    ws.cell(row=4, column=1, value="Key Planning Metric")
    ws.cell(row=4, column=2, value="Value")
    ws.cell(row=4, column=3, value="Plain-Language Meaning")
    _style_header(ws, 4, 3)

    summary_items = [
        ("Expected 6-Month Revenue (Base)", bundle.next_6m_base_revenue, "Most likely total sales over the next 6 months", "$#,##0"),
        ("Conservative Budget Floor", bundle.next_6m_conservative_revenue, "Safe floor for fixed expenses and payroll", "$#,##0"),
        ("Upside / Stretch Potential", bundle.next_6m_upside_revenue, "Revenue if seasonal demand & promos outperform", "$#,##0"),
        ("YoY Growth vs Same 6m Last Year", bundle.next_6m_growth_pct / 100.0, "Expected growth vs H1 prior year", "+0.0%;-0.0%;0.0%"),
        ("Backtest Avg Error (MAPE)", bundle.backtest_mape_pct / 100.0, "Average error when tested on recent actual months", "0.0%"),
    ]
    for idx, (label, val, note, fmt) in enumerate(summary_items, start=5):
        c1 = ws.cell(row=idx, column=1, value=label)
        c2 = ws.cell(row=idx, column=2, value=val)
        c3 = ws.cell(row=idx, column=3, value=note)
        for c in (c1, c2, c3):
            c.font = BODY_FONT
            c.border = THIN_BORDER
        c1.font = BOLD_FONT
        c2.number_format = fmt

    ws["A11"] = "Key Takeaways for the Owner"
    ws["A11"].font = BOLD_FONT
    for offset, line in enumerate(bundle.owner_takeaways, start=12):
        c = ws.cell(row=offset, column=1, value=f"• {line}")
        c.font = BODY_FONT
        ws.merge_cells(start_row=offset, start_column=1, end_row=offset, end_column=3)
    _autofit(ws, min_w=24, max_w=68)

    # Sheet 2: Monthly Forecast
    ws_m = wb.create_sheet("Monthly Forecast")
    headers_m = [
        "Month",
        "Expected Units",
        "Recommended Stock Units",
        "Conservative Revenue",
        "Base Revenue",
        "Upside Revenue",
        "YoY vs Prior Year %",
    ]
    ws_m.append(headers_m)
    _style_header(ws_m, 1, len(headers_m))
    ws_m.freeze_panes = "A2"
    for r_idx, m in enumerate(bundle.monthly_totals, start=2):
        vals = [
            m.month,
            m.base_units,
            m.recommended_stock_units,
            m.conservative_revenue,
            m.base_revenue,
            m.upside_revenue,
            m.yoy_vs_prior_year_pct / 100.0,
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_m.cell(row=r_idx, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c_idx in (2, 3):
                cell.number_format = "#,##0"
            elif c_idx in (4, 5, 6):
                cell.number_format = "$#,##0"
            elif c_idx == 7:
                cell.number_format = "+0.0%;-0.0%;0.0%"
    _autofit(ws_m)

    # Sheet 3: Channel Breakdown
    ws_c = wb.create_sheet("Channel Forecast")
    headers_c = [
        "Month",
        "Channel",
        "Expected Units",
        "Recommended Stock Units",
        "Conservative Revenue",
        "Base Revenue",
        "Upside Revenue",
    ]
    ws_c.append(headers_c)
    _style_header(ws_c, 1, len(headers_c))
    ws_c.freeze_panes = "A2"
    for r_idx, pt in enumerate(bundle.channel_forecasts, start=2):
        vals = [
            pt.month,
            pt.channel,
            pt.base_units,
            pt.recommended_stock_units,
            pt.conservative_revenue,
            pt.base_revenue,
            pt.upside_revenue,
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_c.cell(row=r_idx, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c_idx in (3, 4):
                cell.number_format = "#,##0"
            elif c_idx in (5, 6, 7):
                cell.number_format = "$#,##0"
    _autofit(ws_c)

    # Sheet 4: Accuracy Backtest
    ws_b = wb.create_sheet("Accuracy Check")
    headers_b = ["Month", "Actual Revenue", "Model Forecast", "Abs % Error"]
    ws_b.append(headers_b)
    _style_header(ws_b, 1, len(headers_b))
    ws_b.freeze_panes = "A2"
    for r_idx, bt in enumerate(bundle.backtest_points, start=2):
        vals = [bt.month, bt.actual_revenue, bt.predicted_revenue, bt.abs_pct_error / 100.0]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_b.cell(row=r_idx, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c_idx in (2, 3):
                cell.number_format = "$#,##0"
            elif c_idx == 4:
                cell.number_format = "0.0%"
    _autofit(ws_b)

    # Sheet 5: Historical Sales
    ws_h = wb.create_sheet("Historical Sales")
    headers_h = ["Month", "Channel", "Orders", "Units Sold", "Revenue (USD)", "Avg Order Value"]
    ws_h.append(headers_h)
    _style_header(ws_h, 1, len(headers_h))
    ws_h.freeze_panes = "A2"
    for rec in records:
        ws_h.append([rec.month, rec.channel, rec.orders, rec.units_sold, rec.revenue_usd, rec.avg_order_value_usd])
    _autofit(ws_h)

    wb.save(output_path)
