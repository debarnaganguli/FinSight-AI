"""FinSight AI — Intelligent Multi-User Financial Analytics.

Main Streamlit application entrypoint configuring theming, database schema
initialization, authentication gating, sidebar navigation, and module routing.
"""

from __future__ import annotations

import html
from typing import Callable

import streamlit as st

from database.db import (
    fetch_transactions_df,
    get_all_settings,
    get_backend_status,
    get_user_by_id,
    init_db,
)
from modules.ai_insights import render_ai_insights
from modules.analytics import render_analytics
from modules.auth import render_auth_page
from modules.budget import render_budget
from modules.dashboard import render_dashboard
from modules.reports import render_reports
from modules.settings import render_settings
from modules.transactions import render_transactions
from utils.auth import get_current_user, logout_user
from utils.calculations import compute_kpis
from utils.helpers import format_currency, format_percentage
from utils.styling import inject_custom_css

st.set_page_config(
    page_title="FinSight AI — Intelligent Financial Analytics",
    page_icon="💠",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_ROUTES: dict[str, Callable[[int | None], None]] = {
    "📊  Dashboard": render_dashboard,
    "💳  Transactions": render_transactions,
    "📈  Financial Analytics": render_analytics,
    "🎯  Budget Planner": render_budget,
    "🧠  AI Insights": render_ai_insights,
    "📄  Reports & Exports": render_reports,
    "⚙️  Settings": render_settings,
}


def _render_sidebar_snapshot(user_id: int) -> None:
    """Display a live mini-KPI snapshot strictly for the authenticated user."""
    settings = get_all_settings(user_id)
    currency = settings.get("currency", "USD")
    df = fetch_transactions_df(user_id)
    kpis = compute_kpis(df)

    st.sidebar.markdown(
        f"""
        <div style="background:#111A2E;border:1px solid rgba(59,130,246,0.22);
                    border-radius:12px;padding:0.85rem 0.95rem;margin-top:0.85rem;">
            <div style="font-size:0.7rem;font-weight:700;text-transform:uppercase;
                        letter-spacing:0.06em;color:#94A3B8;margin-bottom:0.45rem;">
                Your Portfolio Snapshot
            </div>
            <div style="display:flex;justify-content:space-between;font-size:0.84rem;margin-bottom:0.25rem;">
                <span style="color:#94A3B8;">Balance</span>
                <strong style="color:#F8FAFC;">{format_currency(kpis['total_savings'], currency)}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:0.84rem;margin-bottom:0.25rem;">
                <span style="color:#94A3B8;">Savings Rate</span>
                <strong style="color:#06B6D4;">{format_percentage(kpis['savings_rate'], 1)}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:0.84rem;">
                <span style="color:#94A3B8;">Ledger Entries</span>
                <strong style="color:#F8FAFC;">{kpis['tx_count']}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Initialize FinSight AI, enforce authentication, and render the selected page."""
    init_db()
    inject_custom_css()

    session_user = get_current_user()
    if session_user is not None:
        # Confirm account still exists in the active database
        db_user = get_user_by_id(int(session_user["id"]))
        if db_user is None:
            logout_user()
            session_user = None

    if session_user is None:
        render_auth_page()
        return

    user_id = int(session_user["id"])
    backend = get_backend_status()
    safe_name = html.escape(str(session_user["name"]))
    safe_email = html.escape(str(session_user["email"]))

    with st.sidebar:
        st.markdown(
            """
            <div class="fs-brand">
                <span class="fs-brand-badge">Fintech Platform</span>
                <div class="fs-brand-title">FinSight AI</div>
                <div class="fs-brand-sub">Intelligent Financial Analytics</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            f"""
            <div style="background:rgba(59,130,246,0.08);border:1px solid rgba(59,130,246,0.22);
                        border-radius:10px;padding:0.6rem 0.8rem;margin-bottom:0.85rem;">
                <div style="font-size:0.86rem;font-weight:700;color:#F8FAFC;">{safe_name}</div>
                <div style="font-size:0.75rem;color:#94A3B8;word-break:break-all;">{safe_email}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        selected_route = st.radio(
            "Navigation",
            options=list(NAV_ROUTES.keys()),
            index=0,
            label_visibility="collapsed",
        )

        _render_sidebar_snapshot(user_id)

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
        if st.button("Sign Out", width="stretch", key="sidebar_logout_btn"):
            logout_user()
            st.rerun()

        st.markdown(
            f"""
            <div style="margin-top:0.85rem;font-size:0.73rem;color:#64748B;padding:0 0.25rem;">
                {html.escape(backend['label'])} &bull; v2.0.0 Multi-User
            </div>
            """,
            unsafe_allow_html=True,
        )

    page_renderer = NAV_ROUTES[selected_route]
    try:
        page_renderer(user_id)
    except Exception as exc:
        st.error(f"An unexpected error occurred while rendering this view: {exc}")


if __name__ == "__main__":
    main()
