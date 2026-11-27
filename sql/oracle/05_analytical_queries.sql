-- ============================================================================
-- 05_analytical_queries.sql
-- Executive Financial Analytics, Reconciliation & Anomaly Queries (Oracle SQL)
-- ============================================================================

-- Q1: Executive Monthly Net Spend, Gross Spend, Refunds, and MoM Growth %
WITH monthly_totals AS (
    SELECT
        d.year_month,
        COUNT(*)                         AS txn_count,
        ROUND(SUM(f.gross_amount), 2)    AS gross_spend,
        ROUND(SUM(f.refund_amount), 2)   AS total_refunds,
        ROUND(SUM(f.net_amount), 2)      AS net_spend
    FROM FACT_TRANSACTIONS f
    JOIN DIM_DATE d ON f.txn_date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    year_month,
    txn_count,
    gross_spend,
    total_refunds,
    net_spend,
    LAG(net_spend) OVER (ORDER BY year_month) AS prev_month_net,
    ROUND(
        CASE
            WHEN LAG(net_spend) OVER (ORDER BY year_month) > 0
            THEN ((net_spend - LAG(net_spend) OVER (ORDER BY year_month))
                  / LAG(net_spend) OVER (ORDER BY year_month)) * 100
        END, 2
    ) AS mom_growth_pct
FROM monthly_totals
ORDER BY year_month;

-- Q2: 3-Month Rolling Average Spend & Cumulative YTD Burn
WITH monthly_totals AS (
    SELECT d.year_month, ROUND(SUM(f.net_amount), 2) AS net_spend
    FROM FACT_TRANSACTIONS f
    JOIN DIM_DATE d ON f.txn_date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    year_month,
    net_spend,
    ROUND(AVG(net_spend) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_avg,
    ROUND(SUM(net_spend) OVER (ORDER BY year_month), 2) AS cumulative_ytd_spend
FROM monthly_totals
ORDER BY year_month;

-- Q3: All PL/SQL Flagged Budget Breaches Ranked by Dollar Overrun
SELECT
    year_month,
    category_name,
    parent_group,
    net_spend,
    budget_amount,
    variance_amount AS overrun_dollars,
    utilization_pct,
    budget_status,
    alert_message
FROM VW_BUDGET_VS_ACTUAL
WHERE budget_status = 'BREACH'
ORDER BY variance_amount DESC, year_month;

-- Q4: Pareto (80/20) Merchant Spend Concentration (excluding Fixed Rent)
WITH merchant_totals AS (
    SELECT
        m.merchant_clean,
        c.category_name,
        COUNT(*) AS txn_count,
        ROUND(SUM(f.net_amount), 2) AS net_spend
    FROM FACT_TRANSACTIONS f
    JOIN DIM_MERCHANT m ON f.merchant_key = m.merchant_key
    JOIN DIM_CATEGORY c ON f.category_key = c.category_key
    WHERE c.category_name <> 'Housing & Rent'
    GROUP BY m.merchant_clean, c.category_name
)
SELECT
    merchant_clean,
    category_name,
    txn_count,
    net_spend,
    ROUND(RATIO_TO_REPORT(net_spend) OVER () * 100, 2) AS spend_share_pct,
    ROUND(
        SUM(net_spend) OVER (ORDER BY net_spend DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
        / SUM(net_spend) OVER () * 100, 2
    ) AS cumulative_share_pct
FROM merchant_totals
ORDER BY net_spend DESC;

-- Q5: Essential vs Discretionary Spend Mix by Month
SELECT
    d.year_month,
    ROUND(SUM(CASE WHEN c.is_discretionary = 'N' THEN f.net_amount ELSE 0 END), 2) AS essential_net,
    ROUND(SUM(CASE WHEN c.is_discretionary = 'Y' THEN f.net_amount ELSE 0 END), 2) AS discretionary_net,
    ROUND(SUM(f.net_amount), 2) AS total_net,
    ROUND(
        100 * SUM(CASE WHEN c.is_discretionary = 'Y' THEN f.net_amount ELSE 0 END)
        / NULLIF(SUM(f.net_amount), 0), 2
    ) AS discretionary_share_pct
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE     d ON f.txn_date_key = d.date_key
JOIN DIM_CATEGORY c ON f.category_key = c.category_key
GROUP BY d.year_month
ORDER BY d.year_month;

-- Q6: Weekday vs Weekend Spend Pattern (excluding Fixed Rent & Utilities)
SELECT
    CASE WHEN d.is_weekend = 'Y' THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    COUNT(*) AS txn_count,
    ROUND(SUM(f.net_amount), 2) AS net_spend,
    ROUND(AVG(f.net_amount), 2) AS avg_ticket_size
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE     d ON f.txn_date_key = d.date_key
JOIN DIM_CATEGORY c ON f.category_key = c.category_key
WHERE c.parent_group <> 'Essential Fixed'
GROUP BY d.is_weekend;

-- Q7: Accrual (Txn Month) vs Cash-Basis (Posting Month) Boundary Reconciliation
WITH txn_m AS (
    SELECT d.year_month, ROUND(SUM(f.net_amount), 2) AS accrual_net
    FROM FACT_TRANSACTIONS f JOIN DIM_DATE d ON f.txn_date_key = d.date_key
    GROUP BY d.year_month
),
post_m AS (
    SELECT d.year_month, ROUND(SUM(f.net_amount), 2) AS cash_posted_net
    FROM FACT_TRANSACTIONS f JOIN DIM_DATE d ON f.post_date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    COALESCE(t.year_month, p.year_month) AS year_month,
    NVL(t.accrual_net, 0)                AS accrual_txn_month_net,
    NVL(p.cash_posted_net, 0)            AS bank_posting_month_net,
    ROUND(NVL(t.accrual_net, 0) - NVL(p.cash_posted_net, 0), 2) AS timing_shift_delta
FROM txn_m t
FULL OUTER JOIN post_m p ON t.year_month = p.year_month
ORDER BY year_month;

-- Q8: Categorisation Method Effectiveness & Uncategorised Governance Audit
SELECT
    categorisation_method,
    COUNT(*) AS txn_count,
    ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_volume,
    ROUND(AVG(categorisation_confidence), 2)         AS avg_confidence,
    ROUND(SUM(net_amount), 2)                        AS total_net_amount
FROM FACT_TRANSACTIONS
GROUP BY categorisation_method
ORDER BY txn_count DESC;
