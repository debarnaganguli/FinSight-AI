"""FinSight AI — Intelligent Financial Analytics.

Main Streamlit application entrypoint configuring theming, persistent SQLite
initialization, sidebar navigation, and module routing.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st

from database.db import fetch_transactions_df, get_all_settings, init_db
from modules.ai_insights import render_ai_insights
from modules.analytics import render_analytics
from modules.budget import render_budget
from modules.dashboard import render_dashboard
from modules.reports import render_reports
from modules.settings import render_settings
from modules.transactions import render_transactions
from utils.calculations import compute_kpis
from utils.helpers import format_currency, format_percentage
from utils.styling import inject_custom_css

st.set_page_config(
    page_title="FinSight AI — Intelligent Financial Analytics",
    page_icon="💠",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_ROUTES: dict[str, Callable[[], None]] = {
    "📊  Dashboard": render_dashboard,
    "💳  Transactions": render_transactions,
    "📈  Financial Analytics": render_analytics,
    "🎯  Budget Planner": render_budget,
    "🧠  AI Insights": render_ai_insights,
    "📄  Reports & Exports": render_reports,
    "⚙️  Settings": render_settings,
}


def _render_sidebar_snapshot() -> None:
    """Display a live mini-KPI snapshot in the sidebar footer."""
    settings = get_all_settings()
    currency = settings.get("currency", "USD")
    df = fetch_transactions_df()
    kpis = compute_kpis(df)

    st.sidebar.markdown(
        f"""
        <div style="background:#111A2E;border:1px solid rgba(59,130,246,0.22);
                    border-radius:12px;padding:0.85rem 0.95rem;margin-top:0.85rem;">
            <div style="font-size:0.7rem;font-weight:700;text-transform:uppercase;
                        letter-spacing:0.06em;color:#94A3B8;margin-bottom:0.45rem;">
                Live Portfolio Snapshot
            </div>
            <div style="display:flex;justify-content:space-between;font-size:0.84rem;margin-bottom:0.25rem;">
                <span style="color:#94A3B8;">Net Savings</span>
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
    """Initialize FinSight AI and render the selected page."""
    init_db()
    inject_custom_css()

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

        selected_route = st.radio(
            "Navigation",
            options=list(NAV_ROUTES.keys()),
            index=0,
            label_visibility="collapsed",
        )

        _render_sidebar_snapshot()

        st.markdown(
            """
            <div style="margin-top:1.1rem;font-size:0.74rem;color:#64748B;padding:0 0.25rem;">
                Local SQLite storage &bull; Deterministic AI rules &bull; v1.0.0
            </div>
            """,
            unsafe_allow_html=True,
        )

    page_renderer = NAV_ROUTES[selected_route]
    try:
        page_renderer()
    except Exception as exc:
        st.error(f"An unexpected error occurred while rendering this view: {exc}")


if __name__ == "__main__":
    main()
