# Finance Performance Dashboard

**P&L, budget-vs-actual and margin analysis on a SQL Server data warehouse — built in T-SQL, Power BI (DAX) and Python (Streamlit).**

🔗 **Live dashboard:** [finance-performance-dashboard.streamlit.app](https://finance-performance-dashboard.streamlit.app) · 💼 **Case study:** [learningstudent2021.github.io/cv/finance-dashboard.html](https://learningstudent2021.github.io/cv/finance-dashboard.html)

![Executive P&L page](screenshots/streamlit_01_executive_pnl.png)

---

## The business question

A finance team wants one place to answer three questions:

1. **How is profit trending?** Net sales, gross margin, operating profit and net income by year.
2. **Did we hit budget, and why not?** Actual vs budget by P&L line and by department.
3. **Where is margin made and lost?** Gross margin by sales channel and product category.

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Profit is growing.** Net income rose from $4.9M (2011) to $6.1M (2012, +25%) and $7.4M (2013, +20%) on a steady ~69% gross margin. | Executive P&L |
| 2 | **Operating profit missed budget by $1.9M (−25.7%)** in the budget year (Dec 2010 – Nov 2011). Gross sales came in $2.25M (−9.7%) under budget and labour ran $0.45M over; lower volumes saved $0.83M on cost of sales. | Budget vs Actual |
| 3 | **Research & Development accounts for $1.5M of the $1.9M shortfall.** | Budget vs Actual – department table |
| 4 | **The reseller channel is ~73% of revenue but earns a 0.6% gross margin**, against 41.1% online. Bikes sold through resellers go out below cost (−1.5% on $65.8M of revenue). | Sales & Margin |

## What I built

```
SQL Server (AdventureWorksDW2022)
   │  T-SQL profiling → reporting views (rpt schema)
   ▼
rpt.vw_FinanceFact · vw_PnL_Monthly · vw_BudgetVsActual · vw_Sales
   │                                   │
   ▼                                   ▼
Power BI Desktop                   CSV extracts → Streamlit + Plotly
(star schema, 21 DAX measures,     (live web dashboard, free hosting
 custom dark theme, 3 pages)        on Streamlit Community Cloud)
```

**1. Data profiling (T-SQL).** Profiled scenarios, account types, departments, sales coverage and currencies
before modelling anything ([`sql/01_data_profiling.sql`](sql/01_data_profiling.sql)). This surfaced the issues
that shaped the design:
- budget only exists for 12 months, and there's no forecast data
- the ledger holds balance-sheet and statistical accounts alongside the P&L
- nine organisations report in four currencies (USD, CAD, EUR, AUD)

**2. Reporting layer (T-SQL views).** [`sql/02_create_reporting_views.sql`](sql/02_create_reporting_views.sql)
- maps 35 ledger accounts onto eight P&L lines (gross sales → net income)
- converts local currencies to USD with the daily average rate. Profiling showed rates are stored as *USD per
  unit of local currency* (GBP ≈ 1.54), so amounts are multiplied, not divided
- applies one sign convention (income +, costs −) so that *actual − budget > 0* always means favourable
- compares actual with budget only for the periods, organisations and accounts that have a budget
- ends with validation queries: no unmapped accounts, no missing exchange rates

**3. Power BI model and report.** Star schema with a DAX date table at the centre and single-direction
relationships to three fact views. 21 measures, including:

```DAX
Gross Margin %   = DIVIDE ( [Gross Profit], [Net Sales] )
Net Income YoY % = DIVIDE ( [Net Income] - [Net Income PY], [Net Income PY] )
Variance %       = DIVIDE ( [Variance], ABS ( [BvA Budget] ) )
```

Full list: [`powerbi/measures.dax`](powerbi/measures.dax). Custom theme:
[`powerbi/canary-wharf-dark-theme.json`](powerbi/canary-wharf-dark-theme.json).

**4. Streamlit web dashboard.** The same numbers rebuilt in Python for a public, always-on link
([`app/app.py`](app/app.py)). Extracts are rebuilt reproducibly with DuckDB from Microsoft's source files
([`scripts/build_extracts.py`](scripts/build_extracts.py)) and match the SQL Server views to the cent.

## Data model

```mermaid
erDiagram
    DATE ||--o{ FINANCE_FACT : "PeriodDate"
    DATE ||--o{ BUDGET_VS_ACTUAL : "PeriodDate"
    DATE ||--o{ SALES : "OrderDate"
    DATE {
        date Date
        int Year
        int MonthNo
        string YearMonth
    }
    FINANCE_FACT {
        string Scenario
        string Organization
        string Department
        string PnLSection
        float SignedUSD
    }
    BUDGET_VS_ACTUAL {
        string Department
        string PnLSection
        float ActualUSD
        float BudgetUSD
        float VarianceUSD
    }
    SALES {
        string Channel
        string Category
        string Country
        float Revenue
        float GrossMargin
    }
```

## Screenshots

| Power BI | Streamlit |
|---|---|
| ![](screenshots/powerbi_01_executive_pnl.jpg) | ![](screenshots/streamlit_01_executive_pnl.png) |
| ![](screenshots/powerbi_02_budget_vs_actual.jpg) | ![](screenshots/streamlit_02_budget_vs_actual.png) |
| ![](screenshots/powerbi_03_sales_margin.jpg) | ![](screenshots/streamlit_03_sales_margin.png) |

## Repository structure

```
├── app/app.py                     Streamlit dashboard
├── data/                          CSV extracts used by the app
├── powerbi/                       .pbix report, DAX measures, theme
├── scripts/build_extracts.py      rebuilds data/ from Microsoft's source files
├── sql/                           profiling + reporting views (T-SQL)
├── screenshots/
├── .streamlit/config.toml         dark theme for the web app
└── requirements.txt
```

## Run it locally

```bash
pip install -r requirements.txt
streamlit run app/app.py
```

To rebuild the extracts: download `AdventureWorksDW-data-warehouse-install-script.zip` from Microsoft's
[sql-server-samples releases](https://github.com/microsoft/sql-server-samples/releases/tag/adventureworks),
unzip it, then run `python scripts/build_extracts.py <unzipped folder>`.

## Caveats

- AdventureWorks is fictional sample data from Microsoft.
- The budget covers one year (Dec 2010 – Nov 2011). There's no forecast scenario.
- The finance ledger and the sales tables are separate datasets in AdventureWorks and don't reconcile, so they're
  analysed on separate pages.
- 2010 holds a single month and is excluded from yearly views.

## Tools

SQL Server Express · SSMS · T-SQL · Power BI Desktop · DAX · Python · pandas · DuckDB · Plotly · Streamlit

---

**Zishan Rasheed** · [Portfolio](https://learningstudent2021.github.io/cv/)
