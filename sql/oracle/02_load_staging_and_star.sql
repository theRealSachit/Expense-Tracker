-- ============================================================================
-- 02_load_staging_and_star.sql
-- Master SQL*Plus / SQLcl Load & Verification Orchestration Script
-- Usage: sqlplus user/pass@db @02_load_staging_and_star.sql
-- Note: For SQL*Loader bulk import, run sqlldr commands first; alternatively
--       execute @02b_seed_sample_data.sql for standalone client-side loading.
-- ============================================================================

SET ECHO ON;
SET DEFINE OFF;

-- Option A: Load pre-generated curated Star Schema inserts
@02b_seed_sample_data.sql

-- Run PL/SQL budget checks & monthly reconciliation across all 2025 months
BEGIN
    PKG_BUDGET_MONITOR.EVALUATE_ALL_MONTHS;

    DELETE FROM ETL_RECONCILIATION_LOG;
    FOR m IN (
        SELECT DISTINCT year_month
        FROM DIM_DATE
        WHERE year_num = 2025
        ORDER BY year_month
    ) LOOP
        PKG_BUDGET_MONITOR.RECONCILE_MONTHLY_TOTALS(m.year_month);
    END LOOP;
    COMMIT;
END;
/

-- Verify row counts
SELECT 'DIM_DATE'          AS table_name, COUNT(*) AS row_cnt FROM DIM_DATE          UNION ALL
SELECT 'DIM_CATEGORY'      AS table_name, COUNT(*) AS row_cnt FROM DIM_CATEGORY      UNION ALL
SELECT 'DIM_MERCHANT'      AS table_name, COUNT(*) AS row_cnt FROM DIM_MERCHANT      UNION ALL
SELECT 'DIM_ACCOUNT'       AS table_name, COUNT(*) AS row_cnt FROM DIM_ACCOUNT       UNION ALL
SELECT 'FACT_TRANSACTIONS' AS table_name, COUNT(*) AS row_cnt FROM FACT_TRANSACTIONS UNION ALL
SELECT 'BUDGET_LIMITS'     AS table_name, COUNT(*) AS row_cnt FROM BUDGET_LIMITS     UNION ALL
SELECT 'BUDGET_ALERT_LOG'  AS table_name, COUNT(*) AS row_cnt FROM BUDGET_ALERT_LOG;

-- Verify reconciliation status
SELECT year_month, source_row_count, target_row_count, source_net_total, target_net_total, variance_amount, recon_status
FROM ETL_RECONCILIATION_LOG
ORDER BY year_month;
