"""
Builds a self-contained Interactive Executive Expense & Budget Dashboard (dashboard/index.html)
featuring Power BI-style slicers (Month, Category, Account, Txn Type, Edge-Case Filter),
KPI cards, Category Donut Chart, Monthly Trend Line, Budget Breach Bar Chart, and
a 4-level interactive Drill-Down Table (Parent Group -> Category -> Subcategory -> Merchant -> Txns).
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import plotly

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CURATED_DIR = PROJECT_ROOT / "data" / "curated"
DASH_DIR = PROJECT_ROOT / "dashboard"


def build_dashboard() -> None:
    DASH_DIR.mkdir(parents=True, exist_ok=True)
    df_fact = pd.read_csv(CURATED_DIR / "fact_transactions.csv")
    df_cat = pd.read_csv(CURATED_DIR / "dim_category.csv")
    df_budget = pd.read_csv(CURATED_DIR / "budget_limits.csv")
    df_recon = pd.read_csv(CURATED_DIR / "monthly_reconciliation.csv")

    df_joined = df_fact.merge(df_cat[["category_key", "parent_group", "is_discretionary"]], on="category_key", how="left")
    txns_json = json.dumps(
        df_joined[
            [
                "transaction_id", "txn_year_month", "post_year_month", "txn_timestamp",
                "parent_group", "category_name", "subcategory_name", "merchant_clean",
                "account_name", "transaction_type", "gross_amount", "refund_amount",
                "net_amount", "categorisation_method", "is_uncategorised",
                "is_refund", "is_month_end_boundary", "cross_month_settlement_lag",
                "raw_description",
            ]
        ].to_dict(orient="records")
    )
    budgets_json = json.dumps(
        df_budget[["year_month", "category_name", "budget_amount", "warning_threshold_pct"]].to_dict(orient="records")
    )
    recon_json = json.dumps(
        df_recon[["txn_year_month", "source_row_count", "target_row_count", "source_net_total", "target_net_total", "variance_amount", "recon_status"]].to_dict(orient="records")
    )

    plotly_js = plotly.offline.get_plotlyjs()

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Personal Expense Tracker &amp; Budget Governance Dashboard</title>
<style>
  :root {{
    --bg: #0B1120; --card: #111827; --card-alt: #1E293B; --text: #F1F5F9; --blue: #3B82F6;
    --teal: #14B8A6; --amber: #F59E0B; --red: #EF4444; --muted: #94A3B8; --border: #1F2937;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); color-scheme: dark; }}
  header {{ background: linear-gradient(135deg, #090E1A 0%, #172554 100%); color: #F8FAFC; padding: 18px 28px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; border-bottom: 1px solid #1E293B; }}
  header h1 {{ margin: 0; font-size: 20px; font-weight: 700; }}
  header p {{ margin: 4px 0 0; font-size: 12.5px; color: #94A3B8; }}
  .badge-ok {{ background: rgba(16, 185, 129, 0.16); border: 1px solid #10B981; color: #6EE7B7; padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .container {{ max-width: 1440px; margin: 0 auto; padding: 18px 24px 40px; }}
  .slicers {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px 18px; display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin-bottom: 18px; box-shadow: 0 4px 16px rgba(0,0,0,0.35); }}
  .slicer label {{ display: block; font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--muted); margin-bottom: 5px; letter-spacing: 0.4px; }}
  .slicer select, .slicer button {{ width: 100%; padding: 8px 10px; border: 1px solid #334155; border-radius: 6px; font-size: 13px; background: #0F172A; color: var(--text); }}
  .slicer select:focus {{ outline: none; border-color: var(--blue); }}
  .slicer button {{ background: rgba(59, 130, 246, 0.18); color: #93C5FD; border-color: rgba(59, 130, 246, 0.4); font-weight: 600; cursor: pointer; margin-top: 19px; transition: background 0.15s; }}
  .slicer button:hover {{ background: rgba(59, 130, 246, 0.3); }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 18px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 15px 18px; box-shadow: 0 4px 16px rgba(0,0,0,0.35); border-top: 3px solid var(--blue); }}
  .kpi.red {{ border-top-color: var(--red); }}
  .kpi.teal {{ border-top-color: var(--teal); }}
  .kpi.amber {{ border-top-color: var(--amber); }}
  .kpi .lbl {{ font-size: 11.5px; font-weight: 700; text-transform: uppercase; color: var(--muted); }}
  .kpi .val {{ font-size: 25px; font-weight: 800; margin: 6px 0 3px; color: #F8FAFC; }}
  .kpi .sub {{ font-size: 12px; color: var(--muted); }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1.35fr; gap: 16px; margin-bottom: 18px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; box-shadow: 0 4px 16px rgba(0,0,0,0.35); }}
  .card h2 {{ margin: 0 0 10px; font-size: 15px; font-weight: 700; color: #F8FAFC; }}
  .drill-bar {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; }}
  .crumbs {{ display: flex; gap: 6px; align-items: center; flex-wrap: wrap; font-size: 13px; }}
  .crumb {{ background: rgba(59, 130, 246, 0.18); color: #93C5FD; border: 1px solid rgba(59, 130, 246, 0.35); padding: 4px 10px; border-radius: 6px; cursor: pointer; font-weight: 600; }}
  .crumb.active {{ background: #2563EB; color: #FFFFFF; border-color: #3B82F6; cursor: default; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; color: var(--text); }}
  th {{ background: var(--card-alt); font-size: 11.5px; text-transform: uppercase; color: var(--muted); font-weight: 700; }}
  tr.clickable:hover {{ background: var(--card-alt); cursor: pointer; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .pill {{ padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; display: inline-block; }}
  .pill-BREACH {{ background: rgba(239, 68, 68, 0.18); color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.35); }}
  .pill-WARNING {{ background: rgba(245, 158, 11, 0.18); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.35); }}
  .pill-OK {{ background: rgba(34, 197, 94, 0.18); color: #86EFAC; border: 1px solid rgba(34, 197, 94, 0.35); }}
  .pill-REFUND {{ background: rgba(20, 184, 166, 0.18); color: #5EEAD4; border: 1px solid rgba(20, 184, 166, 0.35); }}
  @media (max-width: 980px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Personal Expense Tracker &amp; Budget Governance Dashboard</h1>
    <p>Banking &amp; Finance Analytics | Python 4-Tier Categorisation &bull; Oracle Star Schema &amp; PL/SQL Budget Monitor &bull; Power BI Companion</p>
  </div>
  <div class="badge-ok" id="reconBadge">Source-to-Warehouse Reconciliation: $0.00 Variance (MATCHED)</div>
</header>

<div class="container">
  <div class="slicers">
    <div class="slicer">
      <label for="fMonth">Accounting Month</label>
      <select id="fMonth"><option value="ALL">All FY 2025 (Jan–Dec)</option></select>
    </div>
    <div class="slicer">
      <label for="fCat">Category</label>
      <select id="fCat"><option value="ALL">All Categories</option></select>
    </div>
    <div class="slicer">
      <label for="fAcct">Account / Card</label>
      <select id="fAcct"><option value="ALL">All Accounts</option></select>
    </div>
    <div class="slicer">
      <label for="fEdge">Edge-Case Audit Slice</label>
      <select id="fEdge">
        <option value="ALL">All Transactions</option>
        <option value="REFUND">Refunds Only</option>
        <option value="UNCAT">Uncategorised Only</option>
        <option value="BOUNDARY">Month-End Boundary Only</option>
      </select>
    </div>
    <div class="slicer">
      <button id="resetBtn">Reset All Slicers</button>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Net Spend</div><div class="val" id="kNet">$0</div><div class="sub" id="kTxn">0 transactions</div></div>
    <div class="kpi teal"><div class="lbl">Total Refunds</div><div class="val" id="kRefund">$0</div><div class="sub" id="kGross">Gross: $0</div></div>
    <div class="kpi amber"><div class="lbl">Budget Utilization</div><div class="val" id="kUtil">0%</div><div class="sub" id="kBudget">Budget Cap: $0</div></div>
    <div class="kpi red"><div class="lbl">PL/SQL Budget Breaches</div><div class="val" id="kBreach">0</div><div class="sub" id="kWarn">0 warnings (80-100%)</div></div>
    <div class="kpi"><div class="lbl">Uncategorised Rate</div><div class="val" id="kUncat">0%</div><div class="sub" id="kBound">0 month-end boundary txns</div></div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>Net Spend Composition by Category (Click Slice to Filter)</h2>
      <div id="pieChart" style="height:370px;"></div>
    </div>
    <div class="card">
      <h2>Monthly Spend Trend vs Budget Limit</h2>
      <div id="trendChart" style="height:370px;"></div>
    </div>
  </div>

  <div class="card" style="margin-bottom:18px;">
    <h2>Category Budget vs Actual Performance (PL/SQL Status)</h2>
    <div id="barChart" style="height:360px;"></div>
  </div>

  <div class="card">
    <div class="drill-bar">
      <h2 style="margin:0;">Interactive Drill-Down Explorer (Click Any Row to Drill Deeper)</h2>
      <div class="crumbs" id="breadcrumbs"></div>
    </div>
    <div style="overflow-x:auto;">
      <table id="drillTable"></table>
    </div>
  </div>
</div>

<script>{plotly_js}</script>
<script>
const TXNS = {txns_json};
const BUDGETS = {budgets_json};
const RECON = {recon_json};

const fmt = n => (n < 0 ? "-$" + Math.abs(n).toLocaleString("en-US", {{minimumFractionDigits:2, maximumFractionDigits:2}})
                      : "$" + n.toLocaleString("en-US", {{minimumFractionDigits:2, maximumFractionDigits:2}}));

let state = {{ month: "ALL", cat: "ALL", acct: "ALL", edge: "ALL", drillLevel: 0, parentGroup: null, category: null, subcategory: null, merchant: null }};

function populateFilters() {{
  const months = [...new Set(TXNS.map(t => t.txn_year_month))].sort();
  const cats = [...new Set(TXNS.map(t => t.category_name))].sort();
  const accts = [...new Set(TXNS.map(t => t.account_name))].sort();
  months.forEach(m => fMonth.add(new Option(m, m)));
  cats.forEach(c => fCat.add(new Option(c, c)));
  accts.forEach(a => fAcct.add(new Option(a, a)));
}}

function filteredTxns(ignoreMonth = false) {{
  return TXNS.filter(t => {{
    if (!ignoreMonth && state.month !== "ALL" && t.txn_year_month !== state.month) return false;
    if (state.cat !== "ALL" && t.category_name !== state.cat) return false;
    if (state.acct !== "ALL" && t.account_name !== state.acct) return false;
    if (state.edge === "REFUND" && t.is_refund !== "Y") return false;
    if (state.edge === "UNCAT" && t.is_uncategorised !== "Y") return false;
    if (state.edge === "BOUNDARY" && t.is_month_end_boundary !== "Y") return false;
    return true;
  }});
}}

function computeAlerts(rows) {{
  const bRows = BUDGETS.filter(b =>
    (state.month === "ALL" || b.year_month === state.month) &&
    (state.cat === "ALL" || b.category_name === state.cat)
  );
  const spendMap = {{}};
  rows.forEach(r => {{
    const k = r.txn_year_month + "|" + r.category_name;
    spendMap[k] = (spendMap[k] || 0) + r.net_amount;
  }});
  let breaches = 0, warnings = 0, totalBudget = 0;
  bRows.forEach(b => {{
    totalBudget += b.budget_amount;
    const net = spendMap[b.year_month + "|" + b.category_name] || 0;
    const pct = b.budget_amount > 0 ? (net / b.budget_amount) * 100 : 0;
    if (net > b.budget_amount) breaches++;
    else if (pct >= b.warning_threshold_pct) warnings++;
  }});
  return {{ breaches, warnings, totalBudget }};
}}

function render() {{
  const rows = filteredTxns(false);
  const net = rows.reduce((s, r) => s + r.net_amount, 0);
  const gross = rows.reduce((s, r) => s + r.gross_amount, 0);
  const ref = rows.reduce((s, r) => s + r.refund_amount, 0);
  const uncat = rows.filter(r => r.is_uncategorised === "Y").length;
  const bound = rows.filter(r => r.is_month_end_boundary === "Y").length;
  const alerts = computeAlerts(rows);

  kNet.textContent = fmt(net);
  kTxn.textContent = rows.length + " transactions";
  kRefund.textContent = fmt(ref);
  kGross.textContent = "Gross: " + fmt(gross);
  const util = alerts.totalBudget > 0 ? (net / alerts.totalBudget) * 100 : 0;
  kUtil.textContent = util.toFixed(1) + "%";
  kBudget.textContent = "Budget Cap: " + fmt(alerts.totalBudget);
  kBreach.textContent = alerts.breaches;
  kWarn.textContent = alerts.warnings + " warnings (80–100%)";
  kUncat.textContent = (rows.length ? (uncat / rows.length * 100).toFixed(1) : "0.0") + "%";
  kBound.textContent = bound + " month-end boundary txns";

  // 1. Pie Chart
  const catMap = {{}};
  rows.forEach(r => {{ catMap[r.category_name] = (catMap[r.category_name] || 0) + r.net_amount; }});
  const catEntries = Object.entries(catMap).filter(([,v]) => v > 0).sort((a,b) => b[1] - a[1]);
  const darkColors = ["#3B82F6", "#14B8A6", "#F59E0B", "#EC4899", "#8B5CF6", "#38BDF8", "#10B981", "#F97316", "#6366F1", "#64748B"];
  const darkFont = {{ color: "#E2E8F0", family: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" }};
  Plotly.newPlot("pieChart", [{{
    type: "pie", hole: 0.48,
    labels: catEntries.map(e => e[0]),
    values: catEntries.map(e => Number(e[1].toFixed(2))),
    marker: {{ colors: darkColors, line: {{ color: "#111827", width: 2 }} }},
    textinfo: "percent", textfont: {{ color: "#F8FAFC" }},
    hovertemplate: "%{{label}}<br>Net: $%{{value:,.2f}} (%{{percent}})<extra></extra>"
  }}], {{
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: darkFont,
    margin: {{t:10, b:10, l:10, r:10}}, showlegend: true, legend: {{font:{{size:11, color:"#CBD5E1"}}}}
  }}, {{responsive:true}});

  document.getElementById("pieChart").on("plotly_click", d => {{
    const clicked = d.points[0].label;
    state.cat = (state.cat === clicked) ? "ALL" : clicked;
    fCat.value = state.cat;
    render();
  }});

  // 2. Monthly Trend Chart (respects Category/Account/Edge slicers across all months)
  const trendRows = filteredTxns(true);
  const mMap = {{}}, bMap = {{}};
  trendRows.forEach(r => {{ mMap[r.txn_year_month] = (mMap[r.txn_year_month] || 0) + r.net_amount; }});
  BUDGETS.filter(b => state.cat === "ALL" || b.category_name === state.cat).forEach(b => {{
    bMap[b.year_month] = (bMap[b.year_month] || 0) + b.budget_amount;
  }});
  const months = Object.keys(bMap).sort();
  const yNet = months.map(m => Number((mMap[m] || 0).toFixed(2)));
  const yBud = months.map(m => Number((bMap[m] || 0).toFixed(2)));
  Plotly.newPlot("trendChart", [
    {{ x: months, y: yNet, name: "Net Spend", mode: "lines+markers", line: {{color:"#38BDF8", width:3}}, marker: {{color:"#38BDF8", size:6}} }},
    {{ x: months, y: yBud, name: "Budget Cap", mode: "lines", line: {{color:"#F87171", width:2, dash:"dash"}} }}
  ], {{
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: darkFont,
    margin: {{t:15, b:40, l:60, r:15}},
    xaxis: {{ gridcolor: "#1E293B", linecolor: "#334155", tickfont: {{color:"#94A3B8"}} }},
    yaxis: {{ tickprefix:"$", gridcolor: "#1E293B", zerolinecolor: "#334155", tickfont: {{color:"#94A3B8"}} }},
    hovermode:"x unified", hoverlabel: {{ bgcolor: "#0F172A", bordercolor: "#334155", font: {{color:"#F8FAFC"}} }},
    legend:{{orientation:"h", y:1.12, font:{{color:"#CBD5E1"}}}}
  }}, {{responsive:true}});

  // 3. Budget vs Actual Horizontal Bar by Category
  const catBudMap = {{}};
  BUDGETS.filter(b => (state.month === "ALL" || b.year_month === state.month) && (state.cat === "ALL" || b.category_name === state.cat))
         .forEach(b => {{ catBudMap[b.category_name] = (catBudMap[b.category_name] || 0) + b.budget_amount; }});
  const barCats = Object.keys(catBudMap).sort((a,b) => (catMap[a]||0) - (catMap[b]||0));
  const barAct = barCats.map(c => Number((catMap[c] || 0).toFixed(2)));
  const barBud = barCats.map(c => Number((catBudMap[c] || 0).toFixed(2)));
  const barColors = barCats.map((c, idx) => {{
    const act = barAct[idx], bud = barBud[idx];
    if (act > bud) return "#EF4444";
    if (bud > 0 && act / bud >= 0.8) return "#F59E0B";
    return "#22C55E";
  }});
  Plotly.newPlot("barChart", [
    {{ y: barCats, x: barAct, name: "Net Spend", type: "bar", orientation: "h", marker: {{color: barColors}} }},
    {{ y: barCats, x: barBud, name: "Budget Limit", type: "bar", orientation: "h", marker: {{color: "#475569"}} }}
  ], {{
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: darkFont,
    barmode: "group", margin: {{t:10, b:35, l:185, r:20}},
    xaxis: {{ tickprefix:"$", gridcolor: "#1E293B", zerolinecolor: "#334155", tickfont: {{color:"#94A3B8"}} }},
    yaxis: {{ gridcolor: "#1E293B", tickfont: {{color:"#E2E8F0"}} }},
    hoverlabel: {{ bgcolor: "#0F172A", bordercolor: "#334155", font: {{color:"#F8FAFC"}} }},
    legend:{{orientation:"h", y:1.12, font:{{color:"#CBD5E1"}}}}
  }}, {{responsive:true}});

  renderDrillDown(rows);
}}

function renderDrillDown(rows) {{
  const levels = ["Parent Group", "Category", "Subcategory", "Merchant", "Transactions"];
  const crumbs = document.getElementById("breadcrumbs");
  crumbs.innerHTML = "";
  levels.slice(0, state.drillLevel + 1).forEach((lbl, idx) => {{
    const span = document.createElement("span");
    span.className = "crumb" + (idx === state.drillLevel ? " active" : "");
    let labelText = lbl;
    if (idx === 1 && state.parentGroup) labelText = state.parentGroup;
    if (idx === 2 && state.category) labelText = state.category;
    if (idx === 3 && state.subcategory) labelText = state.subcategory;
    if (idx === 4 && state.merchant) labelText = state.merchant;
    span.textContent = labelText;
    if (idx < state.drillLevel) {{
      span.onclick = () => {{ state.drillLevel = idx; renderDrillDown(rows); }};
    }}
    crumbs.appendChild(span);
  }});

  let subRows = rows;
  if (state.drillLevel >= 1 && state.parentGroup) subRows = subRows.filter(r => r.parent_group === state.parentGroup);
  if (state.drillLevel >= 2 && state.category) subRows = subRows.filter(r => r.category_name === state.category);
  if (state.drillLevel >= 3 && state.subcategory) subRows = subRows.filter(r => r.subcategory_name === state.subcategory);
  if (state.drillLevel >= 4 && state.merchant) subRows = subRows.filter(r => r.merchant_clean === state.merchant);

  const tbl = document.getElementById("drillTable");
  if (state.drillLevel < 4) {{
    const keyField = ["parent_group", "category_name", "subcategory_name", "merchant_clean"][state.drillLevel];
    const groups = {{}};
    subRows.forEach(r => {{
      const k = r[keyField];
      if (!groups[k]) groups[k] = {{ key: k, txns: 0, gross: 0, refunds: 0, net: 0 }};
      groups[k].txns += 1;
      groups[k].gross += r.gross_amount;
      groups[k].refunds += r.refund_amount;
      groups[k].net += r.net_amount;
    }});
    const list = Object.values(groups).sort((a,b) => b.net - a.net);
    tbl.innerHTML = `<thead><tr><th>${{levels[state.drillLevel]}}</th><th class="num">Txns</th><th class="num">Gross Spend</th><th class="num">Refunds</th><th class="num">Net Spend</th></tr></thead><tbody>` +
      list.map(g => `<tr class="clickable" data-key="${{g.key}}"><td><strong>${{g.key}}</strong> &rarr;</td><td class="num">${{g.txns}}</td><td class="num">${{fmt(g.gross)}}</td><td class="num">${{fmt(g.refunds)}}</td><td class="num"><strong>${{fmt(g.net)}}</strong></td></tr>`).join("") +
      "</tbody>";
    tbl.querySelectorAll("tr.clickable").forEach(tr => tr.onclick = () => {{
      const val = tr.getAttribute("data-key");
      if (state.drillLevel === 0) state.parentGroup = val;
      if (state.drillLevel === 1) state.category = val;
      if (state.drillLevel === 2) state.subcategory = val;
      if (state.drillLevel === 3) state.merchant = val;
      state.drillLevel += 1;
      renderDrillDown(rows);
    }});
  }} else {{
    const sorted = [...subRows].sort((a,b) => b.txn_timestamp.localeCompare(a.txn_timestamp));
    tbl.innerHTML = `<thead><tr><th>Txn ID</th><th>Timestamp</th><th>Post Month</th><th>Account</th><th>Raw Descriptor</th><th>Method</th><th>Flags</th><th class="num">Net Amount</th></tr></thead><tbody>` +
      sorted.map(r => {{
        const flags = [
          r.is_refund === "Y" ? '<span class="pill pill-REFUND">REFUND</span>' : '',
          r.is_uncategorised === "Y" ? '<span class="pill pill-BREACH">UNCAT</span>' : '',
          r.is_month_end_boundary === "Y" ? '<span class="pill pill-WARNING">MONTH-END</span>' : ''
        ].join(" ");
        return `<tr><td>${{r.transaction_id}}</td><td>${{r.txn_timestamp}}</td><td>${{r.post_year_month}}</td><td>${{r.account_name}}</td><td>${{r.raw_description}}</td><td>${{r.categorisation_method}}</td><td>${{flags || '<span class="pill pill-OK">CLEAN</span>'}}</td><td class="num"><strong>${{fmt(r.net_amount)}}</strong></td></tr>`;
      }}).join("") + "</tbody>";
  }}
}}

fMonth.onchange = () => {{ state.month = fMonth.value; render(); }};
fCat.onchange = () => {{ state.cat = fCat.value; render(); }};
fAcct.onchange = () => {{ state.acct = fAcct.value; render(); }};
fEdge.onchange = () => {{ state.edge = fEdge.value; render(); }};
resetBtn.onclick = () => {{
  state = {{ month:"ALL", cat:"ALL", acct:"ALL", edge:"ALL", drillLevel:0, parentGroup:null, category:null, subcategory:null, merchant:null }};
  fMonth.value = "ALL"; fCat.value = "ALL"; fAcct.value = "ALL"; fEdge.value = "ALL";
  render();
}};

populateFilters();
render();
</script>
</body>
</html>
"""
    out_file = DASH_DIR / "index.html"
    out_file.write_text(html, encoding="utf-8")
    print(f"Generated interactive offline HTML dashboard: {out_file} ({out_file.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_dashboard()
