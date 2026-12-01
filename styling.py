"""Dark fintech theme styling, reusable cards, and Plotly configuration."""

from __future__ import annotations

import html
from typing import Any

import plotly.graph_objects as go
import streamlit as st

# Core design tokens
NAVY_BG = "#0B1020"
SURFACE_BG = "#111A2E"
ELEVATED_BG = "#16223D"
ELECTRIC_BLUE = "#3B82F6"
VIOLET = "#8B5CF6"
CYAN = "#06B6D4"
EMERALD = "#10B981"
AMBER = "#F59E0B"
ROSE = "#F43F5E"
TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
BORDER_SUBTLE = "rgba(59, 130, 246, 0.20)"

CHART_PALETTE = [
    ELECTRIC_BLUE,
    CYAN,
    VIOLET,
    EMERALD,
    AMBER,
    ROSE,
    "#6366F1",
    "#14B8A6",
    "#EC4899",
    "#A855F7",
]


def inject_custom_css() -> None:
    """Inject FinSight AI's dark fintech CSS design system into Streamlit."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {TEXT_PRIMARY};
        }}

        .stApp {{
            background: radial-gradient(circle at top right, rgba(59, 130, 246, 0.09), transparent 38%),
                        radial-gradient(circle at 15% 20%, rgba(139, 92, 246, 0.08), transparent 32%),
                        {NAVY_BG};
        }}

        /* Main block spacing */
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1420px;
        }}

        /* Sidebar styling */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #0D1428 0%, #090E1C 100%);
            border-right: 1px solid {BORDER_SUBTLE};
        }}

        section[data-testid="stSidebar"] .stRadio > div {{
            gap: 0.35rem;
        }}

        section[data-testid="stSidebar"] .stRadio label {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 10px;
            padding: 0.55rem 0.85rem;
            transition: all 0.18s ease;
            cursor: pointer;
        }}

        section[data-testid="stSidebar"] .stRadio label:hover {{
            background: rgba(59, 130, 246, 0.10);
            border-color: rgba(59, 130, 246, 0.28);
        }}

        /* Fintech brand header in sidebar */
        .fs-brand {{
            padding: 0.75rem 0.5rem 1rem 0.5rem;
            border-bottom: 1px solid {BORDER_SUBTLE};
            margin-bottom: 1rem;
        }}
        .fs-brand-badge {{
            display: inline-block;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: {CYAN};
            background: rgba(6, 182, 212, 0.12);
            border: 1px solid rgba(6, 182, 212, 0.28);
            border-radius: 999px;
            padding: 2px 8px;
            margin-bottom: 0.45rem;
        }}
        .fs-brand-title {{
            font-size: 1.35rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            background: linear-gradient(90deg, {TEXT_PRIMARY} 0%, {CYAN} 60%, {VIOLET} 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            line-height: 1.2;
        }}
        .fs-brand-sub {{
            font-size: 0.78rem;
            color: {TEXT_MUTED};
            margin-top: 0.2rem;
        }}

        /* Page header */
        .fs-page-header {{
            background: linear-gradient(135deg, rgba(17, 26, 46, 0.95) 0%, rgba(22, 34, 61, 0.82) 100%);
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 16px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1.35rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.75rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.22);
        }}
        .fs-page-title {{
            font-size: 1.55rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: {TEXT_PRIMARY};
            margin: 0;
        }}
        .fs-page-subtitle {{
            font-size: 0.9rem;
            color: {TEXT_MUTED};
            margin-top: 0.25rem;
        }}
        .fs-header-pill {{
            font-size: 0.78rem;
            font-weight: 600;
            color: {CYAN};
            background: rgba(6, 182, 212, 0.12);
            border: 1px solid rgba(6, 182, 212, 0.30);
            border-radius: 999px;
            padding: 0.35rem 0.85rem;
        }}

        /* KPI Cards */
        .fs-kpi-card {{
            background: linear-gradient(165deg, {SURFACE_BG} 0%, #0E1629 100%);
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18);
            position: relative;
            overflow: hidden;
            height: 100%;
        }}
        .fs-kpi-card:hover {{
            transform: translateY(-3px);
            border-color: rgba(59, 130, 246, 0.45);
            box-shadow: 0 12px 28px rgba(11, 16, 32, 0.55);
        }}
        .fs-kpi-accent {{
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 3px;
        }}
        .fs-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {TEXT_MUTED};
            margin-bottom: 0.45rem;
        }}
        .fs-kpi-value {{
            font-size: 1.72rem;
            font-weight: 700;
            font-variant-numeric: tabular-nums;
            color: {TEXT_PRIMARY};
            letter-spacing: -0.02em;
            line-height: 1.2;
        }}
        .fs-kpi-delta {{
            margin-top: 0.5rem;
            font-size: 0.8rem;
            font-weight: 500;
            display: inline-block;
            padding: 2px 8px;
            border-radius: 999px;
        }}
        .fs-tone-positive {{
            color: {EMERALD};
            background: rgba(16, 185, 129, 0.12);
        }}
        .fs-tone-negative {{
            color: {ROSE};
            background: rgba(244, 63, 94, 0.12);
        }}
        .fs-tone-warning {{
            color: {AMBER};
            background: rgba(245, 158, 11, 0.12);
        }}
        .fs-tone-neutral {{
            color: {CYAN};
            background: rgba(6, 182, 212, 0.12);
        }}

        /* Surface cards & insight cards */
        .fs-card {{
            background: {SURFACE_BG};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            margin-bottom: 0.85rem;
            transition: border-color 0.2s ease, transform 0.2s ease;
        }}
        .fs-card:hover {{
            border-color: rgba(59, 130, 246, 0.38);
        }}
        .fs-section-title {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            margin: 0.25rem 0 0.15rem 0;
        }}
        .fs-section-caption {{
            font-size: 0.83rem;
            color: {TEXT_MUTED};
            margin-bottom: 0.75rem;
        }}

        /* Budget progress bars */
        .fs-budget-row {{
            background: {SURFACE_BG};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
            padding: 0.9rem 1.1rem;
            margin-bottom: 0.7rem;
            transition: border-color 0.18s ease;
        }}
        .fs-budget-row:hover {{
            border-color: rgba(59, 130, 246, 0.42);
        }}
        .fs-budget-head {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.45rem;
            gap: 0.5rem;
            flex-wrap: wrap;
        }}
        .fs-budget-cat {{
            font-weight: 600;
            color: {TEXT_PRIMARY};
            font-size: 0.95rem;
        }}
        .fs-budget-nums {{
            font-size: 0.85rem;
            color: {TEXT_MUTED};
            font-variant-numeric: tabular-nums;
        }}
        .fs-progress-track {{
            width: 100%;
            height: 8px;
            background: rgba(148, 163, 184, 0.14);
            border-radius: 999px;
            overflow: hidden;
        }}
        .fs-progress-fill {{
            height: 100%;
            border-radius: 999px;
            transition: width 0.35s ease;
        }}

        /* Insight Cards */
        .fs-insight-card {{
            background: linear-gradient(155deg, {SURFACE_BG} 0%, #0E172C 100%);
            border: 1px solid {BORDER_SUBTLE};
            border-left-width: 4px;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.8rem;
            transition: transform 0.18s ease, border-color 0.18s ease;
        }}
        .fs-insight-card:hover {{
            transform: translateY(-2px);
        }}
        .fs-insight-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.35rem;
            gap: 0.5rem;
        }}
        .fs-insight-title {{
            font-weight: 700;
            font-size: 0.96rem;
            color: {TEXT_PRIMARY};
        }}
        .fs-insight-tag {{
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            padding: 2px 8px;
            border-radius: 999px;
        }}
        .fs-insight-body {{
            font-size: 0.88rem;
            color: #CBD5E1;
            line-height: 1.5;
        }}

        /* Inputs, buttons, tabs polish */
        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid {BORDER_SUBTLE};
            transition: all 0.18s ease;
        }}
        .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, {ELECTRIC_BLUE} 0%, {VIOLET} 100%);
            border: none;
            color: white;
        }}
        .stButton > button[kind="primary"]:hover {{
            filter: brightness(1.08);
            box-shadow: 0 6px 18px rgba(59, 130, 246, 0.35);
        }}
        .stDownloadButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid rgba(6, 182, 212, 0.38);
            background: rgba(6, 182, 212, 0.12);
            color: {TEXT_PRIMARY};
        }}
        .stDownloadButton > button:hover {{
            background: rgba(6, 182, 212, 0.22);
            border-color: {CYAN};
        }}

        .stTabs [data-baseweb="tab-list"] {{
            gap: 0.45rem;
            background: {SURFACE_BG};
            padding: 0.35rem;
            border-radius: 12px;
            border: 1px solid {BORDER_SUBTLE};
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 8px;
            padding: 0.45rem 1rem;
            font-weight: 600;
            color: {TEXT_MUTED};
        }}
        .stTabs [aria-selected="true"] {{
            background: rgba(59, 130, 246, 0.18) !important;
            color: {TEXT_PRIMARY} !important;
        }}

        div[data-testid="stExpander"] {{
            background: {SURFACE_BG};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, badge: str | None = None) -> None:
    """Render a consistent top header banner across every page."""
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    badge_html = (
        f'<span class="fs-header-pill">{html.escape(badge)}</span>' if badge else ""
    )
    st.markdown(
        f"""
        <div class="fs-page-header">
            <div>
                <h1 class="fs-page-title">{safe_title}</h1>
                <div class="fs-page-subtitle">{safe_sub}</div>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta_text: str = "",
    delta_tone: str = "neutral",
    accent_color: str = ELECTRIC_BLUE,
) -> None:
    """Render a single styled KPI card with hover state and accent bar."""
    tone_class = {
        "positive": "fs-tone-positive",
        "negative": "fs-tone-negative",
        "warning": "fs-tone-warning",
        "neutral": "fs-tone-neutral",
    }.get(delta_tone, "fs-tone-neutral")

    delta_html = (
        f'<div class="fs-kpi-delta {tone_class}">{html.escape(delta_text)}</div>'
        if delta_text
        else ""
    )

    st.markdown(
        f"""
        <div class="fs-kpi-card">
            <div class="fs-kpi-accent" style="background: {accent_color};"></div>
            <div class="fs-kpi-label">{html.escape(label)}</div>
            <div class="fs-kpi-value">{html.escape(value)}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_title(title: str, caption: str | None = None) -> None:
    """Render a consistent section heading and optional subtitle."""
    cap_html = (
        f'<div class="fs-section-caption">{html.escape(caption)}</div>'
        if caption
        else ""
    )
    st.markdown(
        f"""
        <div class="fs-section-title">{html.escape(title)}</div>
        {cap_html}
        """,
        unsafe_allow_html=True,
    )


def render_budget_progress_row(
    category: str,
    spent_str: str,
    limit_str: str,
    remaining_str: str,
    utilization_pct: float,
    status: str,
) -> None:
    """Render a styled budget utilization row with progress bar."""
    bar_width = min(max(utilization_pct, 0.0), 100.0)
    if status == "Exceeded":
        bar_color = ROSE
        badge_bg = "rgba(244, 63, 94, 0.14)"
        badge_fg = ROSE
    elif status == "Near Limit":
        bar_color = AMBER
        badge_bg = "rgba(245, 158, 11, 0.14)"
        badge_fg = AMBER
    else:
        bar_color = EMERALD
        badge_bg = "rgba(16, 185, 129, 0.14)"
        badge_fg = EMERALD

    st.markdown(
        f"""
        <div class="fs-budget-row">
            <div class="fs-budget-head">
                <span class="fs-budget-cat">{html.escape(category)}</span>
                <span class="fs-budget-nums">
                    {html.escape(spent_str)} / {html.escape(limit_str)}
                    &nbsp;&bull;&nbsp; Remaining: <strong>{html.escape(remaining_str)}</strong>
                    &nbsp;&nbsp;
                    <span style="background:{badge_bg};color:{badge_fg};padding:2px 8px;border-radius:999px;font-weight:700;font-size:0.74rem;">
                        {utilization_pct:.1f}% &bull; {html.escape(status)}
                    </span>
                </span>
            </div>
            <div class="fs-progress-track">
                <div class="fs-progress-fill" style="width:{bar_width:.1f}%;background:{bar_color};"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_card(
    title: str,
    message: str,
    category_tag: str,
    severity: str = "info",
) -> None:
    """Render an AI financial insight card with severity indicator."""
    palette: dict[str, tuple[str, str]] = {
        "positive": (EMERALD, "rgba(16, 185, 129, 0.14)"),
        "warning": (AMBER, "rgba(245, 158, 11, 0.14)"),
        "alert": (ROSE, "rgba(244, 63, 94, 0.14)"),
        "info": (CYAN, "rgba(6, 182, 212, 0.14)"),
    }
    accent, bg = palette.get(severity, palette["info"])

    st.markdown(
        f"""
        <div class="fs-insight-card" style="border-left-color: {accent};">
            <div class="fs-insight-header">
                <span class="fs-insight-title">{html.escape(title)}</span>
                <span class="fs-insight-tag" style="color:{accent};background:{bg};">
                    {html.escape(category_tag)}
                </span>
            </div>
            <div class="fs-insight-body">{html.escape(message)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(
    fig: go.Figure,
    title: str = "",
    height: int = 360,
    show_legend: bool = True,
) -> go.Figure:
    """Apply FinSight AI's dark navy fintech styling to any Plotly figure."""
    layout_kwargs: dict[str, Any] = {
        "paper_bgcolor": "rgba(17, 26, 46, 0.85)",
        "plot_bgcolor": "rgba(11, 16, 32, 0.45)",
        "font": {"family": "Inter, sans-serif", "color": TEXT_PRIMARY, "size": 12},
        "height": height,
        "margin": {"l": 20, "r": 20, "t": 50 if title else 24, "b": 24},
        "showlegend": show_legend,
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1,
            "font": {"color": TEXT_MUTED, "size": 11},
            "bgcolor": "rgba(0,0,0,0)",
        },
        "hoverlabel": {
            "bgcolor": "#0F172A",
            "bordercolor": ELECTRIC_BLUE,
            "font": {"color": TEXT_PRIMARY, "family": "Inter, sans-serif"},
        },
        "xaxis": {
            "gridcolor": "rgba(148, 163, 184, 0.10)",
            "zerolinecolor": "rgba(148, 163, 184, 0.15)",
            "tickfont": {"color": TEXT_MUTED},
        },
        "yaxis": {
            "gridcolor": "rgba(148, 163, 184, 0.10)",
            "zerolinecolor": "rgba(148, 163, 184, 0.15)",
            "tickfont": {"color": TEXT_MUTED},
        },
    }
    if title:
        layout_kwargs["title"] = {
            "text": title,
            "font": {"size": 15, "color": TEXT_PRIMARY, "family": "Inter, sans-serif"},
            "x": 0.02,
            "xanchor": "left",
        }
    fig.update_layout(**layout_kwargs)
    return fig
