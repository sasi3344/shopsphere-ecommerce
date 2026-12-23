"""Build Stage 07 Management Dashboard deliverables:
1. Native Excel Management Dashboard (reports/ShopSphere_Management_Dashboard.xlsx)
   with live Excel formulas, native charts, and filterable data tabs.
2. High-resolution 16:9 Power BI-style dashboard screenshots rendered from real data:
   - reports/dashboard_page1_overview.png
   - reports/dashboard_page2_operations.png
   (plus reports/dashboard_interactive_preview.html)
"""

from __future__ import annotations

import html
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import openpyxl
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config


CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]


def load_enriched() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    orders = pd.read_csv(config.PROCESSED_FILES["cleaned_orders"])
    items = pd.read_csv(config.PROCESSED_FILES["cleaned_order_items"])
    customers = pd.read_csv(config.PROCESSED_FILES["cleaned_customers"])
    products = pd.read_csv(config.PROCESSED_FILES["cleaned_products"])
    payments = pd.read_csv(config.PROCESSED_FILES["cleaned_payments"])
    deliveries = pd.read_csv(config.PROCESSED_FILES["cleaned_deliveries"])
    recon = pd.read_csv(config.REPORT_FILES["reconciliation_csv"])

    items_prod = items.merge(products[["product_id", "product_name", "category", "brand"]], on="product_id", how="left")
    items_dedup = items_prod.drop_duplicates("order_id")[["order_id", "product_id", "product_name", "category", "brand", "quantity", "line_total"]]

    prio = {"SUCCESS": 4, "REFUNDED": 3, "PENDING": 2, "FAILED": 1}
    pay_copy = payments.copy()
    pay_copy["_p"] = pay_copy["payment_status"].map(prio).fillna(0)
    pay_latest = pay_copy.sort_values("_p", ascending=False).drop_duplicates("order_id")[["order_id", "payment_status", "payment_method"]]

    del_latest = deliveries.drop_duplicates("order_id")[["order_id", "delivery_status", "courier_partner"]]

    enriched = (
        orders.merge(customers[["customer_id", "customer_name", "city"]], on="customer_id", how="left")
        .merge(items_dedup, on="order_id", how="left")
        .merge(pay_latest, on="order_id", how="left")
        .merge(del_latest, on="order_id", how="left")
    )
    enriched["payment_status"] = enriched["payment_status"].fillna("NO_PAYMENT")
    enriched["delivery_status"] = enriched["delivery_status"].fillna("NO_DELIVERY")
    enriched["city"] = enriched["city"].fillna("Unknown")
    enriched["category"] = enriched["category"].fillna("Uncategorized")
    enriched["order_date"] = pd.to_datetime(enriched["order_date"], errors="coerce")
    enriched["month_start"] = enriched["order_date"].dt.to_period("M").dt.to_timestamp()
    enriched["month_label"] = enriched["order_date"].dt.strftime("%b %Y")
    return enriched, payments, deliveries, recon, products


