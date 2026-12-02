"""User-isolated Budget Planner module for FinSight AI."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.db import (
    EXPENSE_CATEGORIES,
    delete_budget,
    fetch_budgets_df,
    fetch_transactions_df,
    get_all_settings,
    set_setting,
    update_budget_by_id,
    upsert_budget,
)
from utils.auth import get_current_user_id
from utils.calculations import compute_budget_status
from utils.helpers import format_currency, format_percentage, safe_unique_sorted
from utils.styling import (
    CYAN,
    ELECTRIC_BLUE,
    EMERALD,
    ROSE,
    VIOLET,
    apply_plotly_theme,
    render_budget_progress_row,
    render_kpi_card,
    render_page_header,
    render_section_title,
)


def render_budget(user_id: int | None = None) -> None:
    """Render the authenticated user's Budget Planner workspace."""
    uid = user_id or get_current_user_id()
    if not uid:
        st.warning("Please sign in to manage your personal budgets.")
        return

    settings = get_all_settings(uid)
    currency = settings.get("currency", "USD")
    overall_budget = float(settings.get("monthly_budget", "0") or 0)
    alert_threshold = float(settings.get("budget_alert_threshold", "85") or 85)

    transactions_df = fetch_transactions_df(uid)
    budgets_df = fetch_budgets_df(uid)

    render_page_header(
        "Budget Planner",
        "Set your personal monthly spending caps, track category utilization, and catch overspending early.",
        badge=f"Alert Threshold: {alert_threshold:.0f}%",
    )

    # Month selector based on user's available data + current month
    current_month = date.today().strftime("%Y-%m")
    available_months = {current_month}
    if not transactions_df.empty:
        available_months.update(transactions_df["date"].astype(str).str.slice(0, 7).tolist())
    month_options = sorted(available_months, reverse=True)

    col_m, col_info = st.columns([1.2, 3])
    with col_m:
        selected_month = st.selectbox("Tracking Month", month_options, index=0)
    with col_info:
        st.markdown(
            f"<div style='padding-top:1.75rem;color:#94A3B8;font-size:0.9rem;'>"
            f"Comparing your personal expenses in <strong style='color:#F8FAFC;'>{selected_month}</strong> "
            f"against your planned limits.</div>",
            unsafe_allow_html=True,
        )

    status = compute_budget_status(
        transactions_df,
        budgets_df,
        overall_monthly_budget=overall_budget,
        target_month=selected_month,
        alert_threshold=alert_threshold,
    )
    ov = status["overall"]
    cats_df = status["categories"]
    unbudgeted_df = status["unbudgeted"]

    # Top KPI summary
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Overall Monthly Budget",
            format_currency(ov["budget_limit"], currency) if ov["budget_limit"] > 0 else "Not Set",
            delta_text=f"Category sum: {format_currency(status['total_allocated_categories'], currency)}",
            delta_tone="neutral",
            accent_color=ELECTRIC_BLUE,
        )
    with k2:
        render_kpi_card(
            "Actual Spent",
            format_currency(ov["actual_spent"], currency),
            delta_text=f"{ov['utilization_pct']:.1f}% utilized" if ov["budget_limit"] > 0 else "No overall cap set",
            delta_tone="negative" if ov["status"] == "Exceeded" else ("warning" if ov["status"] == "Near Limit" else "neutral"),
            accent_color=VIOLET,
        )
    with k3:
        rem = ov["remaining"]
        render_kpi_card(
            "Remaining Budget",
            format_currency(rem, currency) if ov["budget_limit"] > 0 else format_currency(0.0, currency),
            delta_text="Set budget cap" if ov["budget_limit"] <= 0 else ("Under limit" if rem >= 0 else "Over budget"),
            delta_tone="neutral" if ov["budget_limit"] <= 0 else ("positive" if rem >= 0 else "negative"),
            accent_color=EMERALD if rem >= 0 else ROSE,
        )
    with k4:
        exceeded_count = int(cats_df["is_exceeded"].sum()) if not cats_df.empty else 0
        render_kpi_card(
            "Exceeded Categories",
            str(exceeded_count),
            delta_text=f"Overall: {ov['status']}",
            delta_tone="negative" if exceeded_count > 0 else "positive",
            accent_color=ROSE if exceeded_count > 0 else CYAN,
        )

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    # Notifications for approaching or exceeding limits
    if ov["status"] == "Exceeded":
        st.error(
            f"Overall Budget Exceeded for {selected_month}: spent "
            f"{format_currency(ov['actual_spent'], currency)} vs. "
            f"{format_currency(ov['budget_limit'], currency)} limit."
        )
    elif ov["status"] == "Near Limit":
        st.warning(
            f"Approaching Overall Budget Limit for {selected_month}: "
            f"{ov['utilization_pct']:.1f}% utilized ({format_currency(ov['remaining'], currency)} remaining)."
        )

    if not cats_df.empty:
        over_rows = cats_df[cats_df["status"] == "Exceeded"]
        near_rows = cats_df[cats_df["status"] == "Near Limit"]
        if not over_rows.empty:
            over_list = ", ".join(
                f"**{r['category']}** (+{format_currency(abs(r['remaining']), currency)})"
                for _, r in over_rows.iterrows()
            )
            st.error(f"Category Budget Alert ({selected_month}): Exceeded limits in {over_list}.")
        if not near_rows.empty:
            near_list = ", ".join(
                f"**{r['category']}** ({r['utilization_pct']:.1f}%)"
                for _, r in near_rows.iterrows()
            )
            st.warning(f"Approaching Category Limits ({selected_month}): {near_list}.")

    tab_overview, tab_manage = st.tabs(
        ["Utilization & Visuals", "Manage Monthly & Category Budgets"]
    )

    # ------------------------------------------------------------------
    # TAB 1: UTILIZATION & CHARTS
    # ------------------------------------------------------------------
    with tab_overview:
        render_section_title(
            "Overall Budget Progress",
            f"Total spending across all categories in {selected_month}.",
        )
        if ov["budget_limit"] > 0:
            render_budget_progress_row(
                "Overall Monthly Budget",
                format_currency(ov["actual_spent"], currency),
                format_currency(ov["budget_limit"], currency),
                format_currency(ov["remaining"], currency),
                ov["utilization_pct"],
                ov["status"],
            )
        else:
            st.info(
                "No overall monthly budget set yet. Open the **Manage Monthly & Category Budgets** tab to configure your spending cap."
            )

        if cats_df.empty:
            st.info(
                "No category budgets created yet. Use the **Manage Monthly & Category Budgets** tab to set category-wise spending limits."
            )
        else:
            col_bars, col_chart = st.columns([1.15, 1])

            with col_bars:
                render_section_title(
                    "Category Budget Utilization",
                    "Categories sorted from highest to lowest utilization.",
                )
                for _, row in cats_df.iterrows():
                    render_budget_progress_row(
                        str(row["category"]),
                        format_currency(row["actual_spent"], currency),
                        format_currency(row["budget_limit"], currency),
                        format_currency(row["remaining"], currency),
                        float(row["utilization_pct"]),
                        str(row["status"]),
                    )

            with col_chart:
                fig_b = go.Figure()
                fig_b.add_trace(
                    go.Bar(
                        x=cats_df["category"],
                        y=cats_df["budget_limit"],
                        name="Planned Budget",
                        marker_color=ELECTRIC_BLUE,
                    )
                )
                fig_b.add_trace(
                    go.Bar(
                        x=cats_df["category"],
                        y=cats_df["actual_spent"],
                        name="Actual Spent",
                        marker_color=[
                            ROSE if exc else CYAN for exc in cats_df["is_exceeded"]
                        ],
                    )
                )
                fig_b.update_layout(barmode="group", xaxis_tickangle=-28)
                apply_plotly_theme(fig_b, title="Planned vs. Actual by Category", height=420)
                st.plotly_chart(fig_b, width="stretch")

                summary_tbl = pd.DataFrame(
                    {
                        "Category": cats_df["category"],
                        "Planned": cats_df["budget_limit"].apply(lambda v: format_currency(v, currency)),
                        "Actual": cats_df["actual_spent"].apply(lambda v: format_currency(v, currency)),
                        "Remaining": cats_df["remaining"].apply(lambda v: format_currency(v, currency)),
                        "Used %": cats_df["utilization_pct"].apply(lambda v: format_percentage(v, 1)),
                        "Status": cats_df["status"],
                    }
                )
                st.dataframe(summary_tbl, width="stretch", hide_index=True)

        if not unbudgeted_df.empty:
            with st.expander(
                f"Unbudgeted Spending in {selected_month} ({len(unbudgeted_df)} categories)"
            ):
                ub_disp = pd.DataFrame(
                    {
                        "Category": unbudgeted_df["category"],
                        "Actual Spent (No Limit Set)": unbudgeted_df["actual_spent"].apply(
                            lambda v: format_currency(v, currency)
                        ),
                    }
                )
                st.dataframe(ub_disp, width="stretch", hide_index=True)

    # ------------------------------------------------------------------
    # TAB 2: ADD / EDIT / DELETE BUDGETS
    # ------------------------------------------------------------------
    with tab_manage:
        m_left, m_right = st.columns(2)

        with m_left:
            render_section_title(
                "Overall Monthly Budget",
                "Controls your personal total monthly spending cap.",
            )
            with st.form("overall_budget_form"):
                new_overall = st.number_input(
                    f"Monthly Overall Budget ({currency})",
                    min_value=0.0,
                    step=100.0,
                    value=max(overall_budget, 0.0),
                    format="%.2f",
                    help="Set to 0.00 to disable the overall cap.",
                )
                if st.form_submit_button("Save Overall Budget", type="primary"):
                    set_setting(uid, "monthly_budget", f"{new_overall:.2f}")
                    if new_overall > 0:
                        st.success(f"Overall monthly budget updated to {format_currency(new_overall, currency)}.")
                    else:
                        st.info("Overall monthly budget cap cleared.")
                    st.rerun()

            st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
            render_section_title(
                "Add or Update Category Budget",
                "Create a new category limit or overwrite an existing category's target.",
            )
            tx_expense_cats = (
                transactions_df.loc[transactions_df["type"] == "Expense", "category"].tolist()
                if not transactions_df.empty
                else []
            )
            cat_options = safe_unique_sorted(EXPENSE_CATEGORIES + tx_expense_cats)
            with st.form("add_category_budget_form"):
                new_cat = st.selectbox("Expense Category", cat_options)
                new_limit = st.number_input(
                    f"Monthly Limit ({currency})",
                    min_value=1.0,
                    step=25.0,
                    value=300.00,
                    format="%.2f",
                )
                if st.form_submit_button("Save Category Budget", type="primary"):
                    try:
                        upsert_budget(uid, new_cat, new_limit)
                        st.success(
                            f"Budget for {new_cat} set to {format_currency(new_limit, currency)}."
                        )
                        st.rerun()
                    except ValueError as exc:
                        st.error(f"Validation error: {exc}")

        with m_right:
            render_section_title(
                "Edit or Delete Existing Category Budgets",
                "Modify or remove an existing personal category limit.",
            )
            if budgets_df.empty:
                st.info("No category budgets configured yet.")
            else:
                budget_map = {
                    int(r["id"]): f"{r['category']} ({format_currency(r['monthly_limit'], currency)})"
                    for _, r in budgets_df.iterrows()
                }
                selected_bid = st.selectbox(
                    "Select Category Budget",
                    options=list(budget_map.keys()),
                    format_func=lambda bid: budget_map[bid],
                    key="edit_budget_select",
                )
                current_row = budgets_df[budgets_df["id"] == selected_bid].iloc[0]

                with st.form(f"edit_budget_form_{selected_bid}"):
                    edit_cat_options = safe_unique_sorted(
                        EXPENSE_CATEGORIES + [str(current_row["category"])]
                    )
                    cat_idx = edit_cat_options.index(str(current_row["category"]))
                    edited_cat = st.selectbox("Category", edit_cat_options, index=cat_idx)
                    edited_limit = st.number_input(
                        f"Monthly Limit ({currency})",
                        min_value=1.0,
                        step=25.0,
                        value=float(current_row["monthly_limit"]),
                        format="%.2f",
                    )
                    if st.form_submit_button("Update Category Budget", type="primary"):
                        try:
                            update_budget_by_id(uid, selected_bid, edited_cat, edited_limit)
                            st.success(
                                f"Updated {edited_cat} budget to {format_currency(edited_limit, currency)}."
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Could not update budget: {exc}")

                with st.expander("Delete Selected Category Budget"):
                    confirm_b_del = st.checkbox(
                        f"Confirm deletion of '{current_row['category']}' budget",
                        key=f"confirm_b_del_{selected_bid}",
                    )
                    if st.button(
                        "Delete Budget",
                        disabled=not confirm_b_del,
                        key=f"del_b_btn_{selected_bid}",
                    ):
                        if delete_budget(uid, selected_bid):
                            st.success(f"Deleted budget for {current_row['category']}.")
                            st.rerun()
                        else:
                            st.error("Failed to delete budget.")
