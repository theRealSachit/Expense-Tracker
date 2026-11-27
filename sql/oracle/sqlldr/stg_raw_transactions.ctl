OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE '../../data/raw/raw_bank_transactions.csv'
BADFILE 'stg_raw_transactions.bad'
TRUNCATE INTO TABLE STG_RAW_TRANSACTIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_id,
    txn_timestamp_raw,
    posting_date_raw,
    raw_description,
    amount_raw,
    txn_direction,
    account_name,
    source_batch_id
)
