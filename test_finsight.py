"""Automated multi-user verification suite for FinSight AI."""

from __future__ import annotations

import importlib
import json
import sqlite3
from contextlib import nullcontext
from datetime import date
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from database import db
from modules import (
    ai_insights,
    analytics,
    auth as auth_module,
    budget,
    dashboard,
    reports,
    settings,
    transactions,
)
from utils import auth as auth_utils
from utils.calculations import (
    compute_budget_status,
    compute_category_breakdown,
    compute_daily_spending_trend,
    compute_kpis,
    compute_monthly_summary,
    compute_payment_method_breakdown,
    compute_spending_behavior_metrics,
)
from utils.helpers import (
    CURRENCY_MAP,
    DATE_FORMAT_OPTIONS,
    dataframe_to_csv_bytes,
    format_currency,
    format_date_str,
)


@pytest.fixture()
def temp_db(tmp_path):
    """Provide an isolated temporary SQLite database initialized with multi-user schema."""
    db_file = str(tmp_path / "test_multiuser.db")
    db.init_db(db_path=db_file)
    return db_file


def test_all_modules_import_cleanly():
    module_names = [
        "app",
        "database.db",
        "modules.auth",
        "modules.dashboard",
        "modules.transactions",
        "modules.analytics",
        "modules.budget",
        "modules.ai_insights",
        "modules.reports",
        "modules.settings",
        "utils.auth",
        "utils.calculations",
        "utils.helpers",
        "utils.styling",
    ]
    for mod in module_names:
        imported = importlib.import_module(mod)
        assert imported is not None


def test_no_preloaded_demo_transactions_and_legacy_migration(tmp_path):
    db_file = str(tmp_path / "legacy_upgrade.db")
    # Simulate legacy v1 single-user DB containing preloaded demo transactions
    conn = sqlite3.connect(db_file)
    conn.execute(
        "CREATE TABLE transactions (id INTEGER PRIMARY KEY, date TEXT, description TEXT, amount REAL, type TEXT, category TEXT, payment_method TEXT, notes TEXT);"
    )
    conn.execute(
        "INSERT INTO transactions VALUES (1, '2026-01-01', 'Demo Payroll', 5800.0, 'Income', 'Salary', 'Bank Transfer', '');"
    )
    conn.execute("CREATE TABLE budgets (id INTEGER PRIMARY KEY, category TEXT, monthly_limit REAL);")
    conn.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);")
    conn.commit()
    conn.close()

    # Upgrading must drop legacy unowned demo tables and start completely empty
    db.init_db(db_path=db_file)
    user = db.register_user("Alice Starter", "alice@example.com", "SecurePass1", db_path=db_file)

    assert len(db.fetch_transactions_df(user["id"], db_path=db_file)) == 0
    assert len(db.fetch_budgets_df(user["id"], db_path=db_file)) == 0
    user_settings = db.get_all_settings(user["id"], db_path=db_file)
    assert user_settings["monthly_budget"] == "0.00"


