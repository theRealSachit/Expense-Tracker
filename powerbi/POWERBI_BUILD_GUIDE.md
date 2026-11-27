# Power BI Dashboard Build Guide (`.pbix` Assembly, Slicers & Drill-Down)

> **Environment Note**: Microsoft Power BI Desktop is a Windows-native application and `.pbix` is a proprietary compiled archive format. This directory provides every Power BI source artifact—Power Query (`M`) scripts, DAX measures, JSON theme, data-model relationships, and exact visual specifications—while [`dashboard/index.html`](../dashboard/index.html) provides an immediately runnable cross-platform web companion with identical slicers, charts, and drill-down.

---

## 1. Data Loading (2 Options)

- **Option A (CSV Star Schema)**: Open Power BI Desktop → *Transform Data* → create parameter `pDataFolder` pointing to `data/curated/` → paste the queries from [`power_query_m/load_star_schema.pq`](power_query_m/load_star_schema.pq).
- **Option B (Direct Oracle Database)**: *Get Data → Oracle Database* → connect to your Oracle instance and import `DIM_DATE`, `DIM_CATEGORY`, `DIM_MERCHANT`, `DIM_ACCOUNT`, `FACT_TRANSACTIONS`, `BUDGET_LIMITS`, and `BUDGET_ALERT_LOG` (or `VW_POWERBI_EXPENSE_MART`).

## 2. Star Schema Model Relationships

Configure these exact relationships in **Model View**:
1. `FACT_TRANSACTIONS[txn_date_key]` `(*:1, Active, Single)` → `DIM_DATE[date_key]`
2. `FACT_TRANSACTIONS[post_date_key]` `(*:1, Inactive, Single)` → `DIM_DATE[date_key]` *(activated by `[Bank Settled Net Spend]` via `USERELATIONSHIP`)*
3. `FACT_TRANSACTIONS[category_key]` `(*:1, Active, Single)` → `DIM_CATEGORY[category_key]`
4. `FACT_TRANSACTIONS[merchant_key]` `(*:1, Active, Single)` → `DIM_MERCHANT[merchant_key]`
5. `FACT_TRANSACTIONS[account_key]` `(*:1, Active, Single)` → `DIM_ACCOUNT[account_key]`
6. `BUDGET_LIMITS[category_key]` `(*:1, Active, Single)` → `DIM_CATEGORY[category_key]`
7. `BUDGET_LIMITS[year_month]` ↔ `DIM_DATE[year_month]` *(or create a bridge `DIM_YEAR_MONTH` table so month slicers filter both `FACT_TRANSACTIONS` and `BUDGET_LIMITS` cleanly with `1:*` cardinality).*

## 3. Theme & DAX Measures

1. Import theme: **View → Themes → Browse for themes** → select [`theme/finance_theme.json`](theme/finance_theme.json).
2. Create a `_Measures` display table and add all measures from [`dax/measures.dax`](dax/measures.dax).

## 4. Report Pages, Slicers & Drill-Down Hierarchy

### Page 1: Executive Spend & Budget Overview
- **Top Slicer Bar** (Horizontal / Dropdowns):
  - `DIM_DATE[year_month]` (Dropdown / Tile slicer)
  - `DIM_CATEGORY[category_name]`
  - `DIM_ACCOUNT[account_name]`
  - `FACT_TRANSACTIONS[transaction_type]` (`DEBIT` / `REFUND`)
- **KPI Cards (Top Row)**:
  1. `[Net Spend]`
  2. `[Total Refunds]`
  3. `[Budget Utilization %]`
  4. `[Active Breach Count]`
  5. `[Uncategorised Rate %]`
- **Visual 1 (Left) — Category Composition Donut/Pie Chart**:
  - Legend: `DIM_CATEGORY[category_name]`
  - Values: `[Net Spend]`
  - Drill-down: Enable drill mode using `DIM_CATEGORY[parent_group]` → `DIM_CATEGORY[category_name]` → `DIM_MERCHANT[subcategory_name]` → `DIM_MERCHANT[merchant_clean]`.
- **Visual 2 (Right) — Monthly Spend Trend Line**:
  - X-axis: `DIM_DATE[year_month]`
  - Y-axis: `[Net Spend]`, `[Monthly Budget Limit]`, `[Rolling 3M Avg Spend]`
- **Visual 3 (Bottom Left) — Category Budget vs Actual Bar Chart**:
  - Y-axis: `DIM_CATEGORY[category_name]`
  - X-axis: `[Net Spend]` & `[Monthly Budget Limit]`
  - Conditional formatting on bar fill using `[Budget Status Color]` (`#DC2626` Breach, `#D97706` Warning, `#16A34A` OK).
- **Visual 4 (Bottom Right) — Interactive Drill-Down Matrix**:
  - Rows hierarchy: `DIM_CATEGORY[parent_group]` → `DIM_CATEGORY[category_name]` → `DIM_MERCHANT[subcategory_name]` → `DIM_MERCHANT[merchant_clean]`
  - Values: `[Transaction Count]`, `[Gross Spend]`, `[Total Refunds]`, `[Net Spend]`, `[Budget Utilization %]`, `[Budget Status]`

### Page 2: Data Quality, Refunds & Month-End Reconciliation
- Slicers: `FACT_TRANSACTIONS[is_uncategorised]`, `FACT_TRANSACTIONS[is_refund]`, `FACT_TRANSACTIONS[is_month_end_boundary]`
- Clustered Column Chart: `[Net Spend]` vs `[Bank Settled Net Spend]` by `DIM_DATE[year_month]`
- Donut Chart: `FACT_TRANSACTIONS[categorisation_method]` by `[Transaction Count]`
- Detail Audit Table: `transaction_id`, `txn_timestamp`, `raw_description`, `merchant_clean`, `transaction_type`, `net_amount`, `cross_month_settlement_lag`

### Save as `.pbix`
Click **File → Save As → `PersonalExpenseTracker.pbix`** inside `powerbi/`.
