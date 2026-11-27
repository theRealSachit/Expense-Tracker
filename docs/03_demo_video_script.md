# Demo Video Storyboard & Narration Script (2.5 – 3 Minutes)

Use this shot-by-shot script to record a crisp walkthrough on macOS (**QuickTime Player → File → New Screen Recording** or **OBS Studio**).

---

## Shot 1: Architecture & Problem Statement (0:00 – 0:30)
- **On Screen:** Open [README.md](../README.md) and [star_schema_diagram.png](../docs/images/star_schema_diagram.png).
- **Narration:**
  > "Hi! Today I'm presenting my Banking & Finance data analysis project: the **Personal Expense Tracker and Budget Governance Dashboard**. Raw bank exports are messy—cryptic merchant codes, negative/parenthesis refunds, duplicate feed rows, and month-end settlement lags. To solve this, I built a 3-layer pipeline using **Python**, **Oracle SQL & PL/SQL**, and **Power BI / Interactive Analytics**."

## Shot 2: Python Cleaning, 4-Tier Categorisation & Reconciliation (0:30 – 1:15)
- **On Screen:** Open [01_expense_cleaning_and_categorization.ipynb](../notebooks/01_expense_cleaning_and_categorization.ipynb) (or run `python3 src/expense_etl_categorizer.py && python3 src/verify_and_reconcile.py` in terminal).
- **Narration:**
  > "First, our Python ETL ingests 721 raw transactions, strips currency formatting quirks, and deduplicates 18 exact feed duplicates down to 703 clean transactions. Next, a 4-tier categorisation engine—Exact Rules, Payment-Processor Regexes, Keyword Matching, and Fuzzy Matching for typos like `STARBUKS`—classifies 96.3% of transactions, while intentionally quarantining 26 ambiguous bank memos as `Uncategorised`. Finally, our reconciliation check proves **$0.00 variance** across all 12 months between the deduplicated source and the Star Schema fact table: **$65,639.47 gross spend minus $1,344.79 in refunds equals $64,294.68 net spend**."

## Shot 3: Oracle Star Schema & PL/SQL Budget Monitor (1:15 – 1:55)
- **On Screen:** Show [`sql/oracle/01_ddl_star_schema.sql`](../sql/oracle/01_ddl_star_schema.sql) and [`sql/oracle/03_plsql_budget_check.sql`](../sql/oracle/03_plsql_budget_check.sql) (`PKG_BUDGET_MONITOR` & `TRG_FACT_TXN_BUDGET_GUARD`).
- **Narration:**
  > "In Oracle, data is modeled as a Kimball Star Schema centered on `FACT_TRANSACTIONS` with role-playing `DIM_DATE` keys (`txn_date_key` for accrual budgeting and `post_date_key` for bank statement reconciliation). The `PKG_BUDGET_MONITOR` PL/SQL package and compound trigger automatically evaluate net spend after refunds against monthly caps—flagging **23 breaches** and **47 warnings** across 2025, such as July/August A/C utility spikes and December holiday shopping at 191% utilization."

## Shot 4: Interactive Dashboard Walk-Through (Slicers & Drill-Down) (1:55 – 2:45)
- **On Screen:** Open [`dashboard/index.html`](../dashboard/index.html) in Chrome/Safari.
  1. Show all 5 KPI cards (`$64,294.68` Net Spend, `$1,344.79` Refunds, `23` Breaches, `$0.00 Variance MATCHED`).
  2. Filter **Accounting Month → `2025-12`** to show the December surge (`$6,815.00`, 5 breaches).
  3. Reset slicers, switch **Edge-Case Audit Slice → `Refunds Only`** (`26` refunds) and then **`Month-End Boundary Only`** (`49` boundary transactions).
  4. Click through the **Interactive Drill-Down Explorer**: `Discretionary` → `Shopping & Retail` → `Online Marketplace` → `Amazon` → individual transaction rows.
- **Narration:**
  > "Finally, in the interactive dashboard—and matching Power BI build—we can slice by month, category, account, or edge-case audit flags like Refunds and Month-End Boundaries, inspect the category donut and monthly spend vs budget trend line, and drill all the way down from Parent Group to Category, Subcategory, Merchant, and raw bank transaction descriptors. Thanks for watching!"
