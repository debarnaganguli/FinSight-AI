"""SQLite database layer for FinSight AI.

Handles schema creation, parameterized CRUD operations for transactions,
budgets, and user settings, plus one-time realistic sample data seeding.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Iterator

import pandas as pd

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
    "monthly_budget": "4200.00",
    "budget_alert_threshold": "85",
}


class DatabaseError(Exception):
    """Raised when a database operation fails or receives invalid input."""


@contextmanager
def get_connection(db_path: str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with row factory and foreign keys."""
    parent_dir = os.path.dirname(os.path.abspath(db_path))
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"SQLite operation failed: {exc}") from exc
    finally:
        conn.close()


def init_db(db_path: str = DEFAULT_DB_PATH, seed_sample: bool = True) -> None:
    """Create tables if missing and seed sample data on first initialization."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                description TEXT NOT NULL,
                amount REAL NOT NULL CHECK (amount > 0),
                type TEXT NOT NULL CHECK (type IN ('Income', 'Expense')),
                category TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_date
            ON transactions (date DESC);
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_type_category
            ON transactions (type, category);
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL UNIQUE,
                monthly_limit REAL NOT NULL CHECK (monthly_limit > 0),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO settings (key, value)
                VALUES (?, ?);
                """,
                (key, value),
            )

        if seed_sample:
            seeded_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'sample_seeded';"
            ).fetchone()
            tx_count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM transactions;"
            ).fetchone()

            if seeded_row is None and tx_count_row["cnt"] == 0:
                _seed_initial_data(conn)
                conn.execute(
                    """
                    INSERT OR REPLACE INTO settings (key, value, updated_at)
                    VALUES ('sample_seeded', '1', datetime('now'));
                    """
                )


