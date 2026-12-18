# Bluestock Fintech - Mutual Fund Analytics Capstone

End-to-end data engineering project: AMFI / mfapi.in data -> ETL -> SQLite -> EDA -> risk metrics -> dashboard.

**Status: Day 1 complete (project setup + data ingestion).**

## Project structure

```
bluestock_mf_capstone/
├── data/
│   ├── raw/              # 10 provided CSVs + live NAV CSVs from mfapi.in
│   └── processed/        # cleaned data (Day 2)
├── notebooks/            # EDA and analytics notebooks (Day 3+)
├── scripts/
│   ├── data_ingestion.py # load 10 CSVs, profile, validate AMFI codes
│   └── live_nav_fetch.py # fetch live NAV for 6 schemes from mfapi.in
├── sql/                  # schema.sql, queries.sql (Day 2)
├── dashboard/            # Power BI / Tableau file (Day 5)
├── reports/
│   └── data_quality_summary.md   # written by data_ingestion.py
├── requirements.txt
└── README.md
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
`sqlite3` is part of Python's standard library, so it is not in requirements.txt.

## Run Day 1

```bash
python scripts/data_ingestion.py    # shape/dtypes/head, anomalies, fund master, code validation
python scripts/live_nav_fetch.py    # needs internet; saves data/raw/live_nav_<code>.csv
```

| Day 1 task | Where |
|---|---|
| 1. Folder structure + Git | this repo |
| 2. Dependencies + requirements.txt | `requirements.txt` |
| 3. Load 10 CSVs (.shape/.dtypes/.head, anomalies) | `scripts/data_ingestion.py` |
| 4. Live NAV: HDFC Top 100 Direct (125497) | `scripts/live_nav_fetch.py` |
| 5. Live NAV: SBI 119551, ICICI 120503, Nippon 118632, Axis 119092, Kotak 120841 | `scripts/live_nav_fetch.py` |
| 6. Explore fund master + AMFI code structure | `scripts/data_ingestion.py` |
| 7. Validate AMFI codes + data quality summary | `reports/data_quality_summary.md` |
| 8. Commit `Day 1: Data ingestion complete` | git |

## Data sources
AMFI India, mfapi.in, NSE/BSE public data. Educational use only - not financial advice.
