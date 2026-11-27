-- ============================================================================
-- 04_analytical_views.sql
-- Governed Analytical Views for Power BI & Executive Reporting
-- ============================================================================

-- 1. Monthly Category Spend Summary (Gross, Refunds, Net, Txn Count)
CREATE OR REPLACE VIEW VW_MONTHLY_CATEGORY_SPEND AS
SELECT
    d.year_num,
    d.quarter_num,
    d.month_num,
    d.month_name,
    d.year_month,
    c.category_key,
    c.category_name,
    c.parent_group,
    c.is_discretionary,
    COUNT(f.transaction_key)                                           AS transaction_count,
    SUM(CASE WHEN f.is_refund = 'Y' THEN 1 ELSE 0 END)                 AS refund_count,
    ROUND(NVL(SUM(f.gross_amount), 0), 2)                              AS gross_spend,
    ROUND(NVL(SUM(f.refund_amount), 0), 2)                             AS total_refunds,
    ROUND(NVL(SUM(f.net_amount), 0), 2)                                AS net_spend
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE     d ON f.txn_date_key = d.date_key
JOIN DIM_CATEGORY c ON f.category_key = c.category_key
GROUP BY
    d.year_num, d.quarter_num, d.month_num, d.month_name, d.year_month,
    c.category_key, c.category_name, c.parent_group, c.is_discretionary;

-- 2. Budget vs Actual Performance with PL/SQL Breach Status
CREATE OR REPLACE VIEW VW_BUDGET_VS_ACTUAL AS
SELECT
    b.year_month,
    c.category_key,
    c.category_name,
    c.parent_group,
    c.is_discretionary,
    ROUND(NVL(s.gross_spend, 0), 2)                                    AS gross_spend,
    ROUND(NVL(s.total_refunds, 0), 2)                                  AS total_refunds,
    ROUND(NVL(s.net_spend, 0), 2)                                      AS net_spend,
    ROUND(b.budget_amount, 2)                                          AS budget_amount,
    ROUND(NVL(s.net_spend, 0) - b.budget_amount, 2)                    AS variance_amount,
    ROUND(
        CASE WHEN b.budget_amount > 0
             THEN (NVL(s.net_spend, 0) / b.budget_amount) * 100
             ELSE 0
        END, 2
    )                                                                  AS utilization_pct,
    CASE
        WHEN NVL(s.net_spend, 0) > b.budget_amount THEN 'BREACH'
        WHEN b.budget_amount > 0
             AND (NVL(s.net_spend, 0) / b.budget_amount) * 100 >= b.warning_threshold_pct THEN 'WARNING'
        ELSE 'OK'
    END                                                                AS budget_status,
    a.alert_message,
    a.checked_at                                                       AS last_plsql_check_ts
FROM BUDGET_LIMITS b
JOIN DIM_CATEGORY c ON b.category_key = c.category_key
LEFT JOIN VW_MONTHLY_CATEGORY_SPEND s
       ON s.year_month = b.year_month AND s.category_key = b.category_key
LEFT JOIN BUDGET_ALERT_LOG a
       ON a.year_month = b.year_month AND a.category_key = b.category_key;

-- 3. Month-End Boundary & Cross-Month Settlement Lag Audit View
CREATE OR REPLACE VIEW VW_MONTH_END_BOUNDARY_AUDIT AS
SELECT
    dt.year_month                                                      AS accrual_txn_month,
    dp.year_month                                                      AS bank_posting_month,
    COUNT(*)                                                           AS boundary_txn_count,
    ROUND(SUM(f.gross_amount), 2)                                      AS boundary_gross_amount,
    ROUND(SUM(f.refund_amount), 2)                                     AS boundary_refund_amount,
    ROUND(SUM(f.net_amount), 2)                                        AS boundary_net_amount,
    ROUND(AVG(f.cross_month_settlement_lag), 2)                        AS avg_settlement_lag_days
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE dt ON f.txn_date_key  = dt.date_key
JOIN DIM_DATE dp ON f.post_date_key = dp.date_key
WHERE f.is_month_end_boundary = 'Y'
   OR dt.year_month <> dp.year_month
GROUP BY dt.year_month, dp.year_month;

-- 4. Refund & Uncategorised Governance Audit View
CREATE OR REPLACE VIEW VW_REFUND_AND_UNCATEGORISED_AUDIT AS
SELECT
    d.year_month,
    COUNT(*)                                                           AS total_transactions,
    SUM(CASE WHEN f.is_refund = 'Y' THEN 1 ELSE 0 END)                 AS refund_txn_count,
    ROUND(SUM(f.refund_amount), 2)                                     AS total_refund_amount,
    SUM(CASE WHEN f.is_uncategorised = 'Y' THEN 1 ELSE 0 END)          AS uncategorised_txn_count,
    ROUND(SUM(CASE WHEN f.is_uncategorised = 'Y' THEN f.net_amount ELSE 0 END), 2) AS uncategorised_net_spend,
    ROUND(
        100 * SUM(CASE WHEN f.is_uncategorised = 'Y' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0),
        2
    )                                                                  AS uncategorised_pct
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE d ON f.txn_date_key = d.date_key
GROUP BY d.year_month;

-- 5. Power BI Conformed Star Export View
CREATE OR REPLACE VIEW VW_POWERBI_EXPENSE_MART AS
SELECT
    f.transaction_key,
    f.transaction_id,
    dt.full_date                                                       AS transaction_date,
    dt.year_month                                                      AS txn_year_month,
    dt.quarter_num,
    dt.month_name,
    dt.is_weekend,
    dp.full_date                                                       AS posting_date,
    dp.year_month                                                      AS post_year_month,
    c.category_name,
    c.parent_group,
    c.is_discretionary,
    m.merchant_clean,
    m.subcategory_name,
    m.is_recurring_merchant,
    a.account_name,
    a.account_type,
    a.institution,
    f.transaction_type,
    f.gross_amount,
    f.refund_amount,
    f.net_amount,
    f.categorisation_method,
    f.categorisation_confidence,
    f.is_uncategorised,
    f.is_refund,
    f.is_month_end_boundary,
    f.cross_month_settlement_lag
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE     dt ON f.txn_date_key  = dt.date_key
JOIN DIM_DATE     dp ON f.post_date_key = dp.date_key
JOIN DIM_CATEGORY c  ON f.category_key  = c.category_key
JOIN DIM_MERCHANT m  ON f.merchant_key  = m.merchant_key
JOIN DIM_ACCOUNT  a  ON f.account_key   = a.account_key;
