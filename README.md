# FinSight AI — Intelligent Multi-User Financial Analytics

FinSight AI is a dark-themed, multi-user personal financial analytics web application built with **Python**, **Streamlit**, **Pandas**, **NumPy**, **Plotly**, and **Supabase PostgreSQL** (with an automatic local SQLite development fallback). Every registered user gets an isolated, empty personal ledger and dashboard with zero preloaded demo data.

---

## 1. Key Capabilities

- **Multi-User Authentication & Isolation**: Register with name, email, and password (hashed with salted `scrypt`); sign in/out securely; strict per-user isolation (`user_id` scoping) across all transactions, budgets, settings, insights, and reports.
- **Zero Preloaded Demo Data**: Every new user starts with an empty transaction ledger (`0` transactions, `$0.00` balances) and clean onboarding prompts.
- **Executive Dashboard**: Live KPI cards (Total Income, Total Expenses, Current Balance, Savings Rate), Monthly Income vs. Expenses, Expense Category Distribution, Savings Trends, Monthly Spending Trends, Budget Status Overview, AI Financial Highlights, and Recent Transactions.
- **Transaction Management**: Add, edit, delete, search, filter (date, type, category, keyword), and export personal transactions as CSV.
- **Financial Analytics**: Date- and category-filtered deep dives, daily spending velocity with 7-day rolling averages, weekday vs. weekend behavior, payment method shares, and historical monthly comparisons.
- **Budget Planner**: User-specific monthly overall spending caps and category limits, utilization progress bars, and proactive notifications when approaching or exceeding limits.
- **AI Financial Insights**: Deterministic Pandas/NumPy rule engine computed exclusively from the signed-in user's real records (with `BaseInsightProvider` ready for future LLM APIs).
- **Reports & Exports**: Period statements and downloads in **CSV** (Transactions CSV, Financial Summary CSV) and **JSON**.
- **Settings**: Profile management, currency preference (`USD`, `EUR`, `GBP`, `INR`, `CAD`, `AUD`, `SGD`, `JPY`), date format, password change, logout, and backend storage diagnostics.

---

## 2. Folder Structure

```text
FinSight_AI/
│
├── .streamlit/
│   ├── config.toml               # Dark navy Streamlit theme
│   └── secrets.toml.example      # Template for Streamlit Cloud Secrets (never commit secrets.toml)
├── app.py                        # Auth gate, sidebar navigation, user-scoped routing
├── requirements.txt              # Runtime dependencies (includes psycopg[binary])
├── README.md
├── .gitignore
│
├── database/
│   ├── __init__.py
│   ├── db.py                     # Dual-backend (Supabase PostgreSQL + SQLite dev) user-isolated layer
│   └── supabase_schema.sql       # Optional SQL script with RLS for Supabase SQL Editor
│
├── modules/
│   ├── __init__.py
│   ├── auth.py                   # Sign In & Create Account UI
│   ├── dashboard.py              # Personal overview dashboard
│   ├── transactions.py           # User-scoped transaction CRUD & CSV export
│   ├── analytics.py              # Spending & historical analytics
│   ├── budget.py                 # User-scoped budget planner & alerts
│   ├── ai_insights.py            # Rule-based insight engine
│   ├── reports.py                # Period reports & CSV/JSON exports
│   └── settings.py               # Profile, currency, password, logout & diagnostics
│
├── utils/
│   ├── __init__.py
│   ├── auth.py                   # Salted scrypt hashing, input validation, session state helpers
│   ├── calculations.py           # Pandas/NumPy KPI, trend, and budget calculations
│   ├── helpers.py                # Currency/date formatting & CSV helpers
│   └── styling.py                # Dark fintech CSS & Plotly theming
│
├── tests/
│   └── test_finsight.py          # Automated multi-user pytest suite
│
└── assets/
    └── .gitkeep
```

---

## 3. Local Development Setup

```bash
cd FinSight_AI
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Launch app (runs in Safe Development Mode with local SQLite if DATABASE_URL is unset)
streamlit run app.py
```

Run automated tests:
```bash
pytest -v
```

> **Important Note on Development Mode vs. Production:** When `DATABASE_URL` is not configured, FinSight AI runs in **Local SQLite Development Mode**. On Streamlit Community Cloud, local SQLite storage is ephemeral across container restarts and is **not** suitable for persistent public multi-user hosting. Configure **Supabase PostgreSQL** below for production deployment.

---

## 4. Production Database Setup (Supabase PostgreSQL)

1. Create a free project at [supabase.com](https://supabase.com).
2. *(Recommended)* Open **SQL Editor** in your Supabase dashboard and execute `database/supabase_schema.sql` to pre-create tables and enable Row-Level Security (`RLS`). (Even if skipped, `init_db()` creates all tables automatically on first boot.)
3. In Supabase, click **Connect** (top bar) → **Connection String** → select **Session pooler** (IPv4-compatible for Streamlit Community Cloud) and copy the URI:
   ```text
   postgresql://postgres.<PROJECT-REF>:<YOUR-DB-PASSWORD>@aws-0-<REGION>.pooler.supabase.com:6543/postgres?sslmode=require
   ```
4. **Never commit** your password or `.streamlit/secrets.toml` to GitHub.

---

## 5. Streamlit Community Cloud Secrets Configuration

In your existing Streamlit Community Cloud app dashboard:
1. Open **Settings** → **Secrets**.
2. Paste:
   ```toml
   DATABASE_URL = "postgresql://postgres.<PROJECT-REF>:<YOUR-DB-PASSWORD>@aws-0-<REGION>.pooler.supabase.com:6543/postgres?sslmode=require"
   ```
3. Save Secrets.

---

## 6. Updating Your Existing GitHub Repo & Redeploying

From your local `FinSight_AI` folder connected to your existing GitHub repository:

```bash
git status
git add .
git commit -m "Upgrade FinSight AI to multi-user auth, empty onboarding, and Supabase PostgreSQL support"
git push origin main
```

Streamlit Community Cloud automatically detects the push to your existing repository and redeploys at your existing app URL.
