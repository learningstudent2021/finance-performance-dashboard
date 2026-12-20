"""
Finance Performance Dashboard - Streamlit edition
AdventureWorks sample data warehouse · FY2011-2013 · USD

Data: CSV extracts of the [rpt] reporting views (see sql/ and scripts/build_extracts.py).
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parents[1] / "data"

# ---------------------------------------------------------------- palette ---
SURFACE = "#110f1f"
PAGE = "#07070d"
BORDER = "#2b2548"
TEXT = "#ece9f7"
MUTED = "#a19dbb"
BLUE = "#22e4ff"      # series 1 (neon cyan)
ORANGE = "#9d6bff"    # series 2 (electric violet)
GOOD = "#0aac23"      # status: favourable
BAD = "#dc3c3d"       # status: unfavourable
YEARS = [2011, 2012, 2013]

st.set_page_config(page_title="Finance Performance Dashboard", page_icon="📊", layout="wide")

st.markdown(f"""
<style>
  .block-container {{ padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1400px; }}
  h1, h2, h3 {{ letter-spacing: -0.01em; }}
  .kpi {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:10px; padding:14px 18px; min-height:118px; }}
  .kpi .label {{ color:{MUTED}; font-size:0.80rem; text-transform:uppercase; letter-spacing:0.06em; }}
  .kpi .value {{ color:#ffffff; font-size:1.9rem; font-weight:600; line-height:1.25; margin-top:4px; }}
  .kpi .sub {{ color:{MUTED}; font-size:0.82rem; margin-top:2px; }}
  .kpi .up {{ color:{GOOD}; }} .kpi .down {{ color:{BAD}; }}
  .panel-title {{ color:{TEXT}; font-weight:600; font-size:0.98rem; margin:0 0 2px 2px; }}
  .insight {{ background:{SURFACE}; border-left:3px solid {BLUE}; border-radius:6px; padding:10px 14px;
              color:{TEXT}; font-size:0.92rem; margin-bottom:8px; }}
  table.fin {{ width:100%; border-collapse:collapse; font-size:0.90rem; font-variant-numeric: tabular-nums; }}
  table.fin th {{ color:{MUTED}; font-weight:500; text-align:right; padding:6px 10px; border-bottom:1px solid {BORDER}; }}
  table.fin th:first-child, table.fin td:first-child {{ text-align:left; }}
  table.fin td {{ color:{TEXT}; text-align:right; padding:5px 10px; border-bottom:1px solid #1c1834; }}
  table.fin tr.total td {{ font-weight:700; border-top:1px solid {BORDER}; }}
  table.fin td.neg {{ color:#f2b8b8; }}
  .footer {{ color:{MUTED}; font-size:0.8rem; margin-top:1.5rem; }}
  div[data-testid="stTabs"] button p {{ font-size:0.98rem; }}
  /* Neon Noir: matches the portfolio site */
  [data-testid="stAppViewContainer"] {{
    background:
      radial-gradient(900px 500px at 8% -5%, rgba(157,107,255,.16), transparent 60%),
      radial-gradient(900px 600px at 100% 110%, rgba(34,228,255,.12), transparent 60%),
      linear-gradient(rgba(34,228,255,.04) 1px, transparent 1px) 0 0 / 44px 44px,
      linear-gradient(90deg, rgba(34,228,255,.04) 1px, transparent 1px) 0 0 / 44px 44px,
      {PAGE};
    background-attachment: fixed;
  }}
  [data-testid="stHeader"] {{ background: rgba(7,7,13,.6); }}
  h1 span, h2 span, h1:not(:has(span)), h2:not(:has(span)) {{ background: linear-gradient(90deg, #22e4ff, #9d6bff 60%, #4f8bff); -webkit-background-clip: text;
        background-clip: text; color: transparent !important; -webkit-text-fill-color: transparent; }}
  .kpi {{ box-shadow: inset 0 0 0 1px rgba(34,228,255,.04); transition: border-color .2s, box-shadow .2s; }}
  .kpi:hover {{ border-color:#9d6bff; box-shadow: 0 0 20px rgba(157,107,255,.25); }}
  .kpi .value {{ text-shadow: 0 0 14px rgba(34,228,255,.35); }}
  .insight {{ border-left-color:#9d6bff; }}
  div[data-testid="stTabs"] button[aria-selected="true"] p {{ color:#22e4ff; text-shadow: 0 0 10px rgba(34,228,255,.5); }}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ data ---
@st.cache_data
def load():
    pnl = pd.read_csv(DATA / "pnl_monthly.csv", parse_dates=["PeriodDate"])
    bva = pd.read_csv(DATA / "budget_vs_actual.csv", parse_dates=["PeriodDate"])
    sales = pd.read_csv(DATA / "sales_monthly.csv", parse_dates=["Month"])
    return pnl, bva, sales


pnl, bva, sales = load()


# --------------------------------------------------------------- helpers ---
def money(v: float, dp: int = 1) -> str:
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e6:
        return f"{sign}${a / 1e6:,.{dp}f}M"
    if a >= 1e3:
        return f"{sign}${a / 1e3:,.0f}K"
    return f"{sign}${a:,.0f}"


def acct(v: float) -> str:
    """Accounting style: negatives in brackets."""
    return f"(${abs(v):,.0f})" if v < 0 else f"${v:,.0f}"


def kpi(label: str, value: str, sub: str = "", tone: str = "") -> str:
    sub_html = f'<div class="sub {tone}">{sub}</div>' if sub else ""
    return f'<div class="kpi"><div class="label">{label}</div><div class="value">{value}</div>{sub_html}</div>'


def style(fig: go.Figure, height: int = 330, legend: bool = False) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=12, t=8, b=8),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(color=MUTED, size=12),
        hoverlabel=dict(bgcolor="#1a1630", bordercolor=BORDER, font=dict(color=TEXT)),
        showlegend=legend,
        legend=dict(orientation="h", y=1.08, x=0, font=dict(color=TEXT), bgcolor="rgba(0,0,0,0)"),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, linecolor=BORDER, tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=BORDER, zeroline=True, zerolinecolor="#3a3366", tickfont=dict(color=MUTED))
    return fig


def panel(title: str):
    st.markdown(f'<div class="panel-title">{title}</div>', unsafe_allow_html=True)


def pct(n, d):
    return n / d if d else float("nan")


# ---------------------------------------------------------------- header ---
left, right = st.columns([3, 2], vertical_alignment="bottom")
with left:
    st.markdown("## Finance Performance Dashboard")
    st.caption("AdventureWorks sample data warehouse · FY2011–2013 · USD · SQL Server → Power BI / Streamlit")
with right:
    years = st.segmented_control("Year", YEARS, selection_mode="multi", default=YEARS,
                                 help="Filters the Executive P&L and Sales & Margin pages. "
                                      "Budget vs Actual covers the single budget year.")
    years = years or YEARS

tab1, tab2, tab3, tab4 = st.tabs(["Executive P&L", "Budget vs Actual", "Sales & Margin", "About the data"])

# ======================================================== 1. EXECUTIVE P&L ===
with tab1:
    act = pnl[(pnl.Scenario == "Actual") & (pnl.CalendarYear.isin(years))]

    def sec(df, orders):
        return df[df.PnLOrder.isin(orders)].AmountUSD.sum()

    net_sales = sec(act, [1, 2])
    gross_profit = sec(act, [1, 2, 3])
    op_profit = sec(act, [1, 2, 3, 4, 5, 6])
    net_income = act.AmountUSD.sum()

    # year-on-year for the latest selected year
    latest = max(years)
    prev = latest - 1
    ni_by_year = pnl[pnl.Scenario == "Actual"].groupby("CalendarYear").AmountUSD.sum()
    yoy = pct(ni_by_year.get(latest, 0) - ni_by_year.get(prev, 0), ni_by_year.get(prev, 0)) if prev in YEARS else None

    c = st.columns(4)
    c[0].markdown(kpi("Net sales", money(net_sales)), unsafe_allow_html=True)
    c[1].markdown(kpi("Gross margin", f"{pct(gross_profit, net_sales):.1%}", f"{money(gross_profit)} gross profit"), unsafe_allow_html=True)
    c[2].markdown(kpi("Operating profit", money(op_profit), f"{pct(op_profit, net_sales):.1%} operating margin"), unsafe_allow_html=True)
    sub = f"{'▲' if yoy >= 0 else '▼'} {abs(yoy):.1%} in {latest} vs {prev}" if yoy is not None else ""
    c[3].markdown(kpi("Net income", money(net_income), sub, "up" if (yoy or 0) >= 0 else "down"), unsafe_allow_html=True)
    st.write("")

    a, b = st.columns([3, 2])
    with a:
        panel("Net sales by month")
        m = act[act.PnLOrder.isin([1, 2])].groupby("PeriodDate").AmountUSD.sum().reset_index()
        fig = go.Figure(go.Scatter(
            x=m.PeriodDate, y=m.AmountUSD, mode="lines", line=dict(color=BLUE, width=2),
            hovertemplate="%{x|%b %Y}<br><b>%{y:$,.0f}</b><extra>Net sales</extra>"))
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        fig.update_xaxes(tickformat="%b %Y")
        st.plotly_chart(style(fig), width="stretch", config={"displayModeBar": False})
    with b:
        panel("Net income by year")
        y = ni_by_year.reindex(years).reset_index()
        fig = go.Figure(go.Bar(
            x=y.CalendarYear.astype(str), y=y.AmountUSD, marker=dict(color=BLUE, cornerradius=4),
            text=[money(v) for v in y.AmountUSD], textposition="outside", textfont=dict(color=TEXT),
            hovertemplate="%{x}<br><b>%{y:$,.0f}</b><extra>Net income</extra>", width=0.5))
        fig.update_yaxes(tickprefix="$", tickformat="~s", range=[0, y.AmountUSD.max() * 1.2])
        fig.update_xaxes(type="category")
        st.plotly_chart(style(fig).update_layout(hovermode="closest"), width="stretch",
                        config={"displayModeBar": False})

    panel("Profit & loss statement (USD)")
    pv = act.pivot_table(index=["PnLOrder", "PnLSection"], columns="CalendarYear",
                         values="AmountUSD", aggfunc="sum").fillna(0)
    pv["Total"] = pv.sum(axis=1)
    rows = []
    running = {col: 0.0 for col in pv.columns}
    subtotals = {2: "Net sales", 3: "Gross profit", 6: "Operating profit"}
    for (order, name), r in pv.iterrows():
        rows.append(("", name, r))
        for col in pv.columns:
            running[col] += r[col]
        if order in subtotals:
            rows.append(("total", subtotals[order], pd.Series(running)))
    rows.append(("total", "Net income", pd.Series(running)))
    head = "".join(f"<th>{c}</th>" for c in pv.columns)
    body = ""
    for cls, name, r in rows:
        tds = "".join(f'<td class="{"neg" if v < 0 else ""}">{acct(v)}</td>' for v in r.values)
        body += f'<tr class="{cls}"><td>{name}</td>{tds}</tr>'
    st.markdown(f'<table class="fin"><tr><th>P&amp;L line</th>{head}</tr>{body}</table>', unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="insight"><b>Headline:</b> net income grew from $4.9M in 2011 to $7.4M in 2013 '
                '(+25% in 2012, +20% in 2013) on a steady gross margin of about 69%. Labour is the largest cost '
                'line and grew faster than sales in 2012, so operating margin is the lever to watch.</div>',
                unsafe_allow_html=True)

# ===================================================== 2. BUDGET VS ACTUAL ===
with tab2:
    actual = bva.ActualUSD.sum()
    budget = bva.BudgetUSD.sum()
    var = actual - budget
    c = st.columns(4)
    c[0].markdown(kpi("Operating profit · actual", money(actual)), unsafe_allow_html=True)
    c[1].markdown(kpi("Operating profit · budget", money(budget)), unsafe_allow_html=True)
    c[2].markdown(kpi("Variance vs budget", money(var), "▼ unfavourable" if var < 0 else "▲ favourable",
                      "down" if var < 0 else "up"), unsafe_allow_html=True)
    c[3].markdown(kpi("Variance %", f"{pct(var, abs(budget)):+.1%}", "Dec 2010 – Nov 2011"), unsafe_allow_html=True)
    st.write("")

    a, b = st.columns([3, 2])
    with a:
        panel("Operating profit: actual vs budget by month")
        mm = bva.groupby("PeriodDate")[["ActualUSD", "BudgetUSD"]].sum().reset_index()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=mm.PeriodDate, y=mm.BudgetUSD, name="Budget", mode="lines",
                                 line=dict(color=ORANGE, width=2, dash="dot"),
                                 hovertemplate="<b>%{y:$,.0f}</b>"))
        fig.add_trace(go.Scatter(x=mm.PeriodDate, y=mm.ActualUSD, name="Actual", mode="lines+markers",
                                 line=dict(color=BLUE, width=2), marker=dict(size=8),
                                 hovertemplate="<b>%{y:$,.0f}</b>"))
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        fig.update_xaxes(tickformat="%b %Y")
        st.plotly_chart(style(fig, legend=True), width="stretch", config={"displayModeBar": False})
    with b:
        panel("Variance by P&L line")
        s = bva.groupby(["PnLOrder", "PnLSection"]).VarianceUSD.sum().reset_index().sort_values("PnLOrder", ascending=False)
        colors = [GOOD if v >= 0 else BAD for v in s.VarianceUSD]
        labels = [f"{'+' if v >= 0 else '−'}{money(abs(v), 2)} {'▲' if v >= 0 else '▼'}" for v in s.VarianceUSD]
        fig = go.Figure(go.Bar(
            y=s.PnLSection, x=s.VarianceUSD, orientation="h", marker=dict(color=colors, cornerradius=4),
            text=labels, textposition="outside", textfont=dict(color=TEXT), cliponaxis=False,
            customdata=["Favourable" if v >= 0 else "Unfavourable" for v in s.VarianceUSD],
            hovertemplate="%{y}<br><b>%{x:$,.0f}</b> · %{customdata}<extra></extra>"))
        span = s.VarianceUSD.abs().max() * 1.6
        fig.update_xaxes(range=[-span, span * 0.8], showgrid=False, showticklabels=False)
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(style(fig).update_layout(hovermode="closest"), width="stretch",
                        config={"displayModeBar": False})
        st.caption("▲ green = favourable to profit · ▼ red = unfavourable")

    panel("Operating profit vs budget by department")
    d = bva.groupby("Department")[["ActualUSD", "BudgetUSD", "VarianceUSD"]].sum()
    d = d.sort_values("VarianceUSD")
    d.loc["Total"] = d.sum()
    body = ""
    for name, r in d.iterrows():
        vp = pct(r.VarianceUSD, abs(r.BudgetUSD))
        cls = "total" if name == "Total" else ""
        body += (f'<tr class="{cls}"><td>{name}</td><td>{acct(r.ActualUSD)}</td><td>{acct(r.BudgetUSD)}</td>'
                 f'<td class="{"neg" if r.VarianceUSD < 0 else ""}">{acct(r.VarianceUSD)}</td><td>{vp:+.1%}</td></tr>')
    st.markdown('<table class="fin"><tr><th>Department</th><th>Actual</th><th>Budget</th><th>Variance</th>'
                f'<th>Variance %</th></tr>{body}</table>', unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="insight"><b>What drove the miss:</b> gross sales came in $2.25M (9.7%) under budget and '
                'labour ran $0.45M over, while lower volumes saved $0.83M on cost of sales. Research &amp; Development '
                'accounts for $1.5M of the $1.9M shortfall.</div>', unsafe_allow_html=True)

# ======================================================= 3. SALES & MARGIN ===
with tab3:
    sv = sales[sales.CalendarYear.isin(years)]
    rev, gm, qty = sv.Revenue.sum(), sv.GrossMargin.sum(), sv.Quantity.sum()
    ch = sv.groupby("Channel")[["Revenue", "GrossMargin"]].sum()
    c = st.columns(4)
    c[0].markdown(kpi("Sales revenue", money(rev)), unsafe_allow_html=True)
    c[1].markdown(kpi("Gross margin", money(gm), f"{pct(gm, rev):.1%} of revenue"), unsafe_allow_html=True)
    c[2].markdown(kpi("Internet vs reseller margin",
                      f"{pct(ch.loc['Internet'].GrossMargin, ch.loc['Internet'].Revenue):.1%} / "
                      f"{pct(ch.loc['Reseller'].GrossMargin, ch.loc['Reseller'].Revenue):.1%}"), unsafe_allow_html=True)
    c[3].markdown(kpi("Units sold", f"{qty:,.0f}"), unsafe_allow_html=True)
    st.write("")

    a, b = st.columns([3, 2])
    with a:
        panel("Revenue by month and channel")
        mc = sv.groupby(["Month", "Channel"]).Revenue.sum().reset_index()
        fig = go.Figure()
        for name, color in [("Internet", BLUE), ("Reseller", ORANGE)]:
            dd = mc[mc.Channel == name]
            fig.add_trace(go.Scatter(x=dd.Month, y=dd.Revenue, name=name, mode="lines",
                                     line=dict(color=color, width=2), hovertemplate="<b>%{y:$,.0f}</b>"))
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        fig.update_xaxes(tickformat="%b %Y")
        st.plotly_chart(style(fig, legend=True), width="stretch", config={"displayModeBar": False})
    with b:
        panel("Gross margin % by category and channel")
        cc = sv.groupby(["Category", "Channel"])[["Revenue", "GrossMargin"]].sum().reset_index()
        cc["GM"] = cc.GrossMargin / cc.Revenue
        order = ["Components", "Bikes", "Clothing", "Accessories"]
        fig = go.Figure()
        for name, color in [("Reseller", ORANGE), ("Internet", BLUE)]:
            dd = cc[cc.Channel == name].set_index("Category").reindex(order).dropna().reset_index()
            fig.add_trace(go.Bar(y=dd.Category, x=dd.GM, name=name, orientation="h",
                                 marker=dict(color=color, cornerradius=3),
                                 text=[f"{v:.1%}" for v in dd.GM], textposition="outside",
                                 textfont=dict(color=TEXT), cliponaxis=False,
                                 customdata=dd.Revenue,
                                 hovertemplate=name + " · %{y}<br><b>%{x:.1%}</b> margin on %{customdata:$,.0f}<extra></extra>"))
        fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.1)
        fig.update_xaxes(tickformat=".0%", range=[-0.08, 0.8], showgrid=True, gridcolor=BORDER)
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(style(fig, legend=True).update_layout(hovermode="closest"), width="stretch",
                        config={"displayModeBar": False})

    panel("Revenue and gross margin by category and channel")
    t = sv.groupby(["Category", "Channel"])[["Revenue", "GrossMargin"]].sum().unstack("Channel").fillna(0)
    body = ""
    tot = {k: 0.0 for k in ["ir", "ig", "rr", "rg"]}
    for cat in t.sort_values(("Revenue", "Reseller"), ascending=False).index:
        ir, ig = t.loc[cat, ("Revenue", "Internet")], t.loc[cat, ("GrossMargin", "Internet")]
        rr, rg = t.loc[cat, ("Revenue", "Reseller")], t.loc[cat, ("GrossMargin", "Reseller")]
        for k, v in zip(tot, [ir, ig, rr, rg]):
            tot[k] += v
        body += (f"<tr><td>{cat}</td><td>{acct(ir) if ir else '–'}</td><td>{pct(ig, ir):.1%}</td>"
                 if ir else f"<tr><td>{cat}</td><td>–</td><td>–</td>")
        body += (f'<td>{acct(rr)}</td><td class="{"neg" if rg < 0 else ""}">{pct(rg, rr):.1%}</td>'
                 f"<td>{acct(ir + rr)}</td><td>{pct(ig + rg, ir + rr):.1%}</td></tr>")
    body += (f'<tr class="total"><td>Total</td><td>{acct(tot["ir"])}</td><td>{pct(tot["ig"], tot["ir"]):.1%}</td>'
             f'<td>{acct(tot["rr"])}</td><td>{pct(tot["rg"], tot["rr"]):.1%}</td>'
             f'<td>{acct(tot["ir"] + tot["rr"])}</td><td>{pct(tot["ig"] + tot["rg"], tot["ir"] + tot["rr"]):.1%}</td></tr>')
    st.markdown('<table class="fin"><tr><th>Category</th><th>Internet revenue</th><th>Internet GM %</th>'
                '<th>Reseller revenue</th><th>Reseller GM %</th><th>Total revenue</th><th>Total GM %</th></tr>'
                f'{body}</table>', unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="insight"><b>Where margin leaks:</b> the reseller channel brings in roughly 73% of revenue '
                'but earns well under 1% gross margin, because bikes sold through resellers go out below cost. '
                'Online sales of the same products earn about 41%.</div>', unsafe_allow_html=True)

# ======================================================== 4. ABOUT ===
with tab4:
    st.markdown(f"""
**Business question.** How is the business performing on profit, how did it do against budget, and which
channels and products drive margin?

**Data.** Microsoft's *AdventureWorksDW2022* sample data warehouse (a fictional bicycle manufacturer).
The general ledger (`FactFinance`: Actual and Budget by account, department and organisation) feeds the P&L
and budget pages; the internet and reseller sales facts feed the sales page.

**Pipeline.**
1. Restored the warehouse into SQL Server Express and profiled it in T-SQL.
2. Built a reporting layer of four views (`rpt` schema): mapped 35 ledger accounts to eight P&L lines, converted
   three local currencies (CAD, EUR, AUD) to USD using daily average rates, and lined up actuals against budget like for like.
3. Modelled the views in Power BI (star schema around a date table, 21 DAX measures) and rebuilt the same
   numbers here in Python with Streamlit and Plotly.

**Caveats.** The budget covers one year (Dec 2010 – Nov 2011) and there's no forecast data. The ledger and the
sales tables are separate datasets in AdventureWorks and don't reconcile to each other, so they're shown on
separate pages. 2010 holds a single month and is left out of the yearly views.

Built by **Zishan Rasheed** · [Portfolio](https://learningstudent2021.github.io/MY-PORTFOLIO-26/)
""")

st.markdown('<div class="footer">Source: Microsoft AdventureWorksDW2022 sample database (fictional data). '
            'Figures in USD.</div>', unsafe_allow_html=True)
