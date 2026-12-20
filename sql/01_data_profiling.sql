/* =====================================================================
   Finance Performance Dashboard - 01 Data profiling
   Database: AdventureWorksDW2022 (Microsoft sample data warehouse)
   Purpose : Understand scenarios, accounts, departments, sales coverage
             and currency handling before building reporting views.
   ===================================================================== */
USE AdventureWorksDW2022;
GO

-- 1. Scenarios: Actual / Budget / Forecast coverage
SELECT s.ScenarioName,
       COUNT(*)                     AS RowCnt,
       MIN(d.FullDateAlternateKey)  AS FirstDate,
       MAX(d.FullDateAlternateKey)  AS LastDate,
       SUM(f.Amount)                AS TotalAmount
FROM dbo.FactFinance f
JOIN dbo.DimScenario s ON s.ScenarioKey = f.ScenarioKey
JOIN dbo.DimDate d     ON d.DateKey     = f.DateKey
GROUP BY s.ScenarioName;

-- 2. Account types used in the finance data (Actuals only)
SELECT a.AccountType,
       COUNT(DISTINCT a.AccountKey) AS Accounts,
       SUM(f.Amount)                AS ActualAmount
FROM dbo.FactFinance f
JOIN dbo.DimAccount a  ON a.AccountKey  = f.AccountKey
JOIN dbo.DimScenario s ON s.ScenarioKey = f.ScenarioKey
WHERE s.ScenarioName = 'Actual'
GROUP BY a.AccountType
ORDER BY ActualAmount DESC;

-- 3. Every account that has data, with its parent line
SELECT a.AccountKey,
       a.AccountDescription,
       p.AccountDescription AS ParentAccount,
       a.AccountType,
       a.Operator,
       SUM(CASE WHEN s.ScenarioName = 'Actual' THEN f.Amount END) AS Actual,
       SUM(CASE WHEN s.ScenarioName = 'Budget' THEN f.Amount END) AS Budget
FROM dbo.FactFinance f
JOIN dbo.DimAccount a      ON a.AccountKey  = f.AccountKey
LEFT JOIN dbo.DimAccount p ON p.AccountKey  = a.ParentAccountKey
JOIN dbo.DimScenario s     ON s.ScenarioKey = f.ScenarioKey
GROUP BY a.AccountKey, a.AccountDescription, p.AccountDescription, a.AccountType, a.Operator
ORDER BY a.AccountType, a.AccountKey;

-- 4. Departments
SELECT dg.DepartmentGroupName, COUNT(*) AS RowCnt
FROM dbo.FactFinance f
JOIN dbo.DimDepartmentGroup dg ON dg.DepartmentGroupKey = f.DepartmentGroupKey
GROUP BY dg.DepartmentGroupName;

-- 5. Sales tables: date range, revenue and cost
SELECT 'Internet' AS Channel, MIN(OrderDate) AS FirstOrder, MAX(OrderDate) AS LastOrder,
       SUM(SalesAmount) AS Revenue, SUM(TotalProductCost) AS Cost
FROM dbo.FactInternetSales
UNION ALL
SELECT 'Reseller', MIN(OrderDate), MAX(OrderDate),
       SUM(SalesAmount), SUM(TotalProductCost)
FROM dbo.FactResellerSales;

-- 6. Currency check: which organisations / currencies hold finance data
SELECT o.OrganizationName,
       c.CurrencyAlternateKey       AS Currency,
       COUNT(*)                     AS RowCnt,
       SUM(CASE WHEN f.AccountKey = 101 AND s.ScenarioName = 'Actual'
                THEN f.Amount END)  AS TradeSalesLocal
FROM dbo.FactFinance f
JOIN dbo.DimOrganization o ON o.OrganizationKey = f.OrganizationKey
JOIN dbo.DimCurrency c     ON c.CurrencyKey     = o.CurrencyKey
JOIN dbo.DimScenario s     ON s.ScenarioKey     = f.ScenarioKey
GROUP BY o.OrganizationName, c.CurrencyAlternateKey
ORDER BY Currency, o.OrganizationName;

-- 7. Exchange-rate direction check (2011 averages)
--    If GBP/EUR are below 1, rates are "currency units per 1 USD".
SELECT c.CurrencyAlternateKey AS Currency,
       AVG(r.AverageRate)     AS AvgRate2011,
       MIN(r.DateKey)         AS FirstRateDate,
       MAX(r.DateKey)         AS LastRateDate
FROM dbo.FactCurrencyRate r
JOIN dbo.DimCurrency c ON c.CurrencyKey = r.CurrencyKey
WHERE c.CurrencyAlternateKey IN ('GBP','EUR','CAD','AUD')
  AND r.DateKey BETWEEN 20110101 AND 20111231
GROUP BY c.CurrencyAlternateKey;
