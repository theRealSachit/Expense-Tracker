OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE '../../data/curated/oracle_fact_transactions.csv'
BADFILE 'fact_transactions.bad'
DISCARDFILE 'fact_transactions.dsc'
TRUNCATE INTO TABLE FACT_TRANSACTIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_key,
    transaction_id,
    txn_date_key,
    post_date_key,
    category_key,
    merchant_key,
    account_key,
    txn_timestamp TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    raw_description,
    transaction_type,
    gross_amount,
    refund_amount,
    net_amount,
    categorisation_method,
    categorisation_confidence,
    is_uncategorised,
    is_refund,
    is_month_end_boundary,
    cross_month_settlement_lag,
    source_batch_id
)
