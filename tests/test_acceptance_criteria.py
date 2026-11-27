#!/usr/bin/env python3
"""
Automated Acceptance & Edge-Case Verification Suite
Project: Personal Expense Tracker and Budget Dashboard (Banking & Finance)
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import unittest

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "raw_bank_transactions.csv"
CURATED_DIR = PROJECT_ROOT / "data" / "curated"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = PROJECT_ROOT / "sql" / "oracle"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
DOCS_DIR = PROJECT_ROOT / "docs"
DASHBOARD_HTML = PROJECT_ROOT / "dashboard" / "index.html"
NOTEBOOK_PATH = PROJECT_ROOT / "notebooks" / "01_expense_cleaning_and_categorization.ipynb"


class TestPersonalExpenseTracker(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df_raw = pd.read_csv(RAW_PATH)
        cls.df_fact = pd.read_csv(CURATED_DIR / "oracle_fact_transactions.csv")
        cls.df_date = pd.read_csv(CURATED_DIR / "dim_date.csv")
        cls.df_cat = pd.read_csv(CURATED_DIR / "dim_category.csv")
        cls.df_merch = pd.read_csv(CURATED_DIR / "dim_merchant.csv")
        cls.df_acct = pd.read_csv(CURATED_DIR / "dim_account.csv")
        cls.df_budget = pd.read_csv(CURATED_DIR / "budget_limits.csv")
        cls.df_alerts = pd.read_csv(CURATED_DIR / "budget_alert_log.csv")
        cls.df_recon = pd.read_csv(CURATED_DIR / "monthly_reconciliation.csv")

        with open(REPORTS_DIR / "etl_audit_summary.json", encoding="utf-8") as f:
            cls.etl_audit = json.load(f)
        with open(REPORTS_DIR / "reconciliation_and_breach_audit.json", encoding="utf-8") as f:
            cls.recon_audit = json.load(f)

    def test_01_monthly_totals_reconcile_with_zero_variance(self) -> None:
        """Acceptance Criterion: Monthly totals in curated Star Schema match source to $0.00."""
        self.assertEqual(len(self.df_recon), 12)
        self.assertTrue(self.recon_audit["reconciliation_all_months_matched"])
        self.assertEqual(self.etl_audit["overall_reconciliation_variance"], 0.0)
        self.assertTrue((self.df_recon["variance_amount"].abs() < 0.005).all())
        self.assertTrue((self.df_recon["recon_status"] == "MATCHED").all())
        self.assertTrue((self.df_recon["source_row_count"] == self.df_recon["target_row_count"]).all())

        # Cross-check directly in SQLite against DIM_DATE + FACT_TRANSACTIONS
        conn = sqlite3.connect(":memory:")
        self.df_fact.to_sql("fact_transactions", conn, index=False)
        self.df_date.to_sql("dim_date", conn, index=False)
        db_monthly = pd.read_sql_query(
            """
            SELECT d.year_month, COUNT(*) AS cnt, ROUND(SUM(f.net_amount), 2) AS net_spend
            FROM fact_transactions f
            JOIN dim_date d ON f.txn_date_key = d.date_key
            GROUP BY d.year_month
            ORDER BY d.year_month
            """,
            conn,
        )
        conn.close()
        merged = self.df_recon.merge(db_monthly, left_on="txn_year_month", right_on="year_month")
        self.assertEqual(len(merged), 12)
        self.assertTrue(((merged["source_net_total"] - merged["net_spend"]).abs() < 0.005).all())
        self.assertTrue((merged["source_row_count"] == merged["cnt"]).all())

    def test_02_duplicate_suppression(self) -> None:
        """Edge Case: Exact duplicate feed rows removed without altering unique transactions."""
        self.assertEqual(len(self.df_raw), 721)
        self.assertEqual(len(self.df_fact), 703)
        self.assertEqual(self.etl_audit["exact_duplicates_removed"], 18)
        self.assertEqual(self.df_fact["transaction_id"].nunique(), len(self.df_fact))

    def test_03_uncategorised_expenses_quarantined(self) -> None:
        """Edge Case: Ambiguous bank descriptors are explicitly flagged Uncategorised."""
        uncat = self.df_fact[self.df_fact["is_uncategorised"] == "Y"]
        self.assertEqual(len(uncat), 26)
        self.assertTrue((uncat["categorisation_method"] == "UNCAT_FALLBACK").all())
        uncat_cat_key = int(self.df_cat.loc[self.df_cat["category_name"] == "Uncategorised", "category_key"].iloc[0])
        self.assertTrue((uncat["category_key"] == uncat_cat_key).all())

    def test_04_refund_entries_sign_and_constraint_integrity(self) -> None:
        """Edge Case: Refunds reduce net spend without corrupting gross spend."""
        refunds = self.df_fact[self.df_fact["is_refund"] == "Y"]
        debits = self.df_fact[self.df_fact["is_refund"] == "N"]
        self.assertEqual(len(refunds), 26)
        self.assertTrue((refunds["transaction_type"] == "REFUND").all())
        self.assertTrue((refunds["gross_amount"] == 0).all())
        self.assertTrue((refunds["refund_amount"] > 0).all())
        self.assertTrue(((refunds["net_amount"] + refunds["refund_amount"]).abs() < 0.005).all())

        self.assertTrue((debits["transaction_type"] == "DEBIT").all())
        self.assertTrue((debits["refund_amount"] == 0).all())
        self.assertTrue(((debits["net_amount"] - debits["gross_amount"]).abs() < 0.005).all())
        self.assertAlmostEqual(float(refunds["refund_amount"].sum()), 1344.79, places=2)

    def test_05_month_end_boundary_and_cross_month_settlements(self) -> None:
        """Edge Case: Month-end boundary timestamps and posting-month lags reconcile identically."""
        boundary = self.df_fact[self.df_fact["is_month_end_boundary"] == "Y"]
        self.assertEqual(len(boundary), 49)
        cross_month = self.df_fact[self.df_fact["cross_month_settlement_lag"] > 0]
        self.assertGreaterEqual(len(cross_month), 43)

        # Grand total by txn_date_key must equal grand total by post_date_key
        txn_sum = self.df_fact.merge(self.df_date, left_on="txn_date_key", right_on="date_key")["net_amount"].sum()
        post_sum = self.df_fact.merge(self.df_date, left_on="post_date_key", right_on="date_key")["net_amount"].sum()
        self.assertAlmostEqual(float(txn_sum), float(post_sum), places=2)
        self.assertAlmostEqual(float(txn_sum), 64294.68, places=2)

    def test_06_budget_breaches_flagged_and_plsql_defined(self) -> None:
        """Acceptance Criterion: Budget breaches evaluated accurately and defined in Oracle PL/SQL."""
        self.assertEqual(len(self.df_alerts), 120)
        breaches = self.df_alerts[self.df_alerts["alert_status"] == "BREACH"]
        warnings = self.df_alerts[self.df_alerts["alert_status"] == "WARNING"]
        oks = self.df_alerts[self.df_alerts["alert_status"] == "OK"]
        self.assertEqual(len(breaches), 23)
        self.assertEqual(len(warnings), 47)
        self.assertEqual(len(oks), 50)
        self.assertTrue((breaches["net_spend"] > breaches["budget_amount"]).all())

        plsql_text = (SQL_DIR / "03_plsql_budget_check.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE OR REPLACE PACKAGE PKG_BUDGET_MONITOR", plsql_text)
        self.assertIn("PROCEDURE CHECK_CATEGORY_BUDGET", plsql_text)
        self.assertIn("PROCEDURE RECONCILE_MONTHLY_TOTALS", plsql_text)
        self.assertIn("TRG_FACT_TXN_BUDGET_GUARD", plsql_text)

    def test_07_star_schema_referential_integrity(self) -> None:
        """Star Schema: All foreign keys in FACT_TRANSACTIONS and BUDGET_LIMITS resolve."""
        date_keys = set(self.df_date["date_key"])
        cat_keys = set(self.df_cat["category_key"])
        merch_keys = set(self.df_merch["merchant_key"])
        acct_keys = set(self.df_acct["account_key"])

        self.assertTrue(set(self.df_fact["txn_date_key"]).issubset(date_keys))
        self.assertTrue(set(self.df_fact["post_date_key"]).issubset(date_keys))
        self.assertTrue(set(self.df_fact["category_key"]).issubset(cat_keys))
        self.assertTrue(set(self.df_fact["merchant_key"]).issubset(merch_keys))
        self.assertTrue(set(self.df_fact["account_key"]).issubset(acct_keys))
        self.assertTrue(set(self.df_budget["category_key"]).issubset(cat_keys))

    def test_08_required_deliverables_present_and_complete(self) -> None:
        """Deliverables: Docs, SQL scripts, notebook, Power BI artifacts, dashboard, reports exist."""
        required_files = [
            PROJECT_ROOT / "README.md",
            DOCS_DIR / "01_problem_statement_and_kpis.md",
            DOCS_DIR / "02_star_schema_architecture.md",
            DOCS_DIR / "03_demo_video_script.md",
            DOCS_DIR / "images" / "star_schema_diagram.png",
            NOTEBOOK_PATH,
            SQL_DIR / "01_ddl_star_schema.sql",
            SQL_DIR / "02_load_staging_and_star.sql",
            SQL_DIR / "02b_seed_sample_data.sql",
            SQL_DIR / "03_plsql_budget_check.sql",
            SQL_DIR / "04_analytical_views.sql",
            SQL_DIR / "05_analytical_queries.sql",
            SQL_DIR / "sqlldr" / "stg_raw_transactions.ctl",
            SQL_DIR / "sqlldr" / "fact_transactions.ctl",
            POWERBI_DIR / "POWERBI_BUILD_GUIDE.md",
            POWERBI_DIR / "dax" / "measures.dax",
            POWERBI_DIR / "power_query_m" / "load_star_schema.pq",
            POWERBI_DIR / "theme" / "finance_theme.json",
            REPORTS_DIR / "data_quality_report.md",
            REPORTS_DIR / "insights_summary.md",
            REPORTS_DIR / "figures" / "01_category_spend_pie_and_breakdown.png",
            REPORTS_DIR / "figures" / "02_monthly_spend_trend_and_budget.png",
            REPORTS_DIR / "figures" / "03_budget_breach_heatmap.png",
            REPORTS_DIR / "figures" / "04_data_quality_and_reconciliation.png",
            DASHBOARD_HTML,
        ]
        for path in required_files:
            self.assertTrue(path.exists(), f"Missing required deliverable: {path}")
            self.assertGreater(path.stat().st_size, 0, f"Empty deliverable: {path}")

        html_text = DASHBOARD_HTML.read_text(encoding="utf-8")
        self.assertIn("pieChart", html_text)
        self.assertIn("trendChart", html_text)
        self.assertIn("renderDrillDown", html_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
