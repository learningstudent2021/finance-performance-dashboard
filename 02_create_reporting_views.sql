/* =====================================================================
   Finance Performance Dashboard - 02 Reporting views
   Database: AdventureWorksDW2022
   Creates schema [rpt] with four views:
     rpt.vw_FinanceFact     - clean P&L fact: one row per finance entry,
                              mapped to P&L sections, converted to USD
     rpt.vw_PnL_Monthly     - monthly P&L by section and scenario
     rpt.vw_BudgetVsActual  - budget vs actual for the budgeted window
     rpt.vw_Sales           - internet + reseller sales with product,
                              territory, cost and margin
   Sign convention: SignedUSD is + for income, - for costs, so summing
   it gives profit, and (Actual - Budget) > 0 is always favourable.
   ===================================================================== */
USE AdventureWorksDW2022;
GO

IF SCHEMA_ID('rpt') IS NULL EXEC('CREATE SCHEMA rpt');
GO

/* ---------------------------------------------------------------------
   1. Clean P&L fact
   --------------------------------------------------------------------- */
CREATE OR ALTER VIEW rpt.vw_FinanceFact AS
WITH base AS (
    SELECT
        d.FullDateAlternateKey              AS PeriodDate,
        d.CalendarYear,
        d.MonthNumberOfYear                 AS MonthNo,
        LEFT(d.EnglishMonthName, 3)         AS MonthName,
        s.ScenarioName                      AS Scenario,
        o.OrganizationName                  AS Organization,
        c.CurrencyAlternateKey              AS Currency,
        dg.DepartmentGroupName              AS Department,
        a.AccountKey,
        a.AccountDescription                AS Account,
        p.AccountDescription                AS ParentAccount,
        a.AccountType,
        CASE
            WHEN a.AccountKey IN (52, 101)                  THEN 'Gross Sales'
            WHEN a.AccountKey IN (53, 54)                   THEN 'Returns & Discounts'
            WHEN a.AccountKey IN (56, 57)                   THEN 'Cost of Sales'
            WHEN a.AccountKey IN (60, 61, 62)               THEN 'Labour'
            WHEN a.AccountKey IN (63, 65, 66, 67, 68, 69, 71, 72,
                                  73, 74, 76, 77, 78, 87)   THEN 'Operating Expenses'
            WHEN a.AccountKey BETWEEN 80 AND 85             THEN 'Depreciation & Amortisation'
            WHEN a.AccountKey IN (89, 90, 91, 92, 93)       THEN 'Other Income & Expense'
            WHEN a.AccountKey = 94                          THEN 'Taxes'
            ELSE 'Unmapped'
        END                                 AS PnLSection,
        CASE
            WHEN a.AccountKey IN (52, 101)                  THEN 1
            WHEN a.AccountKey IN (53, 54)                   THEN 2
            WHEN a.AccountKey IN (56, 57)                   THEN 3
            WHEN a.AccountKey IN (60, 61, 62)               THEN 4
            WHEN a.AccountKey IN (63, 65, 66, 67, 68, 69, 71, 72,
                                  73, 74, 76, 77, 78, 87)   THEN 5
            WHEN a.AccountKey BETWEEN 80 AND 85             THEN 6
            WHEN a.AccountKey IN (89, 90, 91, 92, 93)       THEN 7
            WHEN a.AccountKey = 94                          THEN 8
            ELSE 99
        END                                 AS PnLOrder,
        f.Amount                            AS AmountLocal,
        -- Currency conversion. FactCurrencyRate.AverageRate is stored as
        -- "USD per 1 unit of local currency" (profiling query 7: GBP ~1.54,
        -- AUD ~0.59), so local amounts are MULTIPLIED by the rate.
        CASE
            WHEN c.CurrencyAlternateKey = 'USD' THEN f.Amount
            ELSE f.Amount * fx.AverageRate
        END                                 AS AmountUSD
    FROM dbo.FactFinance f
    JOIN dbo.DimDate d             ON d.DateKey            = f.DateKey
    JOIN dbo.DimScenario s         ON s.ScenarioKey        = f.ScenarioKey
    JOIN dbo.DimOrganization o     ON o.OrganizationKey    = f.OrganizationKey
    JOIN dbo.DimCurrency c         ON c.CurrencyKey        = o.CurrencyKey
    JOIN dbo.DimDepartmentGroup dg ON dg.DepartmentGroupKey = f.DepartmentGroupKey
    JOIN dbo.DimAccount a          ON a.AccountKey         = f.AccountKey
    LEFT JOIN dbo.DimAccount p     ON p.AccountKey         = a.ParentAccountKey
    OUTER APPLY (
        SELECT TOP (1) r.AverageRate
        FROM dbo.FactCurrencyRate r
        WHERE r.CurrencyKey = o.CurrencyKey
          AND r.DateKey    <= f.DateKey
        ORDER BY r.DateKey DESC
    ) fx
    WHERE a.AccountType IN ('Revenue', 'Expenditures')   -- P&L accounts only
)
SELECT
    base.*,
    CASE WHEN AccountType = 'Revenue' THEN AmountUSD ELSE -AmountUSD END AS SignedUSD
