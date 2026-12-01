"""Financial calculation engine for FinSight AI.

All metrics, aggregations, trend tables, and budget comparisons are
calculated dynamically from DataFrames using Pandas and NumPy.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd


def _prepare_transactions_df(df: pd.DataFrame) -> pd.DataFrame:
    """Return a clean copy of the transactions DataFrame with parsed dates."""
    if df is None or df.empty:
        return pd.DataFrame(
            columns=[
                "id",
                "date",
                "description",
                "amount",
                "type",
                "category",
                "payment_method",
                "notes",
                "dt",
                "month_key",
            ]
        )

    work = df.copy()
    work["amount"] = pd.to_numeric(work["amount"], errors="coerce").fillna(0.0)
    work["dt"] = pd.to_datetime(work["date"], errors="coerce")
    work = work.dropna(subset=["dt"])
    work["month_key"] = work["dt"].dt.strftime("%Y-%m")
    return work


def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute core financial KPIs from a transactions DataFrame."""
    work = _prepare_transactions_df(df)
    if work.empty:
        return {
            "total_income": 0.0,
            "total_expenses": 0.0,
            "total_savings": 0.0,
            "savings_rate": 0.0,
            "tx_count": 0,
            "income_count": 0,
            "expense_count": 0,
            "avg_income": 0.0,
            "avg_expense": 0.0,
        }

    income_mask = work["type"] == "Income"
    expense_mask = work["type"] == "Expense"

    income_vals = work.loc[income_mask, "amount"].to_numpy(dtype=float)
    expense_vals = work.loc[expense_mask, "amount"].to_numpy(dtype=float)

    total_income = float(np.sum(income_vals)) if income_vals.size else 0.0
    total_expenses = float(np.sum(expense_vals)) if expense_vals.size else 0.0
    total_savings = total_income - total_expenses
    savings_rate = (total_savings / total_income * 100.0) if total_income > 0 else 0.0

    return {
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "total_savings": round(total_savings, 2),
        "savings_rate": round(savings_rate, 2),
        "tx_count": int(len(work)),
        "income_count": int(income_vals.size),
        "expense_count": int(expense_vals.size),
        "avg_income": round(float(np.mean(income_vals)), 2) if income_vals.size else 0.0,
        "avg_expense": round(float(np.mean(expense_vals)), 2) if expense_vals.size else 0.0,
    }


