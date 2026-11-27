-- ============================================================================
-- 01_ddl_star_schema.sql
-- Personal Expense Tracker & Budget Governance Data Warehouse (Oracle 19c/21c)
-- Creates Staging, Star Schema Dimensions, Fact Table, Governance & Audit Tables
-- ============================================================================

-- Idempotent cleanup block
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'BUDGET_ALERT_LOG', 'ETL_RECONCILIATION_LOG', 'BUDGET_LIMITS',
            'FACT_TRANSACTIONS', 'STG_RAW_TRANSACTIONS',
            'DIM_DATE', 'DIM_CATEGORY', 'DIM_MERCHANT', 'DIM_ACCOUNT'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

BEGIN
    FOR s IN (
        SELECT sequence_name FROM user_sequences
        WHERE sequence_name IN ('SEQ_ALERT_ID', 'SEQ_RECON_ID', 'SEQ_BUDGET_ID', 'SEQ_TXN_KEY')
    ) LOOP
        EXECUTE IMMEDIATE 'DROP SEQUENCE ' || s.sequence_name;
    END LOOP;
END;
/

-- Sequences
CREATE SEQUENCE SEQ_TXN_KEY    START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE SEQ_BUDGET_ID  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE SEQ_ALERT_ID   START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE SEQ_RECON_ID   START WITH 1 INCREMENT BY 1 NOCACHE;

-- 1. Staging Table (for raw CSV / SQL*Loader ingestion & pre-ETL reconciliation)
CREATE TABLE STG_RAW_TRANSACTIONS (
    transaction_id     VARCHAR2(30)   NOT NULL,
    txn_timestamp_raw  VARCHAR2(40),
    posting_date_raw   VARCHAR2(20),
    raw_description    VARCHAR2(250),
    amount_raw         VARCHAR2(40),
    txn_direction      VARCHAR2(20),
    account_name       VARCHAR2(80),
    source_batch_id    VARCHAR2(30),
    loaded_at          TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL
);

-- 2. Dimension: Date (Role-playing for Transaction Date & Posting Date)
CREATE TABLE DIM_DATE (
    date_key      NUMBER(8)     CONSTRAINT PK_DIM_DATE PRIMARY KEY,
    full_date     DATE          NOT NULL,
    year_num      NUMBER(4)     NOT NULL,
    quarter_num   NUMBER(1)     NOT NULL CHECK (quarter_num BETWEEN 1 AND 4),
    month_num     NUMBER(2)     NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_name    VARCHAR2(15)  NOT NULL,
    year_month    VARCHAR2(7)   NOT NULL,
    day_of_month  NUMBER(2)     NOT NULL,
    day_of_week   NUMBER(1)     NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    day_name      VARCHAR2(10)  NOT NULL,
    is_weekend    CHAR(1)       NOT NULL CHECK (is_weekend IN ('Y', 'N')),
    is_month_end  CHAR(1)       NOT NULL CHECK (is_month_end IN ('Y', 'N'))
);

CREATE INDEX IDX_DIM_DATE_YM ON DIM_DATE (year_month);

-- 3. Dimension: Category
CREATE TABLE DIM_CATEGORY (
    category_key            NUMBER(10)    CONSTRAINT PK_DIM_CATEGORY PRIMARY KEY,
    category_name           VARCHAR2(50)  NOT NULL CONSTRAINT UK_DIM_CATEGORY_NAME UNIQUE,
    parent_group            VARCHAR2(30)  NOT NULL,
    is_discretionary        CHAR(1)       NOT NULL CHECK (is_discretionary IN ('Y', 'N')),
    default_monthly_budget  NUMBER(12,2)  NOT NULL CHECK (default_monthly_budget >= 0)
);

-- 4. Dimension: Merchant
CREATE TABLE DIM_MERCHANT (
    merchant_key           NUMBER(10)    CONSTRAINT PK_DIM_MERCHANT PRIMARY KEY,
    merchant_clean         VARCHAR2(80)  NOT NULL CONSTRAINT UK_DIM_MERCHANT_NAME UNIQUE,
    subcategory_name       VARCHAR2(50)  NOT NULL,
    is_recurring_merchant  CHAR(1)       NOT NULL CHECK (is_recurring_merchant IN ('Y', 'N'))
);

-- 5. Dimension: Account
CREATE TABLE DIM_ACCOUNT (
    account_key   NUMBER(10)    CONSTRAINT PK_DIM_ACCOUNT PRIMARY KEY,
    account_name  VARCHAR2(60)  NOT NULL CONSTRAINT UK_DIM_ACCOUNT_NAME UNIQUE,
    account_type  VARCHAR2(30)  NOT NULL,
    institution   VARCHAR2(50)  NOT NULL
);