def test_registration_login_password_hashing_and_session_lifecycle(temp_db):
    # Password validation checks
    with pytest.raises(ValueError):
        auth_utils.validate_registration_inputs("Al", "bad-email", "Pass1234", "Pass1234")
    with pytest.raises(ValueError):
        auth_utils.validate_registration_inputs("Alice", "alice@example.com", "weak", "weak")
    with pytest.raises(ValueError):
        auth_utils.validate_registration_inputs("Alice", "alice@example.com", "NoDigitsHere", "NoDigitsHere")
    with pytest.raises(ValueError):
        auth_utils.validate_registration_inputs("Alice", "alice@example.com", "ValidPass1", "Mismatch1")

    user = db.register_user(
        name="Alice Morgan",
        email="Alice@Example.com",
        password="Password123",
        currency="EUR",
        db_path=temp_db,
    )
    assert user["email"] == "alice@example.com"
    assert "password_hash" not in user

    # Verify stored hash is salted scrypt and never plaintext
    with db.get_connection(temp_db) as (conn, is_pg):
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?;", (user["id"],)).fetchone()
        stored_hash = row["password_hash"]
    assert stored_hash.startswith("scrypt$")
    assert "Password123" not in stored_hash

    # Duplicate email rejection
    with pytest.raises(ValueError):
        db.register_user("Alice Two", "alice@example.com", "Password123", db_path=temp_db)

    # Authentication success & failure
    assert db.authenticate_user("alice@example.com", "WrongPass1", db_path=temp_db) is None
    authed = db.authenticate_user("ALICE@example.com", "Password123", db_path=temp_db)
    assert authed is not None
    assert authed["id"] == user["id"]
    assert "password_hash" not in authed

    # Profile update & password change
    assert db.update_user_profile(user["id"], "Alice M. Updated", db_path=temp_db) is True
    with pytest.raises(ValueError):
        db.change_user_password(user["id"], "WrongCurrent1", "NewPass123", "NewPass123", db_path=temp_db)
    db.change_user_password(user["id"], "Password123", "NewPass123", "NewPass123", db_path=temp_db)
    assert db.authenticate_user("alice@example.com", "Password123", db_path=temp_db) is None
    assert db.authenticate_user("alice@example.com", "NewPass123", db_path=temp_db) is not None

    # Session helpers & logout cleanup
    fake_state = {"tx_search_query": "rent", "ana_start": "2026-01-01"}
    with patch.object(auth_utils.st, "session_state", fake_state):
        auth_utils.set_authenticated_user(authed)
        assert auth_utils.get_current_user_id() == user["id"]
        auth_utils.logout_user()
        assert auth_utils.get_current_user() is None
        assert "tx_search_query" not in fake_state
        assert "ana_start" not in fake_state


def test_strict_multi_user_data_isolation(temp_db):
    user_a = db.register_user("User Alpha", "alpha@example.com", "AlphaPass1", currency="USD", db_path=temp_db)
    user_b = db.register_user("User Beta", "beta@example.com", "BetaPass1", currency="INR", db_path=temp_db)

    # User A creates transactions and budgets
    tx_a1 = db.add_transaction(
        user_a["id"], "2026-11-01", "Alpha Salary", 6000.0, "Income", "Salary", "Bank Transfer", db_path=temp_db
    )
    tx_a2 = db.add_transaction(
        user_a["id"], "2026-11-05", "Alpha Rent", 1800.0, "Expense", "Housing & Rent", "Bank Transfer", db_path=temp_db
    )
    b_a = db.upsert_budget(user_a["id"], "Housing & Rent", 2000.0, db_path=temp_db)
    db.set_setting(user_a["id"], "monthly_budget", "3500.00", db_path=temp_db)

    # User B starts completely blank and cannot see or touch User A's records
    assert len(db.fetch_transactions_df(user_b["id"], db_path=temp_db)) == 0
    assert len(db.fetch_budgets_df(user_b["id"], db_path=temp_db)) == 0
    assert db.get_all_settings(user_b["id"], db_path=temp_db)["currency"] == "INR"
    assert db.get_transaction_by_id(user_b["id"], tx_a1, db_path=temp_db) is None

    # Cross-user update & delete attempts MUST return False and leave User A untouched
    assert (
        db.update_transaction(
            user_b["id"], tx_a2, "2026-11-05", "Hijacked", 1.0, "Expense", "Groceries", "Cash", db_path=temp_db
        )
        is False
    )
    assert db.delete_transaction(user_b["id"], tx_a1, db_path=temp_db) is False
    assert db.update_budget_by_id(user_b["id"], b_a, "Groceries", 10.0, db_path=temp_db) is False
    assert db.delete_budget(user_b["id"], b_a, db_path=temp_db) is False

    # Verify User A's records remain completely intact
    df_a = db.fetch_transactions_df(user_a["id"], db_path=temp_db)
    assert len(df_a) == 2
    assert db.get_transaction_by_id(user_a["id"], tx_a2, db_path=temp_db)["description"] == "Alpha Rent"

    # User B adds own transaction; User A cannot see it
    tx_b1 = db.add_transaction(
        user_b["id"], "2026-11-10", "Beta Freelance", 2500.0, "Income", "Freelance & Consulting", "Instant Pay", db_path=temp_db
    )
    assert len(db.fetch_transactions_df(user_a["id"], db_path=temp_db)) == 2
    df_b = db.fetch_transactions_df(user_b["id"], db_path=temp_db)
    assert len(df_b) == 1
    assert df_b.iloc[0]["description"] == "Beta Freelance"
    assert db.get_transaction_by_id(user_a["id"], tx_b1, db_path=temp_db) is None


