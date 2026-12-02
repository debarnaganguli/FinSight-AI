"""User-isolated Settings, Profile, Security, and Diagnostics module for FinSight AI."""

from __future__ import annotations

from datetime import date

import streamlit as st

from database.db import (
    change_user_password,
    get_all_settings,
    get_database_info,
    get_user_by_id,
    set_setting,
    update_user_profile,
)
from utils.auth import get_current_user_id, logout_user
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


def render_settings(user_id: int | None = None) -> None:
    """Render the authenticated user's Profile, Preferences, Account Security, and Storage page."""
    uid = user_id or get_current_user_id()
    if not uid:
        st.warning("Please sign in to manage your settings.")
        return

    user_profile = get_user_by_id(uid)
    settings = get_all_settings(uid)
    db_info = get_database_info(uid)

    current_currency = settings.get("currency", "USD")
    current_date_fmt = settings.get("date_format", "%Y-%m-%d")
    current_budget = float(settings.get("monthly_budget", "0.00") or 0.0)
    current_threshold = int(float(settings.get("budget_alert_threshold", "85") or 85))

    render_page_header(
        "Settings & Account Preferences",
        "Manage your profile, currency preference, password security, session, and storage status.",
        badge=db_info["backend_label"],
    )

    col_prefs, col_account = st.columns([1.2, 1])

    with col_prefs:
        render_section_title(
            "Profile Information",
            "Update your display name across your personal workspace.",
        )
        profile_name = user_profile["name"] if user_profile else ""
        profile_email = user_profile["email"] if user_profile else ""
        joined_date = (
            str(user_profile["created_at"])[:10] if user_profile and user_profile.get("created_at") else "-"
        )

        with st.form("profile_update_form"):
            new_name = st.text_input("Full Name", value=profile_name, max_chars=80)
            st.text_input("Email Address (Account ID)", value=profile_email, disabled=True)
            st.caption(f"Account Member Since: `{joined_date}`")
            if st.form_submit_button("Update Profile", type="primary"):
                try:
                    update_user_profile(uid, new_name)
                    if "auth_user" in st.session_state and isinstance(st.session_state["auth_user"], dict):
                        st.session_state["auth_user"]["name"] = " ".join(new_name.strip().split())
                    st.success("Profile updated successfully.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
        render_section_title(
            "Currency & Display Preferences",
            "Applied consistently across your dashboard, analytics, budgets, and reports.",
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
                min_value=0.0,
                step=100.0,
                value=max(current_budget, 0.0),
                format="%.2f",
            )
            selected_threshold = st.slider(
                "Budget Warning Alert Threshold (%)",
                min_value=50,
                max_value=100,
                value=min(max(current_threshold, 50), 100),
            )

            if st.form_submit_button("Save Preferences", type="primary"):
                set_setting(uid, "currency", selected_currency)
                set_setting(uid, "date_format", selected_date_fmt)
                set_setting(uid, "monthly_budget", f"{selected_budget:.2f}")
                set_setting(uid, "budget_alert_threshold", str(selected_threshold))
                st.success("Preferences saved to your account.")
                st.rerun()

        st.markdown(
            f"<div class='fs-card' style='margin-top:0.75rem;'>"
            f"<strong>Live Preview:</strong> Sample amount renders as "
            f"<code>{format_currency(12540.75, current_currency)}</code> &bull; "
            f"Today renders as <code>{date.today().strftime(current_date_fmt)}</code>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with col_account:
        render_section_title("Account Security & Session", "Update your password or sign out securely.")
        with st.form("change_password_form", clear_on_submit=True):
            cur_pw = st.text_input("Current Password", type="password")
            new_pw = st.text_input(
                "New Password",
                type="password",
                placeholder="Min 8 chars, letters & numbers",
            )
            conf_pw = st.text_input("Confirm New Password", type="password")
            if st.form_submit_button("Update Password"):
                try:
                    change_user_password(uid, cur_pw, new_pw, conf_pw)
                    st.success("Password updated successfully.")
                except ValueError as exc:
                    st.error(str(exc))

        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        if st.button("Sign Out of FinSight AI", type="secondary", width="stretch", key="settings_logout_btn"):
            logout_user()
            st.rerun()

        st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)
        render_section_title("Your Account Storage Telemetry", "Scoped strictly to your user ID.")
        d1, d2 = st.columns(2)
        with d1:
            render_kpi_card(
                "Your Transactions",
                str(db_info["transaction_count"]),
                accent_color=ELECTRIC_BLUE,
            )
        with d2:
            render_kpi_card(
                "Your Budgets",
                str(db_info["budget_count"]),
                accent_color=VIOLET,
            )

        st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

        d3, d4 = st.columns(2)
        with d3:
            render_kpi_card(
                "Backend Mode",
                "PostgreSQL" if db_info["is_production"] else "SQLite Dev",
                delta_text="Persistent Cloud" if db_info["is_production"] else "Local Dev Mode",
                delta_tone="positive" if db_info["is_production"] else "warning",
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

        if not db_info["is_production"]:
            st.warning(
                "Running in **Local SQLite Development Mode**. Do not rely on local ephemeral SQLite "
                "for public multi-user production hosting on Streamlit Community Cloud; configure "
                "`DATABASE_URL` with **Supabase PostgreSQL** in Streamlit Secrets."
            )
