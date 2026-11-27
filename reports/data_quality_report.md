# Data Quality, Edge-Case & Reconciliation Report (FY 2025)

## 1. Executive Audit Summary

| Audit Dimension | Metric / Outcome | Status |
| :--- | :--- | :--- |
| **Raw Source Records Ingested** | `721` rows (`raw_bank_transactions.csv`) | Verified |
| **Exact Duplicate Feed Rows Removed** | `18` rows deduplicated on `transaction_id` (`$752.75` duplicate inflation prevented) | Clean |
| **Curated Fact Table Rows** | `703` unique transactions | Verified |
| **Deduplicated Source Net Total** | `$64,294.68` | Baseline |
| **Warehouse Star Schema Net Total** | `$64,294.68` (`$65,639.47` Gross − `$1,344.79` Refunds) | **MATCHED (`$0.00` Variance)** |
| **Monthly Reconciliation (12/12 Months)** | `12 / 12` months (`2025-01` to `2025-12`) matched at `$0.00` variance | **100% PASS** |
| **Automated Categorisation Rate** | `96.30%` (`677 / 703` categorised; `26` flagged `Uncategorised`) | Governed |
| **Refund Entries Processed** | `26` refunds totaling `$1,344.79` | Integrity Verified |
| **Month-End Boundary Transactions** | `49` boundary transactions (`43` settling in the following calendar month) | Reconciled |

![Data Quality and Reconciliation](figures/04_data_quality_and_reconciliation.png)

---

## 2. Monthly Source-to-Warehouse Reconciliation Proof

Every month reconciles **100%** between the deduplicated raw banking feed and `FACT_TRANSACTIONS` joined to `DIM_DATE(txn_date_key)`:

| Month | Source Rows | Target Rows | Source Net ($) | Target Gross ($) | Target Refunds ($) | Target Net ($) | Variance ($) | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `2025-01` | 55 | 55 | 4,970.19 | 5,027.32 | 57.13 | 4,970.19 | 0.00 | MATCHED |
| `2025-02` | 57 | 57 | 5,144.97 | 5,235.91 | 90.94 | 5,144.97 | 0.00 | MATCHED |
| `2025-03` | 58 | 58 | 5,276.27 | 5,404.31 | 128.04 | 5,276.27 | 0.00 | MATCHED |
| `2025-04` | 56 | 56 | 4,956.62 | 5,029.86 | 73.24 | 4,956.62 | 0.00 | MATCHED |
| `2025-05` | 60 | 60 | 5,711.37 | 5,781.68 | 70.31 | 5,711.37 | 0.00 | MATCHED |
| `2025-06` | 54 | 54 | 4,795.47 | 4,894.67 | 99.20 | 4,795.47 | 0.00 | MATCHED |
| `2025-07` | 63 | 63 | 5,342.87 | 5,558.62 | 215.75 | 5,342.87 | 0.00 | MATCHED |
| `2025-08` | 55 | 55 | 5,407.87 | 5,524.21 | 116.34 | 5,407.87 | 0.00 | MATCHED |
| `2025-09` | 53 | 53 | 4,706.32 | 4,792.07 | 85.75 | 4,706.32 | 0.00 | MATCHED |
| `2025-10` | 57 | 57 | 5,289.14 | 5,396.91 | 107.77 | 5,289.14 | 0.00 | MATCHED |
| `2025-11` | 65 | 65 | 5,878.59 | 5,981.84 | 103.25 | 5,878.59 | 0.00 | MATCHED |
| `2025-12` | 70 | 70 | 6,815.00 | 7,012.07 | 197.07 | 6,815.00 | 0.00 | MATCHED |
| **Total** | **703** | **703** | **64,294.68** | **65,639.47** | **1,344.79** | **64,294.68** | **0.00** | **MATCHED** |

---

## 3. Edge-Case Handling Verification

### A. 4-Tier Python Expense Categorisation Coverage
| Categorisation Tier | Transactions | Share (%) | Description |
| :--- | ---: | ---: | :--- |
| `RULE_KEYWORD` | 402 | 57.18% | Substring dictionary match on normalized merchant tokens |
| `REGEX_PATTERN` | 159 | 22.62% | Payment-processor patterns (`SQ *`, `TST*`, `DD *`, `AMZN MKTP`, `MTA*`, `VZWRLSS*`) |
| `RULE_EXACT` | 86 | 12.23% | Exact canonical descriptor lookup |
| `FUZZY_MATCH` | 30 | 4.27% | `SequenceMatcher` similarity (`>= 0.80`) resolving typos (`STARBUKS`, `WHOLE FOODZ`, `TRDR JOES`) |
| `UNCAT_FALLBACK` | 26 | 3.70% | Intentionally quarantined ambiguous bank memos (`is_uncategorised = 'Y'`) |

**Quarantined Uncategorised Descriptors (6 unique patterns, 26 rows, `$1,052.91` net):**
- `ACH WITHDRAWAL #7741`, `CARD DEBIT AUTH 00912`, `CHECKCARD MISC 8812`, `MISC DEBIT MEMO 4412`, `POS TXN #99412 UNKN`, `UPI-UNKNOWN-3391`.
- Governed via a `$110/month` ceiling in `BUDGET_LIMITS`, triggering a PL/SQL `BREACH` in `2025-11` (`$122.49`) when uncategorised spend exceeded threshold.

### B. Refund Entries (`26` transactions, `$1,344.79` total)
- Input formats normalized cleanly: negative values (`-89.50`), accounting parentheses (`($42.00)`), `CR` suffixes (`35.00 CR`), and `REFUND`/`CREDIT` direction flags.
- **Shopping & Retail** captured `$1,096.04` in refunds (e.g., Amazon & Target returns), reducing gross spend from `$8,605.90` to `$7,509.86` net.
- **Travel** captured `$248.75` in airline cancellation credits (July & December), preventing false inflation of travel overrun alerts.
- Database `CHECK` constraint `CHK_FACT_AMOUNT_CONSISTENCY` guarantees `gross_amount = 0`, `refund_amount > 0`, and `net_amount = -refund_amount` for every refund row.

### C. Month-End Boundary & Cross-Month Settlement Timing (`49` boundary txns; `43` cross-month)
- Transactions occurring on month-end dates (`23:42–23:58`) frequently settle 1–3 days later in the following bank statement month (including `2025-12-31` purchases settling in `2026-01`).
- Modeling dual role-playing date keys (`txn_date_key` for accrual budget attribution and `post_date_key` for bank-statement settlement) ensures both monthly budget tracking and bank-statement cash reconciliation agree to the penny (`$64,294.68`).
