"""Multi-user database layer for FinSight AI.

Supports persistent Supabase PostgreSQL (via DATABASE_URL in Streamlit Secrets
or environment variables) for production cloud deployment, with an automatic
local SQLite safe development fallback when no external database is configured.

All user data (transactions, budgets, settings) is strictly isolated by user_id
and never seeded with artificial demo records.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Iterator

import pandas as pd

from utils.auth import (
    hash_password,
    validate_email,
    validate_name,
    validate_password_strength,
    verify_password,
)

DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "finsight.db"
)

VALID_TRANSACTION_TYPES = ("Income", "Expense")

INCOME_CATEGORIES = [
    "Salary",
    "Freelance & Consulting",
    "Investments & Dividends",
    "Bonus & Rewards",
    "Other Income",
]

EXPENSE_CATEGORIES = [
    "Housing & Rent",
    "Groceries",
    "Dining & Coffee",
    "Transportation",
    "Utilities & Internet",
    "Software & Subscriptions",
    "Healthcare",
    "Shopping & Lifestyle",
    "Entertainment",
    "Travel & Leisure",
    "Education",
    "Other Expense",
]

PAYMENT_METHODS = [
    "Bank Transfer",
    "Credit Card",
    "Debit Card",
    "Digital Wallet",
    "Instant Pay",
    "Cash",
]

DEFAULT_SETTINGS: dict[str, str] = {
    "currency": "USD",
    "date_format": "%Y-%m-%d",
    "monthly_budget": "0.00",
    "budget_alert_threshold": "85",
}


class DatabaseError(Exception):
    """Raised when a database operation fails or receives invalid input."""


def _resolve_postgres_url() -> str | None:
    """Resolve an external PostgreSQL connection URI from env or Streamlit Secrets."""
    for env_key in ("DATABASE_URL", "SUPABASE_DB_URL", "POSTGRES_URL"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val

    try:
        import streamlit as st

        secrets = st.secrets
        for key in ("DATABASE_URL", "SUPABASE_DB_URL", "POSTGRES_URL"):
            if key in secrets and str(secrets[key]).strip():
                return str(secrets[key]).strip()
        for section in ("postgres", "database", "supabase"):
            if section in secrets:
                sec = secrets[section]
                if hasattr(sec, "get") and sec.get("url"):
                    return str(sec["url"]).strip()
    except Exception:
        # Streamlit secrets may be absent in CLI/test contexts
        return None

    return None


def _is_postgres_driver_available() -> bool:
    """Return True if psycopg (v3) is installed."""
    try:
        import psycopg  # noqa: F401

        return True
    except ImportError:
        return False


def get_backend_status(db_path: str = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Describe the active storage backend without exposing sensitive credentials."""
    if db_path != DEFAULT_DB_PATH:
        return {
            "backend": "sqlite",
            "label": "SQLite (Isolated Test DB)",
            "is_production": False,
            "configured_external_url": False,
            "driver_installed": _is_postgres_driver_available(),
        }

    pg_url = _resolve_postgres_url()
    driver_ok = _is_postgres_driver_available()
    if pg_url and driver_ok:
        return {
            "backend": "postgresql",
            "label": "Supabase PostgreSQL (Production)",
            "is_production": True,
            "configured_external_url": True,
            "driver_installed": True,
        }

    return {
        "backend": "sqlite",
        "label": "Local SQLite (Development Mode)",
        "is_production": False,
        "configured_external_url": bool(pg_url),
        "driver_installed": driver_ok,
    }


def _should_use_postgres(db_path: str) -> bool:
    return get_backend_status(db_path)["backend"] == "postgresql"


def _require_user_id(user_id: int | None) -> int:
    """Ensure every user-scoped operation carries a valid positive user_id."""
    try:
        uid = int(user_id)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError("Valid authenticated user_id is required.") from exc
    if uid <= 0:
        raise ValueError("Valid authenticated user_id is required.")
    return uid


def _adapt_sql(sql: str, is_pg: bool) -> str:
    """Convert SQLite '?' placeholders to psycopg '%s' placeholders when on Postgres."""
    return sql.replace("?", "%s") if is_pg else sql


def _query_all(
    conn: Any, is_pg: bool, sql: str, params: tuple[Any, ...] | list[Any] = ()
) -> list[dict[str, Any]]:
    cur = conn.execute(_adapt_sql(sql, is_pg), tuple(params))
    rows = cur.fetchall()
    return [dict(r) for r in rows]


