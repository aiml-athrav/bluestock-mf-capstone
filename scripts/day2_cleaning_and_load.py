import os
import pandas as pd
from sqlalchemy import create_engine, text

RAW_DIR = "data/raw"
PROC_DIR = "data/processed"
DB_PATH = "bluestock_mf.db"
os.makedirs(PROC_DIR, exist_ok=True)


def clean_all():
    # 01_fund_master.csv
    df01 = pd.read_csv(f"{RAW_DIR}/01_fund_master.csv")
    df01["launch_date"] = pd.to_datetime(df01["launch_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df01 = df01.drop_duplicates(subset=["amfi_code"])
    df01.to_csv(f"{PROC_DIR}/01_fund_master.csv", index=False)

    # 02_nav_history.csv
    df02 = pd.read_csv(f"{RAW_DIR}/02_nav_history.csv")
    df02["date"] = pd.to_datetime(df02["date"], errors="coerce")
    df02 = df02.dropna(subset=["amfi_code", "date"]).sort_values(["amfi_code", "date"])
    df02 = df02.drop_duplicates(subset=["amfi_code", "date"])
    df02["nav"] = pd.to_numeric(df02["nav"], errors="coerce")
    df02["nav"] = df02.groupby("amfi_code")["nav"].ffill()
    df02 = df02[df02["nav"] > 0].copy()
    df02["date"] = df02["date"].dt.strftime("%Y-%m-%d")
    df02.to_csv(f"{PROC_DIR}/02_nav_history.csv", index=False)

    # 03_aum_by_fund_house.csv
    df03 = pd.read_csv(f"{RAW_DIR}/03_aum_by_fund_house.csv")
    df03["date"] = pd.to_datetime(df03["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df03 = df03.drop_duplicates(subset=["date", "fund_house"])
    df03 = df03[df03["aum_crore"] >= 0]
    df03.to_csv(f"{PROC_DIR}/03_aum_by_fund_house.csv", index=False)

    # 04_monthly_sip_inflows.csv
    df04 = pd.read_csv(f"{RAW_DIR}/04_monthly_sip_inflows.csv").sort_values("month").drop_duplicates(subset=["month"])
    df04.to_csv(f"{PROC_DIR}/04_monthly_sip_inflows.csv", index=False)

    # 05_category_inflows.csv
    df05 = pd.read_csv(f"{RAW_DIR}/05_category_inflows.csv").drop_duplicates(subset=["month", "category"])
    df05.to_csv(f"{PROC_DIR}/05_category_inflows.csv", index=False)

    # 06_industry_folio_count.csv
    df06 = pd.read_csv(f"{RAW_DIR}/06_industry_folio_count.csv").sort_values("month").drop_duplicates(subset=["month"])
    df06.to_csv(f"{PROC_DIR}/06_industry_folio_count.csv", index=False)

    # 07_scheme_performance.csv
    df07 = pd.read_csv(f"{RAW_DIR}/07_scheme_performance.csv")
    ret_cols = ["return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct"]
    for c in ret_cols + ["expense_ratio_pct", "aum_crore"]:
        df07[c] = pd.to_numeric(df07[c], errors="coerce")
    df07["expense_ratio_valid"] = df07["expense_ratio_pct"].between(0.1, 2.5).astype(int)
    df07["is_anomaly"] = (
        (df07["expense_ratio_valid"] == 0)
        | df07[ret_cols].lt(-100).any(axis=1)
        | df07[ret_cols].gt(500).any(axis=1)
        | df07[ret_cols].isna().any(axis=1)
    ).astype(int)
    df07 = df07.drop_duplicates(subset=["amfi_code"])
    df07.to_csv(f"{PROC_DIR}/07_scheme_performance.csv", index=False)

    # 08_investor_transactions.csv
    df08 = pd.read_csv(f"{RAW_DIR}/08_investor_transactions.csv")
    df08["transaction_date"] = pd.to_datetime(df08["transaction_date"], errors="coerce")
    tx_map = {
        "sip": "SIP", "systematic investment plan": "SIP",
        "lumpsum": "Lumpsum", "lump sum": "Lumpsum",
        "redemption": "Redemption", "redeem": "Redemption",
    }
    df08["transaction_type"] = df08["transaction_type"].astype(str).str.strip().str.lower().map(tx_map)
    df08["amount_inr"] = pd.to_numeric(df08["amount_inr"], errors="coerce")
    df08["kyc_status"] = df08["kyc_status"].astype(str).str.strip().str.title()
    df08 = df08[
        df08["transaction_date"].notna()
        & df08["transaction_type"].notna()
        & (df08["amount_inr"] > 0)
        & df08["kyc_status"].isin({"Verified", "Pending", "Rejected"})
    ].copy()
    df08["transaction_date"] = df08["transaction_date"].dt.strftime("%Y-%m-%d")
    df08.to_csv(f"{PROC_DIR}/08_investor_transactions.csv", index=False)

    # 09_portfolio_holdings.csv
    df09 = pd.read_csv(f"{RAW_DIR}/09_portfolio_holdings.csv")
    df09["portfolio_date"] = pd.to_datetime(df09["portfolio_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df09 = df09.drop_duplicates(subset=["amfi_code", "stock_symbol", "portfolio_date"])
    df09.to_csv(f"{PROC_DIR}/09_portfolio_holdings.csv", index=False)

    # 10_benchmark_indices.csv
    df10 = pd.read_csv(f"{RAW_DIR}/10_benchmark_indices.csv")
    df10["date"] = pd.to_datetime(df10["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df10 = df10.sort_values(["index_name", "date"]).drop_duplicates(subset=["index_name", "date"])
    df10 = df10[df10["close_value"] > 0]
    df10.to_csv(f"{PROC_DIR}/10_benchmark_indices.csv", index=False)

    all_dates = pd.concat([
        pd.to_datetime(df02["date"]),
        pd.to_datetime(df08["transaction_date"]),
        pd.to_datetime(df03["date"]),
        pd.to_datetime(df10["date"]),
    ]).dropna().drop_duplicates().sort_values()

    dim_date = pd.DataFrame({
        "date_id": all_dates.dt.strftime("%Y-%m-%d"),
        "year": all_dates.dt.year,
        "quarter": all_dates.dt.quarter,
        "month": all_dates.dt.month,
        "month_name": all_dates.dt.strftime("%B"),
        "day": all_dates.dt.day,
        "day_of_week": all_dates.dt.strftime("%A"),
        "is_weekend": (all_dates.dt.dayofweek >= 5).astype(int),
    })

    return {
        "dim_fund": df01,
        "dim_date": dim_date,
        "fact_nav": df02,
        "fact_aum": df03,
        "fact_monthly_sip_inflows": df04,
        "fact_category_inflows": df05,
        "fact_industry_folio_count": df06,
        "fact_performance": df07,
        "fact_transactions": df08,
        "fact_portfolio_holdings": df09,
        "fact_benchmark_indices": df10,
    }


def load_to_sqlite(tables):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    engine = create_engine(f"sqlite:///{DB_PATH}")
    with open("schema.sql", "r") as f:
        schema_sql = f.read()
    with engine.begin() as conn:
        for stmt in schema_sql.split(";"):
            if stmt.strip():
                conn.execute(text(stmt))

    with engine.connect() as conn:
        for tname, df in tables.items():
            df.to_sql(tname, con=engine, if_exists="append", index=False)
            cnt = conn.execute(text(f"SELECT COUNT(*) FROM {tname}")).scalar()
            assert cnt == len(df), f"Row count mismatch for {tname}: {cnt} != {len(df)}"
            print(f"{tname:28s} | CSV={len(df):6d} | SQLite={cnt:6d} [OK]")


if __name__ == "__main__":
    tables = clean_all()
    load_to_sqlite(tables)