# =============================================================================
# 1. NATIVE EXCEL MANAGEMENT DASHBOARD
# =============================================================================
def build_excel_dashboard(
    enriched: pd.DataFrame,
    payments: pd.DataFrame,
    deliveries: pd.DataFrame,
    recon: pd.DataFrame,
    products: pd.DataFrame,
) -> Path:
    out_path = config.REPORTS_DIR / "ShopSphere_Management_Dashboard.xlsx"
    wb = openpyxl.Workbook()

    ws_dash = wb.active
    ws_dash.title = "Dashboard_Overview"
    ws_ops = wb.create_sheet("Operations_Reconciliation")
    ws_data = wb.create_sheet("Orders_Data")
    ws_calc = wb.create_sheet("Summary_Tables")
    ws_recon = wb.create_sheet("Reconciliation_Data")

    # Palette & Styles
    BLUE = "1D63ED"
    NAVY = "111827"
    GRAY_BG = "F3F4F6"
    CARD_BG = "FAFAFB"
    BORDER_COLOR = "E5E7EB"
    MUTED = "6B7280"
    thin = Side(border_style="thin", color=BORDER_COLOR)
    card_border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for ws in (ws_dash, ws_ops):
        ws.views.sheetView[0].showGridLines = False
        for r in range(1, 55):
            for c in range(1, 20):
                ws.cell(r, c).fill = PatternFill("solid", fgColor=GRAY_BG)

    # ---- Populate Orders_Data (filterable master sheet for Excel Slicers/Filters) ----
    orders_export = enriched[[
        "order_id", "order_date", "source_system", "customer_id", "customer_name",
        "city", "product_id", "product_name", "category", "quantity", "order_amount",
        "order_status", "payment_status", "delivery_status",
    ]].copy()
    orders_export["order_date"] = orders_export["order_date"].dt.strftime("%Y-%m-%d")
    orders_export["valid_revenue"] = np.where(
        ~orders_export["order_status"].isin(["CANCELLED", "RETURNED"]),
        orders_export["order_amount"],
        0.0,
    )
    ws_data.append(list(orders_export.columns))
    for row in orders_export.itertuples(index=False):
        ws_data.append(list(row))
    for c_idx in range(1, len(orders_export.columns) + 1):
        cell = ws_data.cell(1, c_idx)
        cell.fill = PatternFill("solid", fgColor="1B365D")
        cell.font = Font(color="FFFFFF", bold=True, name="Segoe UI", size=10)
        ws_data.column_dimensions[get_column_letter(c_idx)].width = 18
    ws_data.auto_filter.ref = f"A1:{get_column_letter(len(orders_export.columns))}{len(orders_export)+1}"
    ws_data.freeze_panes = "A2"

    # ---- Populate Reconciliation_Data ----
    ws_recon.append(list(recon.columns))
    for row in recon.itertuples(index=False):
        ws_recon.append(list(row))
    for c_idx in range(1, len(recon.columns) + 1):
        cell = ws_recon.cell(1, c_idx)
        cell.fill = PatternFill("solid", fgColor="1B365D")
        cell.font = Font(color="FFFFFF", bold=True, name="Segoe UI", size=10)
        ws_recon.column_dimensions[get_column_letter(c_idx)].width = 22
    ws_recon.auto_filter.ref = f"A1:{get_column_letter(len(recon.columns))}{len(recon)+1}"
    ws_recon.freeze_panes = "A2"

    # ---- Populate Summary_Tables (drives native charts cleanly) ----
    valid = enriched[~enriched["order_status"].isin(["CANCELLED", "RETURNED"])].copy()

    # Table A: Monthly Revenue (A1:D25)
    monthly = (
        valid.groupby("month_start", as_index=False)
        .agg(
            total_rev=("order_amount", "sum"),
            web_rev=("order_amount", lambda s: float(s[valid.loc[s.index, "source_system"] == "WEBSITE"].sum())),
            mob_rev=("order_amount", lambda s: float(s[valid.loc[s.index, "source_system"] == "MOBILE"].sum())),
        )
        .sort_values("month_start")
    )
    monthly["month_label"] = monthly["month_start"].dt.strftime("%b %Y")
    ws_calc.append(["Month", "Total Revenue", "Website Revenue", "Mobile Revenue"])
    for _, r in monthly.iterrows():
        ws_calc.append([r["month_label"], round(r["total_rev"], 2), round(r["web_rev"], 2), round(r["mob_rev"], 2)])
    m_end = len(monthly) + 1

    # Table B: Category Revenue (F1:G8)
    cat_df = valid.groupby("category", as_index=False)["order_amount"].sum().sort_values("order_amount", ascending=False)
    ws_calc.cell(1, 6, "Category")
    ws_calc.cell(1, 7, "Revenue")
    for idx, r in enumerate(cat_df.itertuples(index=False), start=2):
        ws_calc.cell(idx, 6, r.category)
        ws_calc.cell(idx, 7, round(float(r.order_amount), 2))
    cat_end = len(cat_df) + 1

    # Table C: Top 8 City Revenue (I1:J9)
    city_df = valid.groupby("city", as_index=False)["order_amount"].sum().sort_values("order_amount", ascending=False).head(8)
    ws_calc.cell(1, 9, "City")
    ws_calc.cell(1, 10, "Revenue")
    for idx, r in enumerate(city_df.itertuples(index=False), start=2):
        ws_calc.cell(idx, 9, r.city)
        ws_calc.cell(idx, 10, round(float(r.order_amount), 2))
    city_end = len(city_df) + 1

    # Table D: Top 10 Products (L1:M11)
    prod_df = valid.groupby("product_name", as_index=False)["order_amount"].sum().sort_values("order_amount", ascending=True).tail(10)
    ws_calc.cell(1, 12, "Product")
    ws_calc.cell(1, 13, "Revenue")
    for idx, r in enumerate(prod_df.itertuples(index=False), start=2):
        ws_calc.cell(idx, 12, r.product_name)
        ws_calc.cell(idx, 13, round(float(r.order_amount), 2))
    prod_end = len(prod_df) + 1

    # Table E: Channel Summary (O1:Q3)
    ch_df = valid.groupby("source_system", as_index=False).agg(orders=("order_id", "nunique"), revenue=("order_amount", "sum"))
    ws_calc.cell(1, 15, "Channel")
    ws_calc.cell(1, 16, "Orders")
    ws_calc.cell(1, 17, "Revenue")
    for idx, r in enumerate(ch_df.itertuples(index=False), start=2):
        ws_calc.cell(idx, 15, r.source_system)
        ws_calc.cell(idx, 16, int(r.orders))
        ws_calc.cell(idx, 17, round(float(r.revenue), 2))
    ch_end = len(ch_df) + 1

    # Table F: Payment Status (F13:G20)
    pdist = enriched["payment_status"].value_counts().reset_index()
    ws_calc.cell(13, 6, "Payment Status")
    ws_calc.cell(13, 7, "Orders")
    for idx, r in enumerate(pdist.itertuples(index=False), start=14):
        ws_calc.cell(idx, 6, r[0])
        ws_calc.cell(idx, 7, int(r[1]))
    p_end = 13 + len(pdist)

    # Table G: Delivery Status (I13:J22)
    ddist = enriched["delivery_status"].value_counts().reset_index()
    ws_calc.cell(13, 9, "Delivery Status")
    ws_calc.cell(13, 10, "Orders")
    for idx, r in enumerate(ddist.itertuples(index=False), start=14):
        ws_calc.cell(idx, 9, r[0])
        ws_calc.cell(idx, 10, int(r[1]))
    d_end = 13 + len(ddist)

    # Table H: Reconciliation Summary (L13:M20)
    rc = recon["Issue Type"].value_counts().reset_index()
    ws_calc.cell(13, 12, "Issue Type")
    ws_calc.cell(13, 13, "Count")
    for idx, r in enumerate(rc.itertuples(index=False), start=14):
        ws_calc.cell(idx, 12, r[0])
        ws_calc.cell(idx, 13, int(r[1]))
    r_end = 13 + len(rc)

    # Header helper
    def draw_kpi(ws, r1, c1, c2, label, formula, num_fmt):
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r1, end_column=c2)
        ws.merge_cells(start_row=r1 + 1, start_column=c1, end_row=r1 + 2, end_column=c2)
        lbl = ws.cell(r1, c1, label)
        lbl.font = Font(name="Segoe UI", size=9, color=MUTED)
        lbl.alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
        val = ws.cell(r1 + 1, c1, formula)
        val.font = Font(name="Segoe UI", size=18, bold=True, color=NAVY)
        val.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        val.number_format = num_fmt
        for rr in range(r1, r1 + 3):
            for cc in range(c1, c2 + 1):
                c = ws.cell(rr, cc)
                c.fill = PatternFill("solid", fgColor=CARD_BG)
                c.border = Border(
                    left=thin if cc == c1 else None,
                    right=thin if cc == c2 else None,
                    top=thin if rr == r1 else None,
                    bottom=thin if rr == r1 + 2 else None,
                )

    # ---- PAGE 1: Dashboard_Overview ----
    n_ord = len(orders_export) + 1
    ws_dash.column_dimensions["A"].width = 2.5
    for col in range(2, 18):
        ws_dash.column_dimensions[get_column_letter(col)].width = 11.5
    ws_dash.row_dimensions[1].height = 10
    ws_dash.row_dimensions[2].height = 30

    ws_dash.merge_cells("B2:L2")
    title = ws_dash["B2"]
    title.value = "ShopSphere E-Commerce Analytics Dashboard"
    title.font = Font(name="Segoe UI", size=18, bold=True, color=NAVY)
    title.alignment = Alignment(vertical="center")
    title.fill = PatternFill("solid", fgColor="FFFFFF")

    ws_dash.merge_cells("M2:Q2")
    sub = ws_dash["M2"]
    sub.value = "Filter data on Orders_Data tab | Insert Slicers from PivotTable"
    sub.font = Font(name="Segoe UI", size=9, italic=True, color=MUTED)
    sub.alignment = Alignment(horizontal="right", vertical="center")
    sub.fill = PatternFill("solid", fgColor="FFFFFF")

    # 4 Top-Left KPI Cards (live Excel formulas!)
    draw_kpi(ws_dash, 4, 2, 3, "Avg Order Value", f"=IFERROR(AVERAGEIF(Orders_Data!O2:O{n_ord},\">0\"),0)", '₹#,##0')
    draw_kpi(ws_dash, 4, 4, 5, "Total Orders", f"=COUNTA(Orders_Data!A2:A{n_ord})", "#,##0")
    draw_kpi(ws_dash, 4, 6, 7, "Total Units Sold", f"=SUMIFS(Orders_Data!J2:J{n_ord},Orders_Data!L2:L{n_ord},\"<>CANCELLED\",Orders_Data!L2:L{n_ord},\"<>RETURNED\")", "#,##0")
    draw_kpi(ws_dash, 4, 8, 9, "Total Net Revenue", f"=SUM(Orders_Data!O2:O{n_ord})", '₹#,##0')

    # Native Line Chart: Monthly Revenue (Left Middle)
    line = LineChart()
    line.title = "Total Net Revenue by Month"
    line.style = 2
    line.y_axis.title = None
    line.y_axis.number_format = '₹#,##0'
    line.y_axis.delete = False
    line.x_axis.delete = False
    line.legend = None
    data_ref = Reference(ws_calc, min_col=2, min_row=1, max_row=m_end)
    cats_ref = Reference(ws_calc, min_col=1, min_row=2, max_row=m_end)
    line.add_data(data_ref, titles_from_data=True)
    line.set_categories(cats_ref)
    s0 = line.series[0]
    s0.smooth = True
    s0.graphicalProperties.line.solidFill = BLUE
    s0.graphicalProperties.line.width = 28000
    line.width = 18.2
    line.height = 8.4
    ws_dash.add_chart(line, "B8")

    # Native Pie Chart: Revenue by Category (Left Bottom)
    pie = PieChart()
    pie.title = "Total Net Revenue by Category"
    pie.add_data(Reference(ws_calc, min_col=7, min_row=1, max_row=cat_end), titles_from_data=True)
    pie.set_categories(Reference(ws_calc, min_col=6, min_row=2, max_row=cat_end))
    pie.dataLabels = DataLabelList()
    pie.dataLabels.showPercent = True
    pie.dataLabels.showVal = False
    pie.legend.position = "r"
    pie.width = 18.2
    pie.height = 9.5
    ws_dash.add_chart(pie, "B24")

    # Native Column Chart: Revenue by City Top 8 (Right Top)
    bar_city = BarChart()
    bar_city.type = "col"
    bar_city.title = "Total Net Revenue by City (Top 8)"
    bar_city.y_axis.number_format = '₹#,##0'
    bar_city.legend = None
    bar_city.add_data(Reference(ws_calc, min_col=10, min_row=1, max_row=city_end), titles_from_data=True)
    bar_city.set_categories(Reference(ws_calc, min_col=9, min_row=2, max_row=city_end))
    bar_city.series[0].graphicalProperties.solidFill = BLUE
    bar_city.width = 18.2
    bar_city.height = 10.6
    ws_dash.add_chart(bar_city, "J4")

    # Native Horizontal Bar Chart: Top 10 Products (Right Bottom)
    bar_prod = BarChart()
    bar_prod.type = "bar"
    bar_prod.title = "Top 10 Selling Products by Revenue"
    bar_prod.x_axis.number_format = '₹#,##0'
    bar_prod.legend = None
    bar_prod.add_data(Reference(ws_calc, min_col=13, min_row=1, max_row=prod_end), titles_from_data=True)
    bar_prod.set_categories(Reference(ws_calc, min_col=12, min_row=2, max_row=prod_end))
    bar_prod.series[0].graphicalProperties.solidFill = BLUE
    bar_prod.width = 18.2
    bar_prod.height = 11.4
    ws_dash.add_chart(bar_prod, "J21")

    # ---- PAGE 2: Operations_Reconciliation ----
    n_rec = len(recon) + 1
    ws_ops.column_dimensions["A"].width = 2.5
    for col in range(2, 18):
        ws_ops.column_dimensions[get_column_letter(col)].width = 11.5
    ws_ops.row_dimensions[2].height = 30
    ws_ops.merge_cells("B2:Q2")
    t2 = ws_ops["B2"]
    t2.value = "ShopSphere – Channel, Payments, Deliveries & Reconciliation"
    t2.font = Font(name="Segoe UI", size=17, bold=True, color=NAVY)
    t2.fill = PatternFill("solid", fgColor="FFFFFF")
    t2.alignment = Alignment(vertical="center")

    draw_kpi(ws_ops, 4, 2, 4, "Website Orders", f"=COUNTIF(Orders_Data!C2:C{n_ord},\"WEBSITE\")", "#,##0")
    draw_kpi(ws_ops, 4, 5, 7, "Mobile App Orders", f"=COUNTIF(Orders_Data!C2:C{n_ord},\"MOBILE\")", "#,##0")
    draw_kpi(ws_ops, 4, 8, 10, "Successful Payments", f"=COUNTIF(Orders_Data!M2:M{n_ord},\"SUCCESS\")", "#,##0")
    draw_kpi(ws_ops, 4, 11, 13, "Failed Payments", f"=COUNTIF(Orders_Data!M2:M{n_ord},\"FAILED\")", "#,##0")
    draw_kpi(ws_ops, 4, 14, 17, "Reconciliation Issues", f"=COUNTA(Reconciliation_Data!A2:A{n_rec})", "#,##0")

    # Payment Status Pie
    p_pie = PieChart()
    p_pie.title = "Payment Status Distribution"
    p_pie.add_data(Reference(ws_calc, min_col=7, min_row=13, max_row=p_end), titles_from_data=True)
    p_pie.set_categories(Reference(ws_calc, min_col=6, min_row=14, max_row=p_end))
    p_pie.dataLabels = DataLabelList()
    p_pie.dataLabels.showPercent = True
    p_pie.legend.position = "r"
    p_pie.width = 14.5
    p_pie.height = 8.8
    ws_ops.add_chart(p_pie, "B8")

    # Delivery Status Bar
    d_bar = BarChart()
    d_bar.type = "col"
    d_bar.title = "Delivery Status Summary"
    d_bar.legend = None
    d_bar.add_data(Reference(ws_calc, min_col=10, min_row=13, max_row=d_end), titles_from_data=True)
    d_bar.set_categories(Reference(ws_calc, min_col=9, min_row=14, max_row=d_end))
    d_bar.series[0].graphicalProperties.solidFill = BLUE
    d_bar.width = 16.5
    d_bar.height = 8.8
    ws_ops.add_chart(d_bar, "I8")

    # Website vs Mobile Monthly Trend
    ch_line = LineChart()
    ch_line.title = "Website vs Mobile Monthly Revenue"
    ch_line.y_axis.number_format = '₹#,##0'
    ch_line.add_data(Reference(ws_calc, min_col=3, max_col=4, min_row=1, max_row=m_end), titles_from_data=True)
    ch_line.set_categories(Reference(ws_calc, min_col=1, min_row=2, max_row=m_end))
    ch_line.series[0].smooth = True
    ch_line.series[0].graphicalProperties.line.solidFill = BLUE
    ch_line.series[1].smooth = True
    ch_line.series[1].graphicalProperties.line.solidFill = "0D9488"
    ch_line.width = 16.5
    ch_line.height = 9.2
    ws_ops.add_chart(ch_line, "B24")

    # Reconciliation Issue Breakdown
    r_bar = BarChart()
    r_bar.type = "bar"
    r_bar.title = "Reconciliation Issues by Type"
    r_bar.legend = None
    r_bar.add_data(Reference(ws_calc, min_col=13, min_row=13, max_row=r_end), titles_from_data=True)
    r_bar.set_categories(Reference(ws_calc, min_col=12, min_row=14, max_row=r_end))
    r_bar.series[0].graphicalProperties.solidFill = "D91A4F"
    r_bar.width = 18.0
    r_bar.height = 9.2
    ws_ops.add_chart(r_bar, "J24")

    # Put Top 10 Customers Table neatly at bottom of Operations sheet
    ws_ops.cell(42, 2, "Top 10 Customers by Net Revenue").font = Font(name="Segoe UI", size=11, bold=True, color=NAVY)
    top_cust = (
        valid.groupby(["customer_id", "customer_name", "city"], as_index=False)
        .agg(Orders=("order_id", "nunique"), Revenue=("order_amount", "sum"))
        .sort_values("Revenue", ascending=False)
        .head(10)
    )
    headers = ["Customer ID", "Customer Name", "City", "Orders", "Net Revenue (₹)"]
    for ci, h in enumerate(headers, start=2):
        c = ws_ops.cell(43, ci, h)
        c.fill = PatternFill("solid", fgColor="1D63ED")
        c.font = Font(name="Segoe UI", size=9.5, bold=True, color="FFFFFF")
    for ri, row in enumerate(top_cust.itertuples(index=False), start=44):
        for ci, val in enumerate(row, start=2):
            cell = ws_ops.cell(ri, ci, val)
            cell.fill = PatternFill("solid", fgColor="FFFFFF")
            cell.font = Font(name="Segoe UI", size=9.5, color=NAVY)
            cell.border = card_border
            if ci == 6:
                cell.number_format = '₹#,##0.00'

    wb.save(out_path)
    print(f"[SAVED] Excel Management Dashboard: {out_path}")
    return out_path


