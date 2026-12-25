"""Formatted multi-sheet Excel workbook generator for weekly business reporting."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .transform import WeeklyReportBundle

HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
ACCENT_FILL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
POSITIVE_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
NEGATIVE_FILL = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")

TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="0F172A")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")

THIN_BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)


def _style_header_row(ws, row_idx: int, col_count: int) -> None:
    for col in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def _auto_fit_columns(ws, min_width: int = 12, max_width: int = 48) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        lengths = [len(str(c.value or "")) for c in col_cells]
        best = max(lengths) if lengths else min_width
        ws.column_dimensions[col_letter].width = max(min_width, min(best + 4, max_width))


def _write_summary_sheet(wb: Workbook, bundle: WeeklyReportBundle) -> None:
    ws = wb.active
    ws.title = "Executive Summary"
    ws.views.sheetView[0].showGridLines = True

    ws["A1"] = "Global E-Commerce & FX Weekly Intelligence Report"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = (
        f"Reporting Window: {bundle.current_week_start} to {bundle.current_week_end} "
        f"(vs prior week {bundle.prior_week_start} to {bundle.prior_week_end}) | "
        f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}"
    )
    ws["A2"].font = SUBTITLE_FONT

    kpi_headers = ["Metric", "Value", "Notes"]
    for idx, text in enumerate(kpi_headers, start=1):
        ws.cell(row=4, column=idx, value=text)
    _style_header_row(ws, 4, 3)

    summary_rows = [
        ("Tracked Sector Weekly Views", bundle.total_brand_views_current, "Combined Wikimedia brand attention"),
        ("Prior Week Sector Views", bundle.total_brand_views_prior, "Previous 7-day baseline"),
        ("Sector Attention WoW %", bundle.total_brand_wow_pct / 100.0, "Week-over-week change"),
        ("Net Weekly FX Impact (USD)", bundle.total_fx_impact_usd, "On $3.4M benchmark international GMV"),
    ]
    for offset, (label, val, note) in enumerate(summary_rows, start=5):
        c1 = ws.cell(row=offset, column=1, value=label)
        c2 = ws.cell(row=offset, column=2, value=val)
        c3 = ws.cell(row=offset, column=3, value=note)
        for c in (c1, c2, c3):
            c.font = BODY_FONT
            c.border = THIN_BORDER
        c1.font = BOLD_FONT
        if "WoW %" in label:
            c2.number_format = "+0.0%;-0.0%;0.0%"
        elif "FX Impact" in label:
            c2.number_format = "+$#,##0;-$#,##0;$0"
        else:
            c2.number_format = "#,##0"

    ws["A10"] = "Automated Executive Takeaways"
    ws["A10"].font = BOLD_FONT
    for idx, insight in enumerate(bundle.insights, start=11):
        cell = ws.cell(row=idx, column=1, value=f"• {insight}")
        cell.font = BODY_FONT
        ws.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=3)

    _auto_fit_columns(ws, min_width=24, max_width=64)


def _write_brand_sheet(wb: Workbook, bundle: WeeklyReportBundle) -> None:
    ws = wb.create_sheet("Brand Weekly KPIs")
    headers = [
        "Brand",
        "Segment",
        "Current Week Views",
        "Prior Week Views",
        "WoW %",
        "Daily Avg (7d)",
        "Daily Avg (28d)",
        "Momentum Index",
        "Attention Share %",
        "Weekend Share %",
        "Status",
    ]
    ws.append(headers)
    _style_header_row(ws, 1, len(headers))
    ws.freeze_panes = "A2"

    for row_idx, kpi in enumerate(bundle.brand_kpis, start=2):
        values = [
            kpi.brand,
            kpi.segment,
            kpi.current_week_views,
            kpi.prior_week_views,
            kpi.wow_change_pct / 100.0,
            kpi.daily_avg_current,
            kpi.daily_avg_28d,
            kpi.momentum_index,
            kpi.attention_share_pct / 100.0,
            kpi.weekend_share_pct / 100.0,
            kpi.status_flag,
        ]
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if col_idx in (3, 4):
                cell.number_format = "#,##0"
            elif col_idx in (6, 7):
                cell.number_format = "#,##0.0"
            elif col_idx == 8:
                cell.number_format = "0.00"
            elif col_idx in (5, 9, 10):
                cell.number_format = "+0.0%;-0.0%;0.0%" if col_idx == 5 else "0.0%"

        wow_cell = ws.cell(row=row_idx, column=5)
        if kpi.wow_change_pct > 0:
            wow_cell.fill = POSITIVE_FILL
        elif kpi.wow_change_pct < 0:
            wow_cell.fill = NEGATIVE_FILL

    _auto_fit_columns(ws)


def _write_fx_sheet(wb: Workbook, bundle: WeeklyReportBundle) -> None:
    ws = wb.create_sheet("FX & Margin Impact")
    headers = [
        "Currency",
        "Region",
        "Current Avg Rate",
        "Prior Avg Rate",
        "WoW %",
        "7d Low",
        "7d High",
        "Volatility %",
        "Weekly GMV Exposure (USD)",
        "Est. FX Impact (USD)",
        "Status",
    ]
    ws.append(headers)
    _style_header_row(ws, 1, len(headers))
    ws.freeze_panes = "A2"

    for row_idx, fx in enumerate(bundle.fx_kpis, start=2):
        values = [
            fx.currency,
            fx.region,
            fx.current_avg_rate,
            fx.prior_avg_rate,
            fx.wow_change_pct / 100.0,
            fx.week_low,
            fx.week_high,
            fx.volatility_pct / 100.0,
            fx.weekly_exposure_usd,
            fx.estimated_fx_impact_usd,
            fx.status_flag,
        ]
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if col_idx in (3, 4, 6, 7):
                cell.number_format = "0.0000"
            elif col_idx == 5:
                cell.number_format = "+0.00%;-0.00%;0.00%"
            elif col_idx == 8:
                cell.number_format = "0.00%"
            elif col_idx == 9:
                cell.number_format = "$#,##0"
            elif col_idx == 10:
                cell.number_format = "+$#,##0;-$#,##0;$0"

        impact_cell = ws.cell(row=row_idx, column=10)
        if fx.estimated_fx_impact_usd > 0:
            impact_cell.fill = POSITIVE_FILL
        elif fx.estimated_fx_impact_usd < 0:
            impact_cell.fill = NEGATIVE_FILL

    _auto_fit_columns(ws)


def _write_daily_sheet(
    wb: Workbook,
    title: str,
    headers: list[str],
    rows: list[dict[str, object]],
    keys: list[str],
) -> None:
    ws = wb.create_sheet(title)
    ws.append(headers)
    _style_header_row(ws, 1, len(headers))
    ws.freeze_panes = "A2"

    for row in rows:
        ws.append([row[k] for k in keys])

    _auto_fit_columns(ws)


def generate_excel_report(output_path: Path, bundle: WeeklyReportBundle) -> None:
    """Create a multi-sheet formatted Excel workbook for the weekly report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    _write_summary_sheet(wb, bundle)
    _write_brand_sheet(wb, bundle)
    _write_fx_sheet(wb, bundle)
    _write_daily_sheet(
        wb,
        "Daily Brand Traffic",
        ["Date", "Brand", "Segment", "Views"],
        bundle.daily_brand_series,
        ["date", "brand", "segment", "views"],
    )
    _write_daily_sheet(
        wb,
        "Daily FX Rates",
        ["Date", "Base", "Currency", "Rate"],
        bundle.daily_fx_series,
        ["date", "base", "currency", "rate"],
    )
    wb.save(output_path)