def _query_one(
    conn: Any, is_pg: bool, sql: str, params: tuple[Any, ...] | list[Any] = ()
) -> dict[str, Any] | None:
    cur = conn.execute(_adapt_sql(sql, is_pg), tuple(params))
    row = cur.fetchone()
    return dict(row) if row is not None else None


def _execute(
    conn: Any, is_pg: bool, sql: str, params: tuple[Any, ...] | list[Any] = ()
) -> int:
    cur = conn.execute(_adapt_sql(sql, is_pg), tuple(params))
    return int(cur.rowcount or 0)


def _insert_returning_id(
    conn: Any, is_pg: bool, sql: str, params: tuple[Any, ...] | list[Any] = ()
) -> int:
    if is_pg:
        pg_sql = _adapt_sql(sql.rstrip().rstrip(";"), True) + " RETURNING id;"
        row = conn.execute(pg_sql, tuple(params)).fetchone()
        return int(row["id"])
    cur = conn.execute(sql, tuple(params))
    return int(cur.lastrowid)


@contextmanager
def get_connection(
    db_path: str = DEFAULT_DB_PATH,
) -> Iterator[tuple[Any, bool]]:
    """Yield `(connection, is_postgres)` with automatic commit/rollback."""
    if _should_use_postgres(db_path):
        import psycopg
        from psycopg.rows import dict_row

        pg_url = _resolve_postgres_url()
        if not pg_url:
            raise DatabaseError("PostgreSQL connection URL is not configured.")
        try:
            conn = psycopg.connect(pg_url, row_factory=dict_row)
        except Exception as exc:
            raise DatabaseError(f"PostgreSQL connection failed: {exc}") from exc

        try:
            yield conn, True
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if isinstance(exc, (DatabaseError, ValueError)):
                raise
            raise DatabaseError(f"PostgreSQL operation failed: {exc}") from exc
        finally:
            conn.close()
        return

    parent_dir = os.path.dirname(os.path.abspath(db_path))
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn, False
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"SQLite operation failed: {exc}") from exc
    finally:
        conn.close()


