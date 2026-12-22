# Data Dictionary — Bluestock Mutual Fund Analytics

## 1. Dimension Tables

### `dim_fund` (Source: `data/processed/01_fund_master.csv`)
| Column | Data Type | Key / Constraint | Business Definition |
| :--- | :--- | :--- | :--- |
| `amfi_code` | INTEGER | Primary Key | Unique AMFI scheme code identifying each mutual fund scheme |
| `fund_house` | TEXT | NOT NULL | Asset Management Company (AMC) managing the scheme |
| `scheme_name` | TEXT | NOT NULL | Full official name of the mutual fund scheme |
| `category` | TEXT | — | Broad asset class (e.g., Equity, Debt, Hybrid) |
| `sub_category` | TEXT | — | SEBI sub-category (e.g., Large Cap, Mid Cap, ELSS) |
| `plan` | TEXT | — | Plan type (`Direct` or `Regular`) |
| `launch_date` | DATE | `YYYY-MM-DD` | Scheme inception date |
| `benchmark` | TEXT | — | Official benchmark index tracked by the scheme |
| `expense_ratio_pct` | REAL | — | Annual Total Expense Ratio (TER) in percentage |
| `exit_load_pct` | REAL | — | Exit load percentage charged on early redemption |
| `min_sip_amount` | REAL | — | Minimum Systematic Investment Plan (SIP) amount in INR |
| `min_lumpsum_amount` | REAL | — | Minimum one-time lumpsum investment in INR |
| `fund_manager` | TEXT | — | Lead fund manager of the scheme |
| `risk_category` | TEXT | — | Riskometer classification (e.g., Moderate, Very High) |
| `sebi_category_code` | TEXT | — | Internal/SEBI category classification code |

### `dim_date` (Source: Derived from transaction, NAV, AUM & benchmark dates)
| Column | Data Type | Key / Constraint | Business Definition |
| :--- | :--- | :--- | :--- |
| `date_id` | DATE | Primary Key | Calendar date (`YYYY-MM-DD`) |
| `year` | INTEGER | NOT NULL | Calendar year |
| `quarter` | INTEGER | NOT NULL | Calendar quarter (`1`–`4`) |
| `month` | INTEGER | NOT NULL | Calendar month (`1`–`12`) |
| `month_name` | TEXT | NOT NULL | Full month name (e.g., January) |
| `day` | INTEGER | NOT NULL | Day of the month (`1`–`31`) |
| `day_of_week` | TEXT | NOT NULL | Day name (e.g., Monday) |
| `is_weekend` | INTEGER | `0` or `1` | Indicator flag (`1` for Saturday/Sunday, `0` otherwise) |

---

## 2. Core Fact Tables

### `fact_nav` (Source: `data/processed/02_nav_history.csv`)
| Column | Data Type | Key / Constraint | Business Definition |
| :--- | :--- | :--- | :--- |
| `nav_id` | INTEGER | Primary Key (Auto) | Surrogate key for daily NAV record |
| `amfi_code` | INTEGER | Foreign Key → `dim_fund` | Scheme identifier |
| `date` | DATE | Foreign Key → `dim_date` | Valuation date (`YYYY-MM-DD`) |
| `nav` | REAL | `CHECK (nav > 0)` | Net Asset Value per unit in INR (forward-filled for holidays/weekends) |

### `fact_transactions` (Source: `data/processed/08_investor_transactions.csv`)
| Column | Data Type | Key / Constraint | Business Definition |
| :--- | :--- | :--- | :--- |
| `txn_id` | INTEGER | Primary Key (Auto) | Surrogate key for transaction |
| `investor_id` | TEXT | NOT NULL | Unique anonymized investor identifier |
| `transaction_date` | DATE | Foreign Key → `dim_date` | Date of transaction (`YYYY-MM-DD`) |
| `amfi_code` | INTEGER | Foreign Key → `dim_fund` | Target mutual fund scheme |
| `transaction_type` | TEXT | Enum (`SIP`, `Lumpsum`, `Redemption`) | Standardized transaction type |
| `amount_inr` | REAL | `CHECK (amount_inr > 0)` | Transaction amount in INR |
| `state` | TEXT | — | Indian state of the investor |
| `city` | TEXT | — | City of the investor |
| `city_tier` | TEXT | — | AMFI city classification (`T30` or `B30`) |
| `age_group` | TEXT | — | Investor age bracket (e.g., `18-25`, `26-35`, `56+`) |
| `gender` | TEXT | — | Investor gender |
| `annual_income_lakh` | REAL | — | Reported annual income in INR Lakhs |
| `payment_mode` | TEXT | — | Payment channel (e.g., UPI, NetBanking, Cheque, ECS) |
| `kyc_status` | TEXT | Enum (`Verified`, `Pending`, `Rejected`) | Investor KYC verification status |

