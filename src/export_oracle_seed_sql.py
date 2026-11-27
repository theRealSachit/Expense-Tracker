"""
Generates Oracle SQL standalone seed file (sql/oracle/02b_seed_sample_data.sql)
from the curated Star Schema CSVs so users can load the entire dataset directly
in Oracle SQL Developer / SQL*Plus / LiveSQL without needing SQL*Loader.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CURATED_DIR = PROJECT_ROOT / "data" / "curated"
OUT_SQL = PROJECT_ROOT / "sql" / "oracle" / "02b_seed_sample_data.sql"


def esc(val: object) -> str:
    return str(val).replace("'", "''")


def export_seed() -> None:
    df_date = pd.read_csv(CURATED_DIR / "dim_date.csv")
    df_cat = pd.read_csv(CURATED_DIR / "dim_category.csv")
    df_merch = pd.read_csv(CURATED_DIR / "dim_merchant.csv")
    df_acct = pd.read_csv(CURATED_DIR / "dim_account.csv")
    df_budget = pd.read_csv(CURATED_DIR / "budget_limits.csv")
    df_fact = pd.read_csv(CURATED_DIR / "oracle_fact_transactions.csv")

    lines: list[str] = [
        "-- ============================================================================",
        "-- 02b_seed_sample_data.sql (Auto-generated from data/curated/*.csv)",
        "-- Standalone Oracle INSERT script for Star Schema dimensions, budgets & facts",
        "-- ============================================================================",
        "SET DEFINE OFF;",
        "",
        "-- 1. DIM_CATEGORY",
    ]
    for _, r in df_cat.iterrows():
        lines.append(
            f"INSERT INTO DIM_CATEGORY (category_key, category_name, parent_group, is_discretionary, default_monthly_budget) "
            f"VALUES ({int(r['category_key'])}, '{esc(r['category_name'])}', '{esc(r['parent_group'])}', "
            f"'{esc(r['is_discretionary'])}', {float(r['default_monthly_budget']):.2f});"
        )

    lines.append("\n-- 2. DIM_MERCHANT")
    for _, r in df_merch.iterrows():
        lines.append(
            f"INSERT INTO DIM_MERCHANT (merchant_key, merchant_clean, subcategory_name, is_recurring_merchant) "
            f"VALUES ({int(r['merchant_key'])}, '{esc(r['merchant_clean'])}', '{esc(r['subcategory_name'])}', "
            f"'{esc(r['is_recurring_merchant'])}');"
        )

    lines.append("\n-- 3. DIM_ACCOUNT")
    for _, r in df_acct.iterrows():
        lines.append(
            f"INSERT INTO DIM_ACCOUNT (account_key, account_name, account_type, institution) "
            f"VALUES ({int(r['account_key'])}, '{esc(r['account_name'])}', '{esc(r['account_type'])}', '{esc(r['institution'])}');"
        )

    lines.append("\n-- 4. DIM_DATE")
    for _, r in df_date.iterrows():
        lines.append(
            f"INSERT INTO DIM_DATE (date_key, full_date, year_num, quarter_num, month_num, month_name, year_month, "
            f"day_of_month, day_of_week, day_name, is_weekend, is_month_end) VALUES ("
            f"{int(r['date_key'])}, DATE '{r['full_date']}', {int(r['year_num'])}, {int(r['quarter_num'])}, "
            f"{int(r['month_num'])}, '{esc(r['month_name'])}', '{esc(r['year_month'])}', {int(r['day_of_month'])}, "
            f"{int(r['day_of_week'])}, '{esc(r['day_name'])}', '{esc(r['is_weekend'])}', '{esc(r['is_month_end'])}');"
        )

    lines.append("\n-- 5. BUDGET_LIMITS")
    for _, r in df_budget.iterrows():
        lines.append(
            f"INSERT INTO BUDGET_LIMITS (budget_id, year_month, category_key, budget_amount, warning_threshold_pct) VALUES ("
            f"{int(r['budget_id'])}, '{esc(r['year_month'])}', {int(r['category_key'])}, "
            f"{float(r['budget_amount']):.2f}, {float(r['warning_threshold_pct']):.2f});"
        )

    lines.append("\n-- 6. FACT_TRANSACTIONS")
    for _, r in df_fact.iterrows():
        lines.append(
            f"INSERT INTO FACT_TRANSACTIONS (transaction_key, transaction_id, txn_date_key, post_date_key, "
            f"category_key, merchant_key, account_key, txn_timestamp, raw_description, transaction_type, "
            f"gross_amount, refund_amount, net_amount, categorisation_method, categorisation_confidence, "
            f"is_uncategorised, is_refund, is_month_end_boundary, cross_month_settlement_lag, source_batch_id) VALUES ("
            f"{int(r['transaction_key'])}, '{esc(r['transaction_id'])}', {int(r['txn_date_key'])}, {int(r['post_date_key'])}, "
            f"{int(r['category_key'])}, {int(r['merchant_key'])}, {int(r['account_key'])}, "
            f"TO_TIMESTAMP('{r['txn_timestamp']}', 'YYYY-MM-DD HH24:MI:SS'), '{esc(r['raw_description'])}', "
            f"'{esc(r['transaction_type'])}', {float(r['gross_amount']):.2f}, {float(r['refund_amount']):.2f}, "
            f"{float(r['net_amount']):.2f}, '{esc(r['categorisation_method'])}', {float(r['categorisation_confidence']):.2f}, "
            f"'{esc(r['is_uncategorised'])}', '{esc(r['is_refund'])}', '{esc(r['is_month_end_boundary'])}', "
            f"{int(r['cross_month_settlement_lag'])}, '{esc(r['source_batch_id'])}');"
        )

    lines.append("\nCOMMIT;")
    OUT_SQL.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Exported standalone Oracle seed SQL: {OUT_SQL} ({len(lines)} lines)")


if __name__ == "__main__":
    export_seed()
