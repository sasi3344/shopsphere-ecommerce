"""Stage 07 – ShopSphere E-Commerce Management Dashboard (Minimalist Power BI Style).

Styled with a clean white card layout, thin borders, royal-blue (#1D63ED) bars and
smooth spline trend line, leader-line pie chart, and subtle gray canvas matching
executive Power BI reporting standards.

Connects to MySQL 8 via SQLAlchemy (or SQLite dev database fallback), with a
toggleable Sample-Data CSV mode.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config import config
from src.utils import get_db_engine


# ---------------------------------------------------------------------------
# Color Palette (Minimalist Power BI Royal Blue Theme)
# ---------------------------------------------------------------------------
PRIMARY_BLUE = "#1D63ED"
PIE_COLORS = ["#0083C3", "#D91A4F", "#D97706", "#1D63ED", "#7C3AED", "#0D9488", "#64748B"]
STATUS_COLORS = {
    "SUCCESS": "#0D9488",
    "FAILED": "#D91A4F",
    "PENDING": "#D97706",
    "REFUNDED": "#1D63ED",
    "NO_PAYMENT": "#94A3B8",
}
SEVERITY_COLORS = {
    "CRITICAL": "#D91A4F",
    "HIGH": "#D97706",
    "MEDIUM": "#0083C3",
}


# ---------------------------------------------------------------------------
# Page Setup & Crisp Minimalist CSS
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ShopSphere Sales Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        /* Clean light gray Power BI canvas */
        .stApp {
            background-color: #F3F4F6;
        }
        .block-container {
            padding-top: 1.1rem;
            padding-bottom: 1.2rem;
            padding-left: 1.4rem;
            padding-right: 1.4rem;
            max-width: 100%;
        }
        /* Minimalist bold top title */
        .dashboard-title {
            font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
            font-size: 1.55rem;
            font-weight: 700;
            color: #111827;
            margin: 0 0 0.7rem 0;
            padding: 0;
            letter-spacing: -0.02em;
        }
        .dashboard-subtitle {
            font-size: 0.78rem;
            font-weight: 500;
            color: #6B7280;
            margin: 0 0 0.7rem 0;
        }
        /* Flat white KPI cards with hairline border */
        .kpi-card {
            background: #FAFAFB;
            border: 1px solid #E5E7EB;
            border-radius: 6px;
            padding: 0.75rem 0.9rem;
            height: 82px;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }
        .kpi-label {
            font-family: "Segoe UI", sans-serif;
            font-size: 0.74rem;
            color: #6B7280;
            font-weight: 500;
            margin-bottom: 0.25rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .kpi-value {
            font-family: "Segoe UI", sans-serif;
            font-size: 1.48rem;
            font-weight: 700;
            color: #111827;
            line-height: 1.1;
            letter-spacing: -0.015em;
        }
        /* Crisp white bordered chart cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB !important;
            border-radius: 6px !important;
            padding: 0.55rem 0.75rem 0.25rem 0.75rem !important;
        }
        .card-title {
            font-family: "Segoe UI", sans-serif;
            font-size: 0.85rem;
            font-weight: 700;
            color: #111827;
            margin: 0;
            line-height: 1.2;
        }
        .card-subtitle {
            font-family: "Segoe UI", sans-serif;
            font-size: 0.72rem;
            color: #6B7280;
            margin: 0 0 0.25rem 0;
        }
        /* Clean minimalist tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.4rem;
            background: transparent;
            border-bottom: 1px solid #E5E7EB;
            margin-bottom: 0.75rem;
        }
        .stTabs [data-baseweb="tab"] {
            background: transparent;
            border: none;
            padding: 0.4rem 0.9rem;
            font-size: 0.84rem;
            font-weight: 600;
            color: #6B7280;
        }
        .stTabs [aria-selected="true"] {
            color: #1D63ED !important;
            border-bottom: 2px solid #1D63ED !important;
        }
        /* Hide default Streamlit chrome gaps slightly */
        header[data-testid="stHeader"] {
            background: transparent;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_compact(value: float, prefix: str = "") -> str:
    """Format large values concisely like Power BI cards (12.14M, 9.73K, 3,708)."""
    if abs(value) >= 1e6:
        return f"{prefix}{value / 1e6:.2f}M"
    if abs(value) >= 1e3:
        return f"{prefix}{value / 1e3:.2f}K" if prefix else f"{value:,.0f}"
    return f"{prefix}{value:,.0f}"


def kpi_card(label: str, value: str) -> None:
    st.markdown(
        f'<div class="kpi-card"><div class="kpi-label">{label}</div><div class="kpi-value">{value}</div></div>',
        unsafe_allow_html=True,
    )


def apply_clean_layout(fig: go.Figure, height: int = 270, show_legend: bool = False) -> go.Figure:
    """Apply clean Power BI minimalist styling to any Plotly figure."""
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=10, t=8, b=8),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", size=11, color="#374151"),
        showlegend=show_legend,
        hovermode="closest",
    )
    fig.update_xaxes(showgrid=False, linecolor="#E5E7EB", tickfont=dict(size=10, color="#6B7280"), title_text="")
    fig.update_yaxes(
        showgrid=True, gridcolor="#F1F5F9", zeroline=False,
        linecolor="rgba(0,0,0,0)", tickfont=dict(size=10, color="#6B7280"), title_text="",
    )
    return fig


@st.cache_data(ttl=300)
def load_dashboard_data(use_sample_mode: bool = False) -> tuple[dict[str, pd.DataFrame], str]:
    """Load unified tables from DB (MySQL/SQLite) or processed CSV fallback."""
    data: dict[str, pd.DataFrame] = {}

    if not use_sample_mode:
        try:
            engine, backend = get_db_engine()
            with engine.connect() as conn:
                data["orders"] = pd.read_sql(text("SELECT * FROM Orders"), conn)
                data["order_items"] = pd.read_sql(text("SELECT * FROM Order_Items"), conn)
                data["customers"] = pd.read_sql(text("SELECT * FROM Customers"), conn)
                data["products"] = pd.read_sql(text("SELECT * FROM Products"), conn)
                data["payments"] = pd.read_sql(text("SELECT * FROM Payments"), conn)
                data["deliveries"] = pd.read_sql(text("SELECT * FROM Deliveries"), conn)
            engine.dispose()
            source_label = f"DB: {backend.upper()}"
        except Exception:
            use_sample_mode = True

    if use_sample_mode:
        data["orders"] = pd.read_csv(config.PROCESSED_FILES["cleaned_orders"])
        data["order_items"] = pd.read_csv(config.PROCESSED_FILES["cleaned_order_items"])
        data["customers"] = pd.read_csv(config.PROCESSED_FILES["cleaned_customers"])
        data["products"] = pd.read_csv(config.PROCESSED_FILES["cleaned_products"])
        data["payments"] = pd.read_csv(config.PROCESSED_FILES["cleaned_payments"])
        data["deliveries"] = pd.read_csv(config.PROCESSED_FILES["cleaned_deliveries"])
        source_label = "Sample CSV Mode"

    recon_path = config.REPORT_FILES["reconciliation_csv"]
    data["reconciliation"] = (
        pd.read_csv(recon_path)
        if recon_path.exists()
        else pd.DataFrame(
            columns=["Issue ID", "Order ID", "Issue Type", "Expected Value", "Actual Value", "Severity", "Description", "Recommended Action"]
        )
    )
    data["orders"]["order_date"] = pd.to_datetime(data["orders"]["order_date"], errors="coerce")
    return data, source_label


def build_enriched_orders(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join Orders at strict 1-row-per-order grain to prevent double-counting."""
    orders = data["orders"].copy()
    customers = data["customers"][["customer_id", "customer_name", "city"]].copy()
    items = data["order_items"].merge(
        data["products"][["product_id", "product_name", "category", "brand"]],
        on="product_id",
        how="left",
    )
    items_dedup = items.drop_duplicates(subset=["order_id"], keep="first")[
        ["order_id", "product_id", "product_name", "category", "brand", "quantity", "line_total"]
    ]

    pay = data["payments"].copy()
    if not pay.empty:
        prio = {"SUCCESS": 4, "REFUNDED": 3, "PENDING": 2, "FAILED": 1}
        pay["_prio"] = pay["payment_status"].map(prio).fillna(0)
        pay_latest = (
            pay.sort_values("_prio", ascending=False)
            .drop_duplicates(subset=["order_id"], keep="first")[["order_id", "payment_status", "payment_method", "payment_amount"]]
        )
    else:
        pay_latest = pd.DataFrame(columns=["order_id", "payment_status", "payment_method", "payment_amount"])

    dels = data["deliveries"].copy()
    if not dels.empty:
        del_latest = dels.drop_duplicates(subset=["order_id"], keep="first")[["order_id", "delivery_status", "courier_partner"]]
    else:
        del_latest = pd.DataFrame(columns=["order_id", "delivery_status", "courier_partner"])

    enriched = (
        orders.merge(customers, on="customer_id", how="left")
        .merge(items_dedup, on="order_id", how="left")
        .merge(pay_latest, on="order_id", how="left")
        .merge(del_latest, on="order_id", how="left")
    )
    enriched["payment_status"] = enriched["payment_status"].fillna("NO_PAYMENT")
    enriched["delivery_status"] = enriched["delivery_status"].fillna("NO_DELIVERY")
    enriched["city"] = enriched["city"].fillna("Unknown")
    enriched["category"] = enriched["category"].fillna("Uncategorized")
    enriched["month_start"] = enriched["order_date"].dt.to_period("M").dt.to_timestamp()
    return enriched


