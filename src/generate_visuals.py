"""
Generates high-resolution analytical charts (reports/figures/*.png) and the
Star Schema Architecture Diagram (docs/images/star_schema_diagram.png).
"""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

# Ensure writable Matplotlib cache directory
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "mpl_cache"))

import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd
import seaborn as sns

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CURATED_DIR = PROJECT_ROOT / "data" / "curated"
FIG_DIR = PROJECT_ROOT / "reports" / "figures"
DOC_IMG_DIR = PROJECT_ROOT / "docs" / "images"

plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.8


def draw_star_schema_diagram() -> None:
    DOC_IMG_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15, 9.5), dpi=200)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")

    ax.text(
        50, 96,
        "Personal Expense Tracker & Budget Governance — Kimball Star Schema",
        ha="center", va="center", fontsize=15, fontweight="bold", color="#0F172A"
    )
    ax.text(
        50, 92.5,
        "Oracle 19c/21c Dimensional Warehouse | Role-Playing Date Keys + PL/SQL Budget Monitor",
        ha="center", va="center", fontsize=10.5, color="#475569"
    )

    def draw_table(x, y, w, h, title, cols, header_color="#1E3A8A", fill="#FFFFFF"):
        box = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0",
            linewidth=1.4, edgecolor=header_color, facecolor=fill, zorder=3
        )
        ax.add_patch(box)
        hdr = patches.FancyBboxPatch(
            (x, y + h - 4.2), w, 4.2, boxstyle="round,pad=0.3,rounding_size=0.8",
            linewidth=0, facecolor=header_color, zorder=4
        )
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - 2.1, title, ha="center", va="center",
                fontsize=9.5, fontweight="bold", color="#FFFFFF", zorder=5)
        line_y = y + h - 6.8
        for col in cols:
            ax.text(x + 1.1, line_y, col, ha="left", va="center", fontsize=8.0,
                    family="monospace", color="#1E293B", zorder=5)
            line_y -= 2.75

    # Center Fact Table
    draw_table(
        34, 28, 32, 43,
        "FACT_TRANSACTIONS (Fact)",
        [
            "PK transaction_key   NUMBER(12)",
            "UK transaction_id    VARCHAR2(30)",
            "FK txn_date_key      NUMBER(8)",
            "FK post_date_key     NUMBER(8)",
            "FK category_key      NUMBER(10)",
            "FK merchant_key      NUMBER(10)",
            "FK account_key       NUMBER(10)",
            "   txn_timestamp     TIMESTAMP",
            "   transaction_type  DEBIT|REFUND",
            "   gross / refund / net_amount",
            "   categorisation_method & conf",
            "   is_uncategorised / is_refund",
            "   is_month_end_boundary",
        ],
        header_color="#0F172A", fill="#FFFFFF"
    )

    # Dimensions
    draw_table(
        3, 62, 24, 25,
        "DIM_DATE (Role-Playing)",
        [
            "PK date_key       NUMBER(8)",
            "   full_date      DATE",
            "   year_month     VARCHAR2(7)",
            "   quarter_num    NUMBER(1)",
            "   day_name       VARCHAR2(10)",
            "   is_weekend     CHAR(1)",
            "   is_month_end   CHAR(1)",
        ],
        header_color="#1D4ED8"
    )
    draw_table(
        73, 62, 24, 22,
        "DIM_CATEGORY",
        [
            "PK category_key   NUMBER(10)",
            "UK category_name  VARCHAR2(50)",
            "   parent_group   VARCHAR2(30)",
            "   is_discretionary CHAR(1)",
            "   default_monthly_budget",
        ],
        header_color="#047857"
    )
    draw_table(
        3, 18, 24, 20,
        "DIM_MERCHANT",
        [
            "PK merchant_key   NUMBER(10)",
            "UK merchant_clean VARCHAR2(80)",
            "   subcategory_name",
            "   is_recurring_merchant",
        ],
        header_color="#0369A1"
    )
    draw_table(
        73, 18, 24, 20,
        "DIM_ACCOUNT",
        [
            "PK account_key    NUMBER(10)",
            "UK account_name   VARCHAR2(60)",
            "   account_type   VARCHAR2(30)",
            "   institution    VARCHAR2(50)",
        ],
        header_color="#0369A1"
    )

    # Governance Tables
    draw_table(
        35, 3, 29, 20,
        "BUDGET_LIMITS & BUDGET_ALERT_LOG",
        [
            "PK budget_id / alert_id",
            "FK category_key | year_month",
            "   budget_amount / net_spend",
            "   utilization_pct / variance",
            "   alert_status: OK|WARNING|BREACH",
        ],
        header_color="#B45309", fill="#FFFBEB"
    )
    draw_table(
        73, 3, 24, 12,
        "ETL_RECONCILIATION_LOG",
        [
            "   year_month | recon_status",
            "   source_net vs target_net ($0.00)",
        ],
        header_color="#6D28D9", fill="#F5F3FF"
    )

    # Connectors
    arrow_kw = dict(arrowstyle="-|>", lw=1.6, color="#475569", mutation_scale=13)
    ax.annotate("", xy=(34, 60), xytext=(27, 72), arrowprops=arrow_kw)
    ax.text(27.3, 62.5, "1:N\n(txn & post)", fontsize=7.8, color="#1D4ED8", fontweight="bold")

    ax.annotate("", xy=(66, 60), xytext=(73, 71), arrowprops=arrow_kw)
    ax.text(68.2, 67.5, "1:N", fontsize=8, color="#047857", fontweight="bold")

    ax.annotate("", xy=(34, 38), xytext=(27, 29), arrowprops=arrow_kw)
    ax.text(28.5, 35, "1:N", fontsize=8, color="#0369A1", fontweight="bold")

    ax.annotate("", xy=(66, 38), xytext=(73, 29), arrowprops=arrow_kw)
    ax.text(68.5, 35, "1:N", fontsize=8, color="#0369A1", fontweight="bold")

    ax.annotate("", xy=(64, 15), xytext=(85, 62),
                arrowprops=dict(arrowstyle="-|>", lw=1.4, linestyle="--", color="#B45309", mutation_scale=12))
    ax.text(68.5, 46, "PL/SQL\nBudget Guard", fontsize=8, color="#B45309", fontweight="bold", ha="center")

    plt.tight_layout()
    plt.savefig(DOC_IMG_DIR / "star_schema_diagram.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def generate_analytical_charts() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    df_fact = pd.read_csv(CURATED_DIR / "fact_transactions.csv")
    df_cat = pd.read_csv(CURATED_DIR / "dim_category.csv")
    df_alerts = pd.read_csv(CURATED_DIR / "budget_alert_log.csv")
    df_recon = pd.read_csv(CURATED_DIR / "monthly_reconciliation.csv")

    # 1. Category Pie / Donut + Annual Spend vs Annual Budget
    cat_agg = (
        df_fact.groupby("category_name", as_index=False)
        .agg(net_spend=("net_amount", "sum"), gross_spend=("gross_amount", "sum"), refunds=("refund_amount", "sum"))
        .merge(df_cat[["category_name", "default_monthly_budget"]], on="category_name")
    )
    cat_agg["annual_budget"] = cat_agg["default_monthly_budget"] * 12
    cat_agg = cat_agg.sort_values("net_spend", ascending=False).reset_index(drop=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.8), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")

    palette = sns.color_palette("tab10", len(cat_agg))
    wedges, texts, autotexts = ax1.pie(
        cat_agg["net_spend"],
        labels=None,
        autopct=lambda p: f"{p:.1f}%" if p >= 3.0 else "",
        pctdistance=0.77,
        startangle=140,
        colors=palette,
        wedgeprops=dict(width=0.45, edgecolor="white", linewidth=2),
    )
    for at in autotexts:
        at.set_color("white")
        at.set_fontsize(8.5)
        at.set_fontweight("bold")
    total_net = cat_agg["net_spend"].sum()
    ax1.text(0, 0.04, f"${total_net:,.0f}", ha="center", va="center", fontsize=15, fontweight="bold", color="#0F172A")
    ax1.text(0, -0.14, "FY2025 Net Spend", ha="center", va="center", fontsize=9, color="#64748B")
    ax1.legend(
        wedges,
        [f"{r['category_name']} (${r['net_spend']:,.0f})" for _, r in cat_agg.iterrows()],
        loc="center left",
        bbox_to_anchor=(0.95, 0.5),
        fontsize=8.5,
        frameon=False,
    )
    ax1.set_title("Share of Net Spend by Category (FY 2025)", fontsize=12.5, fontweight="bold", color="#0F172A", pad=12)

    cat_sorted = cat_agg.sort_values("net_spend", ascending=True)
    y_pos = np.arange(len(cat_sorted))
    colors_bar = ["#DC2626" if r["net_spend"] > r["annual_budget"] else "#2563EB" for _, r in cat_sorted.iterrows()]
    ax2.barh(y_pos - 0.17, cat_sorted["net_spend"], height=0.34, color=colors_bar, label="Actual Net Spend")
    ax2.barh(y_pos + 0.17, cat_sorted["annual_budget"], height=0.34, color="#CBD5E1", label="Annual Budget Cap")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cat_sorted["category_name"], fontsize=9)
    ax2.set_xlabel("Amount ($ USD)", fontsize=10, color="#334155")
    ax2.set_title("Annual Net Spend vs Budget Cap (Red = Over Annual Cap)", fontsize=12.5, fontweight="bold", color="#0F172A", pad=12)
    ax2.xaxis.set_major_formatter("${x:,.0f}")
    ax2.grid(axis="x", linestyle="--", alpha=0.4)
    ax2.legend(loc="lower right", frameon=True)
    sns.despine(ax=ax2)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "01_category_spend_pie_and_breakdown.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # 2. Monthly Spend Trend Line + Budget Cap + 3M Rolling Avg
    monthly = (
        df_alerts.groupby("year_month", as_index=False)
        .agg(net_spend=("net_spend", "sum"), gross_spend=("gross_spend", "sum"),
             refund_total=("refund_total", "sum"), budget_amount=("budget_amount", "sum"))
        .sort_values("year_month")
    )
    monthly["rolling_3m"] = monthly["net_spend"].rolling(3, min_periods=1).mean()

    fig, ax = plt.subplots(figsize=(13.5, 6.0), dpi=180)
    x = np.arange(len(monthly))
    ax.plot(x, monthly["net_spend"], marker="o", linewidth=2.6, color="#1D4ED8", label="Actual Net Spend")
    ax.plot(x, monthly["gross_spend"], marker="s", linewidth=1.5, linestyle=":", color="#64748B", label="Gross Spend (Pre-Refund)")
    ax.plot(x, monthly["rolling_3m"], linewidth=2.0, linestyle="-.", color="#0D9488", label="3-Month Rolling Avg")
    ax.plot(x, monthly["budget_amount"], linewidth=2.0, linestyle="--", color="#DC2626", label="Monthly Total Budget ($5,900)")

    ax.fill_between(x, monthly["budget_amount"], monthly["net_spend"],
                    where=(monthly["net_spend"] > monthly["budget_amount"]),
                    interpolate=True, color="#FCA5A5", alpha=0.35, label="Total Budget Overrun")

    for i, row in monthly.iterrows():
        offset = 140 if row["net_spend"] >= row["budget_amount"] else -210
        ax.annotate(f"${row['net_spend']:,.0f}", (i, row["net_spend"]),
                    xytext=(0, 9 if offset > 0 else -14), textcoords="offset points",
                    ha="center", fontsize=8.2, fontweight="bold",
                    color="#B91C1C" if row["net_spend"] > row["budget_amount"] else "#1E3A8A")

    ax.set_xticks(x)
    ax.set_xticklabels(monthly["year_month"], rotation=30, ha="right", fontsize=9.5)
    ax.yaxis.set_major_formatter("${x:,.0f}")
    ax.set_ylim(3800, max(monthly["gross_spend"].max(), monthly["budget_amount"].max()) + 650)
    ax.set_title("Monthly Spend Trend vs Total Budget Cap (FY 2025)", fontsize=13.5, fontweight="bold", color="#0F172A", pad=14)
    ax.set_ylabel("Amount ($ USD)", fontsize=10.5)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(loc="upper left", ncol=2, frameon=True, fontsize=9)
    sns.despine(ax=ax)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "02_monthly_spend_trend_and_budget.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # 3. PL/SQL Budget Breach Heatmap (Category x Month Utilization %)
    piv = df_alerts.pivot(index="category_name", columns="year_month", values="utilization_pct")
    order = df_cat.sort_values("category_key")["category_name"].tolist()
    piv = piv.reindex(order)

    fig, ax = plt.subplots(figsize=(14.5, 6.8), dpi=180)
    cmap = sns.diverging_palette(145, 10, s=85, l=55, as_cmap=True)
    sns.heatmap(
        piv, annot=True, fmt=".0f", cmap=cmap, center=95, vmin=40, vmax=165,
        linewidths=0.8, linecolor="white", cbar_kws={"label": "Budget Utilization (%)"}, ax=ax
    )
    ax.set_title("PL/SQL Budget Governance Heatmap — Monthly Utilization % (>100% = BREACH)",
                 fontsize=13, fontweight="bold", color="#0F172A", pad=12)
    ax.set_xlabel("Accounting Month (Transaction Date)", fontsize=10.5)
    ax.set_ylabel("")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "03_budget_breach_heatmap.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # 4. Data Quality & Month-End Settlement Reconciliation
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 5.8), dpi=180)

    meth = df_fact["categorisation_method"].value_counts().reset_index()
    meth.columns = ["method", "count"]
    meth_colors = ["#1D4ED8", "#0284C7", "#0D9488", "#F59E0B", "#DC2626"][:len(meth)]
    bars = ax1.bar(meth["method"], meth["count"], color=meth_colors)
    for b in bars:
        h = b.get_height()
        ax1.text(b.get_x() + b.get_width() / 2, h + 8, f"{int(h)}\n({h/len(df_fact)*100:.1f}%)",
                 ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax1.set_title("4-Tier Python Categorisation Engine Coverage", fontsize=12.5, fontweight="bold", color="#0F172A", pad=12)
    ax1.set_ylabel("Transaction Count")
    ax1.set_ylim(0, meth["count"].max() * 1.18)
    ax1.tick_params(axis="x", rotation=18)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    sns.despine(ax=ax1)

    # Accrual vs Posting Month Delta
    acc_m = df_fact.groupby("txn_year_month")["net_amount"].sum()
    post_m = df_fact.groupby("post_year_month")["net_amount"].sum()
    all_m = sorted(set(acc_m.index) | set(post_m.index))
    delta = [post_m.get(m, 0.0) - acc_m.get(m, 0.0) for m in all_m]
    bar_cols = ["#0D9488" if d >= 0 else "#F59E0B" for d in delta]
    ax2.bar(np.arange(len(all_m)), delta, color=bar_cols)
    ax2.axhline(0, color="#0F172A", linewidth=1)
    ax2.set_xticks(np.arange(len(all_m)))
    ax2.set_xticklabels(all_m, rotation=35, ha="right", fontsize=8.5)
    ax2.yaxis.set_major_formatter("${x:,.0f}")
    ax2.set_title("Month-End Settlement Shift: Bank Posting Net − Accrual Txn Net",
                  fontsize=12, fontweight="bold", color="#0F172A", pad=12)
    ax2.set_ylabel("Timing Shift ($ USD)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    sns.despine(ax=ax2)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "04_data_quality_and_reconciliation.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Generated Star Schema diagram and 4 analytical figures in {FIG_DIR}")


if __name__ == "__main__":
    draw_star_schema_diagram()
    generate_analytical_charts()