FROM base;
GO

/* ---------------------------------------------------------------------
   2. Monthly P&L by section (all organisations and departments)
   --------------------------------------------------------------------- */
CREATE OR ALTER VIEW rpt.vw_PnL_Monthly AS
SELECT
    PeriodDate,
    CalendarYear,
    MonthNo,
    MonthName,
    Scenario,
    PnLOrder,
    PnLSection,
    SUM(SignedUSD) AS AmountUSD
FROM rpt.vw_FinanceFact
GROUP BY PeriodDate, CalendarYear, MonthNo, MonthName, Scenario, PnLOrder, PnLSection;
GO

/* ---------------------------------------------------------------------
   3. Budget vs Actual
      Limited to periods, organisations and accounts that have a budget,
      so actuals are compared like-for-like.
   --------------------------------------------------------------------- */
CREATE OR ALTER VIEW rpt.vw_BudgetVsActual AS
WITH budgeted AS (
    SELECT DISTINCT PeriodDate, Organization, AccountKey
    FROM rpt.vw_FinanceFact
    WHERE Scenario = 'Budget'
),
agg AS (
    SELECT
        f.PeriodDate,
        f.CalendarYear,
        f.MonthNo,
        f.MonthName,
        f.Organization,
        f.Department,
        f.PnLOrder,
        f.PnLSection,
        f.ParentAccount,
        f.Account,
        SUM(CASE WHEN f.Scenario = 'Actual' THEN f.SignedUSD ELSE 0 END) AS ActualUSD,
        SUM(CASE WHEN f.Scenario = 'Budget' THEN f.SignedUSD ELSE 0 END) AS BudgetUSD
    FROM rpt.vw_FinanceFact f
    JOIN budgeted b
      ON  b.PeriodDate   = f.PeriodDate
      AND b.Organization = f.Organization
      AND b.AccountKey   = f.AccountKey
    GROUP BY f.PeriodDate, f.CalendarYear, f.MonthNo, f.MonthName, f.Organization,
             f.Department, f.PnLOrder, f.PnLSection, f.ParentAccount, f.Account
)
SELECT
    agg.*,
    ActualUSD - BudgetUSD                                         AS VarianceUSD,
    (ActualUSD - BudgetUSD) / NULLIF(ABS(BudgetUSD), 0)           AS VariancePct
FROM agg;
GO

/* ---------------------------------------------------------------------
   4. Sales: internet + reseller, with product, territory and margin
   --------------------------------------------------------------------- */
