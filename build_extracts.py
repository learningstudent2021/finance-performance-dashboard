"""
Build the dashboard's data extracts from Microsoft's AdventureWorksDW source files.

The logic mirrors sql/02_create_reporting_views.sql (the [rpt] views in SQL Server),
re-expressed in DuckDB so the extracts can be rebuilt without a SQL Server instance.

Source: AdventureWorksDW-data-warehouse-install-script.zip from
https://github.com/microsoft/sql-server-samples/releases/tag/adventureworks

Usage:
    python scripts/build_extracts.py <folder with the unzipped .csv files and instawdbdw.sql>

Writes to data/:
    pnl_monthly.csv        monthly P&L by section and scenario
    budget_vs_actual.csv   budget vs actual, budgeted periods/organisations/accounts only
    sales_monthly.csv      internet + reseller sales by month, product and territory
"""
import re
import sys
from pathlib import Path

import duckdb

TABLES = [
    "FactFinance", "DimDate", "DimScenario", "DimOrganization", "DimCurrency",
    "DimDepartmentGroup", "DimAccount", "FactCurrencyRate",
    "FactInternetSales", "FactResellerSales", "DimProduct",
    "DimProductSubcategory", "DimProductCategory", "DimSalesTerritory",
]


def column_names(ddl: str, table: str) -> list[str]:
    """Read a table's column names from the CREATE TABLE statement in instawdbdw.sql."""
    m = re.search(rf"CREATE TABLE \[dbo\]\.\[{table}\]\((.*?)\)\s*ON \[PRIMARY\]", ddl, re.S)
    if not m:
        raise ValueError(f"No CREATE TABLE found for {table}")
    cols = re.findall(r"^\s*\[(\w+)\]\s+\[", m.group(1), re.M)
    return cols