### `fact_performance` (Source: `data/processed/07_scheme_performance.csv`)
| Column | Data Type | Key / Constraint | Business Definition |
| :--- | :--- | :--- | :--- |
| `amfi_code` | INTEGER | PK & FK → `dim_fund` | Scheme identifier |
| `scheme_name` | TEXT | — | Scheme name |
| `fund_house` | TEXT | — | AMC name |
| `category` | TEXT | — | Fund category |
| `plan` | TEXT | — | Plan type (`Direct`/`Regular`) |
| `return_1yr_pct` | REAL | — | 1-year annualized return (%) |
| `return_3yr_pct` | REAL | — | 3-year annualized return (%) |
| `return_5yr_pct` | REAL | — | 5-year annualized return (%) |
| `benchmark_3yr_pct` | REAL | — | 3-year benchmark return (%) |
| `alpha` | REAL | — | Excess return over benchmark adjusted for risk |
| `beta` | REAL | — | Volatility relative to benchmark |
| `sharpe_ratio` | REAL | — | Risk-adjusted return per unit of total volatility |
| `sortino_ratio` | REAL | — | Risk-adjusted return per unit of downside volatility |
| `std_dev_ann_pct` | REAL | — | Annualized standard deviation (%) |
| `max_drawdown_pct` | REAL | — | Maximum peak-to-trough decline (%) |
| `aum_crore` | REAL | — | Scheme Assets Under Management in INR Crores |
| `expense_ratio_pct` | REAL | Valid range: `0.1%–2.5%` | Annual expense ratio (%) |
| `morningstar_rating` | INTEGER | `1`–`5` | Morningstar star rating |
| `risk_grade` | TEXT | — | Qualitative risk rating |
| `expense_ratio_valid` | INTEGER | `0` or `1` | `1` if `expense_ratio_pct` is within `0.1%–2.5%` |
| `is_anomaly` | INTEGER | `0` or `1` | `1` if return values or expense ratio are flagged anomalous |

### `fact_aum` (Source: `data/processed/03_aum_by_fund_house.csv`)
| Column | Data Type | Key / Constraint | Business Definition |
| :--- | :--- | :--- | :--- |
| `aum_id` | INTEGER | Primary Key (Auto) | Surrogate key |
| `date` | DATE | Foreign Key → `dim_date` | Reporting date (`YYYY-MM-DD`) |
| `fund_house` | TEXT | NOT NULL | Asset Management Company name |
| `aum_lakh_crore` | REAL | — | Total AMC AUM in INR Lakh Crores |
| `aum_crore` | REAL | `CHECK (aum_crore >= 0)` | Total AMC AUM in INR Crores |
| `num_schemes` | INTEGER | — | Number of active schemes managed by the AMC |

---

## 3. Supporting Industry & Portfolio Tables

* **`fact_monthly_sip_inflows`** (`04_monthly_sip_inflows.csv`): Monthly industry SIP inflows (`sip_inflow_crore`), active SIP accounts (crore), new SIP accounts (lakh), SIP AUM (lakh crore), and YoY growth (%).
* **`fact_category_inflows`** (`05_category_inflows.csv`): Monthly net inflows (`net_inflow_crore`) by mutual fund category.
* **`fact_industry_folio_count`** (`06_industry_folio_count.csv`): Industry folio counts (crore) split across Equity, Debt, Hybrid, and Others.
* **`fact_portfolio_holdings`** (`09_portfolio_holdings.csv`): Underlying equity holdings per scheme (`amfi_code`, `stock_symbol`, `stock_name`, `sector`, `weight_pct`, `market_value_cr`, `current_price_inr`, `portfolio_date`).
* **`fact_benchmark_indices`** (`10_benchmark_indices.csv`): Daily closing values (`close_value`) for benchmark indices (`index_name`, `date`).
