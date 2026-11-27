"""
Python Expense ETL & Multi-Tier Categorisation Pipeline.

Reads data/raw/raw_bank_transactions.csv, performs:
1. Timestamp & currency normalization (handles $, commas, accounting parentheses, CR suffixes)
2. Exact deduplication on transaction_id with audit logging
3. 4-tier expense categorisation:
   - RULE_EXACT: exact canonical merchant lookup
   - RULE_KEYWORD: keyword dictionary matching
   - REGEX_PATTERN: payment-processor / pattern regexes (SQ *, TST*, AMZN, DD *, etc.)
   - FUZZY_MATCH: difflib similarity matching for typos (STARBUKS, WHOLE FOODZ)
   - UNCAT_FALLBACK: explicit Uncategorised flag for ambiguous strings
4. Refund & Month-End Boundary classification
5. Star Schema table exports (dim_date, dim_category, dim_merchant, dim_account, fact_transactions)
6. Automated Source-to-Target Monthly Reconciliation & Data Quality Audit JSON
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "raw_bank_transactions.csv"
CURATED_DIR = PROJECT_ROOT / "data" / "curated"
REPORTS_DIR = PROJECT_ROOT / "reports"

CATEGORIES_META = [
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
CATEGORY_KEY_MAP = {row[1]: row[0] for row in CATEGORIES_META}

ACCOUNTS_META = [
    (1, "Chase Sapphire Reserve", "Credit Card", "JPMorgan Chase"),
    (2, "Amex Gold", "Credit Card", "American Express"),
    (3, "Main Checking", "Checking", "Bank of America"),
    (4, "Debit Card - Everyday", "Debit Card", "Bank of America"),
    (5, "Apple Pay Wallet", "Digital Wallet", "Apple / Goldman Sachs"),
]
ACCOUNT_KEY_MAP = {row[1]: row[0] for row in ACCOUNTS_META}

# Canonical merchant dictionary: canonical_name -> (category_name, subcategory_name, is_recurring)
CANONICAL_MERCHANTS = {
    "Oakwood Apartments Rent": ("Housing & Rent", "Monthly Rent", "Y"),
    "Whole Foods Market": ("Groceries", "Supermarkets", "N"),
    "Trader Joe's": ("Groceries", "Supermarkets", "N"),
    "Costco Wholesale": ("Groceries", "Wholesale Club", "N"),
    "Safeway": ("Groceries", "Supermarkets", "N"),
    "Starbucks": ("Dining & Coffee", "Coffee Shops", "N"),
    "Blue Bottle Coffee": ("Dining & Coffee", "Coffee Shops", "N"),
    "Sweetgreen": ("Dining & Coffee", "Fast Casual", "N"),
    "Chipotle": ("Dining & Coffee", "Fast Casual", "N"),
    "Nobu Bistro": ("Dining & Coffee", "Restaurants", "N"),
    "DoorDash": ("Dining & Coffee", "Food Delivery", "N"),
    "Uber": ("Transportation", "Rideshare", "N"),
    "Lyft": ("Transportation", "Rideshare", "N"),
    "Shell Gas Station": ("Transportation", "Fuel", "N"),
    "Metro Transit": ("Transportation", "Public Transit", "N"),
    "ConEdison Electric": ("Utilities & Bills", "Electricity", "Y"),
    "Comcast Xfinity": ("Utilities & Bills", "Internet & Cable", "Y"),
    "Verizon Wireless": ("Utilities & Bills", "Mobile Phone", "Y"),
    "City Water Utility": ("Utilities & Bills", "Water & Gas", "Y"),
    "Amazon": ("Shopping & Retail", "Online Marketplace", "N"),
    "Target": ("Shopping & Retail", "Department Store", "N"),
    "Nike": ("Shopping & Retail", "Apparel", "N"),
    "Apple Store": ("Shopping & Retail", "Electronics", "N"),
    "Uniqlo": ("Shopping & Retail", "Apparel", "N"),
    "Equinox Gym": ("Healthcare & Fitness", "Fitness Membership", "Y"),
    "CVS Pharmacy": ("Healthcare & Fitness", "Pharmacy", "N"),
    "One Medical": ("Healthcare & Fitness", "Medical Clinic", "N"),
    "Netflix": ("Entertainment & Subscriptions", "Streaming", "Y"),
    "Spotify": ("Entertainment & Subscriptions", "Music Streaming", "Y"),
    "AMC Theatres": ("Entertainment & Subscriptions", "Movies & Events", "N"),
    "OpenAI / Cloud": ("Entertainment & Subscriptions", "Software SaaS", "Y"),
    "Delta Air Lines": ("Travel", "Airfare", "N"),
    "Marriott Hotels": ("Travel", "Lodging", "N"),
    "Airbnb": ("Travel", "Lodging", "N"),
    "Unidentified Merchant": ("Uncategorised", "Pending Review", "N"),
}

EXACT_DESCRIPTOR_MAP = {
    "ACH RENT PAYMENT - OAKWOOD APTS": "Oakwood Apartments Rent",
    "CON EDISON BILLPAY": "ConEdison Electric",
    "CITY WATER UTILITY": "City Water Utility",
    "MUNICIPAL WATER BILL": "City Water Utility",
    "EQUINOX FITNESS CLUB": "Equinox Gym",
    "EQUINOX MONTHLY DUES": "Equinox Gym",
    "NETFLIX.COM": "Netflix",
    "COMCAST XFINITY WEB": "Comcast Xfinity",
    "VERIZON WIRELESS PAY": "Verizon Wireless",
    "ONE MEDICAL GROUP": "One Medical",
}

KEYWORD_RULES = [
    ("OAKWOOD", "Oakwood Apartments Rent"),
    ("WHOLE FOODS", "Whole Foods Market"),
    ("WHOLEFDS", "Whole Foods Market"),
    ("TRADER JOE", "Trader Joe's"),
    ("TRDR JOES", "Trader Joe's"),
    ("COSTCO", "Costco Wholesale"),
    ("SAFEWAY", "Safeway"),
    ("STARBUCKS", "Starbucks"),
    ("BLUE BOTTLE", "Blue Bottle Coffee"),
    ("SWEETGREEN", "Sweetgreen"),
    ("CHIPOTLE", "Chipotle"),
    ("NOBU", "Nobu Bistro"),
    ("DOORDASH", "DoorDash"),
    ("UBER", "Uber"),
    ("LYFT", "Lyft"),
    ("SHELL", "Shell Gas Station"),
    ("METRO CARD", "Metro Transit"),
    ("CLIPPER", "Metro Transit"),
    ("CONEDISON", "ConEdison Electric"),
    ("CON EDISON", "ConEdison Electric"),
    ("XFINITY", "Comcast Xfinity"),
    ("VERIZON", "Verizon Wireless"),
    ("VZWRLSS", "Verizon Wireless"),
    ("AMAZON", "Amazon"),
    ("AMZN", "Amazon"),
    ("TARGET", "Target"),
    ("NIKE", "Nike"),
    ("APPLE", "Apple Store"),
    ("UNIQLO", "Uniqlo"),
    ("CVS", "CVS Pharmacy"),
    ("ONEMEDICAL", "One Medical"),
    ("NETFLIX", "Netflix"),
    ("SPOTIFY", "Spotify"),
    ("AMC ", "AMC Theatres"),
    ("OPENAI", "OpenAI / Cloud"),
    ("GOOGLE *CLOUD", "OpenAI / Cloud"),
    ("DELTA", "Delta Air Lines"),
    ("MARRIOTT", "Marriott Hotels"),
    ("AIRBNB", "Airbnb"),
]

REGEX_RULES = [
    (re.compile(r"^(REFUND\s*-\s*|CR\s*-\s*)?(SQ\s*\*).*STARBUCKS", re.I), "Starbucks"),
    (re.compile(r"^(SQ\s*\*).*BLUE\s*BOTTLE", re.I), "Blue Bottle Coffee"),
    (re.compile(r"^(TST\*\s*).*SWEETGREEN", re.I), "Sweetgreen"),
    (re.compile(r"^(TST\*\s*).*NOBU", re.I), "Nobu Bistro"),
    (re.compile(r"^(DD\s*\*|DOORDASH\s*\*)", re.I), "DoorDash"),
    (re.compile(r"^(AMZN\s*MKTP|AMZN\s*MKTPLACE|AMAZON\.COM)", re.I), "Amazon"),
    (re.compile(r"(MTA\*METRO|TRANSIT\s+FARE)", re.I), "Metro Transit"),
    (re.compile(r"VZWRLSS\*", re.I), "Verizon Wireless"),
    (re.compile(r"(COURTYARD\s+BY\s+MARRIOTT|MARRIOTT)", re.I), "Marriott Hotels"),
]

FUZZY_TARGETS = {
    "STARBUCKS": "Starbucks",
    "WHOLE FOODS": "Whole Foods Market",
    "TRADER JOES": "Trader Joe's",
    "CHIPOTLE": "Chipotle",
    "TARGET": "Target",
    "SPOTIFY": "Spotify",
    "NETFLIX": "Netflix",
}


def parse_timestamp(raw_ts: str) -> datetime:
    s = str(raw_ts).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unrecognized timestamp format: {raw_ts}")


def parse_amount_and_type(raw_amount: str, raw_dir: str) -> tuple[float, str]:
    """
    Parse messy amount strings and direction tags into signed float + canonical transaction_type.
    Returns (signed_net_amount, 'DEBIT' | 'REFUND').
    """
    s = str(raw_amount).strip()
    d = str(raw_dir).strip().upper() if pd.notna(raw_dir) else ""

    is_negative_marker = False
    if s.startswith("(") and s.endswith(")"):
        is_negative_marker = True
        s = s[1:-1].strip()
    if "CR" in s.upper():
        is_negative_marker = True
        s = re.sub(r"\bCR\b", "", s, flags=re.I).strip()
    s = s.replace("$", "").replace("USD", "").replace(",", "").strip()
    val = float(s)

    if val < 0:
        is_negative_marker = True
        val = abs(val)

    if is_negative_marker or d in ("REFUND", "CREDIT"):
        return -round(val, 2), "REFUND"
    return round(val, 2), "DEBIT"


def categorise_descriptor(raw_desc: str) -> tuple[str, str, str, str, float]:
    """
    4-tier categorisation returning:
    (canonical_merchant, category_name, subcategory_name, method, confidence)
    """
    cleaned = re.sub(r"\s+", " ", str(raw_desc).strip()).upper()
    # Strip leading refund marker when classifying underlying merchant
    stripped = re.sub(r"^(REFUND\s*-\s*|CR\s*-\s*)", "", cleaned).strip()

    # Tier 1: Exact match
    if stripped in EXACT_DESCRIPTOR_MAP:
        merch = EXACT_DESCRIPTOR_MAP[stripped]
        cat, sub, _ = CANONICAL_MERCHANTS[merch]
        return merch, cat, sub, "RULE_EXACT", 1.00

    # Tier 2: Payment-processor / descriptor regex match (SQ *, TST*, DD *, AMZN MKTP, etc.)
    for pat, merch in REGEX_RULES:
        if pat.search(stripped):
            cat, sub, _ = CANONICAL_MERCHANTS[merch]
            return merch, cat, sub, "REGEX_PATTERN", 0.92

    # Tier 3: Keyword match
    for kw, merch in KEYWORD_RULES:
        if kw in stripped:
            cat, sub, _ = CANONICAL_MERCHANTS[merch]
            return merch, cat, sub, "RULE_KEYWORD", 0.95

    # Tier 4: Fuzzy token match (handles typos like STARBUKS, WHOLE FOODZ)
    tokens = re.sub(r"[^A-Z0-9\s]", " ", stripped).split()
    candidate_phrases = tokens + [" ".join(tokens[i : i + 2]) for i in range(max(0, len(tokens) - 1))]
    best_score = 0.0
    best_merch = None
    for phrase in candidate_phrases:
        if len(phrase) < 5:
            continue
        for target, merch in FUZZY_TARGETS.items():
            score = SequenceMatcher(None, phrase, target).ratio()
            if score > best_score:
                best_score = score
                best_merch = merch
    if best_score >= 0.80 and best_merch is not None:
        cat, sub, _ = CANONICAL_MERCHANTS[best_merch]
        return best_merch, cat, sub, "FUZZY_MATCH", round(best_score, 2)

    # Fallback: Uncategorised
    cat, sub, _ = CANONICAL_MERCHANTS["Unidentified Merchant"]
    return "Unidentified Merchant", cat, sub, "UNCAT_FALLBACK", 0.00


def build_dim_date(start_date: date, end_date: date) -> pd.DataFrame:
    rows = []
    cur = start_date
    while cur <= end_date:
        last_dom = calendar.monthrange(cur.year, cur.month)[1]
        # Oracle-style 1=Sun..7=Sat or ISO 1=Mon..7=Sun; document ISO weekday
        dow = cur.isoweekday()
        rows.append(
            {
                "date_key": int(cur.strftime("%Y%m%d")),
                "full_date": cur.strftime("%Y-%m-%d"),
                "year_num": cur.year,
                "quarter_num": (cur.month - 1) // 3 + 1,
                "month_num": cur.month,
                "month_name": cur.strftime("%B"),
                "year_month": cur.strftime("%Y-%m"),
                "day_of_month": cur.day,
                "day_of_week": dow,
                "day_name": cur.strftime("%A"),
                "is_weekend": "Y" if dow >= 6 else "N",
                "is_month_end": "Y" if cur.day == last_dom else "N",
            }
        )
        cur += timedelta(days=1)
    return pd.DataFrame(rows)


def run_etl() -> dict:
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    df_raw = pd.read_csv(RAW_PATH, dtype=str)
    raw_row_count = len(df_raw)

    # Parse raw amounts on ALL raw rows first so audit captures pre-dedup vs post-dedup delta
    parsed_raw = df_raw.apply(lambda r: parse_amount_and_type(r["amount_raw"], r["txn_direction"]), axis=1)
    df_raw["net_amount_parsed"] = [p[0] for p in parsed_raw]
    raw_gross_sum_with_dups = round(float(df_raw["net_amount_parsed"].sum()), 2)

    # Deduplicate on transaction_id (keep first occurrence after deterministic sort)
    df_raw["txn_dt"] = df_raw["txn_timestamp"].apply(parse_timestamp)
    df_raw = df_raw.sort_values(["txn_dt", "transaction_id"]).reset_index(drop=True)
    duplicate_mask = df_raw.duplicated(subset=["transaction_id"], keep="first")
    duplicate_count = int(duplicate_mask.sum())
    df_dedup = df_raw.loc[~duplicate_mask].copy().reset_index(drop=True)

    dedup_source_net_total = round(float(df_dedup["net_amount_parsed"].sum()), 2)

    # Categorise and enrich
    merchant_names = sorted(CANONICAL_MERCHANTS.keys())
    merchant_key_map = {m: idx + 1 for idx, m in enumerate(merchant_names)}

    fact_records = []
    for idx, row in df_dedup.iterrows():
        txn_dt: datetime = row["txn_dt"]
        post_dt = datetime.strptime(str(row["posting_date"]).strip(), "%Y-%m-%d").date()
        txn_date = txn_dt.date()

        net_amt, txn_type = parse_amount_and_type(row["amount_raw"], row["txn_direction"])
        gross_amt = round(net_amt, 2) if txn_type == "DEBIT" else 0.00
        refund_amt = round(abs(net_amt), 2) if txn_type == "REFUND" else 0.00

        raw_desc_clean = re.sub(r"\s+", " ", str(row["raw_description"]).strip())
        acct_clean = str(row["account_name"]).strip()

        merch, cat, sub, method, conf = categorise_descriptor(raw_desc_clean)

        last_dom = calendar.monthrange(txn_date.year, txn_date.month)[1]
        cross_month = (txn_date.year != post_dt.year) or (txn_date.month != post_dt.month)
        is_boundary = "Y" if (txn_date.day == last_dom or cross_month) else "N"
        lag_days = (post_dt - txn_date).days

        fact_records.append(
            {
                "transaction_key": idx + 1,
                "transaction_id": row["transaction_id"],
                "txn_date_key": int(txn_date.strftime("%Y%m%d")),
                "post_date_key": int(post_dt.strftime("%Y%m%d")),
                "txn_year_month": txn_date.strftime("%Y-%m"),
                "post_year_month": post_dt.strftime("%Y-%m"),
                "category_key": CATEGORY_KEY_MAP[cat],
                "category_name": cat,
                "subcategory_name": sub,
                "merchant_key": merchant_key_map[merch],
                "merchant_clean": merch,
                "account_key": ACCOUNT_KEY_MAP[acct_clean],
                "account_name": acct_clean,
                "txn_timestamp": txn_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "raw_description": raw_desc_clean,
                "transaction_type": txn_type,
                "gross_amount": gross_amt,
                "refund_amount": refund_amt,
                "net_amount": net_amt,
                "categorisation_method": method,
                "categorisation_confidence": conf,
                "is_uncategorised": "Y" if cat == "Uncategorised" else "N",
                "is_refund": "Y" if txn_type == "REFUND" else "N",
                "is_month_end_boundary": is_boundary,
                "cross_month_settlement_lag": lag_days,
                "source_batch_id": str(row["source_batch_id"]).strip(),
            }
        )

    df_fact = pd.DataFrame(fact_records)

    # Dimension tables
    df_dim_date = build_dim_date(date(2025, 1, 1), date(2026, 1, 15))
    df_dim_category = pd.DataFrame(
        CATEGORIES_META,
        columns=["category_key", "category_name", "parent_group", "is_discretionary", "default_monthly_budget"],
    )
    df_dim_merchant = pd.DataFrame(
        [
            (merchant_key_map[m], m, CANONICAL_MERCHANTS[m][1], CANONICAL_MERCHANTS[m][2])
            for m in merchant_names
        ],
        columns=["merchant_key", "merchant_clean", "subcategory_name", "is_recurring_merchant"],
    )
    df_dim_account = pd.DataFrame(
        ACCOUNTS_META,
        columns=["account_key", "account_name", "account_type", "institution"],
    )

    # Save Star Schema CSVs
    df_dim_date.to_csv(CURATED_DIR / "dim_date.csv", index=False)
    df_dim_category.to_csv(CURATED_DIR / "dim_category.csv", index=False)
    df_dim_merchant.to_csv(CURATED_DIR / "dim_merchant.csv", index=False)
    df_dim_account.to_csv(CURATED_DIR / "dim_account.csv", index=False)
    df_fact.to_csv(CURATED_DIR / "fact_transactions.csv", index=False)

    # Also save Oracle-normalized fact CSV (strictly fact columns without denormalized helper names)
    oracle_fact_cols = [
        "transaction_key",
        "transaction_id",
        "txn_date_key",
        "post_date_key",
        "category_key",
        "merchant_key",
        "account_key",
        "txn_timestamp",
        "raw_description",
        "transaction_type",
        "gross_amount",
        "refund_amount",
        "net_amount",
        "categorisation_method",
        "categorisation_confidence",
        "is_uncategorised",
        "is_refund",
        "is_month_end_boundary",
        "cross_month_settlement_lag",
        "source_batch_id",
    ]
    df_fact[oracle_fact_cols].to_csv(CURATED_DIR / "oracle_fact_transactions.csv", index=False)

    # Monthly Reconciliation (Source Dedup vs Fact Target)
    df_dedup["txn_year_month"] = df_dedup["txn_dt"].dt.strftime("%Y-%m")
    src_monthly = (
        df_dedup.groupby("txn_year_month", as_index=False)
        .agg(source_row_count=("transaction_id", "count"), source_net_total=("net_amount_parsed", "sum"))
    )
    tgt_monthly = (
        df_fact.groupby("txn_year_month", as_index=False)
        .agg(
            target_row_count=("transaction_id", "count"),
            target_gross_total=("gross_amount", "sum"),
            target_refund_total=("refund_amount", "sum"),
            target_net_total=("net_amount", "sum"),
        )
    )
    recon = src_monthly.merge(tgt_monthly, on="txn_year_month", how="outer")
    recon["source_net_total"] = recon["source_net_total"].round(2)
    recon["target_gross_total"] = recon["target_gross_total"].round(2)
    recon["target_refund_total"] = recon["target_refund_total"].round(2)
    recon["target_net_total"] = recon["target_net_total"].round(2)
    recon["variance_amount"] = (recon["source_net_total"] - recon["target_net_total"]).round(2)
    recon["recon_status"] = recon["variance_amount"].apply(lambda v: "MATCHED" if abs(v) < 0.005 else "DISCREPANCY")
    recon.to_csv(CURATED_DIR / "monthly_reconciliation.csv", index=False)

    # Audit summary metrics
    method_counts = df_fact["categorisation_method"].value_counts().to_dict()
    audit_summary = {
        "raw_row_count": raw_row_count,
        "exact_duplicates_removed": duplicate_count,
        "dedup_row_count": len(df_fact),
        "raw_sum_including_dups": raw_gross_sum_with_dups,
        "dedup_source_net_total": dedup_source_net_total,
        "fact_target_net_total": round(float(df_fact["net_amount"].sum()), 2),
        "overall_reconciliation_variance": round(dedup_source_net_total - float(df_fact["net_amount"].sum()), 2),
        "total_gross_spend": round(float(df_fact["gross_amount"].sum()), 2),
        "total_refunds": round(float(df_fact["refund_amount"].sum()), 2),
        "refund_count": int((df_fact["is_refund"] == "Y").sum()),
        "uncategorised_count": int((df_fact["is_uncategorised"] == "Y").sum()),
        "uncategorised_pct": round(100.0 * float((df_fact["is_uncategorised"] == "Y").mean()), 2),
        "month_end_boundary_count": int((df_fact["is_month_end_boundary"] == "Y").sum()),
        "cross_month_settlement_count": int((df_fact["txn_year_month"] != df_fact["post_year_month"]).sum()),
        "categorisation_method_breakdown": method_counts,
    }
    with open(REPORTS_DIR / "etl_audit_summary.json", "w", encoding="utf-8") as f:
        json.dump(audit_summary, f, indent=2)

    print("ETL completed successfully.")
    print(json.dumps(audit_summary, indent=2))
    return audit_summary


if __name__ == "__main__":
    run_etl()
