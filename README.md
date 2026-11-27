# Personal Expense Tracker and Budget Dashboard
### Banking & Finance Data Pipeline: Python Categorisation, Oracle Star Schema & PL/SQL Budget Monitor, and Power BI / Interactive Analytics

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Oracle SQL](https://img.shields.io/badge/Oracle-19c%2F21c%20PL%2FSQL-red)
![Power BI](https://img.shields.io/badge/Power%20BI-Star%20Schema%20%2B%20DAX-yellow)
![Reconciliation](https://img.shields.io/badge/Monthly%20Reconciliation-%240.00%20Variance-brightgreen)

---

## 1. Executive Summary

Retail banking and personal card exports are noisy: merchant strings carry payment-processor prefixes (`SQ *`, `TST*`, `DD *`, `AMZN MKTP`), typos (`STARBUKS`, `WHOLE FOODZ`), duplicate feed records, negative/parenthesis/`CR` refund formats, and month-end posting lags where purchases swipe on the last day of a month (`23:45`) and settle in the next month.

This project delivers an end-to-end **Personal Expense Tracker & Budget Governance Warehouse** across three layers:

1. **Python ETL & 4-Tier Categorisation Engine** (`src/expense_etl_categorizer.py`):
   - Ingests `721` raw banking records, normalizes timestamps and currency strings, removes `18` exact duplicates (`$752.75` inflation prevented), and outputs `703` clean Star Schema transactions.
   - Categorises `96.30%` (`677 / 703`) via `RULE_EXACT` → `RULE_KEYWORD` → `REGEX_PATTERN` → `FUZZY_MATCH`, while explicitly quarantining `26` ambiguous bank memos as `Uncategorised` (`is_uncategorised = 'Y'`).
   - Reconciles all `12` months (`2025-01` to `2025-12`) against the deduplicated source at **`$0.00` variance** (`$65,639.47` Gross − `$1,344.79` Refunds = **`$64,294.68` Net Spend**).
2. **Oracle Data Warehouse & PL/SQL Budget Governance** (`sql/oracle/`):
   - Kimball Star Schema (`FACT_TRANSACTIONS`, `DIM_DATE`, `DIM_CATEGORY`, `DIM_MERCHANT`, `DIM_ACCOUNT`) with role-playing `txn_date_key` (accrual budget month) and `post_date_key` (bank settlement month).
   - `PKG_BUDGET_MONITOR` PL/SQL package and `TRG_FACT_TXN_BUDGET_GUARD` compound trigger evaluate Net Spend against monthly caps, logging **`23` BREACH**, **`47` WARNING**, and **`50` OK** checkpoints across `120` category-month pairs.
3. **Power BI Blueprint & Standalone Interactive Dashboard** (`powerbi/` & `dashboard/index.html`):
   - Complete Power Query (`M`) ingestion script, DAX measures library, finance JSON theme, and 2-page report wireframe for assembling `PersonalExpenseTracker.pbix` on Power BI Desktop.
   - Self-contained interactive HTML/Plotly dashboard (`dashboard/index.html`) with live slicers (Month, Category, Account, Edge-Case Audit Filter), Category Donut/Pie Chart, Monthly Spend vs. Budget Trend Line, Budget vs. Actual Bar Chart, and 4-level Drill-Down (`Parent Group → Category → Subcategory → Merchant → Transactions`).

---

## 2. Star Schema Architecture

![Star Schema Architecture](docs/images/star_schema_diagram.png)

See [docs/02_star_schema_architecture.md](docs/02_star_schema_architecture.md) for the full Mermaid ER diagram and design rationale.

---

## 3. Repository Structure

```text
personal_expense_tracker/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── raw/
│   │   └── raw_bank_transactions.csv              # 721 raw records (with duplicates, refunds, typos, month-end lags)
│   └── curated/
│       ├── dim_date.csv                           # 400 calendar rows (role-playing txn & posting dates)
│       ├── dim_category.csv                       # 10 expense categories + Essential/Discretionary flags
│       ├── dim_merchant.csv                       # 35 normalized canonical merchants + subcategories
│       ├── dim_account.csv                        # 5 banking/card/wallet accounts
│       ├── fact_transactions.csv                  # 703 enriched transactions
│       ├── oracle_fact_transactions.csv           # 703 Oracle-ready fact rows with FK keys
│       ├── budget_limits.csv                      # 120 monthly category budget caps (10 x 12)
│       ├── budget_alert_log.csv                   # 120 PL/SQL-mirrored budget status alerts
│       └── monthly_reconciliation.csv             # 12-month source vs warehouse reconciliation proof
├── docs/
│   ├── 01_problem_statement_and_kpis.md           # Business problem, edge cases, and KPI definitions
│   ├── 02_star_schema_architecture.md             # Architecture flow & Mermaid Star Schema ER diagram
│   ├── 03_demo_video_script.md                    # Shot-by-shot 2.5-3 min walkthrough script
│   └── images/
│       └── star_schema_diagram.png                # High-resolution Star Schema architecture diagram
├── notebooks/
│   └── 01_expense_cleaning_and_categorization.ipynb # Interactive cleaning, categorisation & recon notebook
├── src/
│   ├── generate_raw_expenses.py                   # Reproducible synthetic FY 2025 banking feed generator
│   ├── expense_etl_categorizer.py                 # Cleaning, deduplication, 4-tier categoriser & Star Schema export
│   ├── verify_and_reconcile.py                    # SQLite-backed Star Schema reconciliation & PL/SQL mirror
│   ├── export_oracle_seed_sql.py                  # Generates standalone Oracle INSERT seed script
│   ├── generate_visuals.py                        # Generates Matplotlib/Seaborn figures & Star Schema PNG
│   └── build_interactive_dashboard.py             # Generates standalone dashboard/index.html
├── sql/
│   └── oracle/
│       ├── 01_ddl_star_schema.sql                 # Oracle 19c/21c DDL, constraints, sequences & indexes
│       ├── 02_load_staging_and_star.sql           # SQL*Plus orchestration & verification script
│       ├── 02b_seed_sample_data.sql               # Standalone Oracle INSERT seed script
│       ├── 03_plsql_budget_check.sql              # PKG_BUDGET_MONITOR package & TRG_FACT_TXN_BUDGET_GUARD
│       ├── 04_analytical_views.sql                # Governed analytical views (incl. VW_POWERBI_EXPENSE_MART)
│       ├── 05_analytical_queries.sql              # 8 executive SQL queries (MoM, rolling 3M, Pareto, recon)
│       └── sqlldr/
│           ├── stg_raw_transactions.ctl           # SQL*Loader control file for raw staging
│           └── fact_transactions.ctl              # SQL*Loader control file for curated fact table
├── powerbi/
│   ├── POWERBI_BUILD_GUIDE.md                     # Step-by-step .pbix assembly, slicers & drill-down guide
│   ├── power_query_m/load_star_schema.pq          # Power Query (M) ingestion queries
│   ├── dax/measures.dax                           # DAX measures library (incl. USERELATIONSHIP posting date)
│   └── theme/finance_theme.json                   # Executive banking color theme
├── dashboard/
│   └── index.html                                 # Self-contained offline interactive dashboard
├── reports/
│   ├── data_quality_report.md                     # Audit of duplicates, refunds, uncategorised & month-end lags
│   ├── insights_summary.md                        # FY 2025 spend insights, breach analysis & recommendations
│   ├── etl_audit_summary.json                     # Machine-readable ETL metrics
│   ├── reconciliation_and_breach_audit.json       # Machine-readable reconciliation & breach audit
│   └── figures/
│       ├── 01_category_spend_pie_and_breakdown.png
│       ├── 02_monthly_spend_trend_and_budget.png
│       ├── 03_budget_breach_heatmap.png
│       └── 04_data_quality_and_reconciliation.png
└── tests/
    └── test_acceptance_criteria.py                # Automated unittest suite verifying all acceptance criteria
```

---

## 4. Key Edge Cases & Verification Results

| Edge Case / Criterion | Implementation | Verified Outcome |
| :--- | :--- | :--- |
| **Uncategorised Expenses** | 4-tier matcher (`RULE_EXACT` → `RULE_KEYWORD` → `REGEX_PATTERN` → `FUZZY_MATCH`) + `UNCAT_FALLBACK` | `677` auto-categorised (`96.30%`); `26` ambiguous bank memos quarantined (`Uncategorised`, `$1,052.91` net), breaching `$110` cap in `2025-11` (`$122.49`) |
| **Refund Entries** | Normalizes `-amount`, `($amount)`, `CR` suffix, and `REFUND` direction into `gross_amount = 0`, `refund_amount > 0`, `net_amount = -refund_amount` | `26` refunds totaling `$1,344.79` cleanly offset Gross Spend (`$65,639.47` → `$64,294.68` Net) |
| **Month-End Boundary Dates** | Preserves dual date keys (`txn_date_key` accrual vs `post_date_key` bank statement) + `is_month_end_boundary` flag | `49` boundary transactions (`43` cross-month settlements, including `2025-12-31` settling in `2026-01`) reconciled identically |
| **Monthly Reconciliation** | Automated Python + SQL check comparing deduplicated source CSV vs Star Schema `FACT_TRANSACTIONS` | `12 / 12` months **`MATCHED`** with **`$0.00` variance** |
| **PL/SQL Budget Check** | `PKG_BUDGET_MONITOR` + `TRG_FACT_TXN_BUDGET_GUARD` evaluating Net Spend vs `BUDGET_LIMITS` | `23` `BREACH`, `47` `WARNING`, `50` `OK` across `120` monthly category checks |

---

## 5. Quickstart & Reproducibility

### A. Run the Python Pipeline & Verification Suite
```bash
pip install -r requirements.txt

python3 src/generate_raw_expenses.py
python3 src/expense_etl_categorizer.py
python3 src/verify_and_reconcile.py
python3 src/export_oracle_seed_sql.py
python3 src/generate_visuals.py
python3 src/build_interactive_dashboard.py

# Run automated acceptance & edge-case tests
python3 -m unittest discover -s tests -v
```

### B. Execute on Oracle Database (19c / 21c / XE / Free)
Run the scripts in order in SQL*Plus, SQLcl, or Oracle SQL Developer:
```sql
@sql/oracle/01_ddl_star_schema.sql
@sql/oracle/03_plsql_budget_check.sql
@sql/oracle/02_load_staging_and_star.sql
@sql/oracle/04_analytical_views.sql
@sql/oracle/05_analytical_queries.sql
```
*(For bulk CSV loading via SQL*Loader instead of the standalone `02b_seed_sample_data.sql` inserts, see `sql/oracle/sqlldr/`.)*

### C. Open the Dashboard & Assemble Power BI (`.pbix`)
- **Cross-Platform Interactive Dashboard (macOS / Linux / Windows):**
  ```bash
  open dashboard/index.html
  ```
- **Power BI Desktop (`.pbix` on Windows):**
  Microsoft Power BI Desktop is Windows-only and `.pbix` is a proprietary compiled binary format. Follow [powerbi/POWERBI_BUILD_GUIDE.md](powerbi/POWERBI_BUILD_GUIDE.md) to import [powerbi/power_query_m/load_star_schema.pq](powerbi/power_query_m/load_star_schema.pq), [powerbi/dax/measures.dax](powerbi/dax/measures.dax), and [powerbi/theme/finance_theme.json](powerbi/theme/finance_theme.json) and save as `powerbi/PersonalExpenseTracker.pbix`.

### D. Push to GitHub
```bash
git remote add origin https://github.com/<your-username>/personal-expense-tracker.git
git branch -M main
git push -u origin main
```

---

## 6. Deliverables Checklist

- [x] **Problem statement & KPI definitions**: [docs/01_problem_statement_and_kpis.md](docs/01_problem_statement_and_kpis.md)
- [x] **Star-schema diagram**: [docs/02_star_schema_architecture.md](docs/02_star_schema_architecture.md) & [docs/images/star_schema_diagram.png](docs/images/star_schema_diagram.png)
- [x] **Python cleaning script & notebook**: [src/expense_etl_categorizer.py](src/expense_etl_categorizer.py) & [notebooks/01_expense_cleaning_and_categorization.ipynb](notebooks/01_expense_cleaning_and_categorization.ipynb)
- [x] **Oracle SQL scripts (DDL, load, PL/SQL, views, queries)**: [sql/oracle/](sql/oracle/)
- [x] **Power BI source artifacts & interactive companion dashboard**: [powerbi/](powerbi/) & [dashboard/index.html](dashboard/index.html) *(assemble `.pbix` in Power BI Desktop on Windows via [powerbi/POWERBI_BUILD_GUIDE.md](powerbi/POWERBI_BUILD_GUIDE.md))*
- [x] **Data-quality report**: [reports/data_quality_report.md](reports/data_quality_report.md)
- [x] **Insights summary**: [reports/insights_summary.md](reports/insights_summary.md)
- [x] **README & Git repository**: [README.md](README.md)
- [x] **Demo video storyboard & narration script**: [docs/03_demo_video_script.md](docs/03_demo_video_script.md) *(ready to record via QuickTime / OBS)*
