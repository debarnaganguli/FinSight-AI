"""Transaction Management module for FinSight AI.

Provides full CRUD (Add, View, Search, Filter, Edit, Delete) backed by SQLite
with input validation and responsive fintech ledger layout.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from database.db import (
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
    PAYMENT_METHODS,
    add_transaction,
    delete_transaction,
    fetch_transactions_df,
    get_all_settings,
    get_transaction_by_id,
    update_transaction,
)
from utils.calculations import compute_kpis
from utils.helpers import format_currency, format_date_series, safe_unique_sorted
from utils.styling import (
    CYAN,
    ELECTRIC_BLUE,
    EMERALD,
    ROSE,
    render_kpi_card,
    render_page_header,
    render_section_title,
)


def _category_options_for_type(tx_type: str, current_value: str | None = None) -> list[str]:
    """Return ordered category list for Income or Expense, preserving custom values."""
    base = list(INCOME_CATEGORIES if tx_type == "Income" else EXPENSE_CATEGORIES)
    if current_value and current_value not in base:
        base.insert(0, current_value)
    return base


def render_transactions() -> None:
    """Render the Transaction Management workspace."""
    settings = get_all_settings()
    currency = settings.get("currency", "USD")
    date_format = settings.get("date_format", "%Y-%m-%d")

    render_page_header(
        "Transaction Management",
        "Record inflows and outflows, filter your ledger, and update or remove entries.",
        badge="SQLite Persistent Ledger",
    )

    all_df = fetch_transactions_df()

    tab_ledger, tab_add, tab_manage = st.tabs(
        ["Ledger & Search", "Add Transaction", "Edit / Delete Transaction"]
    )

    # ------------------------------------------------------------------
    # TAB 1: LEDGER, SEARCH & FILTERS
    # ------------------------------------------------------------------
    with tab_ledger:
        render_section_title("Filter & Search Transactions", "Combine search keywords with date, type, and category filters.")

        if all_df.empty:
            min_date = date.today() - timedelta(days=90)
            max_date = date.today()
        else:
            min_date = date.fromisoformat(str(all_df["date"].min())[:10])
            max_date = date.fromisoformat(str(all_df["date"].max())[:10])

        f1, f2, f3, f4, f5 = st.columns([1.6, 1, 1, 1.1, 1.2])
        with f1:
            search_query = st.text_input(
                "Search",
                placeholder="Description, category, notes, payment...",
                key="tx_search_query",
            )
        with f2:
            start_date = st.date_input("From Date", value=min_date, key="tx_filter_start")
        with f3:
            end_date = st.date_input("To Date", value=max_date, key="tx_filter_end")
        with f4:
            filter_type = st.selectbox(
                "Type", ["All", "Income", "Expense"], key="tx_filter_type"
            )
        with f5:
            existing_cats = safe_unique_sorted(
                all_df["category"].tolist() if not all_df.empty else []
            )
            available_cats = ["All"] + (
                existing_cats if existing_cats else EXPENSE_CATEGORIES + INCOME_CATEGORIES
            )
            filter_category = st.selectbox(
                "Category", available_cats, key="tx_filter_cat"
            )

        if start_date > end_date:
            st.error("Start date cannot be later than end date.")
            filtered_df = pd.DataFrame(columns=all_df.columns)
        else:
            filtered_df = fetch_transactions_df(
                start_date=start_date,
                end_date=end_date,
                tx_type=filter_type,
                category=filter_category,
                search_query=search_query,
            )

        filtered_kpis = compute_kpis(filtered_df)
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card(
                "Matching Records",
                str(filtered_kpis["tx_count"]),
                accent_color=CYAN,
            )
        with k2:
            render_kpi_card(
                "Filtered Income",
                format_currency(filtered_kpis["total_income"], currency),
                accent_color=ELECTRIC_BLUE,
            )
        with k3:
            render_kpi_card(
                "Filtered Expenses",
                format_currency(filtered_kpis["total_expenses"], currency),
                accent_color=ROSE,
            )
        with k4:
            net_val = filtered_kpis["total_savings"]
            render_kpi_card(
                "Net Cash Flow",
                format_currency(net_val, currency),
                accent_color=EMERALD if net_val >= 0 else ROSE,
            )

        st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

        if filtered_df.empty:
            st.info("No transactions match your current filters.")
        else:
            display_df = filtered_df.copy()
            display_df["date"] = format_date_series(display_df["date"], date_format)
            display_df["amount_fmt"] = display_df.apply(
                lambda r: format_currency(
                    r["amount"] if r["type"] == "Income" else -r["amount"],
                    currency,
                    show_sign=True,
                ),
                axis=1,
            )
            table_df = display_df[
                [
                    "id",
                    "date",
                    "description",
                    "type",
                    "category",
                    "payment_method",
                    "amount_fmt",
                    "notes",
                ]
            ].rename(
                columns={
                    "id": "ID",
                    "date": "Date",
                    "description": "Description",
                    "type": "Type",
                    "category": "Category",
                    "payment_method": "Payment Method",
                    "amount_fmt": "Amount",
                    "notes": "Notes",
                }
            )
            st.dataframe(table_df, width="stretch", hide_index=True)

    # ------------------------------------------------------------------
    # TAB 2: ADD NEW TRANSACTION
    # ------------------------------------------------------------------
    with tab_add:
        render_section_title(
            "Record New Transaction",
            "All fields are validated before saving directly to SQLite.",
        )

        # Keep Type outside st.form so Category dropdown updates dynamically
        add_type = st.radio(
            "Transaction Type",
            ["Expense", "Income"],
            horizontal=True,
            key="add_tx_type_radio",
        )
        cat_choices = _category_options_for_type(add_type)

        with st.form("add_transaction_form", clear_on_submit=True):
            c_left, c_right = st.columns(2)
            with c_left:
                add_date = st.date_input("Date", value=date.today())
                add_desc = st.text_input(
                    "Description",
                    placeholder="e.g., Whole Foods Market or Monthly Payroll",
                    max_chars=160,
                )
                add_amount = st.number_input(
                    f"Amount ({currency})",
                    min_value=0.01,
                    step=10.0,
                    value=50.00,
                    format="%.2f",
                )
            with c_right:
                add_category = st.selectbox("Category", cat_choices)
                add_method = st.selectbox("Payment Method", PAYMENT_METHODS)
                add_notes = st.text_area(
                    "Optional Notes",
                    placeholder="Add context, merchant details, or tags...",
                    height=95,
                    max_chars=500,
                )

            submitted = st.form_submit_button("Save Transaction", type="primary")
            if submitted:
                try:
                    new_id = add_transaction(
                        tx_date=add_date,
                        description=add_desc,
                        amount=add_amount,
                        tx_type=add_type,
                        category=add_category,
                        payment_method=add_method,
                        notes=add_notes,
                    )
                    st.success(f"Transaction #{new_id} saved successfully.")
                    st.rerun()
                except ValueError as exc:
                    st.error(f"Validation error: {exc}")
                except Exception as exc:
                    st.error(f"Could not save transaction: {exc}")

    # ------------------------------------------------------------------
    # TAB 3: EDIT OR DELETE EXISTING TRANSACTION
    # ------------------------------------------------------------------
    with tab_manage:
        render_section_title(
            "Edit or Delete Transaction",
            "Select a transaction by ID to modify its details or remove it permanently.",
        )

        if all_df.empty:
            st.info("No transactions available to edit or delete.")
            return

        option_map = {
            int(row["id"]): (
                f"#{int(row['id'])} | {row['date']} | {row['type']} | "
                f"{row['description']} ({format_currency(row['amount'], currency)})"
            )
            for _, row in all_df.iterrows()
        }
        selected_id = st.selectbox(
            "Select Transaction",
            options=list(option_map.keys()),
            format_func=lambda tid: option_map[tid],
            key="manage_tx_selector",
        )

        record = get_transaction_by_id(selected_id)
        if not record:
            st.warning("Selected transaction could not be loaded.")
            return

        edit_type = st.radio(
            "Type",
            ["Expense", "Income"],
            index=0 if record["type"] == "Expense" else 1,
            horizontal=True,
            key=f"edit_type_{selected_id}",
        )
        edit_categories = _category_options_for_type(edit_type, record["category"])
        cat_idx = (
            edit_categories.index(record["category"])
            if record["category"] in edit_categories
            else 0
        )
        methods = list(PAYMENT_METHODS)
        if record["payment_method"] not in methods:
            methods.insert(0, record["payment_method"])
        method_idx = methods.index(record["payment_method"])

        with st.form(f"edit_tx_form_{selected_id}"):
            ec1, ec2 = st.columns(2)
            with ec1:
                edit_date = st.date_input(
                    "Date",
                    value=date.fromisoformat(str(record["date"])[:10]),
                )
                edit_desc = st.text_input(
                    "Description",
                    value=str(record["description"]),
                    max_chars=160,
                )
                edit_amount = st.number_input(
                    f"Amount ({currency})",
                    min_value=0.01,
                    step=10.0,
                    value=float(record["amount"]),
                    format="%.2f",
                )
            with ec2:
                edit_category = st.selectbox("Category", edit_categories, index=cat_idx)
                edit_method = st.selectbox("Payment Method", methods, index=method_idx)
                edit_notes = st.text_area(
                    "Notes",
                    value=str(record["notes"] or ""),
                    height=95,
                    max_chars=500,
                )

            save_btn = st.form_submit_button("Update Transaction", type="primary")
            if save_btn:
                try:
                    updated = update_transaction(
                        transaction_id=selected_id,
                        tx_date=edit_date,
                        description=edit_desc,
                        amount=edit_amount,
                        tx_type=edit_type,
                        category=edit_category,
                        payment_method=edit_method,
                        notes=edit_notes,
                    )
                    if updated:
                        st.success(f"Transaction #{selected_id} updated.")
                        st.rerun()
                    else:
                        st.error("Transaction was not found for update.")
                except ValueError as exc:
                    st.error(f"Validation error: {exc}")
                except Exception as exc:
                    st.error(f"Could not update transaction: {exc}")

        with st.expander("Danger Zone: Delete Selected Transaction"):
            st.warning(
                f"Deleting transaction **#{selected_id} ({record['description']})** cannot be undone."
            )
            confirm_del = st.checkbox(
                f"Confirm permanent deletion of transaction #{selected_id}",
                key=f"confirm_del_{selected_id}",
            )
            if st.button(
                "Delete Transaction",
                type="secondary",
                disabled=not confirm_del,
                key=f"del_btn_{selected_id}",
            ):
                if delete_transaction(selected_id):
                    st.success(f"Transaction #{selected_id} deleted.")
                    st.rerun()
                else:
                    st.error("Failed to delete transaction.")