def _shift_month(anchor: date, months_back: int, day: int) -> str:
    """Return an ISO date string shifted backward by `months_back` months."""
    year = anchor.year
    month = anchor.month - months_back
    while month <= 0:
        month += 12
        year -= 1
    # Clamp day to valid calendar day for target month
    if month == 12:
        next_month_first = date(year + 1, 1, 1)
    else:
        next_month_first = date(year, month + 1, 1)
    last_day = (next_month_first - timedelta(days=1)).day
    safe_day = min(max(day, 1), last_day)
    target = date(year, month, safe_day)
    if target > anchor:
        target = anchor
    return target.isoformat()


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    """Insert 6 months of realistic multi-category transactions and budgets."""
    today = date.today()

    # Monthly recurring and variable templates across 6 months (5 months ago -> current month)
    sample_records: list[tuple[str, str, float, str, str, str, str]] = []

    monthly_templates = [
        # (months_back, day, description, amount, type, category, payment_method, notes)
        # --- 5 months ago ---
        (5, 1, "TechCorp Monthly Payroll", 5800.00, "Income", "Salary", "Bank Transfer", "Primary salary deposit"),
        (5, 12, "Dividend Payout - Index ETF", 185.00, "Income", "Investments & Dividends", "Bank Transfer", "Quarterly distribution"),
        (5, 2, "Skyline Apartments Rent", 1650.00, "Expense", "Housing & Rent", "Bank Transfer", "Monthly lease"),
        (5, 4, "Whole Foods Market", 245.50, "Expense", "Groceries", "Credit Card", "Weekly essentials"),
        (5, 8, "Fiber Internet & Electric", 162.40, "Expense", "Utilities & Internet", "Debit Card", "Auto-pay utilities"),
        (5, 11, "Metro Transit Pass", 95.00, "Expense", "Transportation", "Digital Wallet", "Monthly commuter pass"),
        (5, 15, "Trader Joe's Grocery Run", 198.20, "Expense", "Groceries", "Debit Card", "Pantry restock"),
        (5, 18, "Cloud & Streaming Bundle", 64.99, "Expense", "Software & Subscriptions", "Credit Card", "Productivity & media"),
        (5, 21, "Blue Bottle & Bistro", 112.80, "Expense", "Dining & Coffee", "Credit Card", "Client coffee & dinner"),
        (5, 25, "Pharmacy & Wellness", 78.00, "Expense", "Healthcare", "Debit Card", "Prescriptions"),
        (5, 27, "Cinema & Live Music", 86.00, "Expense", "Entertainment", "Digital Wallet", "Weekend outing"),

        # --- 4 months ago ---
        (4, 1, "TechCorp Monthly Payroll", 5800.00, "Income", "Salary", "Bank Transfer", "Primary salary deposit"),
        (4, 16, "UX Advisory Retainer", 650.00, "Income", "Freelance & Consulting", "Bank Transfer", "Product audit engagement"),
        (4, 2, "Skyline Apartments Rent", 1650.00, "Expense", "Housing & Rent", "Bank Transfer", "Monthly lease"),
        (4, 5, "Fresh Market Groceries", 262.10, "Expense", "Groceries", "Credit Card", "Fresh produce & staples"),
        (4, 7, "City Power & Fiber", 158.90, "Expense", "Utilities & Internet", "Debit Card", "Monthly utility bill"),
        (4, 10, "Rideshare & Fuel", 128.40, "Expense", "Transportation", "Credit Card", "Airport & city trips"),
        (4, 14, "Artisan Cafe & Sushi", 148.60, "Expense", "Dining & Coffee", "Credit Card", "Team lunch & dinner"),
        (4, 19, "Whole Foods Market", 214.30, "Expense", "Groceries", "Debit Card", "Household groceries"),
        (4, 20, "Cloud & AI Tools", 79.00, "Expense", "Software & Subscriptions", "Credit Card", "Developer subscriptions"),
        (4, 24, "Running Shoes & Apparel", 174.50, "Expense", "Shopping & Lifestyle", "Credit Card", "Seasonal gear"),
        (4, 28, "Online Course Renewal", 49.00, "Expense", "Education", "Debit Card", "Data engineering track"),

        # --- 3 months ago ---
        (3, 1, "TechCorp Monthly Payroll", 5800.00, "Income", "Salary", "Bank Transfer", "Primary salary deposit"),
        (3, 14, "Performance Spot Bonus", 450.00, "Income", "Bonus & Rewards", "Bank Transfer", "Q3 delivery bonus"),
        (3, 2, "Skyline Apartments Rent", 1650.00, "Expense", "Housing & Rent", "Bank Transfer", "Monthly lease"),
        (3, 5, "Whole Foods Market", 254.00, "Expense", "Groceries", "Credit Card", "Weekly groceries"),
        (3, 8, "Utilities & Mobile Plan", 171.25, "Expense", "Utilities & Internet", "Debit Card", "Electric, fiber, mobile"),
        (3, 12, "Dental Checkup", 145.00, "Expense", "Healthcare", "Credit Card", "Routine cleaning"),
        (3, 15, "Boutique Hotel Weekend", 385.00, "Expense", "Travel & Leisure", "Credit Card", "Regional getaway"),
        (3, 18, "Neighborhood Market", 210.45, "Expense", "Groceries", "Debit Card", "Meal prep"),
        (3, 21, "Cloud & Streaming Bundle", 68.99, "Expense", "Software & Subscriptions", "Credit Card", "SaaS renewals"),
        (3, 23, "Steakhouse & Espresso Bar", 164.20, "Expense", "Dining & Coffee", "Credit Card", "Anniversary dinner"),
        (3, 26, "Metro & Rideshare", 114.00, "Expense", "Transportation", "Instant Pay", "Commute & rides"),

        # --- 2 months ago ---
        (2, 1, "TechCorp Monthly Payroll", 6000.00, "Income", "Salary", "Bank Transfer", "Annual merit adjustment"),
        (2, 11, "Dividend Payout - Index ETF", 192.50, "Income", "Investments & Dividends", "Bank Transfer", "Quarterly distribution"),
        (2, 19, "Analytics Workshop", 520.00, "Income", "Freelance & Consulting", "Bank Transfer", "Guest workshop fee"),
        (2, 2, "Skyline Apartments Rent", 1650.00, "Expense", "Housing & Rent", "Bank Transfer", "Monthly lease"),
        (2, 4, "Organic Grocer", 272.80, "Expense", "Groceries", "Credit Card", "Groceries & supplies"),
        (2, 7, "Fiber & Energy Utility", 166.00, "Expense", "Utilities & Internet", "Debit Card", "Monthly utilities"),
        (2, 10, "Commuter Rail & Fuel", 132.50, "Expense", "Transportation", "Digital Wallet", "Transport"),
        (2, 14, "Bistro & Coffee Roasters", 156.90, "Expense", "Dining & Coffee", "Credit Card", "Weekend dining"),
        (2, 17, "Software & Cloud Suite", 84.00, "Expense", "Software & Subscriptions", "Credit Card", "Dev & storage tools"),
        (2, 20, "Fresh Harvest Market", 229.60, "Expense", "Groceries", "Debit Card", "Weekly groceries"),
        (2, 23, "Home Office Desk Lamp", 139.00, "Expense", "Shopping & Lifestyle", "Credit Card", "Workspace upgrade"),
        (2, 27, "Concert Tickets", 142.00, "Expense", "Entertainment", "Credit Card", "Live show"),

        # --- 1 month ago ---
        (1, 1, "TechCorp Monthly Payroll", 6000.00, "Income", "Salary", "Bank Transfer", "Primary salary deposit"),
        (1, 18, "FinTech Architecture Review", 780.00, "Income", "Freelance & Consulting", "Bank Transfer", "Advisory sprint"),
        (1, 2, "Skyline Apartments Rent", 1650.00, "Expense", "Housing & Rent", "Bank Transfer", "Monthly lease"),
        (1, 5, "Whole Foods Market", 268.40, "Expense", "Groceries", "Credit Card", "Weekly groceries"),
        (1, 8, "Electric, Gas & Fiber", 184.30, "Expense", "Utilities & Internet", "Debit Card", "Autumn heating + fiber"),
        (1, 11, "Transit & Rideshare", 122.00, "Expense", "Transportation", "Instant Pay", "Monthly commute"),
        (1, 14, "Omakase & Specialty Coffee", 215.75, "Expense", "Dining & Coffee", "Credit Card", "Client dinner & cafes"),
        (1, 17, "Trader Joe's Market", 236.10, "Expense", "Groceries", "Debit Card", "Pantry & produce"),
        (1, 20, "SaaS & AI Subscriptions", 89.00, "Expense", "Software & Subscriptions", "Credit Card", "Monthly tools"),
        (1, 22, "Ergonomic Chair Upgrade", 295.00, "Expense", "Shopping & Lifestyle", "Credit Card", "Home office chair"),
        (1, 25, "Vision & Optical Care", 160.00, "Expense", "Healthcare", "Debit Card", "Annual eye exam"),
        (1, 28, "Streaming & Museum Pass", 94.00, "Expense", "Entertainment", "Digital Wallet", "Cultural pass"),

        # --- Current month (anchored <= today) ---
        (0, 1, "TechCorp Monthly Payroll", 6000.00, "Income", "Salary", "Bank Transfer", "Primary salary deposit"),
        (0, 2, "Skyline Apartments Rent", 1650.00, "Expense", "Housing & Rent", "Bank Transfer", "Monthly lease"),
        (0, 3, "Whole Foods Market", 284.60, "Expense", "Groceries", "Credit Card", "Weekly groceries"),
        (0, 5, "Electric & Fiber Internet", 176.50, "Expense", "Utilities & Internet", "Debit Card", "Monthly utilities"),
        (0, 6, "Metro Pass & Rideshare", 138.00, "Expense", "Transportation", "Digital Wallet", "Transit + airport ride"),
        (0, 8, "Artisan Dining & Coffee", 342.40, "Expense", "Dining & Coffee", "Credit Card", "Hosting & cafe visits"),
        (0, 10, "SaaS & Cloud Subscriptions", 94.00, "Expense", "Software & Subscriptions", "Credit Card", "Productivity suite"),
        (0, 12, "Freelance Dashboard Audit", 550.00, "Income", "Freelance & Consulting", "Bank Transfer", "Design consultation"),
        (0, 14, "Fresh Market Groceries", 248.90, "Expense", "Groceries", "Debit Card", "Household food"),
        (0, 16, "Winter Jacket & Electronics", 418.00, "Expense", "Shopping & Lifestyle", "Credit Card", "Seasonal wardrobe & hub"),
        (0, 18, "Flight & Hotel Deposit", 510.00, "Expense", "Travel & Leisure", "Credit Card", "Upcoming holiday trip"),
        (0, 20, "Pharmacy & Fitness", 112.00, "Expense", "Healthcare", "Debit Card", "Supplements & gym"),
    ]

    for months_back, day, desc, amount, tx_type, category, method, notes in monthly_templates:
        tx_date = _shift_month(today, months_back, day)
        sample_records.append((tx_date, desc, amount, tx_type, category, method, notes))

    conn.executemany(
        """
        INSERT INTO transactions (date, description, amount, type, category, payment_method, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        sample_records,
    )

    sample_budgets = [
        ("Housing & Rent", 1700.00),
        ("Groceries", 550.00),
        ("Dining & Coffee", 260.00),
        ("Transportation", 180.00),
        ("Utilities & Internet", 200.00),
        ("Software & Subscriptions", 100.00),
        ("Healthcare", 150.00),
        ("Shopping & Lifestyle", 300.00),
        ("Travel & Leisure", 400.00),
        ("Entertainment", 150.00),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO budgets (category, monthly_limit)
        VALUES (?, ?);
        """,
        sample_budgets,
    )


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
    tx_date: str | date,
    description: str,
    amount: float,
    tx_type: str,
    category: str,
    payment_method: str,
    notes: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    """Validate and insert a new transaction, returning its database ID."""
    payload = validate_transaction_payload(
        tx_date, description, amount, tx_type, category, payment_method, notes
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO transactions (date, description, amount, type, category, payment_method, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload["date"],
                payload["description"],
                payload["amount"],
                payload["type"],
                payload["category"],
                payload["payment_method"],
                payload["notes"],
            ),
        )
        return int(cursor.lastrowid)


