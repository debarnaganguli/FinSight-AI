# FinSight AI — Intelligent Financial Analytics

FinSight AI is a modern, dark-themed personal financial analytics web application built with **Python**, **Streamlit**, **Pandas**, **NumPy**, **Plotly**, and **SQLite**. It delivers commercial-grade cash-flow visibility, full transaction ledger management, category and overall monthly budgeting, deterministic rule-based AI financial insights, and audit-ready CSV reporting.

---

## 1. Project Objectives

- Track personal **income and expenses** across categories and payment methods with persistent SQLite storage.
- Monitor **net savings, savings rate, and overall financial health** dynamically from live ledger data.
- Analyze **spending patterns, daily velocity, weekday/weekend habits, and month-over-month deltas** through interactive Plotly charts.
- Plan and track **overall monthly and category-level budgets** with utilization progress bars and overspending alerts.
- Surface **human-readable AI-powered financial insights** using a modular rule engine ready for future LLM integration.
- Generate and export **accurate transaction and financial summary CSV reports**.

---

## 2. Features

- **Executive Dashboard**: Dynamic KPI cards (Total Income, Total Expenses, Total Savings, Savings Rate), Monthly Income vs. Expenses chart, Expense Category Distribution donut chart, Savings Trends, Monthly Spending Trends, Recent Transactions, Monthly Financial Summary, Budget Status Overview, and AI Financial Highlights.
- **Transaction Management**: Add, edit, delete, search, and filter transactions by date range, type (`Income` / `Expense`), and category with input validation and persistent SQLite storage.
- **Financial Analytics**: Date- and category-filtered deep dives including Income vs. Expenses & Savings Rate combo charts, Category-Wise Spending bars, 7-day rolling Daily Spending Velocity, Day-of-Week Spending Behaviour, Payment Method Distribution, and comprehensive monthly tables.
- **Budget Planner**: Manage an overall monthly spending cap and per-category monthly limits, monitor remaining balances and utilization percentages, highlight exceeded budgets, and inspect unbudgeted spending.
- **AI Financial Insights**: Rule-based Pandas/NumPy intelligence engine detecting top expense drivers, month-over-month spending shifts, historical category anomalies, savings performance, budget alerts, discretionary optimization opportunities, and multi-month trajectories (with an extensible `BaseInsightProvider` interface for future LLM integration).
- **Reports & Exports**: Filterable period statements, category summaries, and one-click UTF-8 BOM CSV downloads for both detailed transactions and financial summaries.
- **Settings & Diagnostics**: Persistent display currency selection (`USD`, `EUR`, `GBP`, `INR`, `CAD`, `AUD`, `SGD`, `JPY`), preferred date formats, monthly budget & alert threshold settings, database telemetry, and optional sample-data reset.

---

## 3. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.10+ |
| **Web Framework** | Streamlit |
| **Data Processing** | Pandas, NumPy |
| **Visualizations** | Plotly |
| **Database** | SQLite (`sqlite3`) |
| **Date & Time** | Python `datetime` |

---

## 4. Folder Structure

```text
FinSight_AI/
│
├── .streamlit/
│   └── config.toml             # Native dark navy Streamlit theme
├── app.py                      # Application entrypoint & sidebar navigation
├── requirements.txt            # Minimal runtime dependencies
├── README.md                   # Project documentation
├── .gitignore                  # Git ignore rules
│
├── database/
│   ├── __init__.py
│   └── db.py                   # SQLite schema, parameterized CRUD, sample seeding
│
├── modules/
│   ├── __init__.py
│   ├── dashboard.py            # Overview dashboard & interactive KPIs/charts
│   ├── transactions.py         # Add, edit, delete, search, filter transactions
│   ├── analytics.py            # Deep-dive spending & cash-flow analytics
│   ├── budget.py               # Overall & category budget planner
│   ├── ai_insights.py          # Rule-based insight engine (LLM-ready interface)
│   ├── reports.py              # Date-range financial summaries & CSV exports
│   └── settings.py             # Currency, date format, budget & DB diagnostics
│
├── utils/
│   ├── __init__.py
│   ├── calculations.py         # Pure Pandas/NumPy KPI, trend, and budget math
│   ├── helpers.py              # Formatting, date conversion, CSV serialization
│   └── styling.py              # Dark fintech CSS, KPI cards, Plotly theming
│
├── tests/
│   └── test_finsight.py        # Automated pytest suite
│
└── assets/
    └── .gitkeep
```

---

## 5. Installation Instructions

### Prerequisites
- Python 3.10 or higher installed on your system.
- `pip` package manager.

### Step 1: Clone or Open the Project
```bash
cd FinSight_AI
```

### Step 2: Create a Virtual Environment (Recommended)
```bash
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

---

## 6. How to Run the Application

Launch the Streamlit server from the project root directory:

```bash
streamlit run app.py
```

The application will open in your browser at `http://localhost:8501`.

### Running Automated Tests
If `pytest` is installed in your environment:
```bash
pytest -v
```

---

## 7. Database Information

- **Engine**: Local SQLite database stored automatically at `database/finsight.db` on first launch.
- **Tables**:
  - `transactions`: Stores `id`, `date`, `description`, `amount`, `type`, `category`, `payment_method`, `notes`, `created_at`, `updated_at`.
  - `budgets`: Stores `id`, `category`, `monthly_limit`, `updated_at`.
  - `settings`: Stores persistent configuration (`currency`, `date_format`, `monthly_budget`, `budget_alert_threshold`, `sample_seeded`).
- **Sample Data**: On first initialization, FinSight AI seeds 6 months of realistic multi-category income and expense records along with starter category budgets. The `sample_seeded` flag ensures sample data is **never duplicated** on subsequent restarts.
- **Security**: Every SQL operation uses parameterized queries (`?` placeholders) and strict input validation.

---

## 8. Screenshots

> Replace the placeholder paths below with actual captures from your local run placed inside `assets/`.

- **Executive Dashboard**: `![Executive Dashboard](assets/dashboard_placeholder.png)`
- **Transaction Management**: `![Transactions Ledger](assets/transactions_placeholder.png)`
- **Financial Analytics**: `![Financial Analytics](assets/analytics_placeholder.png)`
- **Budget Planner**: `![Budget Planner](assets/budget_placeholder.png)`
- **AI Financial Insights**: `![AI Insights](assets/insights_placeholder.png)`

---

## 9. Future Improvements

- **LLM Insight Provider**: Implement an `LLMInsightProvider` subclass of `BaseInsightProvider` in `modules/ai_insights.py` for natural-language Q&A over financial summaries.
- **CSV / Bank Statement Import**: Upload bank or credit card CSV statements with automatic column mapping and deduplication.
- **Recurring Transaction Rules**: Automated scheduling for monthly salaries, rent, and subscriptions.
- **Multi-Account & Goal Tracking**: Separate checking, savings, and investment account balances with milestone targets.
