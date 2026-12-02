"""User-isolated Reports & Exports module for FinSight AI."""

from __future__ import annotations

import json
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database.db import fetch_transactions_df, get_all_settings
from utils.auth import get_current_user, get_current_user_id
from utils.calculations import (
    compute_category_breakdown,
    compute_kpis,
    compute_monthly_summary,
)
from utils.helpers import (
    dataframe_to_csv_bytes,
    format_currency,
    format_date_series,
    format_percentage,
)
from utils.styling import (
    CYAN,
    ELECTRIC_BLUE,
    EMERALD,
    ROSE,
    apply_plotly_theme,
    render_kpi_card,
    render_page_header,
    render_section_title,
)


def build_financial_summary_df(
    filtered_df: pd.DataFrame,
    start_date: date,
    end_date: date,
    currency: str,
) -> pd.DataFrame:
    """Build a structured financial summary DataFrame suitable for preview and CSV export."""
    kpis = compute_kpis(filtered_df)
    monthly_df = compute_monthly_summary(filtered_df)
    cat_df = compute_category_breakdown(filtered_df, tx_type="Expense")

    rows: list[dict[str, str | float | int]] = [
        {
            "Section": "Overview",
            "Period / Category": f"{start_date.isoformat()} to {end_date.isoformat()}",
            "Metric": "Total Income",
            "Amount": round(float(kpis["total_income"]), 2),
            "Currency": currency,
            "Share / Rate": "-",
            "Transactions": int(kpis["income_count"]),
        },
        {
            "Section": "Overview",
            "Period / Category": f"{start_date.isoformat()} to {end_date.isoformat()}",
            "Metric": "Total Expenses",
            "Amount": round(float(kpis["total_expenses"]), 2),
            "Currency": currency,
            "Share / Rate": "-",
            "Transactions": int(kpis["expense_count"]),
        },
        {
            "Section": "Overview",
            "Period / Category": f"{start_date.isoformat()} to {end_date.isoformat()}",
            "Metric": "Net Balance",
            "Amount": round(float(kpis["total_savings"]), 2),
            "Currency": currency,
            "Share / Rate": f"{kpis['savings_rate']:.2f}%",
            "Transactions": int(kpis["tx_count"]),
        },
    ]

    for _, m in monthly_df.iterrows():
        rows.append(
            {
                "Section": "Monthly Breakdown",
                "Period / Category": str(m["month_label"]),
                "Metric": "Net Balance (Income - Expenses)",
                "Amount": round(float(m["savings"]), 2),
                "Currency": currency,
                "Share / Rate": f"{float(m['savings_rate']):.2f}%",
                "Transactions": int(m["tx_count"]),
            }
        )
        rows.append(
            {
                "Section": "Monthly Breakdown",
                "Period / Category": str(m["month_label"]),
                "Metric": "Monthly Income",
                "Amount": round(float(m["income"]), 2),
                "Currency": currency,
                "Share / Rate": "-",
                "Transactions": int(m["tx_count"]),
            }
        )
        rows.append(
            {
                "Section": "Monthly Breakdown",
                "Period / Category": str(m["month_label"]),
                "Metric": "Monthly Expenses",
                "Amount": round(float(m["expenses"]), 2),
                "Currency": currency,
                "Share / Rate": "-",
                "Transactions": int(m["tx_count"]),
            }
        )

    for _, c in cat_df.iterrows():
        rows.append(
            {
                "Section": "Expense Category",
                "Period / Category": str(c["category"]),
                "Metric": "Category Spend",
                "Amount": round(float(c["amount"]), 2),
                "Currency": currency,
                "Share / Rate": f"{float(c['share_pct']):.2f}%",
                "Transactions": int(c["tx_count"]),
            }
        )

    return pd.DataFrame(rows)


def build_json_report_bytes(
    filtered_df: pd.DataFrame,
    start_date: date,
    end_date: date,
    currency: str,
    owner_name: str,
) -> bytes:
    """Serialize the authenticated user's report payload to formatted JSON bytes."""
    kpis = compute_kpis(filtered_df)
    monthly_df = compute_monthly_summary(filtered_df)
    cat_df = compute_category_breakdown(filtered_df, tx_type="Expense")

    payload = {
        "report_owner": owner_name,
        "currency": currency,
        "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "overview_kpis": kpis,
        "monthly_summary": monthly_df.to_dict(orient="records"),
        "expense_categories": cat_df.to_dict(orient="records"),
        "transactions": filtered_df.to_dict(orient="records"),
    }
    return json.dumps(payload, indent=2).encode("utf-8")


