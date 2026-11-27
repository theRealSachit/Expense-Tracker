"""
Synthetic Raw Bank & Card Transaction Generator (FY 2025).

Generates realistic, messy personal banking & finance transactions with:
- Cryptic merchant descriptors, processor prefixes (SQ *, TST*, AMZN, etc.)
- Typos/variants for fuzzy matching (e.g., STARBUKS, WHOLE FOODZ)
- Uncategorised / ambiguous entries (POS TXN, MISC DEBIT, ACH TRANSFER)
- Refund entries (negative values, accounting parentheses, CR suffixes)
- Month-end boundary timestamps (23:40-23:59 on last day of month) & cross-month posting lags
- Mixed date/currency formats and intentional exact duplicate rows for ETL deduplication tests
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from pathlib import Path
import random
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CURATED_DIR = PROJECT_ROOT / "data" / "curated"

CATEGORIES_META = [
    # (category_key, category_name, parent_group, is_discretionary, default_monthly_budget)
    (1, "Housing & Rent", "Essential Fixed", "N", 2200.00),
    (2, "Groceries", "Essential Variable", "N", 950.00),
    (3, "Dining & Coffee", "Discretionary", "Y", 530.00),
    (4, "Transportation", "Essential Variable", "N", 330.00),
    (5, "Utilities & Bills", "Essential Fixed", "N", 295.00),
    (6, "Shopping & Retail", "Discretionary", "Y", 650.00),
    (7, "Healthcare & Fitness", "Essential Variable", "N", 275.00),
    (8, "Entertainment & Subscriptions", "Discretionary", "Y", 140.00),
    (9, "Travel", "Discretionary", "Y", 450.00),
    (10, "Uncategorised", "Review Required", "Y", 110.00),
]

MERCHANT_TEMPLATES = {
    "Groceries": [
        ("Whole Foods Market", "Supermarkets", "N", ["WHOLEFDS MKT #10421", "WHOLE FOODS MARKET SF", "WHOLE FOODZ MKT #104"], (28, 165)),
        ("Trader Joe's", "Supermarkets", "N", ["TRADER JOE'S #088", "TRADER JOES STORE 88", "TRDR JOES #088"], (22, 120)),
        ("Costco Wholesale", "Wholesale Club", "N", ["COSTCO WHSE #0421", "COSTCO GAS/WHSE 0421"], (65, 210)),
        ("Safeway", "Supermarkets", "N", ["SAFEWAY #1924", "SAFEWAY STORE 1924"], (18, 95)),
    ],
    "Dining & Coffee": [
        ("Starbucks", "Coffee Shops", "Y", ["STARBUCKS STORE 1142", "SQ *STARBUCKS #114", "STARBUKS COFFEE 1142"], (5, 18)),
        ("Blue Bottle Coffee", "Coffee Shops", "Y", ["SQ *BLUE BOTTLE COFFEE", "BLUE BOTTLE CAFE"], (6, 20)),
        ("Sweetgreen", "Fast Casual", "Y", ["TST* SWEETGREEN #042", "SWEETGREEN ONLINE"], (14, 28)),
        ("Chipotle", "Fast Casual", "Y", ["CHIPOTLE 2941", "CHIPOTLE ONLINE ORDER"], (12, 26)),
        ("Nobu Bistro", "Restaurants", "Y", ["TST* NOBU BISTRO", "NOBU BISTRO DINING"], (45, 145)),
        ("DoorDash", "Food Delivery", "Y", ["DD *DOORDASH ORDER", "DOORDASH*BURGERKING", "DOORDASH *THAI"], (22, 65)),
    ],
    "Transportation": [
        ("Uber", "Rideshare", "N", ["UBER   *TRIP HELP.UBER", "UBER *TRIP 88412", "UBER EATS/TRIP"], (14, 52)),
        ("Lyft", "Rideshare", "N", ["LYFT   *RIDE MON", "LYFT *RIDE 4410"], (12, 46)),
        ("Shell Gas Station", "Fuel", "N", ["SHELL OIL 5744210", "SHELL SERVICE STN"], (32, 68)),
        ("Metro Transit", "Public Transit", "N", ["MTA*METRO CARD", "CLIPPER TRANSIT FARE"], (5, 45)),
    ],
    "Utilities & Bills": [
        ("ConEdison Electric", "Electricity", "Y", ["CON EDISON BILLPAY", "CONEDISON ELEC AUTO"], (75, 165)),
        ("Comcast Xfinity", "Internet & Cable", "Y", ["COMCAST XFINITY WEB", "XFINITY*INTERNET BILL"], (65, 85)),
        ("Verizon Wireless", "Mobile Phone", "Y", ["VZWRLSS*APOCC VISB", "VERIZON WIRELESS PAY"], (55, 75)),
        ("City Water Utility", "Water & Gas", "Y", ["CITY WATER UTILITY", "MUNICIPAL WATER BILL"], (30, 55)),
    ],
    "Shopping & Retail": [
        ("Amazon", "Online Marketplace", "N", ["AMZN MKTP US*2K8X91", "AMAZON.COM*9912AB", "AMZN MKTPLACE PMTS"], (18, 175)),
        ("Target", "Department Store", "N", ["TARGET        000182", "TARGET.COM *4412"], (20, 115)),
        ("Nike", "Apparel", "N", ["NIKE.COM *ORDER", "NIKE RETAIL #204"], (45, 160)),
        ("Apple Store", "Electronics", "N", ["APPLE.COM/BILL", "APPLE STORE #R104"], (29, 220)),
        ("Uniqlo", "Apparel", "N", ["UNIQLO USA #019", "UNIQLO ONLINE"], (25, 110)),
    ],
    "Healthcare & Fitness": [
        ("Equinox Gym", "Fitness Membership", "Y", ["EQUINOX FITNESS CLUB", "EQUINOX MONTHLY DUES"], (95, 115)),
        ("CVS Pharmacy", "Pharmacy", "N", ["CVS/PHARMACY #04192", "CVS PHARMACY 4192"], (12, 58)),
        ("One Medical", "Medical Clinic", "N", ["ONE MEDICAL GROUP", "ONEMEDICAL COPAY"], (25, 85)),
    ],
    "Entertainment & Subscriptions": [
        ("Netflix", "Streaming", "Y", ["NETFLIX.COM*8821", "NETFLIX.COM"], (15.49, 22.99)),
        ("Spotify", "Music Streaming", "Y", ["SPOTIFY USA 8821", "SPOTIFY P29104"], (10.99, 11.99)),
        ("AMC Theatres", "Movies & Events", "N", ["AMC THEATRES #091", "AMC ONLINE TICKETS"], (18, 54)),
        ("OpenAI / Cloud", "Software SaaS", "Y", ["OPENAI *CHATGPT SUB", "GOOGLE *CLOUD STORAGE"], (19.99, 24.99)),
    ],
    "Travel": [
        ("Delta Air Lines", "Airfare", "N", ["DELTA AIR LINES 0062", "DELTA.COM TICKET"], (160, 420)),
        ("Marriott Hotels", "Lodging", "N", ["MARRIOTT HOTEL NY", "COURTYARD BY MARRIOTT"], (130, 290)),
        ("Airbnb", "Lodging", "N", ["AIRBNB *HM88219", "AIRBNB PAYMENTS"], (110, 260)),
    ],
}

UNCAT_DESCRIPTORS = [
    "POS TXN #99412 UNKN",
    "MISC DEBIT MEMO 4412",
    "ACH WITHDRAWAL #7741",
    "UPI-UNKNOWN-3391",
    "CARD DEBIT AUTH 00912",
    "CHECKCARD MISC 8812",
]

ACCOUNTS = [
    ("Chase Sapphire Reserve", "Credit Card", "JPMorgan Chase"),
    ("Amex Gold", "Credit Card", "American Express"),
    ("Main Checking", "Checking", "Bank of America"),
    ("Debit Card - Everyday", "Debit Card", "Bank of America"),
    ("Apple Pay Wallet", "Digital Wallet", "Apple / Goldman Sachs"),
]


def format_messy_amount(val: float, is_refund: bool, rng: random.Random) -> tuple[str, str]:
    """Return (amount_raw_str, txn_direction_str) with realistic banking formatting quirks."""
    if is_refund:
        style = rng.choice(["neg", "paren", "cr_tag", "pos_refund_col"])
        if style == "neg":
            return f"-{val:,.2f}", rng.choice(["REFUND", "CREDIT", "refund"])
        if style == "paren":
            return f"(${val:,.2f})", rng.choice(["CREDIT", "REFUND", ""])
        if style == "cr_tag":
            return f"{val:.2f} CR", rng.choice(["CREDIT", "REFUND"])
        return f"{val:.2f}", "REFUND"
    style = rng.choice(["plain", "dollar", "comma", "usd_prefix"])
    if style == "dollar":
        return f"${val:,.2f}", rng.choice(["DEBIT", "debit", ""])
    if style == "usd_prefix":
        return f"USD {val:.2f}", "DEBIT"
    if style == "comma" and val >= 1000:
        return f"${val:,.2f}", "DEBIT"
    return f"{val:.2f}", rng.choice(["DEBIT", "DEBIT", "Debit", ""])


def format_messy_timestamp(dt: datetime, rng: random.Random) -> str:
    fmt = rng.choice(["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y %H:%M"])
    return dt.strftime(fmt)


def generate_dataset(seed: int = 42) -> None:
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CURATED_DIR.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    txn_seq = 1

    def add_row(
        txn_dt: datetime,
        post_dt: date,
        raw_desc: str,
        amount: float,
        is_refund: bool,
        account_name: str,
        batch_id: str,
    ) -> None:
        nonlocal txn_seq
        amt_str, direction = format_messy_amount(amount, is_refund, rng)
        # Occasional leading/trailing whitespace on account or description
        desc_out = f" {raw_desc} " if rng.random() < 0.12 else raw_desc
        acct_out = f" {account_name}" if rng.random() < 0.08 else account_name
        rows.append(
            {
                "transaction_id": f"TXN-2025-{txn_seq:05d}",
                "txn_timestamp": format_messy_timestamp(txn_dt, rng),
                "posting_date": post_dt.strftime("%Y-%m-%d"),
                "raw_description": desc_out,
                "amount_raw": amt_str,
                "txn_direction": direction,
                "account_name": acct_out,
                "source_batch_id": batch_id,
            }
        )
        txn_seq += 1

    for month in range(1, 13):
        last_day = calendar.monthrange(2025, month)[1]
        batch_id = f"BATCH_2025_{month:02d}"

        # 1. Fixed Rent on 1st of month
        rent_dt = datetime(2025, month, 1, 9, 15, 0)
        add_row(rent_dt, rent_dt.date(), "ACH RENT PAYMENT - OAKWOOD APTS", 2200.00, False, "Main Checking", batch_id)

        # 2. Fixed Recurring Subscriptions (Utilities + Entertainment + Gym)
        fixed_recurring = [
            (3, "EQUINOX FITNESS CLUB", 105.00, "Amex Gold"),
            (5, "NETFLIX.COM*8821", 19.99, "Chase Sapphire Reserve"),
            (8, "SPOTIFY USA 8821", 11.99, "Apple Pay Wallet"),
            (12, "OPENAI *CHATGPT SUB", 20.00, "Chase Sapphire Reserve"),
            (15, "COMCAST XFINITY WEB", 79.99, "Main Checking"),
            (18, "VERIZON WIRELESS PAY", 68.50, "Main Checking"),
            (22, "CITY WATER UTILITY", 42.00, "Main Checking"),
        ]
        for day, desc, amt, acct in fixed_recurring:
            dt = datetime(2025, month, day, rng.randint(7, 18), rng.randint(0, 59), 0)
            post_dt = (dt + timedelta(days=rng.choice([0, 1]))).date()
            add_row(dt, post_dt, desc, amt, False, acct, batch_id)

        # ConEdison spikes in July/August (summer AC)
        coned_amt = round(rng.uniform(145, 165) if month in (7, 8) else rng.uniform(72, 102), 2)
        coned_dt = datetime(2025, month, 20, 10, 30, 0)
        add_row(coned_dt, coned_dt.date() + timedelta(days=1), "CON EDISON BILLPAY", coned_amt, False, "Main Checking", batch_id)

        # 3. Variable monthly volume by category (calibrated to trigger realistic seasonal breaches)
        monthly_counts = {
            "Groceries": 11 if month == 11 else rng.randint(8, 10),
            "Dining & Coffee": (22 if month == 12 else (19 if month == 7 else rng.randint(13, 16))),
            "Transportation": rng.randint(7, 10),
            "Shopping & Retail": (11 if month == 11 else (9 if month == 12 else rng.randint(5, 7))),
            "Healthcare & Fitness": rng.randint(2, 3),
        }

        for cat, count in monthly_counts.items():
            merchants = MERCHANT_TEMPLATES[cat]
            for _ in range(count):
                _, _, _, variants, (lo, hi) = rng.choice(merchants)
                desc = rng.choice(variants)
                # Bias toward larger baskets in peak months
                scale = 1.25 if (cat == "Shopping & Retail" and month in (11, 12)) or (cat == "Groceries" and month == 11) else 1.0
                amt = round(float(np_rng.uniform(lo, hi)) * scale, 2)
                day = rng.randint(1, last_day)
                dt = datetime(2025, month, day, rng.randint(8, 22), rng.randint(0, 59), rng.randint(0, 59))
                lag = rng.choices([0, 1, 2], weights=[0.4, 0.45, 0.15])[0]
                post_dt = dt.date() + timedelta(days=lag)
                acct = rng.choice(["Chase Sapphire Reserve", "Amex Gold", "Debit Card - Everyday", "Apple Pay Wallet"])
                add_row(dt, post_dt, desc, amt, False, acct, batch_id)

        # 4. Travel in select months (Mar, Jul, Oct, Dec)
        if month in (3, 7, 10, 12):
            n_travel = 3 if month in (7, 12) else 1
            for _ in range(n_travel):
                _, _, _, variants, (lo, hi) = rng.choice(MERCHANT_TEMPLATES["Travel"])
                day = rng.randint(2, last_day - 2)
                dt = datetime(2025, month, day, rng.randint(9, 20), rng.randint(0, 59), 0)
                amt = round(rng.uniform(lo, hi), 2)
                add_row(dt, dt.date() + timedelta(days=2), rng.choice(variants), amt, False, "Chase Sapphire Reserve", batch_id)

        # 5. Intentional Month-End Boundary Transactions (last day of every month at 23:42-23:58 settling next month)
        for b_idx in range(2):
            cat_pick = rng.choice(["Dining & Coffee", "Shopping & Retail", "Transportation"])
            _, _, _, variants, (lo, hi) = rng.choice(MERCHANT_TEMPLATES[cat_pick])
            dt = datetime(2025, month, last_day, 23, rng.randint(42, 58), rng.randint(10, 55))
            post_dt = dt.date() + timedelta(days=rng.randint(1, 3))  # Crosses into next month (incl. Jan 2026!)
            amt = round(rng.uniform(lo, hi), 2)
            add_row(dt, post_dt, rng.choice(variants), amt, False, "Chase Sapphire Reserve", batch_id)

        # 6. Intentional Uncategorised Expenses (2-3 per month)
        n_uncat = 3 if month in (5, 11) else 2
        for _ in range(n_uncat):
            day = rng.randint(2, last_day)
            dt = datetime(2025, month, day, rng.randint(10, 19), rng.randint(0, 59), 0)
            amt = round(rng.uniform(18.0, 62.0), 2)
            add_row(dt, dt.date() + timedelta(days=1), rng.choice(UNCAT_DESCRIPTORS), amt, False, "Debit Card - Everyday", batch_id)

        # 7. Intentional Refund Entries (2-3 per month across Shopping, Dining, Travel)
        refund_specs = [
            ("REFUND - AMZN MKTP US*2K8X91", round(rng.uniform(24.0, 88.0), 2), "Chase Sapphire Reserve"),
            ("CR - TARGET.COM RETURN", round(rng.uniform(18.0, 52.0), 2), "Amex Gold"),
        ]
        if month in (7, 12):
            refund_specs.append(("CR - DELTA AIR LINES CANCEL", round(rng.uniform(120.0, 165.0), 2), "Chase Sapphire Reserve"))
        for r_desc, r_amt, r_acct in refund_specs:
            day = rng.randint(5, last_day)
            dt = datetime(2025, month, day, rng.randint(11, 17), rng.randint(0, 59), 0)
            add_row(dt, dt.date() + timedelta(days=2), r_desc, r_amt, True, r_acct, batch_id)

    df_raw = pd.DataFrame(rows)

    # 8. Inject 18 exact duplicate feed rows (realistic bank export glitch)
    dup_sample = df_raw.sample(n=18, random_state=seed).copy()
    df_raw_with_dups = pd.concat([df_raw, dup_sample], ignore_index=True)
    # Shuffle slightly while keeping mostly chronological order
    df_raw_with_dups = df_raw_with_dups.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    raw_path = RAW_DIR / "raw_bank_transactions.csv"
    df_raw_with_dups.to_csv(raw_path, index=False)

    # 9. Generate Budget Limits CSV (monthly caps per category across 2025-01 .. 2025-12)
    budget_rows = []
    budget_id = 1
    for month in range(1, 13):
        ym = f"2025-{month:02d}"
        for cat_key, cat_name, _, _, default_limit in CATEGORIES_META:
            budget_rows.append(
                {
                    "budget_id": budget_id,
                    "year_month": ym,
                    "category_key": cat_key,
                    "category_name": cat_name,
                    "budget_amount": default_limit,
                    "warning_threshold_pct": 80.00,
                }
            )
            budget_id += 1
    pd.DataFrame(budget_rows).to_csv(CURATED_DIR / "budget_limits.csv", index=False)

    print(f"Generated raw dataset: {raw_path} ({len(df_raw_with_dups)} rows incl. {len(dup_sample)} exact duplicates)")
    print(f"Generated budget limits: {CURATED_DIR / 'budget_limits.csv'} ({len(budget_rows)} rows)")


if __name__ == "__main__":
    generate_dataset()
