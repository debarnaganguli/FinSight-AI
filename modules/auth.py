"""Authentication portal (Sign In & Create Account) for FinSight AI."""

from __future__ import annotations

import streamlit as st

from database.db import authenticate_user, get_backend_status, register_user
from utils.auth import (
    is_login_locked,
    record_failed_login,
    set_authenticated_user,
    validate_registration_inputs,
)
from utils.helpers import CURRENCY_MAP
from utils.styling import render_page_header, render_section_title


def render_auth_page() -> None:
    """Render the FinSight AI Login and Registration interface."""
    backend = get_backend_status()

    render_page_header(
        "FinSight AI — Intelligent Financial Analytics",
        "Sign in or create a private account to manage your personal finances, budgets, and AI insights.",
        badge=backend["label"],
    )

    if not backend["is_production"]:
        st.info(
            "**Safe Development Mode (Local SQLite):** External database credentials "
            "(`DATABASE_URL`) are not currently configured. Local SQLite is active for "
            "development and single-instance testing. For public multi-user deployment on "
            "Streamlit Community Cloud, configure **Supabase PostgreSQL** in Streamlit Secrets "
            "(see `README.md`)."
        )

    col_left, col_center, col_right = st.columns([0.55, 1.35, 0.55])

    with col_center:
        tab_login, tab_register = st.tabs(["Sign In", "Create Account"])

        with tab_login:
            render_section_title(
                "Sign In to Your Workspace",
                "Your transactions, budgets, and reports are isolated to your account.",
            )
            locked, wait_secs = is_login_locked()
            if locked:
                st.error(
                    f"Too many failed sign-in attempts. Please wait {wait_secs} seconds before trying again."
                )

            with st.form("login_form"):
                login_email = st.text_input(
                    "Email Address",
                    placeholder="you@example.com",
                    key="login_email_input",
                )
                login_password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                    key="login_password_input",
                )
                submit_login = st.form_submit_button(
                    "Sign In", type="primary", width="stretch", disabled=locked
                )

                if submit_login:
                    user = authenticate_user(login_email, login_password)
                    if user is None:
                        attempts = record_failed_login()
                        remaining = max(0, 5 - attempts)
                        if remaining > 0:
                            st.error(
                                f"Invalid email or password. ({remaining} attempt(s) remaining before cooldown.)"
                            )
                        else:
                            st.error(
                                "Invalid email or password. Account sign-in temporarily paused for 60 seconds."
                            )
                    else:
                        set_authenticated_user(user)
                        st.success(f"Welcome back, {user['name']}!")
                        st.rerun()

        with tab_register:
            render_section_title(
                "Create Your FinSight AI Account",
                "Every new account starts with a clean, empty personal financial ledger.",
            )
            currency_codes = list(CURRENCY_MAP.keys())

            with st.form("register_form"):
                reg_name = st.text_input(
                    "Full Name",
                    placeholder="Alex Morgan",
                    max_chars=80,
                    key="reg_name_input",
                )
                reg_email = st.text_input(
                    "Email Address",
                    placeholder="alex@example.com",
                    max_chars=254,
                    key="reg_email_input",
                )
                reg_currency = st.selectbox(
                    "Preferred Currency",
                    options=currency_codes,
                    index=0,
                    format_func=lambda c: f"{CURRENCY_MAP[c]['symbol']} — {CURRENCY_MAP[c]['name']}",
                    key="reg_currency_input",
                )
                p1, p2 = st.columns(2)
                with p1:
                    reg_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Min 8 chars, letters & numbers",
                        key="reg_password_input",
                    )
                with p2:
                    reg_confirm = st.text_input(
                        "Confirm Password",
                        type="password",
                        placeholder="Re-enter password",
                        key="reg_confirm_input",
                    )

                submit_reg = st.form_submit_button(
                    "Create Account", type="primary", width="stretch"
                )

                if submit_reg:
                    try:
                        clean_name, clean_email = validate_registration_inputs(
                            reg_name, reg_email, reg_password, reg_confirm
                        )
                        new_user = register_user(
                            name=clean_name,
                            email=clean_email,
                            password=reg_password,
                            currency=reg_currency,
                        )
                        set_authenticated_user(new_user)
                        st.success("Account created! Loading your personal dashboard...")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Could not create account: {exc}")

        st.markdown(
            """
            <div class="fs-card" style="margin-top:0.85rem;text-align:center;font-size:0.82rem;color:#94A3B8;">
                Passwords are protected with per-user salted <code>scrypt</code> cryptographic hashing.
                Never share your credentials or expose database secrets.
            </div>
            """,
            unsafe_allow_html=True,
        )