def main() -> None:
    # Sidebar: Filters & Data Source
    st.sidebar.markdown("### Filters")
    sample_toggle = st.sidebar.toggle("Use Sample CSV Mode", value=False)
    data, source_label = load_dashboard_data(use_sample_mode=sample_toggle)

    enriched = build_enriched_orders(data)
    recon_df = data["reconciliation"]

    min_dt = enriched["order_date"].min().date()
    max_dt = enriched["order_date"].max().date()
    date_range = st.sidebar.date_input("Date Range", value=(min_dt, max_dt), min_value=min_dt, max_value=max_dt)

    all_sources = sorted(enriched["source_system"].dropna().unique().tolist())
    sel_sources = st.sidebar.multiselect("Source System", all_sources, default=all_sources)

    all_cities = sorted(enriched["city"].dropna().unique().tolist())
    sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

    all_cats = sorted(enriched["category"].dropna().unique().tolist())
    sel_cats = st.sidebar.multiselect("Product Category", all_cats, default=all_cats)

    all_ostatus = sorted(enriched["order_status"].dropna().unique().tolist())
    sel_ostatus = st.sidebar.multiselect("Order Status", all_ostatus, default=all_ostatus)

    all_pstatus = sorted(enriched["payment_status"].dropna().unique().tolist())
    sel_pstatus = st.sidebar.multiselect("Payment Status", all_pstatus, default=all_pstatus)

    st.sidebar.caption(f"Connected: **{source_label}**")

    start_dt, end_dt = (date_range[0], date_range[1]) if isinstance(date_range, (tuple, list)) and len(date_range) == 2 else (min_dt, max_dt)
    mask = (
        (enriched["order_date"].dt.date >= start_dt)
        & (enriched["order_date"].dt.date <= end_dt)
        & (enriched["source_system"].isin(sel_sources))
        & (enriched["city"].isin(sel_cities))
        & (enriched["category"].isin(sel_cats))
        & (enriched["order_status"].isin(sel_ostatus))
        & (enriched["payment_status"].isin(sel_pstatus))
    )
    filtered = enriched[mask].copy()
    valid_sales = filtered[~filtered["order_status"].isin(["CANCELLED", "RETURNED"])].copy()

    filtered_oids = set(filtered["order_id"])
    filtered_payments = data["payments"][data["payments"]["order_id"].isin(filtered_oids)]
    filtered_recon = recon_df[recon_df["Order ID"].isin(filtered_oids) | recon_df["Issue Type"].eq("ORPHAN_PAYMENT_NO_ORDER")]

    # Header bar
    h_left, h_right = st.columns([4, 1])
    with h_left:
        st.markdown('<div class="dashboard-title">ShopSphere E-Commerce Analytics Dashboard</div>', unsafe_allow_html=True)
    with h_right:
        st.markdown(
            f'<div class="dashboard-subtitle" style="text-align:right;padding-top:0.55rem;">'
            f'{source_label} &nbsp;|&nbsp; Open sidebar ▸ for filters</div>',
            unsafe_allow_html=True,
        )

    if filtered.empty:
        st.warning("No orders match the current filter selection.")
        return

    # KPI values
    total_orders = int(filtered["order_id"].nunique())
    total_revenue = float(valid_sales["order_amount"].sum())
    avg_order_val = float(total_revenue / valid_sales["order_id"].nunique()) if not valid_sales.empty else 0.0
    total_units = int(valid_sales["quantity"].fillna(0).sum())
    total_customers = int(filtered["customer_id"].nunique())
    total_products = int(filtered["product_id"].nunique())
    succ_payments = int((filtered_payments["payment_status"] == "SUCCESS").sum())
    fail_payments = int((filtered_payments["payment_status"] == "FAILED").sum())
    pending_del = int(
        filtered[
            ~filtered["order_status"].isin(["DELIVERED", "CANCELLED", "RETURNED"])
            & ~filtered["delivery_status"].isin(["DELIVERED", "CANCELLED", "RETURNED"])
        ]["order_id"].nunique()
    )
    recon_cnt = int(len(filtered_recon))

    tab_overview, tab_ops = st.tabs(["Overview", "Operations & Reconciliation"])

    # ======================================================================
    # PAGE 1: EXACT MINIMALIST 2-COLUMN POWER BI OVERVIEW
    # ======================================================================
    with tab_overview:
        left_col, right_col = st.columns([1.05, 1.15], gap="medium")

        with left_col:
            # 4 Compact KPI Cards matching the screenshot layout
            k1, k2, k3, k4 = st.columns(4, gap="small")
            with k1:
                kpi_card("Avg Order Value", fmt_compact(avg_order_val, "₹"))
            with k2:
                kpi_card("Total Orders", f"{total_orders:,}")
            with k3:
                kpi_card("Total Units Sold", f"{total_units / 1000:.1f}K" if total_units >= 1000 else f"{total_units:,}")
            with k4:
                kpi_card("Total Net Revenue", fmt_compact(total_revenue, "₹"))

            st.markdown('<div style="height:0.55rem;"></div>', unsafe_allow_html=True)

            # Smooth Line Chart: Total Net Revenue by month_year
            with st.container(border=True):
                st.markdown('<p class="card-title">Total Net Revenue</p><p class="card-subtitle">by month_year</p>', unsafe_allow_html=True)
                monthly = (
                    valid_sales.groupby("month_start", as_index=False)["order_amount"]
                    .sum()
                    .sort_values("month_start")
                )
                fig_line = go.Figure()
                fig_line.add_trace(
                    go.Scatter(
                        x=monthly["month_start"],
                        y=monthly["order_amount"],
                        mode="lines",
                        line=dict(color=PRIMARY_BLUE, width=2.4, shape="spline", smoothing=1.1),
                        hovertemplate="%{x|%b %Y}<br>₹%{y:,.0f}<extra></extra>",
                    )
                )
                apply_clean_layout(fig_line, height=235)
                fig_line.update_xaxes(dtick="M3", tickformat="%b %Y")
                fig_line.update_yaxes(tickprefix="₹", tickformat=".2s")
                st.plotly_chart(fig_line, use_container_width=True, config={"displayModeBar": False})

            st.markdown('<div style="height:0.35rem;"></div>', unsafe_allow_html=True)

            # Clean Pie Chart with leader-line labels & right dot legend
            with st.container(border=True):
                st.markdown('<p class="card-title">Total Net Revenue</p><p class="card-subtitle">by category</p>', unsafe_allow_html=True)
                cat_df = (
                    valid_sales.groupby("category", as_index=False)["order_amount"]
                    .sum()
                    .sort_values("order_amount", ascending=False)
                )
                fig_pie = go.Figure(
                    data=[
                        go.Pie(
                            labels=cat_df["category"],
                            values=cat_df["order_amount"],
                            textposition="outside",
                            texttemplate="₹%{value:.2s} (%{percent})",
                            textfont=dict(size=10, color="#4B5563"),
                            marker=dict(colors=PIE_COLORS, line=dict(color="#FFFFFF", width=1.5)),
                            sort=False,
                            hovertemplate="%{label}<br>₹%{value:,.0f} (%{percent})<extra></extra>",
                        )
                    ]
                )
                apply_clean_layout(fig_pie, height=280, show_legend=True)
                fig_pie.update_layout(
                    margin=dict(l=30, r=10, t=18, b=18),
                    legend=dict(
                        orientation="v",
                        yanchor="middle",
                        y=0.5,
                        xanchor="left",
                        x=1.02,
                        font=dict(size=10.5, color="#374151"),
                    ),
                )
                st.plotly_chart(fig_pie, use_container_width=True, config={"displayModeBar": False})

        with right_col:
            # Top Vertical Column Chart: City sales + Channel switch
            with st.container(border=True):
                t_left, t_right = st.columns([3, 1.4])
                with t_left:
                    st.markdown('<p class="card-title">Total Net Revenue</p><p class="card-subtitle">by city (top 8) / channel</p>', unsafe_allow_html=True)
                with t_right:
                    view_dim = st.radio(
                        "View", ["City", "Channel"], horizontal=True, label_visibility="collapsed"
                    )

                if view_dim == "City":
                    bar_df = (
                        valid_sales.groupby("city", as_index=False)["order_amount"]
                        .sum()
                        .sort_values("order_amount", ascending=False)
                        .head(8)
                    )
                    x_col = "city"
                else:
                    bar_df = (
                        valid_sales.groupby("source_system", as_index=False)["order_amount"]
                        .sum()
                        .sort_values("order_amount", ascending=False)
                    )
                    x_col = "source_system"

                fig_col = go.Figure(
                    data=[
                        go.Bar(
                            x=bar_df[x_col],
                            y=bar_df["order_amount"],
                            marker=dict(color=PRIMARY_BLUE),
                            width=0.48 if view_dim == "City" else 0.36,
                            hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>",
                        )
                    ]
                )
                apply_clean_layout(fig_col, height=255)
                fig_col.update_yaxes(tickprefix="₹", tickformat=".2s")
                st.plotly_chart(fig_col, use_container_width=True, config={"displayModeBar": False})

            st.markdown('<div style="height:0.35rem;"></div>', unsafe_allow_html=True)

            # Bottom Horizontal Bar Chart: Top 10 Products
            with st.container(border=True):
                st.markdown('<p class="card-title">Total Net Revenue</p><p class="card-subtitle">by product_name (Top 10)</p>', unsafe_allow_html=True)
                top_prods = (
                    valid_sales.groupby("product_name", as_index=False)["order_amount"]
                    .sum()
                    .sort_values("order_amount", ascending=True)
                    .tail(10)
                )
                fig_hbar = go.Figure(
                    data=[
                        go.Bar(
                            x=top_prods["order_amount"],
                            y=top_prods["product_name"],
                            orientation="h",
                            marker=dict(color=PRIMARY_BLUE),
                            width=0.62,
                            hovertemplate="%{y}<br>₹%{x:,.0f}<extra></extra>",
                        )
                    ]
                )
                apply_clean_layout(fig_hbar, height=345)
                fig_hbar.update_xaxes(showgrid=True, gridcolor="#F1F5F9", tickprefix="₹", tickformat=".2s")
                fig_hbar.update_yaxes(showgrid=False, tickfont=dict(size=10, color="#374151"))
                st.plotly_chart(fig_hbar, use_container_width=True, config={"displayModeBar": False})

    # ======================================================================
    # PAGE 2: PAYMENTS, DELIVERIES, CUSTOMERS & RECONCILIATION
    # ======================================================================
    with tab_ops:
        # Remaining KPI Row (all 8+ brief KPIs covered)
        m1, m2, m3, m4, m5 = st.columns(5, gap="small")
        with m1:
            kpi_card("Active Customers", f"{total_customers:,}")
        with m2:
            kpi_card("Active Products", f"{total_products:,}")
        with m3:
            kpi_card("Successful Payments", f"{succ_payments:,}")
        with m4:
            kpi_card("Failed Payments", f"{fail_payments:,}")
        with m5:
            kpi_card("Reconciliation Issues", f"{recon_cnt:,}")

        st.markdown('<div style="height:0.55rem;"></div>', unsafe_allow_html=True)

        r1c1, r1c2, r1c3 = st.columns([1, 1, 1.15], gap="medium")
        with r1c1:
            with st.container(border=True):
                st.markdown('<p class="card-title">Payment Status</p><p class="card-subtitle">by order count</p>', unsafe_allow_html=True)
                pdist = filtered["payment_status"].value_counts().reset_index()
                pdist.columns = ["status", "count"]
                fig_p = go.Figure(
                    data=[
                        go.Pie(
                            labels=pdist["status"],
                            values=pdist["count"],
                            hole=0.45,
                            marker=dict(colors=[STATUS_COLORS.get(s, "#64748B") for s in pdist["status"]], line=dict(color="#FFF", width=1.5)),
                            textinfo="percent",
                        )
                    ]
                )
                apply_clean_layout(fig_p, height=240, show_legend=True)
                fig_p.update_layout(legend=dict(orientation="v", x=1.0, y=0.5, font=dict(size=10)))
                st.plotly_chart(fig_p, use_container_width=True, config={"displayModeBar": False})

        with r1c2:
            with st.container(border=True):
                st.markdown('<p class="card-title">Delivery Status</p><p class="card-subtitle">by order count</p>', unsafe_allow_html=True)
                ddist = filtered["delivery_status"].value_counts().reset_index()
                ddist.columns = ["status", "count"]
                fig_d = go.Figure(
                    data=[go.Bar(x=ddist["status"], y=ddist["count"], marker=dict(color=PRIMARY_BLUE), width=0.5)]
                )
                apply_clean_layout(fig_d, height=240)
                fig_d.update_xaxes(tickangle=-25)
                st.plotly_chart(fig_d, use_container_width=True, config={"displayModeBar": False})

        with r1c3:
            with st.container(border=True):
                st.markdown('<p class="card-title">Reconciliation Issues</p><p class="card-subtitle">by issue type &amp; severity</p>', unsafe_allow_html=True)
                if not filtered_recon.empty:
                    rc = filtered_recon.groupby(["Issue Type", "Severity"], as_index=False).size()
                    fig_r = px.bar(
                        rc, x="size", y="Issue Type", color="Severity", orientation="h",
                        color_discrete_map=SEVERITY_COLORS,
                    )
                    apply_clean_layout(fig_r, height=240, show_legend=True)
                    fig_r.update_xaxes(showgrid=True, gridcolor="#F1F5F9")
                    fig_r.update_yaxes(showgrid=False)
                    fig_r.update_layout(legend=dict(orientation="h", y=1.12, x=0, title_text="", font=dict(size=9.5)))
                    st.plotly_chart(fig_r, use_container_width=True, config={"displayModeBar": False})
                else:
                    st.success("No reconciliation issues for selected filters.")

        st.markdown('<div style="height:0.35rem;"></div>', unsafe_allow_html=True)

        r2c1, r2c2 = st.columns([1, 1.35], gap="medium")
        with r2c1:
            with st.container(border=True):
                st.markdown('<p class="card-title">Website vs Mobile Sales</p><p class="card-subtitle">daily trend comparison</p>', unsafe_allow_html=True)
                ch_m = (
                    valid_sales.groupby(["month_start", "source_system"], as_index=False)["order_amount"]
                    .sum()
                    .sort_values("month_start")
                )
                fig_ch = px.line(
                    ch_m, x="month_start", y="order_amount", color="source_system",
                    line_shape="spline",
                    color_discrete_map={"WEBSITE": PRIMARY_BLUE, "MOBILE": "#0D9488"},
                )
                apply_clean_layout(fig_ch, height=245, show_legend=True)
                fig_ch.update_xaxes(dtick="M4", tickformat="%b %Y")
                fig_ch.update_yaxes(tickprefix="₹", tickformat=".2s")
                fig_ch.update_layout(legend=dict(orientation="h", y=1.12, x=0, title_text="", font=dict(size=10)))
                st.plotly_chart(fig_ch, use_container_width=True, config={"displayModeBar": False})

        with r2c2:
            with st.container(border=True):
                st.markdown('<p class="card-title">Customer Purchase Analysis</p><p class="card-subtitle">Top 10 customers by net revenue</p>', unsafe_allow_html=True)
                top_cust = (
                    valid_sales.groupby(["customer_id", "customer_name", "city"], as_index=False)
                    .agg(Orders=("order_id", "nunique"), Revenue=("order_amount", "sum"))
                    .sort_values("Revenue", ascending=False)
                    .head(10)
                )
                top_cust["Revenue"] = top_cust["Revenue"].map(lambda v: f"₹{v:,.0f}")
                st.dataframe(top_cust, use_container_width=True, hide_index=True, height=245)

        if not filtered_recon.empty:
            st.markdown('<div style="height:0.35rem;"></div>', unsafe_allow_html=True)
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3, 1])
                with hdr_l:
                    st.markdown(f'<p class="card-title">Reconciliation Audit Queue ({len(filtered_recon):,} issues)</p><p class="card-subtitle">Read-only flags — financial transactions are never auto-modified</p>', unsafe_allow_html=True)
                with hdr_r:
                    st.download_button(
                        "Download CSV",
                        data=filtered_recon.to_csv(index=False).encode("utf-8"),
                        file_name="shopsphere_reconciliation_filtered.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                st.dataframe(filtered_recon, use_container_width=True, hide_index=True, height=240)


if __name__ == "__main__":
    main()