def test_user_crud_calculations_insights_and_exports(temp_db):
    uid = db.register_user("Calc Tester", "calc@example.com", "CalcPass1", db_path=temp_db)["id"]

    t1 = db.add_transaction(uid, "2026-10-01", "Oct Salary", 5000.0, "Income", "Salary", "Bank Transfer", db_path=temp_db)
    t2 = db.add_transaction(uid, "2026-10-03", "Oct Groceries", 450.0, "Expense", "Groceries", "Credit Card", db_path=temp_db)
    t3 = db.add_transaction(uid, "2026-11-01", "Nov Salary", 5200.0, "Income", "Salary", "Bank Transfer", db_path=temp_db)
    t4 = db.add_transaction(uid, "2026-11-05", "Nov Groceries", 650.0, "Expense", "Groceries", "Credit Card", db_path=temp_db)
    assert t1 > 0 and t4 > 0

    assert db.update_transaction(uid, t2, "2026-10-04", "Oct Groceries Updated", 400.0, "Expense", "Groceries", "Debit Card", db_path=temp_db) is True
    assert db.delete_transaction(uid, t3, db_path=temp_db) is True

    df = db.fetch_transactions_df(uid, db_path=temp_db)
    assert len(df) == 3

    kpis = compute_kpis(df)
    assert kpis["total_income"] == pytest.approx(5000.0)
    assert kpis["total_expenses"] == pytest.approx(1050.0)
    assert kpis["total_savings"] == pytest.approx(3950.0)

    monthly = compute_monthly_summary(df)
    assert len(monthly) == 2

    cats = compute_category_breakdown(df, tx_type="Expense")
    assert cats.iloc[0]["category"] == "Groceries"

    pm = compute_payment_method_breakdown(df, tx_type="Expense")
    assert len(pm) == 2

    daily = compute_daily_spending_trend(df)
    assert not daily.empty

    behavior = compute_spending_behavior_metrics(df)
    assert behavior["top_category"] == "Groceries"

    b_id = db.upsert_budget(uid, "Groceries", 500.0, db_path=temp_db)
    budgets_df = db.fetch_budgets_df(uid, db_path=temp_db)
    status = compute_budget_status(df, budgets_df, overall_monthly_budget=1000.0, target_month="2026-11")
    assert status["overall"]["actual_spent"] == pytest.approx(650.0)
    assert bool(status["categories"].iloc[0]["is_exceeded"]) is True
    assert db.delete_budget(uid, b_id, db_path=temp_db) is True

    cfg = db.get_all_settings(uid, db_path=temp_db)
    insights = ai_insights.get_financial_insights(df, budgets_df, cfg)
    assert len(insights) >= 3

    # Reports CSV + JSON exports
    summary_df = reports.build_financial_summary_df(df, date(2026, 10, 1), date(2026, 11, 30), "USD")
    assert b"Total Income" in dataframe_to_csv_bytes(summary_df)
    json_bytes = reports.build_json_report_bytes(df, date(2026, 10, 1), date(2026, 11, 30), "USD", "Calc Tester")
    parsed_json = json.loads(json_bytes.decode("utf-8"))
    assert parsed_json["report_owner"] == "Calc Tester"
    assert len(parsed_json["transactions"]) == 3

    for code in CURRENCY_MAP:
        assert len(format_currency(1234.5, code)) > 0
    for fmt in DATE_FORMAT_OPTIONS:
        assert format_date_str("2026-12-02", fmt) != "-"


