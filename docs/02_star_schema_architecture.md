# Star Schema & Data Warehouse Architecture

## 1. End-to-End Architecture Flow

```mermaid
flowchart LR
    A["Raw Banking & Card CSVs<br/>(Noisy Descriptors, Refunds, Month-End Lags)"] --> B["Python ETL & Categoriser<br/>(Cleaning, Deduplication, 4-Tier NLP/Rule Engine)"]
    B --> C["Staging & Curated CSVs<br/>(Star Schema Tables + Audit Logs)"]
    C --> D["Oracle Database 19c/21c<br/>(DDL Tables, SQL*Loader, Constraints)"]
    D --> E["PL/SQL Budget Governance<br/>(PKG_BUDGET_MONITOR & Triggers)"]
    E --> F["Analytical Views & Queries<br/>(MoM Growth, Pareto, Recon)"]
    F --> G["Power BI (.pbip / .pbix) &<br/>Interactive HTML Dashboard"]
```

---

## 2. Dimensional Star Schema Diagram

The data warehouse follows a **Kimball Star Schema** centered on `FACT_TRANSACTIONS` (grain: **1 row per cleared or pending financial transaction**), surrounded by 4 conformed dimension tables plus 2 governance/audit tables (`BUDGET_LIMITS`, `BUDGET_ALERT_LOG`, and `ETL_RECONCILIATION_LOG`).

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_TRANSACTIONS : "txn_date_key / post_date_key"
    DIM_CATEGORY ||--o{ FACT_TRANSACTIONS : "category_key"
    DIM_MERCHANT ||--o{ FACT_TRANSACTIONS : "merchant_key"
    DIM_ACCOUNT ||--o{ FACT_TRANSACTIONS : "account_key"
    DIM_CATEGORY ||--o{ BUDGET_LIMITS : "category_key"
    DIM_CATEGORY ||--o{ BUDGET_ALERT_LOG : "category_key"

    FACT_TRANSACTIONS {
        NUMBER transaction_key PK
        VARCHAR2 transaction_id UK
        NUMBER txn_date_key FK
        NUMBER post_date_key FK
        NUMBER category_key FK
        NUMBER merchant_key FK
        NUMBER account_key FK
        TIMESTAMP txn_timestamp
        VARCHAR2 raw_description
        VARCHAR2 transaction_type
        NUMBER gross_amount
        NUMBER refund_amount
        NUMBER net_amount
        VARCHAR2 categorisation_method
        NUMBER categorisation_confidence
        CHAR is_uncategorised
        CHAR is_refund
        CHAR is_month_end_boundary
        NUMBER cross_month_settlement_lag
        VARCHAR2 source_batch_id
    }

    DIM_DATE {
        NUMBER date_key PK
        DATE full_date
        NUMBER year_num
        NUMBER quarter_num
        NUMBER month_num
        VARCHAR2 month_name
        VARCHAR2 year_month
        NUMBER day_of_month
        NUMBER day_of_week
        VARCHAR2 day_name
        CHAR is_weekend
        CHAR is_month_end
    }

    DIM_CATEGORY {
        NUMBER category_key PK
        VARCHAR2 category_name UK
        VARCHAR2 parent_group
        CHAR is_discretionary
        NUMBER default_monthly_budget
    }

    DIM_MERCHANT {
        NUMBER merchant_key PK
        VARCHAR2 merchant_clean UK
        VARCHAR2 subcategory_name
        CHAR is_recurring_merchant
    }

    DIM_ACCOUNT {
        NUMBER account_key PK
        VARCHAR2 account_name UK
        VARCHAR2 account_type
        VARCHAR2 institution
    }

    BUDGET_LIMITS {
        NUMBER budget_id PK
        VARCHAR2 year_month
        NUMBER category_key FK
        NUMBER budget_amount
        NUMBER warning_threshold_pct
    }

    BUDGET_ALERT_LOG {
        NUMBER alert_id PK
        TIMESTAMP checked_at
        VARCHAR2 year_month
        NUMBER category_key FK
        NUMBER gross_spend
        NUMBER refund_total
        NUMBER net_spend
        NUMBER budget_amount
        NUMBER utilization_pct
        NUMBER variance_amount
        VARCHAR2 alert_status
        VARCHAR2 alert_message
    }

    ETL_RECONCILIATION_LOG {
        NUMBER recon_id PK
        TIMESTAMP run_timestamp
        VARCHAR2 year_month
        NUMBER source_row_count
        NUMBER target_row_count
        NUMBER source_net_total
        NUMBER target_net_total
        NUMBER variance_amount
        VARCHAR2 recon_status
    }
```

> A high-resolution rendered diagram is also saved at [star_schema_diagram.png](file:///Users/sachinsingher036/.gemini/antigravity/scratch/personal_expense_tracker/docs/images/star_schema_diagram.png).

---

## 3. Design Rationale (Banking & BI Best Practices)

1. **Dual Date Keys (Role-Playing `DIM_DATE`)**:
   - `txn_date_key` (active relationship in Power BI) drives **budget attribution** — an expense swiped on `2025-03-31 23:45` counts against March's budget.
   - `post_date_key` (inactive relationship in Power BI, activated via `USERELATIONSHIP`) drives **cash-flow / bank-statement settlement reconciliation**.
2. **Signed & Separated Monetary Measures**:
   - Storing `gross_amount`, `refund_amount`, and `net_amount` on the fact row eliminates complex sign-flipping bugs in SQL and DAX while ensuring `SUM(net_amount)` always reconciles to the exact net source total.
3. **Database-Enforced Budget Governance**:
   - `BUDGET_ALERT_LOG` is populated by Oracle PL/SQL (`PKG_BUDGET_MONITOR`) rather than only front-end conditional formatting, ensuring auditability and historical alert traceability.
