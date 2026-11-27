// ============================================================================
// Power Query (M) Data Ingestion Scripts
// Update pDataFolder parameter to your local data/curated path (or Oracle DB)
// ============================================================================

// Parameter: pDataFolder (Text) e.g. "C:\Projects\personal_expense_tracker\data\curated"

// 1. DIM_DATE
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_date.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"date_key", Int64.Type}, {"full_date", type date}, {"year_num", Int64.Type},
        {"quarter_num", Int64.Type}, {"month_num", Int64.Type}, {"month_name", type text},
        {"year_month", type text}, {"day_of_month", Int64.Type}, {"day_of_week", Int64.Type},
        {"day_name", type text}, {"is_weekend", type text}, {"is_month_end", type text}
    })
in
    Typed

// 2. DIM_CATEGORY
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_category.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"category_key", Int64.Type}, {"category_name", type text}, {"parent_group", type text},
        {"is_discretionary", type text}, {"default_monthly_budget", Currency.Type}
    })
in
    Typed

// 3. DIM_MERCHANT
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_merchant.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"merchant_key", Int64.Type}, {"merchant_clean", type text},
        {"subcategory_name", type text}, {"is_recurring_merchant", type text}
    })
in
    Typed

// 4. DIM_ACCOUNT
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_account.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"account_key", Int64.Type}, {"account_name", type text},
        {"account_type", type text}, {"institution", type text}
    })
in
    Typed

// 5. FACT_TRANSACTIONS
let
    Source = Csv.Document(File.Contents(pDataFolder & "\oracle_fact_transactions.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"transaction_key", Int64.Type}, {"transaction_id", type text},
        {"txn_date_key", Int64.Type}, {"post_date_key", Int64.Type},
        {"category_key", Int64.Type}, {"merchant_key", Int64.Type}, {"account_key", Int64.Type},
        {"txn_timestamp", type datetime}, {"raw_description", type text}, {"transaction_type", type text},
        {"gross_amount", Currency.Type}, {"refund_amount", Currency.Type}, {"net_amount", Currency.Type},
        {"categorisation_method", type text}, {"categorisation_confidence", type number},
        {"is_uncategorised", type text}, {"is_refund", type text},
        {"is_month_end_boundary", type text}, {"cross_month_settlement_lag", Int64.Type},
        {"source_batch_id", type text}
    })
in
    Typed

// 6. BUDGET_LIMITS
let
    Source = Csv.Document(File.Contents(pDataFolder & "\budget_limits.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"budget_id", Int64.Type}, {"year_month", type text}, {"category_key", Int64.Type},
        {"category_name", type text}, {"budget_amount", Currency.Type}, {"warning_threshold_pct", type number}
    })
in
    Typed

// 7. BUDGET_ALERT_LOG (PL/SQL / Verified Alert Output)
let
    Source = Csv.Document(File.Contents(pDataFolder & "\budget_alert_log.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"alert_id", Int64.Type}, {"year_month", type text}, {"category_key", Int64.Type},
        {"category_name", type text}, {"gross_spend", Currency.Type}, {"refund_total", Currency.Type},
        {"net_spend", Currency.Type}, {"budget_amount", Currency.Type},
        {"utilization_pct", type number}, {"variance_amount", Currency.Type},
        {"alert_status", type text}, {"alert_message", type text}
    })
in
    Typed