def _migrate_legacy_sqlite_schema(conn: sqlite3.Connection) -> None:
    """Drop legacy v1 single-user demo tables if they lack user_id isolation."""
    tx_table = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='transactions';"
    ).fetchone()
    if tx_table is not None:
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(transactions);").fetchall()
        }
        if "user_id" not in cols:
            conn.execute("DROP TABLE IF EXISTS transactions;")
            conn.execute("DROP TABLE IF EXISTS budgets;")
            conn.execute("DROP TABLE IF EXISTS settings;")


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create multi-user schema if missing. Never seeds sample or demo records."""
    with get_connection(db_path) as (conn, is_pg):
        if not is_pg:
            _migrate_legacy_sqlite_schema(conn)

        pk_def = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
        amt_def = "DOUBLE PRECISION" if is_pg else "REAL"
        ts_def = "TIMESTAMP" if is_pg else "TEXT"

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS users (
                id {pk_def},
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at {ts_def} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at {ts_def} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_login_at {ts_def}
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_users_email
            ON users (email);
            """
        )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS transactions (
                id {pk_def},
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                date TEXT NOT NULL,
                description TEXT NOT NULL,
                amount {amt_def} NOT NULL CHECK (amount > 0),
                type TEXT NOT NULL CHECK (type IN ('Income', 'Expense')),
                category TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at {ts_def} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at {ts_def} NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_user_date
            ON transactions (user_id, date DESC);
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_user_type_cat
            ON transactions (user_id, type, category);
            """
        )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS budgets (
                id {pk_def},
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                category TEXT NOT NULL,
                monthly_limit {amt_def} NOT NULL CHECK (monthly_limit > 0),
                updated_at {ts_def} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (user_id, category)
            );
            """
        )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                updated_at {ts_def} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, key)
            );
            """
        )


# ---------------------------------------------------------------------------
# USER AUTHENTICATION & PROFILE OPERATIONS
# ---------------------------------------------------------------------------


def register_user(
    name: str,
    email: str,
    password: str,
    currency: str = "USD",
    db_path: str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Create a new user account with salted scrypt password hash and empty ledger."""
    clean_name = validate_name(name)
    clean_email = validate_email(email)
    validate_password_strength(password)
    pw_hash = hash_password(password)
    clean_currency = (currency or "USD").strip().upper()[:5] or "USD"

    with get_connection(db_path) as (conn, is_pg):
        existing = _query_one(
            conn,
            is_pg,
            "SELECT id FROM users WHERE email = ?;",
            (clean_email,),
        )
        if existing is not None:
            raise ValueError("An account with this email already exists.")

        user_id = _insert_returning_id(
            conn,
            is_pg,
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?);
            """,
            (clean_name, clean_email, pw_hash),
        )

        defaults = dict(DEFAULT_SETTINGS)
        defaults["currency"] = clean_currency
        for key, value in defaults.items():
            _execute(
                conn,
                is_pg,
                """
                INSERT INTO user_settings (user_id, key, value)
                VALUES (?, ?, ?)
                ON CONFLICT (user_id, key) DO NOTHING;
                """,
                (user_id, key, value),
            )

        user_row = _query_one(
            conn,
            is_pg,
            "SELECT id, name, email, created_at FROM users WHERE id = ?;",
            (user_id,),
        )
        return {
            "id": int(user_row["id"]),
            "name": str(user_row["name"]),
            "email": str(user_row["email"]),
            "created_at": str(user_row["created_at"]),
        }


def authenticate_user(
    email: str,
    password: str,
    db_path: str = DEFAULT_DB_PATH,
) -> dict[str, Any] | None:
    """Authenticate a user by email and password. Returns sanitized user dict or None."""
    try:
        clean_email = validate_email(email)
    except ValueError:
        return None
    if not password:
        return None

    with get_connection(db_path) as (conn, is_pg):
        row = _query_one(
            conn,
            is_pg,
            """
            SELECT id, name, email, password_hash, created_at
            FROM users
            WHERE email = ?;
            """,
            (clean_email,),
        )
        if row is None or not verify_password(password, str(row["password_hash"])):
            return None

        _execute(
            conn,
            is_pg,
            "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?;",
            (int(row["id"]),),
        )

        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "email": str(row["email"]),
            "created_at": str(row["created_at"]),
        }


def get_user_by_id(
    user_id: int, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Fetch public profile attributes for an authenticated user."""
    uid = _require_user_id(user_id)
    with get_connection(db_path) as (conn, is_pg):
        row = _query_one(
            conn,
            is_pg,
            """
            SELECT id, name, email, created_at, updated_at, last_login_at
            FROM users
            WHERE id = ?;
            """,
            (uid,),
        )
        if row is None:
            return None
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "email": str(row["email"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
            "last_login_at": str(row["last_login_at"]) if row.get("last_login_at") else None,
        }


def update_user_profile(
    user_id: int, name: str, db_path: str = DEFAULT_DB_PATH
) -> bool:
    """Update the authenticated user's display name."""
    uid = _require_user_id(user_id)
    clean_name = validate_name(name)
    with get_connection(db_path) as (conn, is_pg):
        updated = _execute(
            conn,
            is_pg,
            """
            UPDATE users
            SET name = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (clean_name, uid),
        )
        return updated > 0


def change_user_password(
    user_id: int,
    current_password: str,
    new_password: str,
    confirm_password: str,
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    """Verify current password and update to a new salted scrypt hash."""
    uid = _require_user_id(user_id)
    validate_password_strength(new_password)
    if new_password != confirm_password:
        raise ValueError("New passwords do not match.")

    with get_connection(db_path) as (conn, is_pg):
        row = _query_one(
            conn,
            is_pg,
            "SELECT password_hash FROM users WHERE id = ?;",
            (uid,),
        )
        if row is None or not verify_password(current_password, str(row["password_hash"])):
            raise ValueError("Current password is incorrect.")

        new_hash = hash_password(new_password)
        _execute(
            conn,
            is_pg,
            """
            UPDATE users
            SET password_hash = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (new_hash, uid),
        )


# ---------------------------------------------------------------------------
# USER-SCOPED TRANSACTION CRUD
# ---------------------------------------------------------------------------


def validate_transaction_payload(
    tx_date: str | date,
    description: str,
    amount: float,
    tx_type: str,
    category: str,
    payment_method: str,
    notes: str = "",
) -> dict[str, Any]:
    """Validate and normalize transaction fields before persistence."""
    if isinstance(tx_date, datetime):
        iso_date = tx_date.date().isoformat()
    elif isinstance(tx_date, date):
        iso_date = tx_date.isoformat()
    elif isinstance(tx_date, str):
        cleaned_date = tx_date.strip()
        try:
            iso_date = date.fromisoformat(cleaned_date).isoformat()
        except ValueError as exc:
            raise ValueError("Date must be a valid YYYY-MM-DD value.") from exc
    else:
        raise ValueError("Invalid transaction date.")

    clean_desc = (description or "").strip()
    if len(clean_desc) < 2:
        raise ValueError("Description must be at least 2 characters long.")
    if len(clean_desc) > 160:
        raise ValueError("Description must be 160 characters or fewer.")

    try:
        numeric_amount = round(float(amount), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Amount must be a valid number.") from exc
    if numeric_amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    clean_type = (tx_type or "").strip()
    if clean_type not in VALID_TRANSACTION_TYPES:
        raise ValueError(f"Type must be one of {VALID_TRANSACTION_TYPES}.")

    clean_category = (category or "").strip()
    if not clean_category:
        raise ValueError("Category is required.")

    clean_method = (payment_method or "").strip()
    if not clean_method:
        raise ValueError("Payment method is required.")

    clean_notes = (notes or "").strip()[:500]

    return {
        "date": iso_date,
        "description": clean_desc,
        "amount": numeric_amount,
        "type": clean_type,
        "category": clean_category,
        "payment_method": clean_method,
        "notes": clean_notes,
    }


def add_transaction(
    user_id: int,
    tx_date: str | date,
    description: str,
    amount: float,
    tx_type: str,
    category: str,
    payment_method: str = "Bank Transfer",
    notes: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    """Validate and insert a transaction owned by `user_id`."""
    uid = _require_user_id(user_id)
    payload = validate_transaction_payload(
        tx_date, description, amount, tx_type, category, payment_method, notes
    )
    with get_connection(db_path) as (conn, is_pg):
        return _insert_returning_id(
            conn,
            is_pg,
            """
            INSERT INTO transactions (user_id, date, description, amount, type, category, payment_method, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                uid,
                payload["date"],
                payload["description"],
                payload["amount"],
                payload["type"],
                payload["category"],
                payload["payment_method"],
                payload["notes"],
            ),
        )


def update_transaction(
    user_id: int,
    transaction_id: int,
    tx_date: str | date,
    description: str,
    amount: float,
    tx_type: str,
    category: str,
    payment_method: str,
    notes: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> bool:
    """Update a transaction only if it belongs to `user_id`."""
    uid = _require_user_id(user_id)
    payload = validate_transaction_payload(
        tx_date, description, amount, tx_type, category, payment_method, notes
    )
    with get_connection(db_path) as (conn, is_pg):
        updated = _execute(
            conn,
            is_pg,
            """
            UPDATE transactions
            SET date = ?,
                description = ?,
                amount = ?,
                type = ?,
                category = ?,
                payment_method = ?,
                notes = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?;
            """,
            (
                payload["date"],
                payload["description"],
                payload["amount"],
                payload["type"],
                payload["category"],
                payload["payment_method"],
                payload["notes"],
                int(transaction_id),
                uid,
            ),
        )
        return updated > 0


def delete_transaction(
    user_id: int, transaction_id: int, db_path: str = DEFAULT_DB_PATH
) -> bool:
    """Delete a transaction only if it belongs to `user_id`."""
    uid = _require_user_id(user_id)
    with get_connection(db_path) as (conn, is_pg):
        deleted = _execute(
            conn,
            is_pg,
            "DELETE FROM transactions WHERE id = ? AND user_id = ?;",
            (int(transaction_id), uid),
        )
        return deleted > 0


def get_transaction_by_id(
    user_id: int, transaction_id: int, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Fetch a single transaction owned by `user_id`, or None if inaccessible."""
    uid = _require_user_id(user_id)
    with get_connection(db_path) as (conn, is_pg):
        row = _query_one(
            conn,
            is_pg,
            """
            SELECT id, user_id, date, description, amount, type, category,
                   payment_method, notes, created_at, updated_at
            FROM transactions
            WHERE id = ? AND user_id = ?;
            """,
            (int(transaction_id), uid),
        )
        return row


def fetch_transactions_df(
    user_id: int,
    start_date: str | date | None = None,
    end_date: str | date | None = None,
    tx_type: str | None = None,
    category: str | None = None,
    search_query: str | None = None,
    db_path: str = DEFAULT_DB_PATH,
) -> pd.DataFrame:
    """Query transactions strictly scoped to `user_id` with optional filters."""
    uid = _require_user_id(user_id)
    clauses: list[str] = ["user_id = ?"]
    params: list[Any] = [uid]

    if start_date is not None:
        start_str = start_date.isoformat() if isinstance(start_date, date) else str(start_date)
        clauses.append("date >= ?")
        params.append(start_str)

    if end_date is not None:
        end_str = end_date.isoformat() if isinstance(end_date, date) else str(end_date)
        clauses.append("date <= ?")
        params.append(end_str)

    if tx_type and tx_type != "All":
        clauses.append("type = ?")
        params.append(tx_type)

    if category and category != "All":
        clauses.append("category = ?")
        params.append(category)

    if search_query and search_query.strip():
        like = f"%{search_query.strip()}%"
        clauses.append(
            "(LOWER(description) LIKE LOWER(?) OR LOWER(category) LIKE LOWER(?) "
            "OR LOWER(payment_method) LIKE LOWER(?) OR LOWER(notes) LIKE LOWER(?))"
        )
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}"
    query = f"""
        SELECT id, date, description, amount, type, category, payment_method, notes
        FROM transactions
        {where_sql}
        ORDER BY date DESC, id DESC;
    """

    with get_connection(db_path) as (conn, is_pg):
        rows = _query_all(conn, is_pg, query, params)

    columns = [
        "id",
        "date",
        "description",
        "amount",
        "type",
        "category",
        "payment_method",
        "notes",
    ]
    if not rows:
        df = pd.DataFrame(columns=columns)
        df["amount"] = df["amount"].astype(float)
        return df

    df = pd.DataFrame(rows, columns=columns)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    return df


# ---------------------------------------------------------------------------
# USER-SCOPED BUDGET CRUD
# ---------------------------------------------------------------------------


def fetch_budgets_df(
    user_id: int, db_path: str = DEFAULT_DB_PATH
) -> pd.DataFrame:
    """Return all category budgets owned by `user_id`."""
    uid = _require_user_id(user_id)
    with get_connection(db_path) as (conn, is_pg):
        rows = _query_all(
            conn,
            is_pg,
            """
            SELECT id, category, monthly_limit, updated_at
            FROM budgets
            WHERE user_id = ?
            ORDER BY category ASC;
            """,
            (uid,),
        )

    columns = ["id", "category", "monthly_limit", "updated_at"]
    if not rows:
        df = pd.DataFrame(columns=columns)
        df["monthly_limit"] = df["monthly_limit"].astype(float)
        return df

    df = pd.DataFrame(rows, columns=columns)
    df["monthly_limit"] = pd.to_numeric(df["monthly_limit"], errors="coerce").fillna(0.0)
    return df


def upsert_budget(
    user_id: int,
    category: str,
    monthly_limit: float,
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    """Create or update a category monthly budget strictly for `user_id`."""
    uid = _require_user_id(user_id)
    clean_category = (category or "").strip()
    if not clean_category:
        raise ValueError("Budget category is required.")

    try:
        limit_val = round(float(monthly_limit), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Budget limit must be a valid number.") from exc
    if limit_val <= 0:
        raise ValueError("Budget limit must be greater than zero.")

    with get_connection(db_path) as (conn, is_pg):
        _execute(
            conn,
            is_pg,
            """
            INSERT INTO budgets (user_id, category, monthly_limit, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT (user_id, category) DO UPDATE SET
                monthly_limit = excluded.monthly_limit,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (uid, clean_category, limit_val),
        )
        row = _query_one(
            conn,
            is_pg,
            "SELECT id FROM budgets WHERE user_id = ? AND category = ?;",
            (uid, clean_category),
        )
        return int(row["id"])


def update_budget_by_id(
    user_id: int,
    budget_id: int,
    category: str,
    monthly_limit: float,
    db_path: str = DEFAULT_DB_PATH,
) -> bool:
    """Update a budget row only if it belongs to `user_id`."""
    uid = _require_user_id(user_id)
    clean_category = (category or "").strip()
    if not clean_category:
        raise ValueError("Budget category is required.")
    try:
        limit_val = round(float(monthly_limit), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Budget limit must be a valid number.") from exc
    if limit_val <= 0:
        raise ValueError("Budget limit must be greater than zero.")

    with get_connection(db_path) as (conn, is_pg):
        updated = _execute(
            conn,
            is_pg,
            """
            UPDATE budgets
            SET category = ?, monthly_limit = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?;
            """,
            (clean_category, limit_val, int(budget_id), uid),
        )
        return updated > 0


def delete_budget(
    user_id: int, budget_id: int, db_path: str = DEFAULT_DB_PATH
) -> bool:
    """Delete a category budget only if it belongs to `user_id`."""
    uid = _require_user_id(user_id)
    with get_connection(db_path) as (conn, is_pg):
        deleted = _execute(
            conn,
            is_pg,
            "DELETE FROM budgets WHERE id = ? AND user_id = ?;",
            (int(budget_id), uid),
        )
        return deleted > 0


# ---------------------------------------------------------------------------
# USER-SCOPED SETTINGS & DIAGNOSTICS
# ---------------------------------------------------------------------------


def get_all_settings(
    user_id: int, db_path: str = DEFAULT_DB_PATH
) -> dict[str, str]:
    """Retrieve all preference settings for `user_id` merged with defaults."""
    uid = _require_user_id(user_id)
    settings = dict(DEFAULT_SETTINGS)
    with get_connection(db_path) as (conn, is_pg):
        rows = _query_all(
            conn,
            is_pg,
            "SELECT key, value FROM user_settings WHERE user_id = ?;",
            (uid,),
        )
    for row in rows:
        settings[str(row["key"])] = str(row["value"])
    return settings


def get_setting(
    user_id: int,
    key: str,
    default: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> str:
    """Retrieve a single preference setting for `user_id`."""
    uid = _require_user_id(user_id)
    with get_connection(db_path) as (conn, is_pg):
        row = _query_one(
            conn,
            is_pg,
            "SELECT value FROM user_settings WHERE user_id = ? AND key = ?;",
            (uid, key),
        )
    if row is not None:
        return str(row["value"])
    return DEFAULT_SETTINGS.get(key, default)


def set_setting(
    user_id: int,
    key: str,
    value: str,
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    """Persist a user preference key-value pair."""
    uid = _require_user_id(user_id)
    clean_key = (key or "").strip()
    if not clean_key:
        raise ValueError("Setting key cannot be empty.")
    with get_connection(db_path) as (conn, is_pg):
        _execute(
            conn,
            is_pg,
            """
            INSERT INTO user_settings (user_id, key, value, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT (user_id, key) DO UPDATE SET
                value = excluded.value,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (uid, clean_key, str(value)),
        )


def get_database_info(
    user_id: int, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any]:
    """Return user-scoped storage diagnostics and backend mode metadata."""
    uid = _require_user_id(user_id)
    backend_info = get_backend_status(db_path)
    is_pg_mode = backend_info["backend"] == "postgresql"

    size_kb = 0.0
    location_label = "External Supabase PostgreSQL"
    if not is_pg_mode:
        abs_path = os.path.abspath(db_path)
        size_bytes = os.path.getsize(abs_path) if os.path.exists(abs_path) else 0
        size_kb = round(size_bytes / 1024, 2)
        location_label = abs_path

    with get_connection(db_path) as (conn, is_pg):
        tx_row = _query_one(
            conn,
            is_pg,
            "SELECT COUNT(*) AS cnt FROM transactions WHERE user_id = ?;",
            (uid,),
        )
        b_row = _query_one(
            conn,
            is_pg,
            "SELECT COUNT(*) AS cnt FROM budgets WHERE user_id = ?;",
            (uid,),
        )
        s_row = _query_one(
            conn,
            is_pg,
            "SELECT COUNT(*) AS cnt FROM user_settings WHERE user_id = ?;",
            (uid,),
        )
        bounds = _query_one(
            conn,
            is_pg,
            "SELECT MIN(date) AS min_d, MAX(date) AS max_d FROM transactions WHERE user_id = ?;",
            (uid,),
        )

    return {
        "backend": backend_info["backend"],
        "backend_label": backend_info["label"],
        "is_production": backend_info["is_production"],
        "db_location": location_label,
        "size_kb": size_kb,
        "transaction_count": int(tx_row["cnt"]) if tx_row else 0,
        "budget_count": int(b_row["cnt"]) if b_row else 0,
        "settings_count": int(s_row["cnt"]) if s_row else 0,
        "earliest_transaction": bounds["min_d"] if bounds else None,
        "latest_transaction": bounds["max_d"] if bounds else None,
    }
