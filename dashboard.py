"""Overview Dashboard module for FinSight AI."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.db import fetch_budgets_df, fetch_transactions_df, get_all_settings
from modules.ai_insights import get_financial_insights
from utils.calculations import (
    compute_budget_status,
    compute_category_breakdown,
    compute_kpis,
    compute_monthly_summary,
)
from utils.helpers import format_currency, format_date_series, format_percentage
from utils.styling import (
    CHART_PALETTE,
    CYAN,
    ELECTRIC_BLUE,
    EMERALD,
    ROSE,
    VIOLET,
    apply_plotly_theme,
    render_budget_progress_row,
    render_insight_card,
    render_kpi_card,
    render_page_header,
    render_section_title,
)


def _filter_by_horizon(df, horizon: str):
    """Filter transactions DataFrame according to selected dashboard horizon."""
    if df.empty or horizon == "All Time":
        return df

    today = date.today()
    if horizon == "Current Month":
        start = today.replace(day=1).isoformat()
    elif horizon == "Last 30 Days":
        start = (today - timedelta(days=30)).isoformat()
    elif horizon == "Last 90 Days":
        start = (today - timedelta(days=90)).isoformat()
    elif horizon == "Last 6 Months":
        start = (today - timedelta(days=180)).isoformat()
    else:
        return df

    return df[df["date"] >= start].copy()


def render_dashboard() -> None:
    """Render the main FinSight AI executive overview dashboard."""
    settings = get_all_settings()
    currency = settings.get("currency", "USD")
    date_format = settings.get("date_format", "%Y-%m-%d")
    overall_budget = float(settings.get("monthly_budget", "0") or 0)
    alert_threshold = float(settings.get("budget_alert_threshold", "85") or 85)

    all_transactions = fetch_transactions_df()
    budgets_df = fetch_budgets_df()

    render_page_header(
        "Executive Financial Dashboard",
        "Real-time overview of cash flow, savings velocity, budgets, and AI highlights.",
        badge=f"Currency: {currency}",
    )

    col_spacer, col_horizon = st.columns([3, 1.2])
    with col_spacer:
        st.caption(
            f"Showing live data from SQLite ({len(all_transactions)} total recorded transactions)."
        )
    with col_horizon:
        horizon = st.selectbox(
            "Timeframe",
            ["All Time", "Last 6 Months", "Last 90 Days", "Last 30 Days", "Current Month"],
            index=0,
            label_visibility="collapsed",
        )

    df = _filter_by_horizon(all_transactions, horizon)
    kpis = compute_kpis(df)
    monthly_df = compute_monthly_summary(df)
    category_df = compute_category_breakdown(df, tx_type="Expense")

    # 1. Financial KPI Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Total Income",
            format_currency(kpis["total_income"], currency),
            delta_text=f"{kpis['income_count']} inflows",
            delta_tone="positive",
            accent_color=ELECTRIC_BLUE,
        )
    with c2:
        render_kpi_card(
            "Total Expenses",
            format_currency(kpis["total_expenses"], currency),
            delta_text=f"{kpis['expense_count']} outflows",
            delta_tone="neutral",
            accent_color=VIOLET,
        )
    with c3:
        sav_val = kpis["total_savings"]
        render_kpi_card(
            "Total Savings",
            format_currency(sav_val, currency),
            delta_text="Net Surplus" if sav_val >= 0 else "Net Deficit",
            delta_tone="positive" if sav_val >= 0 else "negative",
            accent_color=EMERALD if sav_val >= 0 else ROSE,
        )
    with c4:
        sr = kpis["savings_rate"]
        sr_tone = "positive" if sr >= 20 else ("warning" if sr >= 5 else "negative")
        render_kpi_card(
            "Savings Rate",
            format_percentage(sr, 1),
            delta_text="Healthy buffer" if sr >= 20 else ("Moderate" if sr >= 5 else "Tight margin"),
            delta_tone=sr_tone,
            accent_color=CYAN,
        )

    st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)

    if df.empty:
        st.warning("No transactions found for the selected timeframe. Try expanding the timeframe or adding transactions.")
        return

    # 2. Primary Interactive Charts Row
    chart_col1, chart_col2 = st.columns([1.45, 1])

    with chart_col1:
        fig_ie = go.Figure()
        fig_ie.add_trace(
            go.Bar(
                x=monthly_df["month_label"],
                y=monthly_df["income"],
                name="Income",
                marker_color=ELECTRIC_BLUE,
                marker_line_width=0,
                hovertemplate="%{x}<br>Income: %{y:,.2f}<extra></extra>",
            )
        )
        fig_ie.add_trace(
            go.Bar(
                x=monthly_df["month_label"],
                y=monthly_df["expenses"],
                name="Expenses",
                marker_color=VIOLET,
                marker_line_width=0,
                hovertemplate="%{x}<br>Expenses: %{y:,.2f}<extra></extra>",
            )
        )
        fig_ie.add_trace(
            go.Scatter(
                x=monthly_df["month_label"],
                y=monthly_df["savings"],
                name="Net Savings",
                mode="lines+markers",
                line={"color": CYAN, "width": 2.5},
                marker={"size": 7, "color": CYAN},
                hovertemplate="%{x}<br>Net Savings: %{y:,.2f}<extra></extra>",
            )
        )
        fig_ie.update_layout(barmode="group", bargap=0.28)
        apply_plotly_theme(fig_ie, title="Monthly Income vs. Expenses", height=370)
        st.plotly_chart(fig_ie, width="stretch")

    with chart_col2:
        if not category_df.empty:
            fig_cat = go.Figure(
                data=[
                    go.Pie(
                        labels=category_df["category"],
                        values=category_df["amount"],
                        hole=0.58,
                        marker={"colors": CHART_PALETTE, "line": {"color": "#0B1020", "width": 2}},
                        textinfo="percent",
                        textposition="inside",
                        hovertemplate="<b>%{label}</b><br>Amount: %{value:,.2f}<br>Share: %{percent}<extra></extra>",
                    )
                ]
            )
            apply_plotly_theme(fig_cat, title="Expense Category Distribution", height=370, show_legend=True)
            fig_cat.update_layout(
                legend={
                    "orientation": "h",
                    "yanchor": "top",
                    "y": -0.05,
                    "xanchor": "center",
                    "x": 0.5,
                }
            )
            st.plotly_chart(fig_cat, width="stretch")
        else:
            st.info("No expense transactions in this timeframe to chart category distribution.")

    # 3. Secondary Trends Row: Savings Trends & Monthly Spending Trends
    trend_col1, trend_col2 = st.columns(2)

    with trend_col1:
        fig_sav = go.Figure()
        fig_sav.add_trace(
            go.Scatter(
                x=monthly_df["month_label"],
                y=monthly_df["savings"],
                name="Monthly Savings",
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(6, 182, 212, 0.16)",
                line={"color": CYAN, "width": 3},
                marker={"size": 7},
                hovertemplate="%{x}<br>Monthly Savings: %{y:,.2f}<extra></extra>",
            )
        )
        fig_sav.add_trace(
            go.Scatter(
                x=monthly_df["month_label"],
                y=monthly_df["cumulative_savings"],
                name="Cumulative Savings",
                mode="lines+markers",
                line={"color": EMERALD, "width": 2.5, "dash": "dot"},
                marker={"size": 6},
                hovertemplate="%{x}<br>Cumulative: %{y:,.2f}<extra></extra>",
            )
        )
        apply_plotly_theme(fig_sav, title="Savings Trends", height=340)
        st.plotly_chart(fig_sav, width="stretch")

    with trend_col2:
        fig_spend = go.Figure()
        fig_spend.add_trace(
            go.Scatter(
                x=monthly_df["month_label"],
                y=monthly_df["expenses"],
                name="Monthly Expenses",
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(139, 92, 246, 0.18)",
                line={"color": VIOLET, "width": 3, "shape": "spline"},
                marker={"size": 8, "color": ELECTRIC_BLUE, "line": {"color": "#F8FAFC", "width": 1.5}},
                hovertemplate="%{x}<br>Spending: %{y:,.2f}<extra></extra>",
            )
        )
        apply_plotly_theme(fig_spend, title="Monthly Spending Trends", height=340)
        st.plotly_chart(fig_spend, width="stretch")

    # 4. Budget Status Overview & AI-Generated Highlights
    mid_left, mid_right = st.columns([1.05, 1])

    with mid_left:
        target_month = (
            str(monthly_df.iloc[-1]["month_key"])
            if not monthly_df.empty
            else date.today().strftime("%Y-%m")
        )
        render_section_title(
            "Budget Status Overview",
            f"Tracking {target_month} expenses against monthly limits.",
        )
        budget_state = compute_budget_status(
            all_transactions,
            budgets_df,
            overall_budget,
            target_month=target_month,
            alert_threshold=alert_threshold,
        )
        ov = budget_state["overall"]
        if ov["budget_limit"] > 0:
            render_budget_progress_row(
                "Overall Monthly Budget",
                format_currency(ov["actual_spent"], currency),
                format_currency(ov["budget_limit"], currency),
                format_currency(ov["remaining"], currency),
                ov["utilization_pct"],
                ov["status"],
            )
        cats = budget_state["categories"]
        if not cats.empty:
            for _, row in cats.head(4).iterrows():
                render_budget_progress_row(
                    str(row["category"]),
                    format_currency(row["actual_spent"], currency),
                    format_currency(row["budget_limit"], currency),
                    format_currency(row["remaining"], currency),
                    float(row["utilization_pct"]),
                    str(row["status"]),
                )
        else:
            st.caption("No category budgets configured yet. Visit Budget Planner to add limits.")

    with mid_right:
        render_section_title(
            "AI Financial Highlights",
            "Key automated observations from your live financial ledger.",
        )
        insights = get_financial_insights(all_transactions, budgets_df, settings)
        for ins in insights[:3]:
            render_insight_card(
                title=ins.title,
                message=ins.message,
                category_tag=ins.category_tag,
                severity=ins.severity,
            )

    # 5. Recent Transactions & Monthly Financial Summary
    bot_left, bot_right = st.columns([1.2, 1])

    with bot_left:
        render_section_title("Recent Transactions", "Latest 8 ledger entries in selected timeframe.")
        recent = df.head(8)[["date", "description", "category", "type", "amount"]].copy()
        recent["date"] = format_date_series(recent["date"], date_format)
        recent["amount"] = recent.apply(
            lambda r: format_currency(
                r["amount"] if r["type"] == "Income" else -r["amount"],
                currency,
                show_sign=True,
            ),
            axis=1,
        )
        recent.columns = ["Date", "Description", "Category", "Type", "Amount"]
        st.dataframe(recent, width="stretch", hide_index=True)

    with bot_right:
        render_section_title("Monthly Financial Summary", "Month-by-month income, spending, and savings.")
        ms = monthly_df.sort_values("month_key", ascending=False).copy()
        ms_display = pd.DataFrame(
            {
                "Month": ms["month_label"],
                "Income": ms["income"].apply(lambda v: format_currency(v, currency)),
                "Expenses": ms["expenses"].apply(lambda v: format_currency(v, currency)),
                "Savings": ms["savings"].apply(lambda v: format_currency(v, currency)),
                "Rate": ms["savings_rate"].apply(lambda v: format_percentage(v, 1)),
            }
        )
        st.dataframe(ms_display, width="stretch", hide_index=True)
