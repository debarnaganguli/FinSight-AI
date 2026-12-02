"""Detailed Financial Analytics module for FinSight AI."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.db import fetch_transactions_df, get_all_settings
from utils.auth import get_current_user_id
from utils.calculations import (
    compute_category_breakdown,
    compute_daily_spending_trend,
    compute_kpis,
    compute_monthly_summary,
    compute_payment_method_breakdown,
    compute_spending_behavior_metrics,
)
from utils.helpers import format_currency, format_percentage, safe_unique_sorted
from utils.styling import (
    CHART_PALETTE,
    CYAN,
    ELECTRIC_BLUE,
    EMERALD,
    ROSE,
    VIOLET,
    apply_plotly_theme,
    render_kpi_card,
    render_page_header,
    render_section_title,
)


def render_analytics(user_id: int | None = None) -> None:
    """Render the authenticated user's deep-dive Financial Analytics workspace."""
    uid = user_id or get_current_user_id()
    if not uid:
        st.warning("Please sign in to view your financial analytics.")
        return

    settings = get_all_settings(uid)
    currency = settings.get("currency", "USD")

    render_page_header(
        "Financial Analytics",
        "Deep-dive income vs. expense comparisons, category drivers, spending trends, and historical comparisons.",
        badge="Dynamic Pandas Engine",
    )

    all_df = fetch_transactions_df(uid)
    if all_df.empty:
        st.info(
            "Insufficient data for analytics. Welcome to FinSight AI — add your first income and "
            "expense transactions in the **Transactions** section to unlock monthly spending analysis, "
            "category distributions, and historical comparisons."
        )
        return

    min_date = date.fromisoformat(str(all_df["date"].min())[:10])
    max_date = date.fromisoformat(str(all_df["date"].max())[:10])

    # Date & Category Filters
    fc1, fc2, fc3 = st.columns([1, 1, 1.4])
    with fc1:
        start_date = st.date_input("Start Date", value=min_date, key="ana_start")
    with fc2:
        end_date = st.date_input("End Date", value=max_date, key="ana_end")
    with fc3:
        all_cats = safe_unique_sorted(all_df["category"].tolist())
        selected_cats = st.multiselect(
            "Filter Categories (optional)",
            options=all_cats,
            default=[],
            placeholder="All categories included",
        )

    if start_date > end_date:
        st.error("Start date must be on or before End date.")
        return

    df = fetch_transactions_df(uid, start_date=start_date, end_date=end_date)
    if selected_cats:
        df = df[df["category"].isin(selected_cats)].copy()

    if df.empty:
        st.warning("No transactions match the selected date range and category filters.")
        return

    kpis = compute_kpis(df)
    behavior = compute_spending_behavior_metrics(df)
    monthly_df = compute_monthly_summary(df)
    expense_cats = compute_category_breakdown(df, tx_type="Expense")
    income_cats = compute_category_breakdown(df, tx_type="Income")
    payment_df = compute_payment_method_breakdown(df, tx_type="Expense")
    daily_df = compute_daily_spending_trend(df)

    # Behavior & Financial Summary KPIs
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        render_kpi_card(
            "Avg Daily Expense",
            format_currency(behavior["avg_daily_spend"], currency),
            delta_text=f"Median tx: {format_currency(behavior['median_expense'], currency)}",
            delta_tone="neutral",
            accent_color=ELECTRIC_BLUE,
        )
    with b2:
        mom = behavior["mom_expense_change_pct"]
        mom_text = f"{mom:+.1f}% MoM" if mom is not None else "Single month"
        mom_tone = "warning" if (mom is not None and mom > 10) else "positive"
        render_kpi_card(
            "Top Expense Category",
            behavior["top_category"],
            delta_text=f"{format_currency(behavior['top_category_amount'], currency)} ({mom_text})",
            delta_tone=mom_tone,
            accent_color=VIOLET,
        )
    with b3:
        render_kpi_card(
            "Largest Single Outflow",
            format_currency(behavior["largest_expense_amount"], currency),
            delta_text=behavior["largest_expense_desc"][:28],
            delta_tone="neutral",
            accent_color=ROSE,
        )
    with b4:
        render_kpi_card(
            "Weekday vs. Weekend",
            f"{behavior['weekday_share_pct']:.0f}% / {behavior['weekend_share_pct']:.0f}%",
            delta_text=f"Weekend: {format_currency(behavior['weekend_spend'], currency)}",
            delta_tone="neutral",
            accent_color=CYAN,
        )

    st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)

    # Section 1: Income vs Expense Comparison & Category Distribution
    col1, col2 = st.columns([1.3, 1])

    with col1:
        fig_comp = go.Figure()
        fig_comp.add_trace(
            go.Bar(
                x=monthly_df["month_label"],
                y=monthly_df["income"],
                name="Income",
                marker_color=ELECTRIC_BLUE,
            )
        )
        fig_comp.add_trace(
            go.Bar(
                x=monthly_df["month_label"],
                y=monthly_df["expenses"],
                name="Expenses",
                marker_color=ROSE,
            )
        )
        fig_comp.add_trace(
            go.Scatter(
                x=monthly_df["month_label"],
                y=monthly_df["savings_rate"],
                name="Savings Rate (%)",
                yaxis="y2",
                mode="lines+markers",
                line={"color": EMERALD, "width": 2.5},
                marker={"size": 7},
                hovertemplate="%{x}<br>Savings Rate: %{y:.1f}%<extra></extra>",
            )
        )
        apply_plotly_theme(fig_comp, title="Monthly Income, Expenses & Savings Rate", height=380)
        fig_comp.update_layout(
            barmode="group",
            yaxis2={
                "title": "Savings Rate (%)",
                "overlaying": "y",
                "side": "right",
                "showgrid": False,
                "tickfont": {"color": EMERALD},
            },
        )
        st.plotly_chart(fig_comp, width="stretch")

    with col2:
        if not expense_cats.empty:
            sorted_cat = expense_cats.sort_values("amount", ascending=True)
            fig_cat = go.Figure(
                go.Bar(
                    x=sorted_cat["amount"],
                    y=sorted_cat["category"],
                    orientation="h",
                    marker_color=CYAN,
                    text=sorted_cat["share_pct"].apply(lambda p: f"{p:.1f}%"),
                    textposition="outside",
                    hovertemplate="<b>%{y}</b><br>Total: %{x:,.2f}<extra></extra>",
                )
            )
            apply_plotly_theme(
                fig_cat, title="Category-Wise Spending Breakdown", height=380, show_legend=False
            )
            st.plotly_chart(fig_cat, width="stretch")
        else:
            render_section_title("Category-Wise Spending Breakdown", "No expense data")
            st.info("Add expense transactions to visualize category-wise spending.")

    # Section 2: Daily Spending Velocity & Day-of-Week Analysis
    vel_col, dow_col = st.columns([1.3, 1])

    with vel_col:
        if not daily_df.empty and len(daily_df) >= 2:
            fig_daily = go.Figure()
            fig_daily.add_trace(
                go.Bar(
                    x=daily_df["date"],
                    y=daily_df["expenses"],
                    name="Daily Spend",
                    marker_color="rgba(59, 130, 246, 0.45)",
                )
            )
            fig_daily.add_trace(
                go.Scatter(
                    x=daily_df["date"],
                    y=daily_df["rolling_7d"],
                    name="7-Day Moving Avg",
                    mode="lines",
                    line={"color": CYAN, "width": 2.5},
                )
            )
            apply_plotly_theme(fig_daily, title="Daily Spending Velocity & 7-Day Rolling Average", height=350)
            st.plotly_chart(fig_daily, width="stretch")
        else:
            render_section_title("Daily Spending Velocity", "Needs multi-day expense history")
            st.info("Record expenses across at least 2 different days to view daily spending trends.")

    with dow_col:
        exp_only = df[df["type"] == "Expense"].copy()
        if not exp_only.empty:
            exp_only["dt"] = pd.to_datetime(exp_only["date"])
            exp_only["day_name"] = exp_only["dt"].dt.day_name()
            day_order = [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday",
            ]
            dow = (
                exp_only.groupby("day_name", as_index=False)["amount"]
                .sum()
                .set_index("day_name")
                .reindex(day_order, fill_value=0.0)
                .reset_index()
            )
            fig_dow = go.Figure(
                go.Bar(
                    x=dow["day_name"].str[:3],
                    y=dow["amount"],
                    marker_color=[
                        VIOLET if d in ("Saturday", "Sunday") else ELECTRIC_BLUE
                        for d in dow["day_name"]
                    ],
                    hovertemplate="%{x}: %{y:,.2f}<extra></extra>",
                )
            )
            apply_plotly_theme(
                fig_dow,
                title="Spending Behaviour by Day of Week",
                height=350,
                show_legend=False,
            )
            st.plotly_chart(fig_dow, width="stretch")
        else:
            render_section_title("Spending by Day of Week", "No expense data")
            st.info("Add expense transactions to analyze weekday vs. weekend habits.")

    # Section 3: Historical Comparison & Payment Methods
    pm_col, tbl_col = st.columns([1, 1.35])

    with pm_col:
        if not payment_df.empty:
            fig_pm = go.Figure(
                data=[
                    go.Pie(
                        labels=payment_df["payment_method"],
                        values=payment_df["amount"],
                        hole=0.55,
                        marker={"colors": CHART_PALETTE, "line": {"color": "#0B1020", "width": 2}},
                        hovertemplate="<b>%{label}</b><br>Volume: %{value:,.2f}<br>Share: %{percent}<extra></extra>",
                    )
                ]
            )
            apply_plotly_theme(fig_pm, title="Payment Method Distribution (Expenses)", height=340)
            st.plotly_chart(fig_pm, width="stretch")
        else:
            render_section_title("Payment Method Distribution", "No expense data")
            st.info("Add expense transactions to view payment method shares.")

    with tbl_col:
        render_section_title(
            "Category Performance Summary",
            "Totals, transaction counts, average ticket size, and share of spending.",
        )
        if not expense_cats.empty:
            cat_disp = pd.DataFrame(
                {
                    "Category": expense_cats["category"],
                    "Transactions": expense_cats["tx_count"],
                    "Total Spent": expense_cats["amount"].apply(lambda v: format_currency(v, currency)),
                    "Avg Ticket": expense_cats["avg_amount"].apply(lambda v: format_currency(v, currency)),
                    "Share": expense_cats["share_pct"].apply(lambda v: format_percentage(v, 1)),
                }
            )
            st.dataframe(cat_disp, width="stretch", hide_index=True)
        else:
            st.caption("No expense categories recorded in the selected filter.")

        if not income_cats.empty:
            with st.expander("View Income Source Breakdown"):
                inc_disp = pd.DataFrame(
                    {
                        "Income Source": income_cats["category"],
                        "Transactions": income_cats["tx_count"],
                        "Total Received": income_cats["amount"].apply(lambda v: format_currency(v, currency)),
                        "Share": income_cats["share_pct"].apply(lambda v: format_percentage(v, 1)),
                    }
                )
                st.dataframe(inc_disp, width="stretch", hide_index=True)

    # Section 4: Historical Monthly Financial Summary Table
    render_section_title(
        "Historical Monthly Summary",
        f"Period totals — Income: {format_currency(kpis['total_income'], currency)} | "
        f"Expenses: {format_currency(kpis['total_expenses'], currency)} | "
        f"Net Balance: {format_currency(kpis['total_savings'], currency)}",
    )
    if len(monthly_df) < 2:
        st.caption(
            "Showing your current month summary. Add transactions across multiple months for multi-month historical comparisons."
        )
    ms_disp = pd.DataFrame(
        {
            "Month": monthly_df["month_label"],
            "Transactions": monthly_df["tx_count"],
            "Income": monthly_df["income"].apply(lambda v: format_currency(v, currency)),
            "Expenses": monthly_df["expenses"].apply(lambda v: format_currency(v, currency)),
            "Net Balance": monthly_df["savings"].apply(lambda v: format_currency(v, currency)),
            "Savings Rate": monthly_df["savings_rate"].apply(lambda v: format_percentage(v, 1)),
            "Cumulative Balance": monthly_df["cumulative_savings"].apply(
                lambda v: format_currency(v, currency)
            ),
        }
    )
    st.dataframe(ms_disp, width="stretch", hide_index=True)