CREATE OR ALTER VIEW rpt.vw_Sales AS
SELECT
    'Internet'                              AS Channel,
    CAST(f.OrderDate AS date)               AS OrderDate,
    d.CalendarYear,
    d.MonthNumberOfYear                     AS MonthNo,
    COALESCE(pc.EnglishProductCategoryName,    'Unknown') AS Category,
    COALESCE(psc.EnglishProductSubcategoryName,'Unknown') AS Subcategory,
    p.EnglishProductName                    AS Product,
    st.SalesTerritoryGroup                  AS TerritoryGroup,
    st.SalesTerritoryCountry                AS Country,
    st.SalesTerritoryRegion                 AS Region,
    f.OrderQuantity                         AS Quantity,
    f.SalesAmount                           AS Revenue,
    f.TotalProductCost                      AS Cost,
    f.SalesAmount - f.TotalProductCost      AS GrossMargin
FROM dbo.FactInternetSales f
JOIN dbo.DimDate d                        ON d.DateKey = f.OrderDateKey
JOIN dbo.DimProduct p                     ON p.ProductKey = f.ProductKey
LEFT JOIN dbo.DimProductSubcategory psc   ON psc.ProductSubcategoryKey = p.ProductSubcategoryKey
LEFT JOIN dbo.DimProductCategory pc       ON pc.ProductCategoryKey = psc.ProductCategoryKey
JOIN dbo.DimSalesTerritory st             ON st.SalesTerritoryKey = f.SalesTerritoryKey

UNION ALL

SELECT
    'Reseller',
    CAST(f.OrderDate AS date),
    d.CalendarYear,
    d.MonthNumberOfYear,
    COALESCE(pc.EnglishProductCategoryName,    'Unknown'),
    COALESCE(psc.EnglishProductSubcategoryName,'Unknown'),
    p.EnglishProductName,
    st.SalesTerritoryGroup,
    st.SalesTerritoryCountry,
    st.SalesTerritoryRegion,
    f.OrderQuantity,
    f.SalesAmount,
    f.TotalProductCost,
    f.SalesAmount - f.TotalProductCost
FROM dbo.FactResellerSales f
JOIN dbo.DimDate d                        ON d.DateKey = f.OrderDateKey
JOIN dbo.DimProduct p                     ON p.ProductKey = f.ProductKey
LEFT JOIN dbo.DimProductSubcategory psc   ON psc.ProductSubcategoryKey = p.ProductSubcategoryKey
LEFT JOIN dbo.DimProductCategory pc       ON pc.ProductCategoryKey = psc.ProductCategoryKey
JOIN dbo.DimSalesTerritory st             ON st.SalesTerritoryKey = f.SalesTerritoryKey;
GO

/* ---------------------------------------------------------------------
   Validation - run after creating the views
   --------------------------------------------------------------------- */
-- a) Every P&L account mapped? ('Unmapped' should not appear)
SELECT PnLOrder, PnLSection, COUNT(*) AS RowCnt,
       SUM(CASE WHEN Scenario = 'Actual' THEN SignedUSD END) AS ActualUSD
FROM rpt.vw_FinanceFact
GROUP BY PnLOrder, PnLSection
ORDER BY PnLOrder;

-- b) Any entries missing an exchange rate? (should be 0)
SELECT COUNT(*) AS RowsWithoutRate
FROM rpt.vw_FinanceFact
WHERE AmountUSD IS NULL;

-- c) Annual P&L, actuals
SELECT CalendarYear, SUM(AmountUSD) AS NetIncomeUSD
FROM rpt.vw_PnL_Monthly
WHERE Scenario = 'Actual'
GROUP BY CalendarYear
ORDER BY CalendarYear;

-- d) Budget vs actual totals by section
SELECT PnLOrder, PnLSection,
       SUM(ActualUSD) AS ActualUSD, SUM(BudgetUSD) AS BudgetUSD, SUM(VarianceUSD) AS VarianceUSD
FROM rpt.vw_BudgetVsActual
GROUP BY PnLOrder, PnLSection
ORDER BY PnLOrder;

-- e) Sales by channel
SELECT Channel, SUM(Revenue) AS Revenue, SUM(GrossMargin) AS GrossMargin,
       SUM(GrossMargin) / SUM(Revenue) AS GrossMarginPct
FROM rpt.vw_Sales
GROUP BY Channel;