def compute_monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly income, expenses, savings, and savings rate."""
    columns = [
        "month_key",
        "month_label",
        "income",
        "expenses",
        "savings",
        "savings_rate",
        "tx_count",
        "cumulative_savings",
    ]
    work = _prepare_transactions_df(df)
    if work.empty:
        return pd.DataFrame(columns=columns)

    grouped = (
        work.groupby(["month_key", "type"], as_index=False)["amount"]
        .sum()
        .pivot(index="month_key", columns="type", values="amount")
        .fillna(0.0)
    )

    for col in ("Income", "Expense"):
        if col not in grouped.columns:
            grouped[col] = 0.0

    counts = work.groupby("month_key")["id"].count().rename("tx_count")
    summary = grouped.join(counts).reset_index()
    summary = summary.sort_values("month_key").reset_index(drop=True)

    summary = summary.rename(columns={"Income": "income", "Expense": "expenses"})
    summary["income"] = summary["income"].astype(float).round(2)
    summary["expenses"] = summary["expenses"].astype(float).round(2)
    summary["savings"] = (summary["income"] - summary["expenses"]).round(2)
    summary["savings_rate"] = np.where(
        summary["income"] > 0,
        (summary["savings"] / summary["income"] * 100.0).round(2),
        0.0,
    )
    summary["cumulative_savings"] = summary["savings"].cumsum().round(2)
    summary["month_label"] = pd.to_datetime(summary["month_key"] + "-01").dt.strftime(
        "%b %Y"
    )
    summary["tx_count"] = summary["tx_count"].astype(int)

    return summary[columns]


def compute_category_breakdown(
    df: pd.DataFrame, tx_type: str = "Expense"
) -> pd.DataFrame:
    """Compute category totals, counts, averages, and percentage shares."""
    columns = ["category", "amount", "tx_count", "avg_amount", "share_pct"]
    work = _prepare_transactions_df(df)
    if work.empty:
        return pd.DataFrame(columns=columns)

    filtered = work[work["type"] == tx_type]
    if filtered.empty:
        return pd.DataFrame(columns=columns)

    agg = (
        filtered.groupby("category", as_index=False)
        .agg(amount=("amount", "sum"), tx_count=("id", "count"))
        .sort_values("amount", ascending=False)
        .reset_index(drop=True)
    )
    total = float(agg["amount"].sum())
    agg["amount"] = agg["amount"].round(2)
    agg["avg_amount"] = (agg["amount"] / agg["tx_count"]).round(2)
    agg["share_pct"] = (
        (agg["amount"] / total * 100.0).round(2) if total > 0 else 0.0
    )
    return agg[columns]


def compute_payment_method_breakdown(
    df: pd.DataFrame, tx_type: str | None = "Expense"
) -> pd.DataFrame:
    """Aggregate transaction volume and count by payment method."""
    columns = ["payment_method", "amount", "tx_count", "share_pct"]
    work = _prepare_transactions_df(df)
    if work.empty:
        return pd.DataFrame(columns=columns)

    filtered = work[work["type"] == tx_type] if tx_type else work
    if filtered.empty:
        return pd.DataFrame(columns=columns)

    agg = (
        filtered.groupby("payment_method", as_index=False)
        .agg(amount=("amount", "sum"), tx_count=("id", "count"))
        .sort_values("amount", ascending=False)
        .reset_index(drop=True)
    )
    total = float(agg["amount"].sum())
    agg["amount"] = agg["amount"].round(2)
    agg["share_pct"] = (
        (agg["amount"] / total * 100.0).round(2) if total > 0 else 0.0
    )
    return agg[columns]


def compute_daily_spending_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Return daily expense totals with cumulative and 7-day moving average."""
    columns = ["date", "expenses", "rolling_7d", "cumulative_expenses"]
    work = _prepare_transactions_df(df)
    if work.empty:
        return pd.DataFrame(columns=columns)

    expenses = work[work["type"] == "Expense"]
    if expenses.empty:
        return pd.DataFrame(columns=columns)

    daily = (
        expenses.groupby("dt", as_index=False)["amount"]
        .sum()
        .rename(columns={"amount": "expenses"})
        .sort_values("dt")
    )

    full_idx = pd.date_range(daily["dt"].min(), daily["dt"].max(), freq="D")
    daily = (
        daily.set_index("dt")
        .reindex(full_idx, fill_value=0.0)
        .rename_axis("dt")
        .reset_index()
    )
    daily["date"] = daily["dt"].dt.strftime("%Y-%m-%d")
    daily["expenses"] = daily["expenses"].round(2)
    daily["rolling_7d"] = daily["expenses"].rolling(window=7, min_periods=1).mean().round(2)
    daily["cumulative_expenses"] = daily["expenses"].cumsum().round(2)
    return daily[columns]