def render_reports(user_id: int | None = None) -> None:
    """Render the authenticated user's Financial Reports and Export page."""
    uid = user_id or get_current_user_id()
    if not uid:
        st.warning("Please sign in to generate your financial reports.")
        return

    user = get_current_user()
    owner_name = user["name"] if user else f"User #{uid}"
    settings = get_all_settings(uid)
    currency = settings.get("currency", "USD")
    date_format = settings.get("date_format", "%Y-%m-%d")

    render_page_header(
        "Reports & Exports",
        "Generate personal period financial statements and download clean CSV or JSON files.",
        badge="Private Audit-Ready Exports",
    )

    all_df = fetch_transactions_df(uid)
    if all_df.empty:
        st.info(
            "No personal transactions available to report yet. Add records in the **Transactions** "
            "section first to generate downloadable CSV and JSON statements."
        )
        return

    min_date = date.fromisoformat(str(all_df["date"].min())[:10])
    max_date = date.fromisoformat(str(all_df["date"].max())[:10])

    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        start_date = st.date_input("Report Start Date", value=min_date, key="rep_start")
    with c2:
        end_date = st.date_input("Report End Date", value=max_date, key="rep_end")
    with c3:
        tx_type_filter = st.selectbox(
            "Transaction Scope",
            ["All", "Income", "Expense"],
            index=0,
            key="rep_type",
        )

    if start_date > end_date:
        st.error("Report Start Date cannot be later than End Date.")
        return

    filtered_df = fetch_transactions_df(
        uid,
        start_date=start_date,
        end_date=end_date,
        tx_type=tx_type_filter,
    )

    if filtered_df.empty:
        st.warning("No transactions found in the selected date range and scope.")
        return

    kpis = compute_kpis(filtered_df)
    cat_df = compute_category_breakdown(filtered_df, tx_type="Expense")
    summary_export_df = build_financial_summary_df(
        filtered_df, start_date=start_date, end_date=end_date, currency=currency
    )

    # KPI Strip
    r1, r2, r3, r4 = st.columns(4)
    with r1:
        render_kpi_card(
            "Period Income",
            format_currency(kpis["total_income"], currency),
            delta_text=f"{kpis['income_count']} records",
            accent_color=ELECTRIC_BLUE,
        )
    with r2:
        render_kpi_card(
            "Period Expenses",
            format_currency(kpis["total_expenses"], currency),
            delta_text=f"{kpis['expense_count']} records",
            accent_color=ROSE,
        )
    with r3:
        render_kpi_card(
            "Period Net Balance",
            format_currency(kpis["total_savings"], currency),
            delta_text=f"Savings rate: {format_percentage(kpis['savings_rate'], 1)}",
            delta_tone="positive" if kpis["total_savings"] >= 0 else "negative",
            accent_color=EMERALD if kpis["total_savings"] >= 0 else ROSE,
        )
    with r4:
        render_kpi_card(
            "Exportable Rows",
            str(len(filtered_df)),
            delta_text=f"{start_date.isoformat()} → {end_date.isoformat()}",
            accent_color=CYAN,
        )

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    # Download Buttons Row
    render_section_title(
        "Download Financial Reports",
        "All exports are generated strictly from your authenticated account records.",
    )
    dl_col1, dl_col2, dl_col3 = st.columns(3)

    tx_export_df = filtered_df.copy()
    tx_export_df["currency"] = currency
    tx_export_df = tx_export_df[
        ["id", "date", "description", "type", "category", "payment_method", "amount", "currency", "notes"]
    ]

    with dl_col1:
        st.download_button(
            label="Download Transactions CSV",
            data=dataframe_to_csv_bytes(tx_export_df),
            file_name=f"finsight_transactions_{start_date.isoformat()}_to_{end_date.isoformat()}.csv",
            mime="text/csv",
            width="stretch",
        )
    with dl_col2:
        st.download_button(
            label="Download Financial Summary CSV",
            data=dataframe_to_csv_bytes(summary_export_df),
            file_name=f"finsight_summary_{start_date.isoformat()}_to_{end_date.isoformat()}.csv",
            mime="text/csv",
            width="stretch",
        )
    with dl_col3:
        st.download_button(
            label="Download Full Report JSON",
            data=build_json_report_bytes(
                filtered_df, start_date, end_date, currency, owner_name
            ),
            file_name=f"finsight_report_{start_date.isoformat()}_to_{end_date.isoformat()}.json",
            mime="application/json",
            width="stretch",
        )

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

    # Category Spending View + Statement Preview
    left_col, right_col = st.columns([1, 1.1])

    with left_col:
        render_section_title("Category-Wise Spending", "Expense distribution for the selected report period.")
        if cat_df.empty:
            st.info("No expense records in the selected scope.")
        else:
            sorted_cat = cat_df.sort_values("amount", ascending=True)
            fig_rep = go.Figure(
                go.Bar(
                    x=sorted_cat["amount"],
                    y=sorted_cat["category"],
                    orientation="h",
                    marker_color=ELECTRIC_BLUE,
                    text=sorted_cat["share_pct"].apply(lambda p: f"{p:.1f}%"),
                    textposition="outside",
                )
            )
            apply_plotly_theme(fig_rep, title="Expense Share by Category", height=350, show_legend=False)
            st.plotly_chart(fig_rep, width="stretch")

            cat_disp = pd.DataFrame(
                {
                    "Category": cat_df["category"],
                    "Tx": cat_df["tx_count"],
                    "Total": cat_df["amount"].apply(lambda v: format_currency(v, currency)),
                    "Share": cat_df["share_pct"].apply(lambda v: format_percentage(v, 1)),
                }
            )
            st.dataframe(cat_disp, width="stretch", hide_index=True)

    with right_col:
        render_section_title("Report Preview: Financial Summary", "Exact rows included in the Financial Summary CSV.")
        st.dataframe(summary_export_df, width="stretch", hide_index=True)

    render_section_title("Report Preview: Matching Transactions", f"Showing {len(filtered_df)} records.")
    preview_df = filtered_df.copy()
    preview_df["date"] = format_date_series(preview_df["date"], date_format)
    preview_df["amount"] = preview_df["amount"].apply(lambda v: format_currency(v, currency))
    preview_df = preview_df[["id", "date", "description", "type", "category", "payment_method", "amount"]]
    preview_df.columns = ["ID", "Date", "Description", "Type", "Category", "Payment Method", "Amount"]
    st.dataframe(preview_df, width="stretch", hide_index=True)