def _make_streamlit_mock() -> MagicMock:
    st_mock = MagicMock()

    def _columns(spec):
        count = spec if isinstance(spec, int) else len(spec)
        return [nullcontext() for _ in range(count)]

    def _tabs(labels):
        return [nullcontext() for _ in labels]

    st_mock.columns.side_effect = _columns
    st_mock.tabs.side_effect = _tabs
    st_mock.expander.side_effect = lambda *a, **k: nullcontext()
    st_mock.form.side_effect = lambda *a, **k: nullcontext()
    st_mock.selectbox.side_effect = lambda label, options, index=0, **k: list(options)[index] if list(options) else None
    st_mock.radio.side_effect = lambda label, options, index=0, **k: list(options)[index] if list(options) else None
    st_mock.date_input.side_effect = lambda label, value=None, **k: value or date.today()
    st_mock.multiselect.return_value = []
    st_mock.text_input.return_value = ""
    st_mock.text_area.return_value = ""
    st_mock.number_input.return_value = 250.0
    st_mock.slider.return_value = 85
    st_mock.checkbox.return_value = False
    st_mock.button.return_value = False
    st_mock.form_submit_button.return_value = False
    st_mock.download_button.return_value = False
    st_mock.session_state = {}
    return st_mock


def test_empty_and_populated_pages_render_without_error(temp_db):
    user = db.register_user("UI Tester", "ui@example.com", "UiTester1", db_path=temp_db)
    uid = user["id"]
    cfg = db.get_all_settings(uid, db_path=temp_db)

    # 1. Auth page + Empty User State across all 7 modules
    empty_mock = _make_streamlit_mock()
    empty_tx = db.fetch_transactions_df(uid, db_path=temp_db)
    empty_b = db.fetch_budgets_df(uid, db_path=temp_db)
    empty_info = db.get_database_info(uid, db_path=temp_db)

    with patch.object(auth_module, "st", empty_mock), patch.object(
        auth_module, "get_backend_status", return_value={"label": "Local SQLite (Development Mode)", "is_production": False}
    ):
        auth_module.render_auth_page()

    _render_all_pages_for_user(uid, user, empty_tx, empty_b, cfg, empty_info, empty_mock, temp_db)
    assert empty_mock.plotly_chart.call_count == 0
    assert empty_mock.exception.call_count == 0

    # 2. Populated User State across all 7 modules
    db.add_transaction(uid, "2026-10-01", "Salary", 5500.0, "Income", "Salary", "Bank Transfer", db_path=temp_db)
    db.add_transaction(uid, "2026-10-05", "Rent", 1600.0, "Expense", "Housing & Rent", "Bank Transfer", db_path=temp_db)
    db.add_transaction(uid, "2026-11-01", "Salary", 5500.0, "Income", "Salary", "Bank Transfer", db_path=temp_db)
    db.add_transaction(uid, "2026-11-06", "Groceries", 420.0, "Expense", "Groceries", "Credit Card", db_path=temp_db)
    db.upsert_budget(uid, "Groceries", 350.0, db_path=temp_db)
    db.set_setting(uid, "monthly_budget", "2500.00", db_path=temp_db)

    pop_mock = _make_streamlit_mock()
    pop_tx = db.fetch_transactions_df(uid, db_path=temp_db)
    pop_b = db.fetch_budgets_df(uid, db_path=temp_db)
    pop_cfg = db.get_all_settings(uid, db_path=temp_db)
    pop_info = db.get_database_info(uid, db_path=temp_db)

    _render_all_pages_for_user(uid, user, pop_tx, pop_b, pop_cfg, pop_info, pop_mock, temp_db)
    assert pop_mock.plotly_chart.call_count >= 9
    assert pop_mock.dataframe.call_count >= 8
    assert pop_mock.download_button.call_count >= 4
    assert pop_mock.exception.call_count == 0


