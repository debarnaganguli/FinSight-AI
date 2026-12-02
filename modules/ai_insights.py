"""AI Financial Insights module for FinSight AI.

Implements a modular rule-based insight engine backed by Pandas and NumPy,
generating observations exclusively from the authenticated user's real records.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from database.db import fetch_budgets_df, fetch_transactions_df, get_all_settings
from utils.auth import get_current_user_id
from utils.calculations import (
    compute_budget_status,
    compute_category_breakdown,
    compute_kpis,
    compute_monthly_summary,
)
from utils.helpers import format_currency
from utils.styling import render_insight_card, render_page_header, render_section_title

DISCRETIONARY_CATEGORIES = {
    "Dining & Coffee",
    "Shopping & Lifestyle",
    "Entertainment",
    "Travel & Leisure",
    "Software & Subscriptions",
}


@dataclass(frozen=True)
class FinancialInsight:
    """Structured representation of a single financial observation."""

    id: str
    title: str
    message: str
    category_tag: str
    severity: str  # 'positive' | 'info' | 'warning' | 'alert'
    metric_value: str = ""


class BaseInsightProvider(ABC):
    """Extensible interface so future LLM APIs can plug in seamlessly."""

    @abstractmethod
    def generate_insights(
        self,
        transactions_df: pd.DataFrame,
        budgets_df: pd.DataFrame,
        settings: dict[str, str],
    ) -> list[FinancialInsight]:
        """Analyze financial data and return structured insights."""


class RuleBasedInsightProvider(BaseInsightProvider):
    """Deterministic Pandas/NumPy financial pattern & anomaly detector."""

    def generate_insights(
        self,
        transactions_df: pd.DataFrame,
        budgets_df: pd.DataFrame,
        settings: dict[str, str],
    ) -> list[FinancialInsight]:
        currency = settings.get("currency", "USD")
        overall_budget = float(settings.get("monthly_budget", "0") or 0)
        alert_threshold = float(settings.get("budget_alert_threshold", "85") or 85)

        if transactions_df is None or transactions_df.empty:
            return [
                FinancialInsight(
                    id="empty-data",
                    title="Add Transactions to Unlock AI Insights",
                    message=(
                        "Your personal ledger is currently empty. Record your own income and "
                        "expense transactions in the Transactions tab to generate spending pattern "
                        "analysis, anomaly alerts, and savings insights."
                    ),
                    category_tag="Getting Started",
                    severity="info",
                )
            ]

        insights: list[FinancialInsight] = []
        kpis = compute_kpis(transactions_df)
        monthly = compute_monthly_summary(transactions_df)
        expense_cats = compute_category_breakdown(transactions_df, tx_type="Expense")

        # 1. Highest spending category
        if not expense_cats.empty:
            top_cat = expense_cats.iloc[0]
            insights.append(
                FinancialInsight(
                    id="top-category",
                    title=f"Top Expense Driver: {top_cat['category']}",
                    message=(
                        f"{top_cat['category']} accounts for {top_cat['share_pct']:.1f}% "
                        f"of your recorded expenses ({format_currency(top_cat['amount'], currency)} "
                        f"across {int(top_cat['tx_count'])} transaction(s))."
                    ),
                    category_tag="Spending Mix",
                    severity="info",
                    metric_value=f"{top_cat['share_pct']:.1f}%",
                )
            )

        # 2. Month-over-month expense change
        if len(monthly) >= 2:
            prev_row = monthly.iloc[-2]
            curr_row = monthly.iloc[-1]
            prev_exp = float(prev_row["expenses"])
            curr_exp = float(curr_row["expenses"])
            if prev_exp > 0:
                delta_pct = (curr_exp - prev_exp) / prev_exp * 100.0
                diff_abs = curr_exp - prev_exp
                direction = "increased" if delta_pct > 0 else "decreased"
                severity = (
                    "warning"
                    if delta_pct >= 12.0
                    else ("positive" if delta_pct <= -5.0 else "info")
                )
                insights.append(
                    FinancialInsight(
                        id="mom-spending",
                        title=f"Monthly Spending {direction.title()} by {abs(delta_pct):.1f}%",
                        message=(
                            f"Expenses in {curr_row['month_label']} total "
                            f"{format_currency(curr_exp, currency)} compared to "
                            f"{format_currency(prev_exp, currency)} in {prev_row['month_label']} "
                            f"(a change of {format_currency(diff_abs, currency, show_sign=True)})."
                        ),
                        category_tag="Monthly Change",
                        severity=severity,
                        metric_value=f"{delta_pct:+.1f}%",
                    )
                )

        # 3. Unusual increases in category expenses (latest month vs historical baseline)
        insights.extend(
            self._detect_category_spikes(transactions_df, currency)
        )

        # 4. Savings performance
        savings_rate = float(kpis["savings_rate"])
        total_savings = float(kpis["total_savings"])
        if kpis["total_income"] > 0:
            if savings_rate >= 25.0:
                sav_sev = "positive"
                sav_note = "This reflects a strong surplus relative to your recorded income."
            elif savings_rate >= 10.0:
                sav_sev = "info"
                sav_note = "Positive net savings observed; trimming discretionary peaks could expand this buffer."
            elif savings_rate >= 0.0:
                sav_sev = "warning"
                sav_note = "Net savings margin is narrow; reviewing top non-essential categories may help."
            else:
                sav_sev = "alert"
                sav_note = "Recorded expenses exceed recorded income over the analyzed period."

            insights.append(
                FinancialInsight(
                    id="savings-performance",
                    title=f"Savings Rate at {savings_rate:.1f}%",
                    message=(
                        f"Your cumulative net balance is {format_currency(total_savings, currency)} "
                        f"on {format_currency(kpis['total_income'], currency)} total income. {sav_note}"
                    ),
                    category_tag="Savings Health",
                    severity=sav_sev,
                    metric_value=f"{savings_rate:.1f}%",
                )
            )

        # 5. Budget overspending & near-limit warnings
        target_month = (
            str(monthly.iloc[-1]["month_key"])
            if not monthly.empty
            else date.today().strftime("%Y-%m")
        )
        budget_state = compute_budget_status(
            transactions_df,
            budgets_df,
            overall_budget,
            target_month=target_month,
            alert_threshold=alert_threshold,
        )
        overall_b = budget_state["overall"]
        if overall_b["budget_limit"] > 0 and overall_b["status"] in ("Exceeded", "Near Limit"):
            sev = "alert" if overall_b["status"] == "Exceeded" else "warning"
            insights.append(
                FinancialInsight(
                    id="overall-budget-alert",
                    title=f"Overall Monthly Budget {overall_b['status']}",
                    message=(
                        f"For {target_month}, your spending is "
                        f"{format_currency(overall_b['actual_spent'], currency)} against a "
                        f"{format_currency(overall_b['budget_limit'], currency)} monthly target "
                        f"({overall_b['utilization_pct']:.1f}% utilized)."
                    ),
                    category_tag="Budget Alert",
                    severity=sev,
                    metric_value=f"{overall_b['utilization_pct']:.1f}%",
                )
            )

        cats_df = budget_state["categories"]
        if not cats_df.empty:
            exceeded = cats_df[cats_df["is_exceeded"]]
            if not exceeded.empty:
                names = ", ".join(exceeded["category"].head(3).tolist())
                over_total = float((-exceeded["remaining"]).sum())
                insights.append(
                    FinancialInsight(
                        id="category-overspend",
                        title=f"{len(exceeded)} Budget Categor{'y' if len(exceeded) == 1 else 'ies'} Exceeded",
                        message=(
                            f"{names} exceeded monthly limits in {target_month} by a combined "
                            f"{format_currency(over_total, currency)}. Reviewing these line items can "
                            f"quickly bring spending back inside plan."
                        ),
                        category_tag="Budget Overspend",
                        severity="alert",
                        metric_value=format_currency(over_total, currency),
                    )
                )

        # 6. Discretionary reduction opportunities
        if not expense_cats.empty and kpis["total_expenses"] > 0:
            disc = expense_cats[expense_cats["category"].isin(DISCRETIONARY_CATEGORIES)]
            if not disc.empty:
                disc_total = float(disc["amount"].sum())
                disc_share = disc_total / float(kpis["total_expenses"]) * 100.0
                top_disc = disc.iloc[0]
                potential_15 = disc_total * 0.15
                insights.append(
                    FinancialInsight(
                        id="discretionary-opportunity",
                        title="Discretionary Spend Optimization Opportunity",
                        message=(
                            f"Discretionary categories ({', '.join(disc['category'].head(3))}) represent "
                            f"{disc_share:.1f}% of your expenses ({format_currency(disc_total, currency)}), led by "
                            f"{top_disc['category']}. A 15% trim across discretionary items would retain "
                            f"roughly {format_currency(potential_15, currency)} in additional cash flow."
                        ),
                        category_tag="Optimization",
                        severity="info" if disc_share < 35 else "warning",
                        metric_value=format_currency(potential_15, currency),
                    )
                )

        # 7. Income & expense multi-month trend
        if len(monthly) >= 3:
            x = np.arange(len(monthly), dtype=float)
            inc_slope = float(np.polyfit(x, monthly["income"].to_numpy(dtype=float), 1)[0])
            exp_slope = float(np.polyfit(x, monthly["expenses"].to_numpy(dtype=float), 1)[0])

            if exp_slope > inc_slope and exp_slope > 25:
                trend_msg = (
                    f"Across {len(monthly)} months, average monthly expenses are trending upward by "
                    f"~{format_currency(exp_slope, currency)}/month while income changes by "
                    f"~{format_currency(inc_slope, currency, show_sign=True)}/month."
                )
                trend_sev = "warning"
            elif inc_slope >= exp_slope and inc_slope > 0:
                trend_msg = (
                    f"Across {len(monthly)} months, income is growing faster "
                    f"(+{format_currency(inc_slope, currency)}/month) than expenses "
                    f"({format_currency(exp_slope, currency, show_sign=True)}/month), widening net cash flow."
                )
                trend_sev = "positive"
            else:
                trend_msg = (
                    f"Income and expense trajectories over the past {len(monthly)} months remain "
                    f"relatively steady (income slope {format_currency(inc_slope, currency, show_sign=True)}/mo, "
                    f"expense slope {format_currency(exp_slope, currency, show_sign=True)}/mo)."
                )
                trend_sev = "info"

            insights.append(
                FinancialInsight(
                    id="income-expense-trend",
                    title="Multi-Month Income vs. Expense Trajectory",
                    message=trend_msg,
                    category_tag="Trend Analysis",
                    severity=trend_sev,
                )
            )

        return insights

    def _detect_category_spikes(
        self, transactions_df: pd.DataFrame, currency: str
    ) -> list[FinancialInsight]:
        """Identify categories where the latest month significantly exceeds prior average."""
        work = transactions_df.copy()
        work = work[work["type"] == "Expense"]
        if work.empty:
            return []

        work["dt"] = pd.to_datetime(work["date"], errors="coerce")
        work = work.dropna(subset=["dt"])
        work["month_key"] = work["dt"].dt.strftime("%Y-%m")

        months = sorted(work["month_key"].unique())
        if len(months) < 2:
            return []

        latest_month = months[-1]
        prior_months = months[:-1]

        pivot = (
            work.groupby(["month_key", "category"])["amount"]
            .sum()
            .unstack(fill_value=0.0)
        )
        if latest_month not in pivot.index:
            return []

        latest_series = pivot.loc[latest_month]
        prior_mean = pivot.loc[prior_months].mean(axis=0)

        anomalies: list[tuple[str, float, float, float]] = []
        for cat, curr_val in latest_series.items():
            baseline = float(prior_mean.get(cat, 0.0))
            curr_f = float(curr_val)
            if baseline >= 40.0 and curr_f >= baseline * 1.35 and (curr_f - baseline) >= 50.0:
                pct_above = (curr_f - baseline) / baseline * 100.0
                anomalies.append((str(cat), curr_f, baseline, pct_above))

        anomalies.sort(key=lambda item: item[3], reverse=True)
        results: list[FinancialInsight] = []
        for cat, curr_f, baseline, pct_above in anomalies[:2]:
            results.append(
                FinancialInsight(
                    id=f"spike-{cat}",
                    title=f"Unusual Spend Spike in {cat}",
                    message=(
                        f"{cat} reached {format_currency(curr_f, currency)} in {latest_month}, "
                        f"which is {pct_above:.0f}% above your prior monthly average of "
                        f"{format_currency(baseline, currency)}."
                    ),
                    category_tag="Anomaly Detection",
                    severity="warning",
                    metric_value=f"+{pct_above:.0f}%",
                )
            )
        return results


def get_financial_insights(
    transactions_df: pd.DataFrame,
    budgets_df: pd.DataFrame,
    settings: dict[str, str],
    provider: BaseInsightProvider | None = None,
) -> list[FinancialInsight]:
    """Public entry point used by Dashboard and AI Insights pages."""
    active_provider = provider or RuleBasedInsightProvider()
    return active_provider.generate_insights(transactions_df, budgets_df, settings)


def render_ai_insights(user_id: int | None = None) -> None:
    """Render the authenticated user's AI Financial Insights page."""
    uid = user_id or get_current_user_id()
    if not uid:
        st.warning("Please sign in to view your personal financial insights.")
        return

    settings = get_all_settings(uid)
    currency = settings.get("currency", "USD")
    transactions_df = fetch_transactions_df(uid)
    budgets_df = fetch_budgets_df(uid)

    render_page_header(
        "AI Financial Insights",
        "Automated pattern detection, spending anomaly checks, and cash-flow observations from your records.",
        badge="Rule-Based Intelligence Engine",
    )

    if transactions_df.empty:
        st.info(
            "You haven't recorded any transactions yet. Please add transactions in the **Transactions** "
            "page first so FinSight AI can analyze your real spending patterns and cash flow."
        )
        return

    st.info(
        "**Methodology & Transparency:** Insights below are computed deterministically from your "
        "personal recorded data using Pandas and NumPy statistical comparisons. They are historical "
        "observations for personal awareness—not financial predictions or guaranteed investment advice."
    )

    if len(transactions_df) < 3:
        st.caption(
            f"You currently have {len(transactions_df)} recorded transaction(s). Add more entries across "
            "categories and months to unlock month-over-month deltas, anomaly checks, and trajectory analysis."
        )

    insights = get_financial_insights(transactions_df, budgets_df, settings)

    # Filter pills by severity
    severities = ["All", "Alert", "Warning", "Positive", "Info"]
    col_filter, col_summary = st.columns([2, 3])
    with col_filter:
        selected_sev = st.selectbox("Filter Insights by Priority", severities, index=0)
    with col_summary:
        alert_cnt = sum(1 for i in insights if i.severity == "alert")
        warn_cnt = sum(1 for i in insights if i.severity == "warning")
        pos_cnt = sum(1 for i in insights if i.severity == "positive")
        st.markdown(
            f"<div style='padding-top:1.75rem;color:#94A3B8;font-size:0.9rem;'>"
            f"Generated <strong style='color:#F8FAFC;'>{len(insights)}</strong> insights &bull; "
            f"<span style='color:#F43F5E;'>{alert_cnt} Alerts</span> &bull; "
            f"<span style='color:#F59E0B;'>{warn_cnt} Warnings</span> &bull; "
            f"<span style='color:#10B981;'>{pos_cnt} Positive</span></div>",
            unsafe_allow_html=True,
        )

    filtered_insights = (
        insights
        if selected_sev == "All"
        else [i for i in insights if i.severity == selected_sev.lower()]
    )

    render_section_title(
        "Generated Intelligence Feed",
        "Observations update automatically as you add, edit, or delete your personal transactions and budgets.",
    )

    if not filtered_insights:
        st.caption("No insights match the selected priority filter.")
    else:
        for item in filtered_insights:
            render_insight_card(
                title=item.title,
                message=item.message,
                category_tag=item.category_tag,
                severity=item.severity,
            )

    # Top outlier expenses spotlight
    expenses_df = transactions_df[transactions_df["type"] == "Expense"].copy()
    if not expenses_df.empty:
        render_section_title(
            "Largest Individual Outflows",
            "High-impact personal transactions that disproportionately affect your monthly totals.",
        )
        top_tx = expenses_df.nlargest(5, "amount")[
            ["date", "description", "category", "payment_method", "amount"]
        ].copy()
        top_tx["amount"] = top_tx["amount"].apply(lambda x: format_currency(x, currency))
        top_tx.columns = ["Date", "Description", "Category", "Payment Method", "Amount"]
        st.dataframe(top_tx, width="stretch", hide_index=True)

    with st.expander("Engine Architecture & Future LLM Readiness"):
        st.markdown(
            """
            The insight engine implements `BaseInsightProvider` in `modules/ai_insights.py`:
            - **Current Provider (`RuleBasedInsightProvider`)**: Zero-dependency Pandas/NumPy statistical rules scoped strictly to your authenticated `user_id` records.
            - **Future Extensibility**: A new `LLMInsightProvider` subclass can consume the same per-user serialized KPI/monthly summary context without modifying `app.py`, `db.py`, or any UI views.
            """
        )