def main(src: Path, out: Path) -> None:
    ddl = (src / "instawdbdw.sql").read_text(encoding="utf-8", errors="ignore")
    con = duckdb.connect()

    for t in TABLES:
        cols = column_names(ddl, t)
        col_spec = ", ".join(f"'{c}': 'VARCHAR'" for c in cols)
        con.execute(f"""
            CREATE TABLE {t} AS
            SELECT * FROM read_csv('{(src / (t + '.csv')).as_posix()}',
                delim='|', header=false, quote='', escape='',
                columns={{{col_spec}}}, nullstr='', encoding='utf-8',
                max_line_size=50000000, ignore_errors=false)
        """)

    # ---- 1. Clean P&L fact (mirrors rpt.vw_FinanceFact) ---------------------
    con.execute("""
    CREATE TABLE finance_fact AS
    WITH f AS (
        SELECT CAST(DateKey AS INT) AS DateKey, CAST(OrganizationKey AS INT) AS OrganizationKey,
               CAST(DepartmentGroupKey AS INT) AS DepartmentGroupKey,
               CAST(ScenarioKey AS INT) AS ScenarioKey, CAST(AccountKey AS INT) AS AccountKey,
               CAST(Amount AS DOUBLE) AS Amount
        FROM FactFinance
    ),
    fx AS (
        SELECT CAST(CurrencyKey AS INT) AS CurrencyKey, CAST(DateKey AS INT) AS DateKey,
               CAST(AverageRate AS DOUBLE) AS AverageRate
        FROM FactCurrencyRate
    ),
    base AS (
        SELECT
            CAST(d.FullDateAlternateKey AS DATE)        AS PeriodDate,
            CAST(d.CalendarYear AS INT)                 AS CalendarYear,
            CAST(d.MonthNumberOfYear AS INT)            AS MonthNo,
            s.ScenarioName                              AS Scenario,
            o.OrganizationName                          AS Organization,
            c.CurrencyAlternateKey                      AS Currency,
            dg.DepartmentGroupName                      AS Department,
            f.AccountKey,
            a.AccountDescription                        AS Account,
            p.AccountDescription                        AS ParentAccount,
            a.AccountType,
            CASE
                WHEN f.AccountKey IN (52, 101)                            THEN 'Gross Sales'
                WHEN f.AccountKey IN (53, 54)                             THEN 'Returns & Discounts'
                WHEN f.AccountKey IN (56, 57)                             THEN 'Cost of Sales'
                WHEN f.AccountKey IN (60, 61, 62)                         THEN 'Labour'
                WHEN f.AccountKey IN (63,65,66,67,68,69,71,72,73,74,76,77,78,87) THEN 'Operating Expenses'
                WHEN f.AccountKey BETWEEN 80 AND 85                       THEN 'Depreciation & Amortisation'
                WHEN f.AccountKey IN (89, 90, 91, 92, 93)                 THEN 'Other Income & Expense'
                WHEN f.AccountKey = 94                                    THEN 'Taxes'
                ELSE 'Unmapped'
            END AS PnLSection,
            CASE
                WHEN f.AccountKey IN (52, 101)                            THEN 1
                WHEN f.AccountKey IN (53, 54)                             THEN 2
                WHEN f.AccountKey IN (56, 57)                             THEN 3
                WHEN f.AccountKey IN (60, 61, 62)                         THEN 4
                WHEN f.AccountKey IN (63,65,66,67,68,69,71,72,73,74,76,77,78,87) THEN 5
                WHEN f.AccountKey BETWEEN 80 AND 85                       THEN 6
                WHEN f.AccountKey IN (89, 90, 91, 92, 93)                 THEN 7
                WHEN f.AccountKey = 94                                    THEN 8
                ELSE 99
            END AS PnLOrder,
            f.Amount AS AmountLocal,
            -- AverageRate is USD per 1 unit of local currency -> multiply
            CASE WHEN c.CurrencyAlternateKey = 'USD' THEN f.Amount
                 ELSE f.Amount * fx.AverageRate END AS AmountUSD
        FROM f
        JOIN DimDate d             ON CAST(d.DateKey AS INT) = f.DateKey
        JOIN DimScenario s         ON CAST(s.ScenarioKey AS INT) = f.ScenarioKey
        JOIN DimOrganization o     ON CAST(o.OrganizationKey AS INT) = f.OrganizationKey
        JOIN DimCurrency c         ON c.CurrencyKey = o.CurrencyKey
        JOIN DimDepartmentGroup dg ON CAST(dg.DepartmentGroupKey AS INT) = f.DepartmentGroupKey
        JOIN DimAccount a          ON CAST(a.AccountKey AS INT) = f.AccountKey
        LEFT JOIN DimAccount p     ON p.AccountKey = a.ParentAccountKey
        ASOF LEFT JOIN fx          ON fx.CurrencyKey = CAST(o.CurrencyKey AS INT)
                                  AND fx.DateKey <= f.DateKey
        WHERE a.AccountType IN ('Revenue', 'Expenditures')
    )
    SELECT *, CASE WHEN AccountType = 'Revenue' THEN AmountUSD ELSE -AmountUSD END AS SignedUSD
    FROM base
    """)

    # ---- 2. Monthly P&L (mirrors rpt.vw_PnL_Monthly) -------------------------
    con.execute("""
    CREATE TABLE pnl_monthly AS
    SELECT PeriodDate, CalendarYear, MonthNo, Scenario, PnLOrder, PnLSection,
           SUM(SignedUSD) AS AmountUSD
    FROM finance_fact
    GROUP BY ALL
    """)

    # ---- 3. Budget vs actual (mirrors rpt.vw_BudgetVsActual) -----------------
    con.execute("""
    CREATE TABLE budget_vs_actual AS
    WITH budgeted AS (
        SELECT DISTINCT PeriodDate, Organization, AccountKey
        FROM finance_fact WHERE Scenario = 'Budget'
    ),
    agg AS (
        SELECT f.PeriodDate, f.CalendarYear, f.MonthNo, f.Organization, f.Department,
               f.PnLOrder, f.PnLSection, f.ParentAccount, f.Account,
               SUM(CASE WHEN f.Scenario = 'Actual' THEN f.SignedUSD ELSE 0 END) AS ActualUSD,
               SUM(CASE WHEN f.Scenario = 'Budget' THEN f.SignedUSD ELSE 0 END) AS BudgetUSD
        FROM finance_fact f
        JOIN budgeted b USING (PeriodDate, Organization, AccountKey)
        GROUP BY ALL
    )
    SELECT *, ActualUSD - BudgetUSD AS VarianceUSD
    FROM agg
    """)

    # ---- 4. Sales, aggregated to month (from rpt.vw_Sales logic) -------------
    con.execute("""
    CREATE TABLE sales_monthly AS
    WITH s AS (
        SELECT 'Internet' AS Channel, OrderDateKey, ProductKey, SalesTerritoryKey,
               OrderQuantity, SalesAmount, TotalProductCost FROM FactInternetSales
        UNION ALL
        SELECT 'Reseller', OrderDateKey, ProductKey, SalesTerritoryKey,
               OrderQuantity, SalesAmount, TotalProductCost FROM FactResellerSales
    )
    SELECT
        s.Channel,
        CAST(date_trunc('month', CAST(d.FullDateAlternateKey AS DATE)) AS DATE) AS Month,
        CAST(d.CalendarYear AS INT)                             AS CalendarYear,
        COALESCE(pc.EnglishProductCategoryName, 'Unknown')      AS Category,
        COALESCE(psc.EnglishProductSubcategoryName, 'Unknown')  AS Subcategory,
        st.SalesTerritoryGroup                                  AS TerritoryGroup,
        st.SalesTerritoryCountry                                AS Country,
        SUM(CAST(s.OrderQuantity AS INT))                       AS Quantity,
        SUM(CAST(s.SalesAmount AS DOUBLE))                      AS Revenue,
        SUM(CAST(s.TotalProductCost AS DOUBLE))                 AS Cost,
        SUM(CAST(s.SalesAmount AS DOUBLE)) - SUM(CAST(s.TotalProductCost AS DOUBLE)) AS GrossMargin
    FROM s
    JOIN DimDate d                      ON d.DateKey = s.OrderDateKey
    JOIN DimProduct p                   ON p.ProductKey = s.ProductKey
    LEFT JOIN DimProductSubcategory psc ON psc.ProductSubcategoryKey = p.ProductSubcategoryKey
    LEFT JOIN DimProductCategory pc     ON pc.ProductCategoryKey = psc.ProductCategoryKey
    JOIN DimSalesTerritory st           ON st.SalesTerritoryKey = s.SalesTerritoryKey
    GROUP BY ALL
    """)

    out.mkdir(parents=True, exist_ok=True)
    for t in ["pnl_monthly", "budget_vs_actual", "sales_monthly"]:
        con.execute(f"COPY (SELECT * FROM {t} ORDER BY ALL) TO '{(out / (t + '.csv')).as_posix()}' (HEADER, DELIMITER ',')")
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"{t:18s} {n:>7,} rows")

    # ---- Validation: same checks as the end of 02_create_reporting_views.sql
    print("\nUnmapped rows:", con.execute("SELECT COUNT(*) FROM finance_fact WHERE PnLSection='Unmapped'").fetchone()[0])
    print("Rows without a rate:", con.execute("SELECT COUNT(*) FROM finance_fact WHERE AmountUSD IS NULL").fetchone()[0])
    print("\nNet income by year (Actual):")
    print(con.execute("SELECT CalendarYear, ROUND(SUM(AmountUSD),2) FROM pnl_monthly WHERE Scenario='Actual' GROUP BY 1 ORDER BY 1").df().to_string(index=False))
    print("\nBudget vs actual by section:")
    print(con.execute("SELECT PnLOrder, PnLSection, ROUND(SUM(ActualUSD),2) a, ROUND(SUM(BudgetUSD),2) b, ROUND(SUM(VarianceUSD),2) v FROM budget_vs_actual GROUP BY 1,2 ORDER BY 1").df().to_string(index=False))
    print("\nSales by channel:")
    print(con.execute("SELECT Channel, ROUND(SUM(Revenue),2) rev, ROUND(SUM(GrossMargin)/SUM(Revenue),4) gm FROM sales_monthly GROUP BY 1").df().to_string(index=False))


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("source")
    main(src, Path(__file__).resolve().parents[1] / "data")