-- 6. Fact Table: Transactions (Grain: 1 row per deduplicated transaction)
CREATE TABLE FACT_TRANSACTIONS (
    transaction_key             NUMBER(12)    DEFAULT SEQ_TXN_KEY.NEXTVAL CONSTRAINT PK_FACT_TXN PRIMARY KEY,
    transaction_id              VARCHAR2(30)  NOT NULL CONSTRAINT UK_FACT_TXN_ID UNIQUE,
    txn_date_key                NUMBER(8)     NOT NULL CONSTRAINT FK_FACT_TXN_DATE  REFERENCES DIM_DATE(date_key),
    post_date_key               NUMBER(8)     NOT NULL CONSTRAINT FK_FACT_POST_DATE REFERENCES DIM_DATE(date_key),
    category_key                NUMBER(10)    NOT NULL CONSTRAINT FK_FACT_CATEGORY  REFERENCES DIM_CATEGORY(category_key),
    merchant_key                NUMBER(10)    NOT NULL CONSTRAINT FK_FACT_MERCHANT  REFERENCES DIM_MERCHANT(merchant_key),
    account_key                 NUMBER(10)    NOT NULL CONSTRAINT FK_FACT_ACCOUNT   REFERENCES DIM_ACCOUNT(account_key),
    txn_timestamp               TIMESTAMP     NOT NULL,
    raw_description             VARCHAR2(200) NOT NULL,
    transaction_type            VARCHAR2(20)  NOT NULL CHECK (transaction_type IN ('DEBIT', 'REFUND')),
    gross_amount                NUMBER(12,2)  NOT NULL CHECK (gross_amount >= 0),
    refund_amount               NUMBER(12,2)  NOT NULL CHECK (refund_amount >= 0),
    net_amount                  NUMBER(12,2)  NOT NULL,
    categorisation_method       VARCHAR2(30)  NOT NULL,
    categorisation_confidence   NUMBER(5,2)   NOT NULL,
    is_uncategorised            CHAR(1)       NOT NULL CHECK (is_uncategorised IN ('Y', 'N')),
    is_refund                   CHAR(1)       NOT NULL CHECK (is_refund IN ('Y', 'N')),
    is_month_end_boundary       CHAR(1)       NOT NULL CHECK (is_month_end_boundary IN ('Y', 'N')),
    cross_month_settlement_lag  NUMBER(4)     NOT NULL,
    source_batch_id             VARCHAR2(30)  NOT NULL,
    CONSTRAINT CHK_FACT_AMOUNT_CONSISTENCY CHECK (
        (transaction_type = 'DEBIT'  AND gross_amount >= 0 AND refund_amount = 0 AND net_amount = gross_amount) OR
        (transaction_type = 'REFUND' AND gross_amount = 0  AND refund_amount > 0 AND net_amount = -refund_amount)
    )
);

CREATE INDEX IDX_FACT_TXN_DATE     ON FACT_TRANSACTIONS (txn_date_key);
CREATE INDEX IDX_FACT_POST_DATE    ON FACT_TRANSACTIONS (post_date_key);
CREATE INDEX IDX_FACT_CATEGORY     ON FACT_TRANSACTIONS (category_key);
CREATE INDEX IDX_FACT_MERCHANT     ON FACT_TRANSACTIONS (merchant_key);
CREATE INDEX IDX_FACT_ACCOUNT      ON FACT_TRANSACTIONS (account_key);
CREATE INDEX IDX_FACT_UNCAT_REFUND ON FACT_TRANSACTIONS (is_uncategorised, is_refund);

-- 7. Governance Table: Monthly Category Budget Limits
CREATE TABLE BUDGET_LIMITS (
    budget_id              NUMBER(10)    DEFAULT SEQ_BUDGET_ID.NEXTVAL CONSTRAINT PK_BUDGET_LIMITS PRIMARY KEY,
    year_month             VARCHAR2(7)   NOT NULL,
    category_key           NUMBER(10)    NOT NULL CONSTRAINT FK_BUDGET_CAT REFERENCES DIM_CATEGORY(category_key),
    budget_amount          NUMBER(12,2)  NOT NULL CHECK (budget_amount >= 0),
    warning_threshold_pct  NUMBER(5,2)   DEFAULT 80.00 NOT NULL CHECK (warning_threshold_pct BETWEEN 1 AND 100),
    CONSTRAINT UK_BUDGET_YM_CAT UNIQUE (year_month, category_key)
);

-- 8. PL/SQL Audit Table: Budget Alert Log
CREATE TABLE BUDGET_ALERT_LOG (
    alert_id         NUMBER(12)    DEFAULT SEQ_ALERT_ID.NEXTVAL CONSTRAINT PK_BUDGET_ALERT_LOG PRIMARY KEY,
    checked_at       TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    year_month       VARCHAR2(7)   NOT NULL,
    category_key     NUMBER(10)    NOT NULL CONSTRAINT FK_ALERT_CAT REFERENCES DIM_CATEGORY(category_key),
    gross_spend      NUMBER(12,2)  NOT NULL,
    refund_total     NUMBER(12,2)  NOT NULL,
    net_spend        NUMBER(12,2)  NOT NULL,
    budget_amount    NUMBER(12,2)  NOT NULL,
    utilization_pct  NUMBER(7,2)   NOT NULL,
    variance_amount  NUMBER(12,2)  NOT NULL,
    alert_status     VARCHAR2(20)  NOT NULL CHECK (alert_status IN ('OK', 'WARNING', 'BREACH', 'NO_BUDGET')),
    alert_message    VARCHAR2(400) NOT NULL
);

CREATE INDEX IDX_ALERT_YM_STATUS ON BUDGET_ALERT_LOG (year_month, alert_status);

-- 9. ETL Reconciliation Audit Table
CREATE TABLE ETL_RECONCILIATION_LOG (
    recon_id          NUMBER(10)    DEFAULT SEQ_RECON_ID.NEXTVAL CONSTRAINT PK_ETL_RECON_LOG PRIMARY KEY,
    run_timestamp     TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    year_month        VARCHAR2(7)   NOT NULL,
    source_row_count  NUMBER(10)    NOT NULL,
    target_row_count  NUMBER(10)    NOT NULL,
    source_net_total  NUMBER(14,2)  NOT NULL,
    target_net_total  NUMBER(14,2)  NOT NULL,
    variance_amount   NUMBER(14,2)  NOT NULL,
    recon_status      VARCHAR2(20)  NOT NULL CHECK (recon_status IN ('MATCHED', 'DISCREPANCY'))
);

PROMPT Star Schema DDL created successfully.
