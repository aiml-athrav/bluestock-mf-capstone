-- Bluestock Mutual Fund Analytics - 10 Analytical SQL Queries

-- 1. Top 5 funds by AUM
SELECT
    f.scheme_name,
    f.fund_house,
    f.category,
    f.plan,
    p.aum_crore
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- 2. Average NAV per month (across all funds)
SELECT
    d.year,
    d.month,
    d.month_name,
    f.scheme_name,
    ROUND(AVG(n.nav), 4) AS avg_nav
FROM fact_nav n
JOIN dim_date d ON n.date = d.date_id
JOIN dim_fund f ON n.amfi_code = f.amfi_code
GROUP BY d.year, d.month, d.month_name, f.scheme_name
ORDER BY d.year DESC, d.month DESC, avg_nav DESC
LIMIT 20;

-- 3. SIP YoY growth (from industry monthly SIP inflows)
SELECT
    SUBSTR(month, 1, 4) AS year,
    ROUND(SUM(sip_inflow_crore), 2) AS total_sip_inflow_crore,
    ROUND(AVG(yoy_growth_pct), 2) AS avg_yoy_growth_pct
FROM fact_monthly_sip_inflows
GROUP BY SUBSTR(month, 1, 4)
ORDER BY year;

-- 4. Transactions by state
SELECT
    state,
    COUNT(*) AS total_transactions,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_amount_crore,
    ROUND(AVG(amount_inr), 2) AS avg_txn_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_crore DESC;

-- 5. Funds with expense_ratio < 1%
SELECT
    f.scheme_name,
    f.fund_house,
    f.plan,
    p.expense_ratio_pct,
    p.return_3yr_pct,
    p.sharpe_ratio
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
WHERE p.expense_ratio_pct < 1.0
ORDER BY p.expense_ratio_pct ASC;

-- 6. Net Inflows (SIP + Lumpsum - Redemption) by Fund Category
SELECT
    f.category,
    f.sub_category,
    ROUND(SUM(CASE WHEN t.transaction_type IN ('SIP', 'Lumpsum') THEN t.amount_inr ELSE -t.amount_inr END) / 10000000.0, 2) AS net_inflow_crore
FROM fact_transactions t
JOIN dim_fund f ON t.amfi_code = f.amfi_code
GROUP BY f.category, f.sub_category
ORDER BY net_inflow_crore DESC;

-- 7. Top 5 Fund Houses by Latest Total AUM & Market Share (%)
WITH latest_aum AS (
    SELECT fund_house, aum_crore, num_schemes
    FROM fact_aum
    WHERE date = (SELECT MAX(date) FROM fact_aum)
)
SELECT
    fund_house,
    aum_crore,
    num_schemes,
    ROUND(aum_crore * 100.0 / (SELECT SUM(aum_crore) FROM latest_aum), 2) AS market_share_pct
FROM latest_aum
ORDER BY aum_crore DESC
LIMIT 5;

-- 8. T30 vs B30 City Tier Investor Activity
SELECT
    city_tier,
    COUNT(DISTINCT investor_id) AS unique_investors,
    COUNT(*) AS txn_count,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_volume_crore
FROM fact_transactions
GROUP BY city_tier
ORDER BY total_volume_crore DESC;

-- 9. Top 10 Equity Sectors by Portfolio Allocation Weight
SELECT
    sector,
    COUNT(DISTINCT stock_symbol) AS unique_stocks,
    ROUND(AVG(weight_pct), 2) AS avg_weight_pct,
    ROUND(SUM(market_value_cr), 2) AS total_market_value_cr
FROM fact_portfolio_holdings
GROUP BY sector
ORDER BY total_market_value_cr DESC
LIMIT 10;

-- 10. Direct vs Regular Plan Performance Comparison
SELECT
    plan,
    COUNT(*) AS num_schemes,
    ROUND(AVG(expense_ratio_pct), 2) AS avg_expense_ratio_pct,
    ROUND(AVG(return_1yr_pct), 2) AS avg_1yr_return_pct,
    ROUND(AVG(return_3yr_pct), 2) AS avg_3yr_return_pct,
    ROUND(AVG(alpha), 2) AS avg_alpha
FROM fact_performance
WHERE is_anomaly = 0
GROUP BY plan;
