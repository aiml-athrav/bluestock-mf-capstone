# Data Quality Summary - Day 1
_Generated 2026-12-18 11:45 by `scripts/data_ingestion.py`_

10 datasets loaded, 87,533 rows in total.

## 1. Dataset overview

| Dataset | Rows | Cols | Missing cells | Duplicate rows |
|---|---:|---:|---:|---:|
| fund_master | 40 | 15 | 0 | 0 |
| nav_history | 46,000 | 3 | 0 | 0 |
| aum_by_fund_house | 90 | 5 | 0 | 0 |
| monthly_sip_inflows | 48 | 6 | 12 | 0 |
| category_inflows | 144 | 3 | 0 | 0 |
| industry_folio_count | 21 | 6 | 0 | 0 |
| scheme_performance | 40 | 19 | 0 | 0 |
| investor_transactions | 32,778 | 13 | 0 | 0 |
| portfolio_holdings | 322 | 8 | 0 | 0 |
| benchmark_indices | 8,050 | 3 | 0 | 0 |

## 2. AMFI code validation

- **PASS** - fund_master codes present in nav_history (40 codes)
- **PASS** - nav_history codes present in fund_master (orphans) (40 codes)
- **PASS** - scheme_performance codes present in fund_master (40 codes)
- **PASS** - investor_transactions codes present in fund_master (40 codes)
- **PASS** - portfolio_holdings codes present in fund_master (34 codes)
- **INFO** - fund_master codes with NO portfolio holdings (info) (40 codes) - 6 code(s): 100025, 101208, 118636, 119120, 120507, 120844

**Result:** every code in fund_master exists in nav_history and all downstream tables.

## 3. Fund master exploration

```
Fund houses (10 unique):
    SBI Mutual Fund                  5
    HDFC Mutual Fund                 5
    ICICI Prudential MF              5
    Nippon India MF                  5
    Kotak Mahindra MF                4
    Axis Mutual Fund                 4
    Aditya Birla Sun Life MF         3
    UTI Mutual Fund                  3
    Mirae Asset MF                   3
    DSP Mutual Fund                  3
Categories (2 unique):
    Equity                           34
    Debt                             6
Sub-categories (12 unique):
    Large Cap                        14
    Mid Cap                          7
    Small Cap                        6
    Liquid                           3
    Gilt                             2
    Flexi Cap                        2
    Short Duration                   1
    Value                            1
    Index/ETF                        1
    Index                            1
    Large & Mid Cap                  1
    ELSS                             1
Risk grades (risk_category) (5 unique):
    Moderate                         16
    High                             8
    Very High                        6
    Low                              6
    Moderately High                  4
Plans (2 unique):
    Regular                          32
    Direct                           8
SEBI category codes (9 unique):
    EC01                             14
    EC02                             7
    EC03                             6
    DC02                             3
    DC01                             3
    EC04                             3
    EI01                             2
    EC06                             1
    EC05                             1
AMFI scheme-code structure:
    - every code is a 6-digit number, range 100016 - 149324; treat it as a plain identifier (category / fund house are NOT encoded in the digits)
    - a code identifies ONE scheme + plan + option: the Regular and Direct plans of the same fund have different codes
      e.g. 119551 = SBI Bluechip Fund - Regular Plan - Growth
      e.g. 119552 = SBI Bluechip Fund - Direct Plan - Growth
    - the code is the primary key that links fund_master -> nav_history, transactions, performance and holdings
```

## 4. Anomalies and observations by dataset

**fund_master**
- amfi_code is a 6-digit code (range 100016-149324)
- risk_category has value(s) not listed in the brief's schema: ['Moderately High']
- category has no rows for ['Hybrid'] (brief says Equity / Debt / Hybrid)

**nav_history**
- date range 2022-01-03 to 2026-05-29; 40 schemes
- every scheme has exactly 1150 rows (no gaps between schemes)
- 0 weekend rows (business days only)
- rows are NOT sorted by amfi_code + date -> sort before computing returns
- largest 1-day NAV move 6.5%; 0 move(s) above 10%
- HDFC Top 100 (125497) Oct-2024 NAV in file: 734.20-790.19, brief quotes anchor Rs 892.45

**aum_by_fund_house**
- 10 fund houses, quarter-end dates 2022-03-31 to 2025-12-31
- aum_crore and aum_lakh_crore are consistent

**monthly_sip_inflows**
- 12 missing value(s) in `yoy_growth_pct`
- months 2022-01 to 2025-12; no gaps
- yoy_growth_pct is empty for the first 12 months (no prior-year base) - expected

**category_inflows**
- months 2024-04 to 2025-03 (FY24-25 only); 12 categories
- category labels (e.g. 'Value/Contra', 'Sectoral/Thematic', 'Hybrid') differ from fund_master.sub_category -> normalise before joining

**industry_folio_count**
- only 21 snapshots between 2022-01 and 2025-12; 27 month(s) have no record (irregular spacing -> interpolate for line charts)
- total vs sum of parts differs by up to 0.01 crore (rounding)

**scheme_performance**
- 0 scheme(s) with negative Sharpe ratio
- 0 expense ratio(s) outside 0.1-2.5%
- `alpha` = return_3yr - benchmark_3yr (simple excess return, NOT a regression alpha) -> recompute properly on Day 4
- column is called `risk_grade` here but `risk_category` in fund_master

**investor_transactions**
- date range 2024-01-01 to 2025-05-30; 5000 investors; 12 states
- KYC Pending share 8.0% (brief: ~8%)
- transaction mix: {'SIP': 0.602, 'Lumpsum': 0.247, 'Redemption': 0.152}
- median amount by type (INR): {'Lumpsum': 251770.0, 'Redemption': 247511.0, 'SIP': 5139.0}

**portfolio_holdings**
- 34 funds covered (equity funds only); portfolio date 2025-12-31
- weights per fund sum to 99.98-100.02% (9 fund(s) slightly above 100 = rounding)
- 30 stock(s) carry different current_price_inr in different funds (price is not consistent per stock)

**benchmark_indices**
- 7 indices x 1150 rows each (2022-01-03 to 2026-05-29); long format
- index names (e.g. NIFTY100) do not match fund_master.benchmark (e.g. 'NIFTY 100 TRI') -> needs a mapping table

## 5. Actions for Day 2 (cleaning)

1. Sort nav_history by `amfi_code`, `date`; keep only NAV > 0; forward-fill only if reindexing to a full calendar.
2. Keep `amfi_code` as TEXT in the database (schema reference).
3. Build a benchmark-name mapping (fund_master.benchmark -> benchmark_indices.index_name).
4. Normalise category labels between category_inflows and fund_master.sub_category.
5. Recompute alpha/beta by regression in Day 4 instead of trusting `alpha` in scheme_performance.
