# Problem Statement and KPI Definitions

## 1. Business Context & Problem Statement

In retail banking and personal wealth management, raw transaction feeds exported from checking accounts, debit cards, credit cards, and digital wallets are noisy and fragmented. Merchant descriptors contain cryptic POS codes, truncated strings, payment-processor prefixes (e.g., `SQ *`, `TST*`, `PAYPAL *`, `UPI-`), duplicate timestamps, refund credits, and settlement timing lags across month-end boundaries.

Without a governed data pipeline:
1. **Unclassified spend accumulates**, leaving households and financial advisors blind to true discretionary burn.
2. **Refunds distort category totals** when credits are ignored, dropped, or summed as positive amounts.
3. **Month-end boundary shifts** (e.g., a `2025-03-31 23:48` purchase settling on `2025-04-02`) cause discrepancies between bank statements and monthly budget trackers.
4. **Budget overruns are discovered retroactively**, after billing cycles close rather than via automated database-level alerting.

### Objective
Build an end-to-end **Banking & Finance Personal Expense Tracker and Budget Governance Pipeline** using:
- **Python** for deterministic + rule/fuzzy merchant normalization, expense categorisation, refund & month-end boundary handling, and automated source-to-target reconciliation.
- **Oracle SQL & PL/SQL** for dimensional star-schema warehousing, automated monthly budget breach detection (`PKG_BUDGET_MONITOR`), and analytical reporting views.
- **Power BI & Interactive Web Dashboard** for executive KPI tracking, category composition, monthly spend trend lines, budget breach alerts, and multi-level drill-down (`Parent Group → Category → Subcategory → Merchant`).

---

## 2. Scope & Edge Cases Explicitly Modeled

| Edge Case | Description | Pipeline Handling |
| :--- | :--- | :--- |
| **Uncategorised Expenses** | Cryptic strings like `POS TXN #99412`, `MISC DEBIT MEMO`, `ACH TRANSFER 8841` with no recognizable merchant token. | Multi-tier matcher (`RULE_EXACT` → `RULE_KEYWORD` → `REGEX_PATTERN` → `FUZZY_MATCH`) resolves known noisy variants; truly ambiguous entries are explicitly tagged `Uncategorised` (`is_uncategorised = 'Y'`) for audit rather than silently misclassified. |
| **Refund Entries** | Negative amounts or `CR` / `REFUND` / `REVERSAL` tags (e.g., returned retail items, cancelled travel bookings, duplicate charge reversals). | Parsed into `gross_amount` (debit), `refund_amount` (credit magnitude), and signed `net_amount = gross_amount - refund_amount`. Budget checks evaluate **Net Spend**. |
| **Month-End Boundary Dates** | Transactions occurring on the last day of a month (`23:40–23:59`), leap-day/short-February dates, and cross-month `posting_date > transaction_date` lags. | Preserves both `txn_date_key` (accrual/budget month) and `post_date_key` (bank statement month), computes `cross_month_settlement_lag`, and reconciles both perspectives with `0.00` variance. |
| **Duplicate / Malformed Rows** | Exact duplicate transaction rows and inconsistent whitespace/currency formatting (`$1,240.50`, `USD 45.00`). | Deduplicated cleanly on `transaction_id` with full audit counts logged in the Data Quality Report. |

---

## 3. KPI Definitions & Calculation Formulas

| KPI Name | Formula / Logic | Grain | Target / Threshold |
| :--- | :--- | :--- | :--- |
| **Gross Spend** | $\sum \text{amount}$ where `transaction_type = 'DEBIT'` | Month / Category | Tracked vs prior month |
| **Total Refunds** | $\sum |\text{amount}|$ where `transaction_type = 'REFUND'` | Month / Category | Informational / Recovery rate |
| **Net Spend** | $\text{Gross Spend} - \text{Total Refunds} = \sum \text{net\_amount}$ | Month / Category | Primary budget metric |
| **Monthly Budget Limit** | Configured cap from `BUDGET_LIMITS.budget_amount` | Month / Category | Fixed monthly governance cap |
| **Budget Variance ($)** | $\text{Net Spend} - \text{Budget Limit}$ | Month / Category | $\le \$0.00$ (under/on budget) |
| **Budget Utilization (%)** | $\left(\frac{\text{Net Spend}}{\text{Budget Limit}}\right) \times 100$ | Month / Category | `< 80%` OK; `80–100%` Warning; `> 100%` Breach |
| **Budget Breach Count** | Count of `(year_month, category)` pairs flagged `BREACH` by PL/SQL | Month / Overall | `0` breaches per month |
| **MoM Spend Growth (%)** | $\frac{\text{Net Spend}_t - \text{Net Spend}_{t-1}}{\text{Net Spend}_{t-1}} \times 100$ | Month | $\le +5\%$ excluding seasonal peaks |
| **Discretionary Spend Share (%)** | $\frac{\text{Net Spend (Discretionary)}}{\text{Total Net Spend}} \times 100$ | Month | $\le 35\%$ of total net spend |
| **Uncategorised Rate (%)** | $\frac{\text{Count(is\_uncategorised = 'Y')}}{\text{Total Transactions}} \times 100$ | Overall / Month | `< 2.5%` (governance SLA) |
| **Reconciliation Variance ($)** | $\text{Source CSV Net Total} - \text{Warehouse Fact Net Total}$ | Month / Overall | Strictly `$0.00` (`MATCHED`) |
| **Cross-Month Settlement Rate (%)** | $\frac{\text{Count(txn\_month} \neq \text{post\_month)}}{\text{Total Transactions}} \times 100$ | Month | Audited at every month-end close |
