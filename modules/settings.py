"""Settings & Workspace Configuration module for FinSight AI."""

from __future__ import annotations

from datetime import date

import streamlit as st

from database.db import (
    get_all_settings,
    get_database_info,
    reset_to_sample_data,
    set_setting,
)
from utils.helpers import CURRENCY_MAP, DATE_FORMAT_OPTIONS, format_currency
from utils.styling import (
    CYAN,
    ELECTRIC_BLUE,
    EMERALD,
    VIOLET,
    render_kpi_card,
    render_page_header,
    render_section_title,
)


def render_settings() -> None:
    """Render the Application Settings and Database Diagnostics page."""
    settings = get_all_settings()
    db_info = get_database_info()

    current_currency = settings.get("currency", "USD")
    current_date_fmt = settings.get("date_format", "%Y-%m-%d")
    current_budget = float(settings.get("monthly_budget", "4200.00") or 4200.00)
    current_threshold = int(float(settings.get("budget_alert_threshold", "85") or 85))

    render_page_header(
        "Settings & System Preferences",
        "Configure display currency, date formatting, budget alerts, and inspect SQLite health.",
        badge="Persistent Configuration",
    )

    col_prefs, col_info = st.columns([1.25, 1])

    with col_prefs:
        render_section_title(
            "Display & Budget Preferences",
            "Changes save to SQLite and apply immediately across every page.",
        )

        currency_codes = list(CURRENCY_MAP.keys())
        cur_idx = currency_codes.index(current_currency) if current_currency in currency_codes else 0

        fmt_codes = list(DATE_FORMAT_OPTIONS.keys())
        fmt_idx = fmt_codes.index(current_date_fmt) if current_date_fmt in fmt_codes else 0

        with st.form("settings_preferences_form"):
            selected_currency = st.selectbox(
                "Display Currency",
                options=currency_codes,
                index=cur_idx,
                format_func=lambda c: f"{CURRENCY_MAP[c]['symbol']} — {CURRENCY_MAP[c]['name']}",
            )
            selected_date_fmt = st.selectbox(
                "Preferred Date Format",
                options=fmt_codes,
                index=fmt_idx,
                format_func=lambda f: DATE_FORMAT_OPTIONS[f],
            )
            selected_budget = st.number_input(
                f"Default Monthly Overall Budget ({selected_currency})",
                min_value=1.0,
                step=100.0,
                value=max(current_budget, 1.0),
                format="%.2f",
            )
            selected_threshold = st.slider(
                "Budget Warning Alert Threshold (%)",
                min_value=50,
                max_value=100,
                value=min(max(current_threshold, 50), 100),
                help="Categories reaching this percentage of their monthly limit are flagged as Near Limit.",
            )

            if st.form_submit_button("Save Preferences", type="primary"):
                set_setting("currency", selected_currency)
                set_setting("date_format", selected_date_fmt)
                set_setting("monthly_budget", f"{selected_budget:.2f}")
                set_setting("budget_alert_threshold", str(selected_threshold))
                st.success("Application preferences saved successfully.")
                st.rerun()

        st.markdown(
            f"<div class='fs-card' style='margin-top:0.75rem;'>"
            f"<strong>Live Preview:</strong> Sample amount renders as "
            f"<code>{format_currency(12540.75, current_currency)}</code> &bull; "
            f"Today renders as <code>{date.today().strftime(current_date_fmt)}</code>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with col_info:
        render_section_title("Application Information", "Platform architecture and runtime stack.")
        st.markdown(
            """
            <div class="fs-card">
                <div style="font-weight:700;font-size:1.05rem;margin-bottom:0.4rem;">
                    FinSight AI — Intelligent Financial Analytics
                </div>
                <div style="color:#94A3B8;font-size:0.86rem;line-height:1.6;">
                    <strong>Release:</strong> v1.0.0 Commercial SaaS Edition<br>
                    <strong>Stack:</strong> Python &bull; Streamlit &bull; Pandas &bull; NumPy &bull; Plotly &bull; SQLite<br>
                    <strong>Insight Engine:</strong> Rule-Based Statistical Intelligence (LLM-ready interface)<br>
                    <strong>Storage Mode:</strong> Local persistent SQLite with parameterized queries
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        render_section_title("Database Diagnostics", "Live SQLite storage telemetry.")
        d1, d2 = st.columns(2)
        with d1:
            render_kpi_card(
                "Transactions",
                str(db_info["transaction_count"]),
                accent_color=ELECTRIC_BLUE,
            )
        with d2:
            render_kpi_card(
                "Budgets",
                str(db_info["budget_count"]),
                accent_color=VIOLET,
            )

        st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

        d3, d4 = st.columns(2)
        with d3:
            render_kpi_card(
                "Database Size",
                f"{db_info['size_kb']} KB",
                accent_color=CYAN,
            )
        with d4:
            date_span = (
                f"{db_info['earliest_transaction']} → {db_info['latest_transaction']}"
                if db_info["earliest_transaction"]
                else "Empty"
            )
            render_kpi_card(
                "Active Date Span",
                date_span if len(date_span) <= 23 else f"{db_info['earliest_transaction']}",
                delta_text=f"To {db_info['latest_transaction']}" if db_info["latest_transaction"] else "",
                accent_color=EMERALD,
            )

        st.caption(f"SQLite File Location: `{db_info['db_path']}`")

        with st.expander("Demo Data Maintenance"):
            st.warning(
                "Restoring sample data replaces all current transactions and category budgets with the default 6-month demonstration dataset."
            )
            confirm_reset = st.checkbox(
                "I understand this will overwrite my current transactions and budgets.",
                key="confirm_demo_reset",
            )
            if st.button("Restore Default Sample Data", disabled=not confirm_reset):
                reset_to_sample_data()
                st.success("Default sample dataset restored.")
                st.rerun()
