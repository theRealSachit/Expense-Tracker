"""
Local Star-Schema Verification, Reconciliation & Budget Breach Simulation.

Loads the curated Star Schema CSVs into a temporary SQLite database mirroring
the Oracle DDL & PL/SQL PKG_BUDGET_MONITOR logic, executes automated assertions,
and exports:
- data/curated/budget_alert_log.csv
- reports/reconciliation_and_breach_audit.json
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CURATED_DIR = PROJECT_ROOT / "data" / "curated"
REPORTS_DIR = PROJECT_ROOT / "reports"


def verify_and_audit() -> dict:
    df_date = pd.read_csv(CURATED_DIR / "dim_date.csv")
    df_cat = pd.read_csv(CURATED_DIR / "dim_category.csv")
    df_merch = pd.read_csv(CURATED_DIR / "dim_merchant.csv")
    df_acct = pd.read_csv(CURATED_DIR / "dim_account.csv")
    df_fact = pd.read_csv(CURATED_DIR / "oracle_fact_transactions.csv")
    df_budget = pd.read_csv(CURATED_DIR / "budget_limits.csv")
    df_recon = pd.read_csv(CURATED_DIR / "monthly_reconciliation.csv")

    conn = sqlite3.connect(":memory:")
    df_date.to_sql("dim_date", conn, index=False, if_exists="replace")
    df_cat.to_sql("dim_category", conn, index=False, if_exists="replace")
    df_merch.to_sql("dim_merchant", conn, index=False, if_exists="replace")
    df_acct.to_sql("dim_account", conn, index=False, if_exists="replace")
    df_fact.to_sql("fact_transactions", conn, index=False, if_exists="replace")
    df_budget.to_sql("budget_limits", conn, index=False, if_exists="replace")

    # 1. Assert monthly totals in Star Schema match monthly_reconciliation.csv to $0.00
    sql_monthly = """
    SELECT
        d.year_month,
        COUNT(*) AS fact_rows,
        ROUND(SUM(f.gross_amount), 2) AS fact_gross,
        ROUND(SUM(f.refund_amount), 2) AS fact_refunds,
        ROUND(SUM(f.net_amount), 2) AS fact_net
    FROM fact_transactions f
    JOIN dim_date d ON f.txn_date_key = d.date_key
    GROUP BY d.year_month
    ORDER BY d.year_month
    """
    db_monthly = pd.read_sql_query(sql_monthly, conn)
    merged = df_recon.merge(db_monthly, left_on="txn_year_month", right_on="year_month", how="outer")
    merged["db_vs_source_variance"] = (merged["source_net_total"] - merged["fact_net"]).round(2)
    assert (merged["db_vs_source_variance"].abs() < 0.005).all(), "Monthly reconciliation mismatch detected!"
    assert (merged["source_row_count"] == merged["fact_rows"]).all(), "Monthly row count mismatch detected!"

    # 2. Assert posting-date vs txn-date overall grand total matches (boundary check)
    sql_post_total = """
    SELECT ROUND(SUM(f.net_amount), 2) AS post_net, COUNT(*) AS post_rows
    FROM fact_transactions f
    JOIN dim_date dp ON f.post_date_key = dp.date_key
    """
    post_df = pd.read_sql_query(sql_post_total, conn)
    assert abs(float(post_df.loc[0, "post_net"]) - float(db_monthly["fact_net"].sum())) < 0.005
    assert int(post_df.loc[0, "post_rows"]) == len(df_fact)

    # 3. Mirror Oracle PL/SQL PKG_BUDGET_MONITOR.EVALUATE_ALL_MONTHS
    sql_budget_check = """
    SELECT
        b.year_month,
        c.category_key,
        c.category_name,
        c.parent_group,
        ROUND(COALESCE(SUM(f.gross_amount), 0), 2) AS gross_spend,
        ROUND(COALESCE(SUM(f.refund_amount), 0), 2) AS refund_total,
        ROUND(COALESCE(SUM(f.net_amount), 0), 2) AS net_spend,
        ROUND(b.budget_amount, 2) AS budget_amount,
        ROUND(
            CASE WHEN b.budget_amount > 0 THEN (COALESCE(SUM(f.net_amount), 0) / b.budget_amount) * 100.0
            ELSE 0 END, 2
        ) AS utilization_pct,
        ROUND(COALESCE(SUM(f.net_amount), 0) - b.budget_amount, 2) AS variance_amount,
        CASE
            WHEN COALESCE(SUM(f.net_amount), 0) > b.budget_amount THEN 'BREACH'
            WHEN (COALESCE(SUM(f.net_amount), 0) / b.budget_amount) * 100.0 >= b.warning_threshold_pct THEN 'WARNING'
            ELSE 'OK'
        END AS alert_status
    FROM budget_limits b
    JOIN dim_category c ON b.category_key = c.category_key
    LEFT JOIN (
        SELECT ft.*, dt.year_month
        FROM fact_transactions ft
        JOIN dim_date dt ON ft.txn_date_key = dt.date_key
    ) f ON f.category_key = b.category_key AND f.year_month = b.year_month
    GROUP BY b.year_month, c.category_key, c.category_name, c.parent_group, b.budget_amount, b.warning_threshold_pct
    ORDER BY b.year_month, c.category_key
    """
    alerts_df = pd.read_sql_query(sql_budget_check, conn)
    alerts_df.insert(0, "alert_id", range(1, len(alerts_df) + 1))
    alerts_df["alert_message"] = alerts_df.apply(
        lambda r: (
            f"BUDGET BREACH: {r['category_name']} in {r['year_month']} spent "
            f"${r['net_spend']:,.2f} vs ${r['budget_amount']:,.2f} limit ({r['utilization_pct']:.1f}%)"
            if r["alert_status"] == "BREACH"
            else (
                f"WARNING: {r['category_name']} in {r['year_month']} reached {r['utilization_pct']:.1f}% of budget"
                if r["alert_status"] == "WARNING"
                else f"OK: {r['category_name']} within budget ({r['utilization_pct']:.1f}%)"
            )
        ),
        axis=1,
    )
    alerts_df.to_csv(CURATED_DIR / "budget_alert_log.csv", index=False)

    # 4. Assert refund and uncategorised integrity
    uncat_rows = pd.read_sql_query(
        "SELECT raw_description FROM fact_transactions WHERE is_uncategorised = 'Y'", conn
    )
    refund_bad = pd.read_sql_query(
        "SELECT COUNT(*) AS cnt FROM fact_transactions WHERE is_refund = 'Y' AND (net_amount >= 0 OR gross_amount != 0 OR refund_amount <= 0)",
        conn,
    )
    assert int(refund_bad.loc[0, "cnt"]) == 0, "Refund sign integrity failed!"

    breaches = alerts_df[alerts_df["alert_status"] == "BREACH"]
    warnings = alerts_df[alerts_df["alert_status"] == "WARNING"]
    assert len(breaches) >= 3, "Expected at least 3 budget breaches for testing!"

    # Cross-month posting lag breakdown
    cross_month_df = pd.read_sql_query(
        """
        SELECT
            dt.year_month AS txn_month,
            dp.year_month AS post_month,
            COUNT(*) AS txn_count,
            ROUND(SUM(f.net_amount), 2) AS net_amount
        FROM fact_transactions f
        JOIN dim_date dt ON f.txn_date_key = dt.date_key
        JOIN dim_date dp ON f.post_date_key = dp.date_key
        WHERE dt.year_month != dp.year_month
        GROUP BY dt.year_month, dp.year_month
        ORDER BY dt.year_month
        """,
        conn,
    )

    audit = {
        "reconciliation_all_months_matched": True,
        "months_reconciled": int(len(merged)),
        "total_fact_rows": int(len(df_fact)),
        "total_net_spend": round(float(db_monthly["fact_net"].sum()), 2),
        "total_gross_spend": round(float(db_monthly["fact_gross"].sum()), 2),
        "total_refunds": round(float(db_monthly["fact_refunds"].sum()), 2),
        "budget_checks_evaluated": int(len(alerts_df)),
        "breach_count": int(len(breaches)),
        "warning_count": int(len(warnings)),
        "ok_count": int((alerts_df["alert_status"] == "OK").sum()),
        "breach_details": breaches[
            ["year_month", "category_name", "net_spend", "budget_amount", "utilization_pct", "variance_amount"]
        ].to_dict(orient="records"),
        "uncategorised_unique_descriptors": sorted(uncat_rows["raw_description"].unique().tolist()),
        "cross_month_settlements": cross_month_df.to_dict(orient="records"),
        "monthly_reconciliation_table": merged[
            ["year_month", "source_row_count", "fact_rows", "source_net_total", "fact_gross", "fact_refunds", "fact_net", "db_vs_source_variance", "recon_status"]
        ].to_dict(orient="records"),
    }

    with open(REPORTS_DIR / "reconciliation_and_breach_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print("Verification & Reconciliation PASSED (0.00 variance across all 12 months).")
    print(f"Budget Alerts -> BREACH: {len(breaches)}, WARNING: {len(warnings)}, OK: {audit['ok_count']}")
    for b in audit["breach_details"]:
        print(f"  - {b['year_month']} | {b['category_name']}: ${b['net_spend']:.2f} / ${b['budget_amount']:.2f} ({b['utilization_pct']}%)")
    return audit


if __name__ == "__main__":
    verify_and_audit()
