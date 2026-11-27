# Executive Insights Summary (FY 2025)

## 1. Headline Financial Snapshot

- **Total FY 2025 Net Spend:** **`$64,294.68`** across **`703`** deduplicated transactions (`$65,639.47` Gross Spend minus **`$1,344.79`** in Refunds).
- **Essential vs. Discretionary Split:** **`$47,246.93` (`73.49%`)** Essential spend (`Housing & Rent`, `Groceries`, `Transportation`, `Utilities & Bills`, `Healthcare & Fitness`) vs. **`$17,047.75` (`26.51%`)** Discretionary spend (`Shopping & Retail`, `Dining & Coffee`, `Travel`, `Entertainment & Subscriptions`, `Uncategorised`).
- **PL/SQL Budget Governance Results:** Across `120` category-month checkpoints (`10 categories × 12 months`), `PKG_BUDGET_MONITOR` flagged:
  - **`23` BREACH alerts** (`>100%` of budget limit)
  - **`47` WARNING alerts** (`80%–100%` of budget limit)
  - **`50` OK statuses** (`<80%`)
- **Monthly Spend Range:** Lowest in **September (`$4,706.32`)** and highest in **December (`$6,815.00`, `+15.9%` MoM from November)**.

---

## 2. Category Composition & Budget Performance

![Category Spend Pie and Breakdown](figures/01_category_spend_pie_and_breakdown.png)

1. **Top 3 Spend Categories Account for `69.6%` of Annual Outflow:**
   - **Housing & Rent:** `$26,400.00` (`41.1%` share; fixed `$2,200/mo`, 0 breaches)
   - **Groceries:** `$10,817.30` (`16.8%` share; `5` monthly breaches peaking at `$1,124.25` in Nov)
   - **Shopping & Retail:** `$7,509.86` net (`11.7%` share; `$8,605.90` gross offset by `$1,096.04` in returns)
2. **Highest Breach Severity (`Shopping & Retail` & `Dining & Coffee`):**
   - **Shopping & Retail** generated the largest cumulative budget overrun (`$1,154.26` over cap across 4 breach months), peaking at **`191.05%` utilization (`$1,241.81` vs `$650.00`) in December** and **`160.54%` (`$1,043.48`) in November**.
   - **Dining & Coffee** (`$6,016.50` annual) recorded the single sharpest monthly spike in **May (`$1,045.02` vs `$530.00`, `197.17%`)**, driven by higher restaurant (`Nobu Bistro`) and delivery (`DoorDash`) activity.

---

## 3. Seasonality, Trend & PL/SQL Breach Heatmap

![Monthly Spend Trend and Budget](figures/02_monthly_spend_trend_and_budget.png)

![PL/SQL Budget Breach Heatmap](figures/03_budget_breach_heatmap.png)

- **Q4 Holiday Acceleration:** Total monthly spend stayed below the `$5,930` aggregate monthly budget cap from January through November (`$4,706–$5,879`), before surging past the aggregate cap in **December (`$6,815.00`)**, when 5 categories breached simultaneously (`Groceries`, `Dining & Coffee`, `Transportation`, `Shopping & Retail`, `Travel`).
- **Summer Utility & Travel Peaks:**
  - **Utilities & Bills** only breached twice all year—in **July (`$353.62`, `119.87%`)** and **August (`$344.40`, `116.75%`)**—reflecting summer air-conditioning electricity demand (`ConEdison Electric`).
  - **Travel** breached strictly during peak trip months: **July (`$631.48`, `140.33%`)** and **December (`$692.78`, `153.95%`)**, even after `$248.75` in airline refunds.

---

## 4. Merchant & Behavioral Insights (Non-Rent Spend)

- **Top Non-Rent Merchants:** `Costco Wholesale` (`$4,496.02`, 30 txns), `Whole Foods Market` (`$3,138.98`, 30 txns), `Equinox Gym` (`$2,401.60`, 23 txns), `Nobu Bistro` (`$2,370.66`, 26 txns), and `Trader Joe's` (`$2,111.44`, 30 txns).
- **Weekend vs. Weekday Ticket Size (Variable Spend):** Excluding fixed rent/utilities, weekday spend totaled `$23,668.77` (`455` txns, **`$52.02`** avg ticket) while weekend spend totaled `$10,766.52` (`188` txns, **`$57.27`** avg ticket — **`+10.1%` higher average basket size** on weekends).
- **Payment Channel Mix:** `Main Checking` handled `$29,859.39` (`46.4%`, primarily rent & utilities), while `Chase Sapphire Reserve` was the most active card by volume (`203` txns, `$9,938.18`), followed by `Debit Card - Everyday` (`153` txns, `$8,791.48`) and `Amex Gold` (`153` txns, `$8,751.66`).

---

## 5. Actionable Recommendations

1. **Dynamic Seasonal Budget Envelopes:** Split static flat monthly caps for `Shopping & Retail`, `Travel`, and `Utilities & Bills` into seasonal envelopes (e.g., Q4 Retail buffer funded by Q1–Q3 underspend) to eliminate predictable holiday/summer false-positive alerts.
2. **Dining & Delivery Guardrail:** Set a mid-month PL/SQL `WARNING` threshold at `75%` (`$397.50`) for `Dining & Coffee` to curb `DoorDash` and weekend fine-dining spikes before breaching.
3. **Uncategorised Resolution Workflow:** Route the `26` quarantined `UNCAT_FALLBACK` memos (`$1,052.91` annual) to a weekly user review queue; resolving just the recurring `ACH WITHDRAWAL #7741` and `POS TXN #99412` patterns would raise automation from `96.3%` to `>98.5%`.
4. **Accrual-Basis Month-End Close:** Continue reporting budgets on `txn_date_key` while reconciling cash flow on `post_date_key` so the `43` cross-month transactions never cause apparent bank-statement mismatches.