def update_transaction(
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
    """Update an existing transaction by ID. Returns True if a row was updated."""
    payload = validate_transaction_payload(
        tx_date, description, amount, tx_type, category, payment_method, notes
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE transactions
            SET date = ?,
                description = ?,
                amount = ?,
                type = ?,
                category = ?,
                payment_method = ?,
                notes = ?,
                updated_at = datetime('now')
            WHERE id = ?;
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
            ),
        )
        return cursor.rowcount > 0


def delete_transaction(transaction_id: int, db_path: str = DEFAULT_DB_PATH) -> bool:
    """Delete a transaction by ID. Returns True if a row was deleted."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM transactions WHERE id = ?;",
            (int(transaction_id),),
        )
        return cursor.rowcount > 0


def get_transaction_by_id(
    transaction_id: int, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Fetch a single transaction as a dict, or None if not found."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, date, description, amount, type, category, payment_method, notes,
                   created_at, updated_at
            FROM transactions
            WHERE id = ?;
            """,
            (int(transaction_id),),
        ).fetchone()
        return dict(row) if row else None


def fetch_transactions_df(
    start_date: str | date | None = None,
    end_date: str | date | None = None,
    tx_type: str | None = None,
    category: str | None = None,
    search_query: str | None = None,
    db_path: str = DEFAULT_DB_PATH,
) -> pd.DataFrame:
    """Query transactions with optional filters and return a typed DataFrame."""
    clauses: list[str] = []
    params: list[Any] = []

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
        clauses.append("(description LIKE ? OR category LIKE ? OR payment_method LIKE ? OR notes LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT id, date, description, amount, type, category, payment_method, notes
        FROM transactions
        {where_sql}
        ORDER BY date DESC, id DESC;
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    columns = ["id", "date", "description", "amount", "type", "category", "payment_method", "notes"]
    if not rows:
        df = pd.DataFrame(columns=columns)
        df["amount"] = df["amount"].astype(float)
        return df

    df = pd.DataFrame([dict(r) for r in rows], columns=columns)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    return df


def fetch_budgets_df(db_path: str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Return all category budgets sorted alphabetically by category."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, category, monthly_limit, updated_at
            FROM budgets
            ORDER BY category ASC;
            """
        ).fetchall()

    columns = ["id", "category", "monthly_limit", "updated_at"]
    if not rows:
        df = pd.DataFrame(columns=columns)
        df["monthly_limit"] = df["monthly_limit"].astype(float)
        return df

    df = pd.DataFrame([dict(r) for r in rows], columns=columns)
    df["monthly_limit"] = pd.to_numeric(df["monthly_limit"], errors="coerce").fillna(0.0)
    return df


def upsert_budget(
    category: str, monthly_limit: float, db_path: str = DEFAULT_DB_PATH
) -> int:
    """Create or update a monthly budget limit for an expense category."""
    clean_category = (category or "").strip()
    if not clean_category:
        raise ValueError("Budget category is required.")

    try:
        limit_val = round(float(monthly_limit), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Budget limit must be a valid number.") from exc
    if limit_val <= 0:
        raise ValueError("Budget limit must be greater than zero.")

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO budgets (category, monthly_limit, updated_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(category) DO UPDATE SET
                monthly_limit = excluded.monthly_limit,
                updated_at = datetime('now');
            """,
            (clean_category, limit_val),
        )
        row = conn.execute(
            "SELECT id FROM budgets WHERE category = ?;",
            (clean_category,),
        ).fetchone()
        return int(row["id"])


def update_budget_by_id(
    budget_id: int,
    category: str,
    monthly_limit: float,
    db_path: str = DEFAULT_DB_PATH,
) -> bool:
    """Update an existing budget row by its ID."""
    clean_category = (category or "").strip()
    if not clean_category:
        raise ValueError("Budget category is required.")
    try:
        limit_val = round(float(monthly_limit), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Budget limit must be a valid number.") from exc
    if limit_val <= 0:
        raise ValueError("Budget limit must be greater than zero.")

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE budgets
            SET category = ?, monthly_limit = ?, updated_at = datetime('now')
            WHERE id = ?;
            """,
            (clean_category, limit_val, int(budget_id)),
        )
        return cursor.rowcount > 0


def delete_budget(budget_id: int, db_path: str = DEFAULT_DB_PATH) -> bool:
    """Delete a category budget by ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM budgets WHERE id = ?;",
            (int(budget_id),),
        )
        return cursor.rowcount > 0


def get_all_settings(db_path: str = DEFAULT_DB_PATH) -> dict[str, str]:
    """Retrieve all settings merged with defaults."""
    settings = dict(DEFAULT_SETTINGS)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings;").fetchall()
    for row in rows:
        settings[row["key"]] = row["value"]
    return settings


def get_setting(key: str, default: str = "", db_path: str = DEFAULT_DB_PATH) -> str:
    """Retrieve a single setting value."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?;",
            (key,),
        ).fetchone()
    if row is not None:
        return str(row["value"])
    return DEFAULT_SETTINGS.get(key, default)


def set_setting(key: str, value: str, db_path: str = DEFAULT_DB_PATH) -> None:
    """Persist a setting key-value pair."""
    clean_key = (key or "").strip()
    if not clean_key:
        raise ValueError("Setting key cannot be empty.")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = datetime('now');
            """,
            (clean_key, str(value)),
        )