def compute_spending_behavior_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Analyze spending habits: weekday/weekend split, burn rate, MoM delta."""
    work = _prepare_transactions_df(df)
    expenses = work[work["type"] == "Expense"].copy() if not work.empty else pd.DataFrame()

    if expenses.empty:
        return {
            "avg_daily_spend": 0.0,
            "median_expense": 0.0,
            "largest_expense_amount": 0.0,
            "largest_expense_desc": "N/A",
            "weekday_spend": 0.0,
            "weekend_spend": 0.0,
            "weekday_share_pct": 0.0,
            "weekend_share_pct": 0.0,
            "mom_expense_change_pct": None,
            "top_category": "N/A",
            "top_category_amount": 0.0,
        }

    span_days = max(int((expenses["dt"].max() - expenses["dt"].min()).days) + 1, 1)
    total_exp = float(expenses["amount"].sum())
    avg_daily = total_exp / span_days
    median_exp = float(np.median(expenses["amount"].to_numpy(dtype=float)))

    top_row = expenses.loc[expenses["amount"].idxmax()]
    is_weekend = expenses["dt"].dt.dayofweek >= 5
    weekend_spend = float(expenses.loc[is_weekend, "amount"].sum())
    weekday_spend = float(expenses.loc[~is_weekend, "amount"].sum())
    weekday_pct = (weekday_spend / total_exp * 100.0) if total_exp > 0 else 0.0
    weekend_pct = (weekend_spend / total_exp * 100.0) if total_exp > 0 else 0.0

    cat_totals = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
    top_cat = str(cat_totals.index[0]) if not cat_totals.empty else "N/A"
    top_cat_amt = float(cat_totals.iloc[0]) if not cat_totals.empty else 0.0

    monthly = compute_monthly_summary(work)
    mom_change: float | None = None
    if len(monthly) >= 2:
        prev_exp = float(monthly.iloc[-2]["expenses"])
        curr_exp = float(monthly.iloc[-1]["expenses"])
        if prev_exp > 0:
            mom_change = round((curr_exp - prev_exp) / prev_exp * 100.0, 2)

    return {
        "avg_daily_spend": round(avg_daily, 2),
        "median_expense": round(median_exp, 2),
        "largest_expense_amount": round(float(top_row["amount"]), 2),
        "largest_expense_desc": str(top_row["description"]),
        "weekday_spend": round(weekday_spend, 2),
        "weekend_spend": round(weekend_spend, 2),
        "weekday_share_pct": round(weekday_pct, 1),
        "weekend_share_pct": round(weekend_pct, 1),
        "mom_expense_change_pct": mom_change,
        "top_category": top_cat,
        "top_category_amount": round(top_cat_amt, 2),
    }


def compute_budget_status(
    transactions_df: pd.DataFrame,
    budgets_df: pd.DataFrame,
    overall_monthly_budget: float,
    target_month: str | None = None,
    alert_threshold: float = 85.0,
) -> dict[str, Any]:
    """Compare actual monthly spending against overall and category budgets."""
    work = _prepare_transactions_df(transactions_df)
    month_key = target_month or date.today().strftime("%Y-%m")

    if not work.empty:
        month_expenses = work[(work["type"] == "Expense") & (work["month_key"] == month_key)]
    else:
        month_expenses = pd.DataFrame(columns=["category", "amount"])

    actual_by_cat = (
        month_expenses.groupby("category", as_index=False)["amount"]
        .sum()
        .rename(columns={"amount": "actual_spent"})
        if not month_expenses.empty
        else pd.DataFrame(columns=["category", "actual_spent"])
    )

    total_actual = float(month_expenses["amount"].sum()) if not month_expenses.empty else 0.0
    overall_limit = max(float(overall_monthly_budget or 0.0), 0.0)
    overall_remaining = overall_limit - total_actual
    overall_util = (total_actual / overall_limit * 100.0) if overall_limit > 0 else 0.0

    if overall_limit <= 0:
        overall_status = "Unset"
    elif overall_util > 100.0:
        overall_status = "Exceeded"
    elif overall_util >= alert_threshold:
        overall_status = "Near Limit"
    else:
        overall_status = "On Track"

    overall_summary = {
        "month_key": month_key,
        "budget_limit": round(overall_limit, 2),
        "actual_spent": round(total_actual, 2),
        "remaining": round(overall_remaining, 2),
        "utilization_pct": round(overall_util, 1),
        "status": overall_status,
    }

    budget_cols = [
        "id",
        "category",
        "budget_limit",
        "actual_spent",
        "remaining",
        "utilization_pct",
        "status",
        "is_exceeded",
    ]

    if budgets_df is None or budgets_df.empty:
        categories_df = pd.DataFrame(columns=budget_cols)
    else:
        merged = budgets_df.rename(columns={"monthly_limit": "budget_limit"}).merge(
            actual_by_cat, on="category", how="left"
        )
        merged["actual_spent"] = merged["actual_spent"].fillna(0.0).astype(float).round(2)
        merged["budget_limit"] = merged["budget_limit"].astype(float).round(2)
        merged["remaining"] = (merged["budget_limit"] - merged["actual_spent"]).round(2)
        merged["utilization_pct"] = np.where(
            merged["budget_limit"] > 0,
            (merged["actual_spent"] / merged["budget_limit"] * 100.0).round(1),
            0.0,
        )
        merged["is_exceeded"] = merged["actual_spent"] > merged["budget_limit"]
        merged["status"] = np.where(
            merged["utilization_pct"] > 100.0,
            "Exceeded",
            np.where(
                merged["utilization_pct"] >= alert_threshold,
                "Near Limit",
                "On Track",
            ),
        )
        categories_df = (
            merged[budget_cols]
            .sort_values("utilization_pct", ascending=False)
            .reset_index(drop=True)
        )

    budgeted_cats = (
        set(budgets_df["category"].tolist())
        if budgets_df is not None and not budgets_df.empty
        else set()
    )
    if not actual_by_cat.empty:
        unbudgeted = actual_by_cat[~actual_by_cat["category"].isin(budgeted_cats)].copy()
        unbudgeted["actual_spent"] = unbudgeted["actual_spent"].round(2)
        unbudgeted = unbudgeted.sort_values("actual_spent", ascending=False).reset_index(
            drop=True
        )
    else:
        unbudgeted = pd.DataFrame(columns=["category", "actual_spent"])

    return {
        "overall": overall_summary,
        "categories": categories_df,
        "unbudgeted": unbudgeted,
        "total_allocated_categories": (
            round(float(categories_df["budget_limit"].sum()), 2)
            if not categories_df.empty
            else 0.0
        ),
    }