def _render_all_pages_for_user(uid, user, tx_df, b_df, cfg, db_info, st_mock, db_path):
    with (
        patch.object(dashboard, "st", st_mock),
        patch.object(dashboard, "get_current_user", return_value=user),
        patch.object(dashboard, "fetch_transactions_df", return_value=tx_df),
        patch.object(dashboard, "fetch_budgets_df", return_value=b_df),
        patch.object(dashboard, "get_all_settings", return_value=cfg),
    ):
        dashboard.render_dashboard(uid)

    with (
        patch.object(transactions, "st", st_mock),
        patch.object(transactions, "fetch_transactions_df", return_value=tx_df),
        patch.object(transactions, "get_all_settings", return_value=cfg),
        patch.object(
            transactions,
            "get_transaction_by_id",
            side_effect=lambda u, tid: db.get_transaction_by_id(u, tid, db_path=db_path),
        ),
    ):
        transactions.render_transactions(uid)

    with (
        patch.object(analytics, "st", st_mock),
        patch.object(analytics, "fetch_transactions_df", return_value=tx_df),
        patch.object(analytics, "get_all_settings", return_value=cfg),
    ):
        analytics.render_analytics(uid)

    with (
        patch.object(budget, "st", st_mock),
        patch.object(budget, "fetch_transactions_df", return_value=tx_df),
        patch.object(budget, "fetch_budgets_df", return_value=b_df),
        patch.object(budget, "get_all_settings", return_value=cfg),
    ):
        budget.render_budget(uid)

    with (
        patch.object(ai_insights, "st", st_mock),
        patch.object(ai_insights, "fetch_transactions_df", return_value=tx_df),
        patch.object(ai_insights, "fetch_budgets_df", return_value=b_df),
        patch.object(ai_insights, "get_all_settings", return_value=cfg),
    ):
        ai_insights.render_ai_insights(uid)

    with (
        patch.object(reports, "st", st_mock),
        patch.object(reports, "get_current_user", return_value=user),
        patch.object(reports, "fetch_transactions_df", return_value=tx_df),
        patch.object(reports, "get_all_settings", return_value=cfg),
    ):
        reports.render_reports(uid)

    with (
        patch.object(settings, "st", st_mock),
        patch.object(settings, "get_user_by_id", return_value=user),
        patch.object(settings, "get_all_settings", return_value=cfg),
        patch.object(settings, "get_database_info", return_value=db_info),
    ):
        settings.render_settings(uid)


def test_app_main_auth_gate_and_sql_adapter(temp_db):
    import app

    assert db._adapt_sql("SELECT * FROM users WHERE id = ?;", True) == "SELECT * FROM users WHERE id = %s;"
    assert db._adapt_sql("SELECT * FROM users WHERE id = ?;", False) == "SELECT * FROM users WHERE id = ?;"

    # Unauthenticated app.main() renders auth portal without touching user data
    st_mock = _make_streamlit_mock()
    with (
        patch.object(app, "init_db", lambda: db.init_db(db_path=temp_db)),
        patch.object(app, "inject_custom_css", lambda: None),
        patch.object(app, "get_current_user", return_value=None),
        patch.object(app, "render_auth_page") as auth_render_mock,
    ):
        app.main()
        auth_render_mock.assert_called_once()

    # Authenticated app.main() routes to the selected dashboard module
    user = db.register_user("App Router", "router@example.com", "RouterPass1", db_path=temp_db)
    st_mock.sidebar = MagicMock()
    st_mock.radio.return_value = "📊  Dashboard"
    with (
        patch.object(app, "st", st_mock),
        patch.object(app, "init_db", lambda: db.init_db(db_path=temp_db)),
        patch.object(app, "inject_custom_css", lambda: None),
        patch.object(app, "get_current_user", return_value=user),
        patch.object(app, "get_user_by_id", return_value=user),
        patch.object(app, "fetch_transactions_df", return_value=db.fetch_transactions_df(user["id"], db_path=temp_db)),
        patch.object(app, "get_all_settings", return_value=db.get_all_settings(user["id"], db_path=temp_db)),
        patch.dict(app.NAV_ROUTES, {"📊  Dashboard": MagicMock()}) as patched_routes,
    ):
        app.main()
        patched_routes["📊  Dashboard"].assert_called_once_with(user["id"])