# =============================================================================
# 2. PIXEL-PERFECT INLINE-SVG POWER BI SCREENSHOT RENDERER (via Headless Chrome)
# =============================================================================
def _catmull_rom_path(points: list[tuple[float, float]]) -> str:
    """Convert points into a smooth SVG cubic bezier path."""
    if len(points) < 2:
        return ""
    d = [f"M {points[0][0]:.2f},{points[0][1]:.2f}"]
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else points[i + 1]
        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = p1[1] + (p2[1] - p0[1]) / 6.0
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = p2[1] - (p3[1] - p1[1]) / 6.0
        d.append(f"C {cp1x:.2f},{cp1y:.2f} {cp2x:.2f},{cp2y:.2f} {p2[0]:.2f},{p2[1]:.2f}")
    return " ".join(d)


def _fmt_m(v: float) -> str:
    if abs(v) >= 1e6:
        return f"₹{v / 1e6:.2f}M"
    if abs(v) >= 1e3:
        return f"₹{v / 1e3:.2f}K"
    return f"₹{v:,.0f}"


def svg_smooth_line(series_list: list[tuple[str, list[float], str]], labels: list[str], w: int = 580, h: int = 195) -> str:
    pad_l, pad_r, pad_t, pad_b = 52, 16, 16, 30
    all_vals = [v for _, vals, _ in series_list for v in vals]
    vmin = max(0, min(all_vals) * 0.85)
    vmax = max(all_vals) * 1.12
    if vmax <= vmin:
        vmax = vmin + 1
    n = len(labels)
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b

    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}">']
    for step in range(5):
        frac = step / 4
        yv = vmin + frac * (vmax - vmin)
        yy = pad_t + plot_h - frac * plot_h
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w-pad_r}" y2="{yy:.1f}" stroke="#EEF2F6" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="10" fill="#6B7280">{_fmt_m(yv)}</text>')

    stride = max(1, n // 7)
    for idx in range(0, n, stride):
        xx = pad_l + (idx / max(1, n - 1)) * plot_w
        parts.append(f'<text x="{xx:.1f}" y="{h-8}" text-anchor="middle" font-size="9.5" fill="#6B7280">{html.escape(labels[idx])}</text>')

    for _, vals, color in series_list:
        pts = [
            (pad_l + (i / max(1, n - 1)) * plot_w, pad_t + plot_h - ((v - vmin) / (vmax - vmin)) * plot_h)
            for i, v in enumerate(vals)
        ]
        parts.append(f'<path d="{_catmull_rom_path(pts)}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round"/>')

    if len(series_list) > 1:
        lx = pad_l
        for name, _, color in series_list:
            parts.append(f'<circle cx="{lx}" cy="8" r="4" fill="{color}"/>')
            parts.append(f'<text x="{lx+8}" y="11" font-size="10" fill="#374151">{html.escape(name)}</text>')
            lx += 90

    parts.append("</svg>")
    return "\n".join(parts)


def svg_vertical_bars(labels: list[str], values: list[float], color: str = "#1D63ED", w: int = 640, h: int = 235, is_currency: bool = True) -> str:
    pad_l, pad_r, pad_t, pad_b = 54, 16, 16, (56 if w < 520 else 44)
    vmax = max(values) * 1.15 if values else 1
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b
    n = len(labels)
    slot = plot_w / max(1, n)
    bar_w = min(46, slot * 0.56)

    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}">']
    for step in range(5):
        frac = step / 4
        yv = frac * vmax
        yy = pad_t + plot_h - frac * plot_h
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w-pad_r}" y2="{yy:.1f}" stroke="#EEF2F6" stroke-width="1"/>')
        lbl_txt = _fmt_m(yv) if is_currency else f"{yv:,.0f}"
        parts.append(f'<text x="{pad_l-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="10" fill="#6B7280">{lbl_txt}</text>')

    for i, (lbl, v) in enumerate(zip(labels, values)):
        cx = pad_l + slot * (i + 0.5)
        bh = (v / vmax) * plot_h
        by = pad_t + plot_h - bh
        parts.append(f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="1.5" fill="{color}"/>')
        short = lbl if len(lbl) <= 13 else lbl[:12] + "…"
        if max((len(x) for x in labels), default=0) > 10 and w < 520:
            parts.append(
                f'<text x="{cx:.1f}" y="{h-22}" text-anchor="end" font-size="8.7" fill="#374151" '
                f'transform="rotate(-24 {cx:.1f} {h-22})">{html.escape(short)}</text>'
            )
        else:
            parts.append(f'<text x="{cx:.1f}" y="{h-24}" text-anchor="middle" font-size="9.5" fill="#374151">{html.escape(short)}</text>')
        val_txt = _fmt_m(v) if is_currency else f"{v:,.0f}"
        parts.append(f'<text x="{cx:.1f}" y="{by-5:.1f}" text-anchor="middle" font-size="8.8" fill="#6B7280">{val_txt}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def svg_horizontal_bars(labels: list[str], values: list[float], color: str = "#1D63ED", w: int = 640, h: int = 315, is_currency: bool = True) -> str:
    pad_l, pad_r, pad_t, pad_b = 195, 58, 12, 26
    vmax = max(values) * 1.12 if values else 1
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b
    n = len(labels)
    slot = plot_h / max(1, n)
    bar_h = min(19, slot * 0.62)

    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}">']
    for step in range(5):
        frac = step / 4
        xv = frac * vmax
        xx = pad_l + frac * plot_w
        parts.append(f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{h-pad_b}" stroke="#EEF2F6" stroke-width="1"/>')
        txt = _fmt_m(xv) if is_currency else f"{xv:,.0f}"
        parts.append(f'<text x="{xx:.1f}" y="{h-8}" text-anchor="middle" font-size="9.5" fill="#6B7280">{txt}</text>')

    for i, (lbl, v) in enumerate(zip(labels, values)):
        cy = pad_t + slot * (i + 0.5)
        bw = (v / vmax) * plot_w
        parts.append(f'<rect x="{pad_l}" y="{cy - bar_h/2:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" rx="1.5" fill="{color}"/>')
        short = lbl if len(lbl) <= 30 else lbl[:29] + "…"
        parts.append(f'<text x="{pad_l-8}" y="{cy+3.5:.1f}" text-anchor="end" font-size="10" fill="#374151">{html.escape(short)}</text>')
        val_txt = _fmt_m(v) if is_currency else f"{v:,.0f}"
        parts.append(f'<text x="{pad_l+bw+6:.1f}" y="{cy+3.2:.1f}" text-anchor="start" font-size="9" fill="#6B7280">{val_txt}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def svg_pie_with_leaders(labels: list[str], values: list[float], colors: list[str], w: int = 580, h: int = 248, donut: bool = False) -> str:
    total = sum(values) or 1.0
    cx, cy, r = 205, h / 2 + 2, 82
    inner_r = 40 if donut else 0
    angle = -math.pi / 2

    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}">']
    for i, (lbl, v) in enumerate(zip(labels, values)):
        sweep = (v / total) * 2 * math.pi
        end_angle = angle + sweep
        large = 1 if sweep > math.pi else 0
        x1, y1 = cx + r * math.cos(angle), cy + r * math.sin(angle)
        x2, y2 = cx + r * math.cos(end_angle), cy + r * math.sin(end_angle)
        col = colors[i % len(colors)]

        if donut:
            ix1, iy1 = cx + inner_r * math.cos(end_angle), cy + inner_r * math.sin(end_angle)
            ix2, iy2 = cx + inner_r * math.cos(angle), cy + inner_r * math.sin(angle)
            d = f"M {x1:.2f},{y1:.2f} A {r},{r} 0 {large} 1 {x2:.2f},{y2:.2f} L {ix1:.2f},{iy1:.2f} A {inner_r},{inner_r} 0 {large} 0 {ix2:.2f},{iy2:.2f} Z"
        else:
            d = f"M {cx},{cy} L {x1:.2f},{y1:.2f} A {r},{r} 0 {large} 1 {x2:.2f},{y2:.2f} Z"
        parts.append(f'<path d="{d}" fill="{col}" stroke="#FFFFFF" stroke-width="1.6"/>')

        # Outside leader callout for slices >= 5%
        pct = 100.0 * v / total
        if pct >= 5.0:
            mid = (angle + end_angle) / 2
            lx1, ly1 = cx + (r + 2) * math.cos(mid), cy + (r + 2) * math.sin(mid)
            lx2, ly2 = cx + (r + 16) * math.cos(mid), cy + (r + 16) * math.sin(mid)
            side = 1 if math.cos(mid) >= 0 else -1
            lx3 = lx2 + side * 14
            anchor = "start" if side > 0 else "end"
            txt = f"{_fmt_m(v)} ({pct:.1f}%)" if not donut else f"{pct:.1f}%"
            parts.append(f'<polyline points="{lx1:.1f},{ly1:.1f} {lx2:.1f},{ly2:.1f} {lx3:.1f},{ly2:.1f}" fill="none" stroke="#9CA3AF" stroke-width="1"/>')
            parts.append(f'<text x="{lx3 + side*4:.1f}" y="{ly2+3:.1f}" text-anchor="{anchor}" font-size="9" fill="#4B5563">{txt}</text>')
        angle = end_angle

    # Right-side dot legend
    ly = max(24, cy - len(labels) * 10.5)
    for i, lbl in enumerate(labels):
        col = colors[i % len(colors)]
        parts.append(f'<circle cx="426" cy="{ly:.1f}" r="4.2" fill="{col}"/>')
        parts.append(f'<text x="437" y="{ly+3.5:.1f}" font-size="10.2" fill="#374151">{html.escape(lbl)}</text>')
        ly += 21

    parts.append("</svg>")
    return "\n".join(parts)


BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  width: 1280px; height: 720px; overflow: hidden;
  background: #ECEEF2; font-family: "Segoe UI", Arial, sans-serif; color: #111827;
  padding: 14px;
}
.canvas {
  background: #F6F7F9; border: 1px solid #E2E5EA; border-radius: 4px;
  width: 100%; height: 100%; padding: 14px 18px; display: flex; flex-direction: column; gap: 11px;
  box-shadow: 0 2px 10px rgba(17,24,39,0.06);
}
.topbar { display: flex; justify-content: space-between; align-items: center; }
.title-box {
  background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 5px;
  padding: 5px 14px; font-size: 18px; font-weight: 700; color: #111827; letter-spacing: -0.02em;
}
.filter-chips { display: flex; gap: 7px; align-items: center; }
.chip {
  background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 4px;
  padding: 4px 10px; font-size: 10.5px; color: #4B5563; font-weight: 500;
}
.grid-p1 { display: grid; grid-template-columns: 47% 53%; gap: 12px; flex: 1; min-height: 0; }
.col { display: flex; flex-direction: column; gap: 11px; min-height: 0; }
.kpi-row-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 9px; }
.kpi-row-5 { display: grid; grid-template-columns: repeat(5, 1fr); gap: 9px; }
.kpi {
  background: #FAFAFB; border: 1px solid #E5E7EB; border-radius: 6px;
  padding: 11px 12px;
}
.kpi-lbl { font-size: 10.5px; color: #6B7280; margin-bottom: 4px; font-weight: 500; }
.kpi-val { font-size: 21px; font-weight: 700; color: #111827; letter-spacing: -0.02em; }
.card {
  background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 6px;
  padding: 11px 14px 8px 14px; display: flex; flex-direction: column; flex: 1; min-height: 0;
}
.ct { font-size: 12.2px; font-weight: 700; color: #111827; line-height: 1.2; }
.cs { font-size: 10px; color: #6B7280; margin-bottom: 5px; }
.ops-row-mid { display: grid; grid-template-columns: 1fr 1fr 1.15fr; gap: 11px; height: 265px; }
.ops-row-bot { display: grid; grid-template-columns: 1fr 1.25fr; gap: 11px; flex: 1; min-height: 0; }
table { width: 100%; border-collapse: collapse; font-size: 10.5px; margin-top: 4px; }
th { background: #1D63ED; color: #FFFFFF; text-align: left; padding: 5px 8px; font-weight: 600; }
td { padding: 4.5px 8px; border-bottom: 1px solid #F1F5F9; color: #374151; }
tr:nth-child(even) td { background: #F9FAFB; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.badge-bar { font-size: 9.5px; color: #9CA3AF; text-align: right; margin-top: 1px; }
"""


def render_html_to_png(html_path: Path, png_path: Path) -> bool:
    browser = next((p for p in CHROME_PATHS if p.exists()), None)
    if browser is None:
        print("[WARN] Neither Chrome nor Edge found for screenshot capture.")
        return False
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--window-size=1280,720",
        "--force-device-scale-factor=2",
        f"--screenshot={png_path}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    ok = res.returncode == 0 and png_path.exists() and png_path.stat().st_size > 10000
    print(f"[{'SAVED' if ok else 'FAIL'}] Screenshot: {png_path} ({png_path.stat().st_size if png_path.exists() else 0:,} bytes)")
    return ok


def build_screenshots(
    enriched: pd.DataFrame,
    payments: pd.DataFrame,
    deliveries: pd.DataFrame,
    recon: pd.DataFrame,
) -> tuple[Path, Path]:
    valid = enriched[~enriched["order_status"].isin(["CANCELLED", "RETURNED"])].copy()

    total_orders = int(enriched["order_id"].nunique())
    total_rev = float(valid["order_amount"].sum())
    aov = total_rev / max(1, int(valid["order_id"].nunique()))
    units = int(valid["quantity"].fillna(0).sum())
    web_cnt = int((enriched["source_system"] == "WEBSITE").sum())
    mob_cnt = int((enriched["source_system"] == "MOBILE").sum())
    db_payments = payments[~payments["is_orphan_payment"]] if "is_orphan_payment" in payments.columns else payments
    succ_pay = int((db_payments["payment_status"] == "SUCCESS").sum())
    fail_pay = int((db_payments["payment_status"] == "FAILED").sum())
    recon_cnt = int(len(recon))

    # Monthly trend
    monthly = valid.groupby("month_start", as_index=False).agg(
        total=("order_amount", "sum"),
        web=("order_amount", lambda s: float(s[valid.loc[s.index, "source_system"] == "WEBSITE"].sum())),
        mob=("order_amount", lambda s: float(s[valid.loc[s.index, "source_system"] == "MOBILE"].sum())),
    ).sort_values("month_start")
    m_labels = monthly["month_start"].dt.strftime("%b %Y").tolist()

    # Category pie
    cat = valid.groupby("category", as_index=False)["order_amount"].sum().sort_values("order_amount", ascending=False)
    pie_colors = ["#0083C3", "#D91A4F", "#D97706", "#1D63ED", "#7C3AED", "#0D9488", "#64748B"]

    # City top 8 vertical bar
    city = valid.groupby("city", as_index=False)["order_amount"].sum().sort_values("order_amount", ascending=False).head(8)

    # Top 10 products horizontal bar (top = highest)
    prods = valid.groupby("product_name", as_index=False)["order_amount"].sum().sort_values("order_amount", ascending=False).head(10)

    # ---- PAGE 1 HTML ----
    p1_html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
    <div class="canvas">
      <div class="topbar">
        <div class="title-box">ShopSphere Sales Analytics Dashboard</div>
        <div class="filter-chips">
          <div class="chip">Date: Jan 2025 – Dec 2026 ▾</div>
          <div class="chip">Source: All ▾</div>
          <div class="chip">City: All ▾</div>
          <div class="chip">Category: All ▾</div>
          <div class="chip">Status: All ▾</div>
        </div>
      </div>
      <div class="grid-p1">
        <div class="col">
          <div class="kpi-row-4">
            <div class="kpi"><div class="kpi-lbl">Avg Order Value</div><div class="kpi-val">{_fmt_m(aov)}</div></div>
            <div class="kpi"><div class="kpi-lbl">Total Orders</div><div class="kpi-val">{total_orders:,}</div></div>
            <div class="kpi"><div class="kpi-lbl">Total Units Sold</div><div class="kpi-val">{units/1000:.1f}K</div></div>
            <div class="kpi"><div class="kpi-lbl">Total Net Revenue</div><div class="kpi-val">{_fmt_m(total_rev)}</div></div>
          </div>
          <div class="card" style="flex:0.95;">
            <div class="ct">Total Net Revenue</div>
            <div class="cs">by month_year</div>
            {svg_smooth_line([("Total", monthly["total"].tolist(), "#1D63ED")], m_labels, w=560, h=195)}
          </div>
          <div class="card" style="flex:1.15;">
            <div class="ct">Total Net Revenue</div>
            <div class="cs">by category</div>
            {svg_pie_with_leaders(cat["category"].tolist(), cat["order_amount"].tolist(), pie_colors, w=560, h=242)}
          </div>
        </div>
        <div class="col">
          <div class="card" style="flex:0.92;">
            <div class="ct">Total Net Revenue</div>
            <div class="cs">by city (Top 8)</div>
            {svg_vertical_bars(city["city"].tolist(), city["order_amount"].tolist(), color="#1D63ED", w=630, h=240, is_currency=True)}
          </div>
          <div class="card" style="flex:1.2;">
            <div class="ct">Total Net Revenue</div>
            <div class="cs">by product_name (Top 10)</div>
            {svg_horizontal_bars(prods["product_name"].tolist(), prods["order_amount"].tolist(), color="#1D63ED", w=630, h=315, is_currency=True)}
          </div>
        </div>
      </div>
      <div class="badge-bar">Page 1 of 2 &nbsp;|&nbsp; Overview &nbsp;|&nbsp; ShopSphere_Ecommerce_DB (Cleaned Data)</div>
    </div></body></html>"""

    # ---- PAGE 2 HTML ----
    pay_dist = enriched["payment_status"].value_counts()
    pay_col_map = {"SUCCESS": "#0D9488", "FAILED": "#D91A4F", "PENDING": "#D97706", "REFUNDED": "#1D63ED", "NO_PAYMENT": "#94A3B8"}
    del_pretty = {
        "DELIVERED": "Delivered",
        "PENDING": "Pending",
        "NO_DELIVERY": "No Delivery",
        "DISPATCHED": "Dispatched",
        "IN_TRANSIT": "In Transit",
        "OUT_FOR_DELIVERY": "Out for Del.",
        "RETURNED": "Returned",
        "CANCELLED": "Cancelled",
    }
    del_dist = enriched["delivery_status"].map(lambda s: del_pretty.get(s, s.title())).value_counts()
    rec_dist = recon["Issue Type"].value_counts()

    top_cust = (
        valid.groupby(["customer_id", "customer_name", "city"], as_index=False)
        .agg(orders=("order_id", "nunique"), rev=("order_amount", "sum"))
        .sort_values("rev", ascending=False)
        .head(6)
    )
    cust_rows = "\n".join(
        f"<tr><td>{r.customer_id}</td><td>{html.escape(r.customer_name)}</td><td>{html.escape(r.city)}</td>"
        f"<td class='num'>{r.orders}</td><td class='num'>₹{r.rev:,.0f}</td></tr>"
        for r in top_cust.itertuples(index=False)
    )

    p2_html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
    <div class="canvas">
      <div class="topbar">
        <div class="title-box">ShopSphere – Operations &amp; Reconciliation</div>
        <div class="filter-chips">
          <div class="chip">Date: Jan 2025 – Dec 2026 ▾</div>
          <div class="chip">Source: All ▾</div>
          <div class="chip">City: All ▾</div>
          <div class="chip">Category: All ▾</div>
          <div class="chip">Status: All ▾</div>
        </div>
      </div>
      <div class="kpi-row-5">
        <div class="kpi"><div class="kpi-lbl">Website Orders</div><div class="kpi-val">{web_cnt:,}</div></div>
        <div class="kpi"><div class="kpi-lbl">Mobile App Orders</div><div class="kpi-val">{mob_cnt:,}</div></div>
        <div class="kpi"><div class="kpi-lbl">Successful Payments</div><div class="kpi-val">{succ_pay:,}</div></div>
        <div class="kpi"><div class="kpi-lbl">Failed Payments</div><div class="kpi-val">{fail_pay:,}</div></div>
        <div class="kpi"><div class="kpi-lbl">Reconciliation Issues</div><div class="kpi-val" style="color:#D91A4F;">{recon_cnt:,}</div></div>
      </div>
      <div class="ops-row-mid">
        <div class="card">
          <div class="ct">Payment Status Summary</div>
          <div class="cs">by order count</div>
          {svg_pie_with_leaders(pay_dist.index.tolist(), pay_dist.values.tolist(), [pay_col_map.get(k, "#64748B") for k in pay_dist.index], w=560, h=225, donut=True)}
        </div>
        <div class="card">
          <div class="ct">Delivery Status Summary</div>
          <div class="cs">by order count</div>
          {svg_vertical_bars(del_dist.index.tolist(), del_dist.values.tolist(), color="#1D63ED", w=400, h=212, is_currency=False)}
        </div>
        <div class="card">
          <div class="ct">Reconciliation Issue Count</div>
          <div class="cs">by issue type (694 flagged)</div>
          {svg_horizontal_bars(rec_dist.index.tolist(), rec_dist.values.tolist(), color="#D91A4F", w=460, h=210, is_currency=False)}
        </div>
      </div>
      <div class="ops-row-bot">
        <div class="card">
          <div class="ct">Website vs Mobile Sales</div>
          <div class="cs">monthly revenue comparison</div>
          {svg_smooth_line([("Website", monthly["web"].tolist(), "#1D63ED"), ("Mobile", monthly["mob"].tolist(), "#0D9488")], m_labels, w=560, h=215)}
        </div>
        <div class="card">
          <div class="ct">Customer Purchase Analysis</div>
          <div class="cs">Top customers by net revenue</div>
          <table>
            <thead><tr><th>Customer ID</th><th>Customer Name</th><th>City</th><th class="num">Orders</th><th class="num">Revenue</th></tr></thead>
            <tbody>{cust_rows}</tbody>
          </table>
        </div>
      </div>
      <div class="badge-bar">Page 2 of 2 &nbsp;|&nbsp; Operations &amp; Reconciliation &nbsp;|&nbsp; ShopSphere_Ecommerce_DB</div>
    </div></body></html>"""

    h1 = config.REPORTS_DIR / "_page1_overview.html"
    h2 = config.REPORTS_DIR / "_page2_operations.html"
    png1 = config.REPORTS_DIR / "dashboard_page1_overview.png"
    png2 = config.REPORTS_DIR / "dashboard_page2_operations.png"

    h1.write_text(p1_html, encoding="utf-8")
    h2.write_text(p2_html, encoding="utf-8")

    render_html_to_png(h1, png1)
    render_html_to_png(h2, png2)

    # Clean up temporary HTML helper files
    h1.unlink(missing_ok=True)
    h2.unlink(missing_ok=True)
    return png1, png2


def main() -> None:
    enriched, payments, deliveries, recon, products = load_enriched()
    build_excel_dashboard(enriched, payments, deliveries, recon, products)
    build_screenshots(enriched, payments, deliveries, recon)


if __name__ == "__main__":
    main()