def reset_to_sample_data(db_path: str = DEFAULT_DB_PATH) -> None:
    """Clear existing transactions and budgets and re-seed demonstration records."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM transactions;")
        conn.execute("DELETE FROM budgets;")
        _seed_initial_data(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO settings (key, value, updated_at)
            VALUES ('sample_seeded', '1', datetime('now'));
            """
        )


def get_database_info(db_path: str = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Return metadata about the SQLite database file and row counts."""
    abs_path = os.path.abspath(db_path)
    size_bytes = os.path.getsize(abs_path) if os.path.exists(abs_path) else 0

    with get_connection(db_path) as conn:
        tx_count = conn.execute("SELECT COUNT(*) FROM transactions;").fetchone()[0]
        budget_count = conn.execute("SELECT COUNT(*) FROM budgets;").fetchone()[0]
        settings_count = conn.execute("SELECT COUNT(*) FROM settings;").fetchone()[0]
        date_bounds = conn.execute(
            "SELECT MIN(date) AS min_d, MAX(date) AS max_d FROM transactions;"
        ).fetchone()

    return {
        "db_path": abs_path,
        "size_kb": round(size_bytes / 1024, 2),
        "transaction_count": int(tx_count),
        "budget_count": int(budget_count),
        "settings_count": int(settings_count),
        "earliest_transaction": date_bounds["min_d"] if date_bounds else None,
        "latest_transaction": date_bounds["max_d"] if date_bounds else None,
    }
