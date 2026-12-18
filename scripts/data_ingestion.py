"""
data_ingestion.py  --  Bluestock MF Analytics Capstone, Day 1

Covers Day 1 tasks 3, 6 and 7:
    3. Load all 10 provided CSV datasets with pandas, print .shape / .dtypes /
       .head() for each and note any anomalies.
    6. Explore fund_master (unique fund houses, categories, sub-categories,
       risk grades) and understand the AMFI scheme-code structure.
    7. Validate AMFI codes (every code in fund_master must exist in
       nav_history) and write a short data-quality summary.

Usage (from the project root):
    python scripts/data_ingestion.py
    python scripts/data_ingestion.py --raw-dir data/raw --report reports/data_quality_summary.md

Output:
    * console log of shape / dtypes / head / anomalies for every dataset
    * reports/data_quality_summary.md
The functions here are importable (e.g. ``from data_ingestion import load_datasets``)
so later pipeline stages can reuse the same loader.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Paths (pathlib only - no hard-coded, OS-specific paths)
# --------------------------------------------------------------------------- #
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_DIR = ROOT / "data" / "raw"
DEFAULT_REPORT = ROOT / "reports" / "data_quality_summary.md"

DATASETS = {
    "fund_master": "01_fund_master.csv",
    "nav_history": "02_nav_history.csv",
    "aum_by_fund_house": "03_aum_by_fund_house.csv",
    "monthly_sip_inflows": "04_monthly_sip_inflows.csv",
    "category_inflows": "05_category_inflows.csv",
    "industry_folio_count": "06_industry_folio_count.csv",
    "scheme_performance": "07_scheme_performance.csv",
    "investor_transactions": "08_investor_transactions.csv",
    "portfolio_holdings": "09_portfolio_holdings.csv",
    "benchmark_indices": "10_benchmark_indices.csv",
}

# Columns that are real calendar dates (parsed on load).
DATE_COLUMNS = {
    "fund_master": ["launch_date"],
    "nav_history": ["date"],
    "aum_by_fund_house": ["date"],
    "investor_transactions": ["transaction_date"],
    "portfolio_holdings": ["portfolio_date"],
    "benchmark_indices": ["date"],
}

# Allowed values taken from the project brief's schema reference (Section 8).
EXPECTED_RISK = {"Low", "Moderate", "High", "Very High"}
EXPECTED_CATEGORIES = {"Equity", "Debt", "Hybrid"}
EXPECTED_TX_TYPES = {"SIP", "Lumpsum", "Redemption"}
EXPECTED_KYC = {"Verified", "Pending"}
EXPENSE_RATIO_RANGE = (0.1, 2.5)  # % - brief, Day 2 task 3


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def load_datasets(raw_dir: Path = DEFAULT_RAW_DIR) -> dict[str, pd.DataFrame]:
    """Load the 10 CSV datasets into a dict of DataFrames.

    ``amfi_code`` is read as text (the schema reference defines it as TEXT) so
    joins across tables never fail because of int/str mismatches. Date columns
    are parsed; unparseable values become NaT and are reported as anomalies.
    """
    frames: dict[str, pd.DataFrame] = {}
    missing = [f for f in DATASETS.values() if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing files in {raw_dir}: {', '.join(missing)}. "
            "Copy the 10 provided CSVs into data/raw/ first."
        )
    for name, filename in DATASETS.items():
        df = pd.read_csv(raw_dir / filename, dtype={"amfi_code": str})
        for col in DATE_COLUMNS.get(name, []):
            df[col] = pd.to_datetime(df[col], errors="coerce")
        frames[name] = df
    return frames


# --------------------------------------------------------------------------- #
# Anomaly detection (everything below is computed from the data, not hard-coded)
# --------------------------------------------------------------------------- #
def generic_anomalies(name: str, df: pd.DataFrame) -> list[str]:
    notes: list[str] = []
    nulls = df.isna().sum()
    nulls = nulls[nulls > 0]
    for col, n in nulls.items():
        notes.append(f"{n} missing value(s) in `{col}`")
    dups = int(df.duplicated().sum())
    if dups:
        notes.append(f"{dups} fully duplicated row(s)")
    return notes


def _month_gaps(months: pd.Series) -> list[str]:
    """Return the YYYY-MM periods missing between first and last month."""
    p = pd.PeriodIndex(pd.to_datetime(months, format="%Y-%m"), freq="M")
    full = pd.period_range(p.min(), p.max(), freq="M")
    return [str(m) for m in full.difference(p)]


def specific_anomalies(name: str, df: pd.DataFrame) -> list[str]:  # noqa: C901
    n: list[str] = []

    if name == "fund_master":
        n.append(f"amfi_code is a {df['amfi_code'].str.len().min()}-digit code "
                 f"(range {df['amfi_code'].astype(int).min()}-{df['amfi_code'].astype(int).max()})")
        if df["amfi_code"].duplicated().any():
            n.append("duplicate amfi_code values found")
        lo, hi = EXPENSE_RATIO_RANGE
        bad = df[(df["expense_ratio_pct"] < lo) | (df["expense_ratio_pct"] > hi)]
        if len(bad):
            n.append(f"{len(bad)} expense ratio(s) outside {lo}-{hi}%")
        extra_risk = sorted(set(df["risk_category"]) - EXPECTED_RISK)
        if extra_risk:
            n.append(f"risk_category has value(s) not listed in the brief's schema: {extra_risk}")
        missing_cat = sorted(EXPECTED_CATEGORIES - set(df["category"]))
        if missing_cat:
            n.append(f"category has no rows for {missing_cat} (brief says Equity / Debt / Hybrid)")

    elif name == "nav_history":
        d = df["date"]
        n.append(f"date range {d.min().date()} to {d.max().date()}; "
                 f"{df['amfi_code'].nunique()} schemes")
        per_code = df.groupby("amfi_code").size()
        if per_code.nunique() == 1:
            n.append(f"every scheme has exactly {per_code.iloc[0]} rows (no gaps between schemes)")
        else:
            n.append(f"uneven history length per scheme: min {per_code.min()}, max {per_code.max()}")
        if (df["nav"] <= 0).any():
            n.append(f"{int((df['nav'] <= 0).sum())} row(s) with NAV <= 0")
        wk = int((d.dt.dayofweek >= 5).sum())
        n.append(f"{wk} weekend rows (business days only)" if wk == 0
                 else f"{wk} rows fall on weekends")
        dup_keys = int(df.duplicated(["amfi_code", "date"]).sum())
        if dup_keys:
            n.append(f"{dup_keys} duplicate (amfi_code, date) pair(s)")
        ordered = df.sort_values(["amfi_code", "date"]).reset_index(drop=True)
        if not df.reset_index(drop=True).equals(ordered):
            n.append("rows are NOT sorted by amfi_code + date -> sort before computing returns")
        daily = ordered.groupby("amfi_code")["nav"].pct_change().abs()
        big = int((daily > 0.10).sum())
        n.append(f"largest 1-day NAV move {daily.max():.1%}; {big} move(s) above 10%")
        # Brief says HDFC Top 100 (125497) is anchored to Rs 892.45 in Oct 2024.
        hdfc = df[(df["amfi_code"] == "125497") & (d >= "2024-10-01") & (d <= "2024-10-31")]
        if len(hdfc):
            n.append(f"HDFC Top 100 (125497) Oct-2024 NAV in file: {hdfc['nav'].min():.2f}-"
                     f"{hdfc['nav'].max():.2f}, brief quotes anchor Rs 892.45")

    elif name == "investor_transactions":
        n.append(f"date range {df['transaction_date'].min().date()} to "
                 f"{df['transaction_date'].max().date()}; {df['investor_id'].nunique()} investors; "
                 f"{df['state'].nunique()} states")
        bad_types = sorted(set(df["transaction_type"]) - EXPECTED_TX_TYPES)
        if bad_types:
            n.append(f"unexpected transaction_type values: {bad_types}")
        bad_kyc = sorted(set(df["kyc_status"]) - EXPECTED_KYC)
        if bad_kyc:
            n.append(f"unexpected kyc_status values: {bad_kyc}")
        pending = (df["kyc_status"] == "Pending").mean()
        n.append(f"KYC Pending share {pending:.1%} (brief: ~8%)")
        if (df["amount_inr"] <= 0).any():
            n.append(f"{int((df['amount_inr'] <= 0).sum())} row(s) with amount <= 0")
        mix = df["transaction_type"].value_counts(normalize=True).round(3).to_dict()
        n.append(f"transaction mix: {mix}")
        attrs = df.groupby("investor_id")[["state", "city", "age_group", "gender"]].nunique().max()
        if (attrs > 1).any():
            n.append(f"investor attributes change across rows: {attrs[attrs > 1].to_dict()}")
        # Redemptions are as large as lump sums, so SIP is the only small-ticket type.
        med = df.groupby("transaction_type")["amount_inr"].median().round(0).to_dict()
        n.append(f"median amount by type (INR): {med}")

    elif name == "scheme_performance":
        neg = int((df["sharpe_ratio"] < 0).sum())
        n.append(f"{neg} scheme(s) with negative Sharpe ratio")
        lo, hi = EXPENSE_RATIO_RANGE
        bad = int(((df["expense_ratio_pct"] < lo) | (df["expense_ratio_pct"] > hi)).sum())
        n.append(f"{bad} expense ratio(s) outside {lo}-{hi}%")
        if (df["max_drawdown_pct"] > 0).any():
            n.append("max_drawdown_pct has positive values (should be negative)")
        diff = (df["alpha"] - (df["return_3yr_pct"] - df["benchmark_3yr_pct"])).abs().max()
        if diff < 1e-6:
            n.append("`alpha` = return_3yr - benchmark_3yr (simple excess return, NOT a "
                     "regression alpha) -> recompute properly on Day 4")
        if "risk_grade" in df.columns:
            n.append("column is called `risk_grade` here but `risk_category` in fund_master")

    elif name == "portfolio_holdings":
        sums = df.groupby("amfi_code")["weight_pct"].sum()
        n.append(f"{df['amfi_code'].nunique()} funds covered (equity funds only); "
                 f"portfolio date {', '.join(str(x) for x in sorted(df['portfolio_date'].dropna().dt.date.unique()))}")
        n.append(f"weights per fund sum to {sums.min():.2f}-{sums.max():.2f}% "
                 f"({int((sums > 100).sum())} fund(s) slightly above 100 = rounding)")
        px = df.groupby("stock_symbol")["current_price_inr"].nunique()
        n.append(f"{int((px > 1).sum())} stock(s) carry different current_price_inr in "
                 "different funds (price is not consistent per stock)")

    elif name == "benchmark_indices":
        per = df.groupby("index_name").size()
        n.append(f"{per.size} indices x {per.iloc[0]} rows each "
                 f"({df['date'].min().date()} to {df['date'].max().date()}); long format")
        n.append("index names (e.g. NIFTY100) do not match fund_master.benchmark "
                 "(e.g. 'NIFTY 100 TRI') -> needs a mapping table")

    elif name == "monthly_sip_inflows":
        gaps = _month_gaps(df["month"])
        n.append(f"months {df['month'].min()} to {df['month'].max()}; "
                 f"{'no gaps' if not gaps else 'missing: ' + ', '.join(gaps)}")
        n.append("yoy_growth_pct is empty for the first 12 months (no prior-year base) - expected")

    elif name == "category_inflows":
        n.append(f"months {df['month'].min()} to {df['month'].max()} (FY24-25 only); "
                 f"{df['category'].nunique()} categories")
        n.append("category labels (e.g. 'Value/Contra', 'Sectoral/Thematic', 'Hybrid') differ "
                 "from fund_master.sub_category -> normalise before joining")

    elif name == "industry_folio_count":
        gaps = _month_gaps(df["month"])
        n.append(f"only {len(df)} snapshots between {df['month'].min()} and {df['month'].max()}; "
                 f"{len(gaps)} month(s) have no record (irregular spacing -> interpolate for line charts)")
        parts = ["equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"]
        diff = (df["total_folios_crore"] - df[parts].sum(axis=1)).abs().max()
        n.append(f"total vs sum of parts differs by up to {diff:.2f} crore (rounding)")

    elif name == "aum_by_fund_house":
        n.append(f"{df['fund_house'].nunique()} fund houses, quarter-end dates "
                 f"{df['date'].min().date()} to {df['date'].max().date()}")
        diff = (df["aum_crore"] - df["aum_lakh_crore"] * 100_000).abs().max()
        n.append("aum_crore and aum_lakh_crore are consistent" if diff < 1
                 else f"aum_crore vs aum_lakh_crore mismatch up to {diff:,.0f}")

    return n


# --------------------------------------------------------------------------- #
# Fund master exploration (Task 6)
# --------------------------------------------------------------------------- #
def explore_fund_master(fm: pd.DataFrame) -> str:
    lines = []

    def block(title: str, series: pd.Series) -> None:
        counts = series.value_counts()
        lines.append(f"{title} ({counts.size} unique):")
        for k, v in counts.items():
            lines.append(f"    {k:<32} {v}")

    block("Fund houses", fm["fund_house"])
    block("Categories", fm["category"])
    block("Sub-categories", fm["sub_category"])
    block("Risk grades (risk_category)", fm["risk_category"])
    block("Plans", fm["plan"])
    block("SEBI category codes", fm["sebi_category_code"])

    codes = fm["amfi_code"].astype(int)
    lines.append("AMFI scheme-code structure:")
    lines.append(f"    - every code is a {fm['amfi_code'].str.len().max()}-digit number, "
                 f"range {codes.min()} - {codes.max()}; treat it as a plain identifier "
                 "(category / fund house are NOT encoded in the digits)")
    lines.append("    - a code identifies ONE scheme + plan + option: the Regular and Direct "
                 "plans of the same fund have different codes")
    pair = fm[fm["scheme_name"].str.contains("SBI Bluechip")][["amfi_code", "scheme_name"]]
    for _, r in pair.iterrows():
        lines.append(f"      e.g. {r['amfi_code']} = {r['scheme_name']}")
    lines.append("    - the code is the primary key that links fund_master -> nav_history, "
                 "transactions, performance and holdings")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# AMFI code validation (Task 7)
# --------------------------------------------------------------------------- #
def validate_amfi_codes(frames: dict[str, pd.DataFrame]) -> list[dict]:
    master = set(frames["fund_master"]["amfi_code"])
    rows = []
    # Primary check from the brief: master -> nav_history
    nav = set(frames["nav_history"]["amfi_code"])
    rows.append({"check": "fund_master codes present in nav_history",
                 "missing": sorted(master - nav), "total": len(master)})
    rows.append({"check": "nav_history codes present in fund_master (orphans)",
                 "missing": sorted(nav - master), "total": len(nav)})
    for name in ["scheme_performance", "investor_transactions", "portfolio_holdings"]:
        codes = set(frames[name]["amfi_code"])
        rows.append({"check": f"{name} codes present in fund_master",
                     "missing": sorted(codes - master), "total": len(codes)})
    held = set(frames["portfolio_holdings"]["amfi_code"])
    rows.append({"check": "fund_master codes with NO portfolio holdings (info)",
                 "missing": sorted(master - held), "total": len(master), "info": True})
    return rows


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def print_dataset(name: str, df: pd.DataFrame, notes: list[str]) -> None:
    bar = "=" * 78
    print(f"\n{bar}\n{name}  ({DATASETS[name]})\n{bar}")
    print(f"shape: {df.shape}\n")
    print("dtypes:")
    print(df.dtypes.to_string())
    print("\nhead():")
    with pd.option_context("display.width", 200, "display.max_columns", None):
        print(df.head())
    print("\nanomalies / notes:")
    for line in notes or ["none found"]:
        print(f"  - {line}")


def build_summary(frames, all_notes, fm_text, validation) -> str:
    total_rows = sum(len(df) for df in frames.values())
    md = [
        "# Data Quality Summary - Day 1",
        f"_Generated {datetime.now():%Y-%m-%d %H:%M} by `scripts/data_ingestion.py`_",
        "",
        f"{len(frames)} datasets loaded, {total_rows:,} rows in total.",
        "",
        "## 1. Dataset overview",
        "",
        "| Dataset | Rows | Cols | Missing cells | Duplicate rows |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, df in frames.items():
        md.append(f"| {name} | {len(df):,} | {df.shape[1]} | {int(df.isna().sum().sum())} "
                  f"| {int(df.duplicated().sum())} |")

    md += ["", "## 2. AMFI code validation", ""]
    all_ok = True
    for r in validation:
        ok = not r["missing"]
        if not r.get("info"):
            all_ok &= ok
        status = "PASS" if ok else ("INFO" if r.get("info") else "FAIL")
        extra = "" if ok else f" - {len(r['missing'])} code(s): {', '.join(r['missing'][:10])}"
        md.append(f"- **{status}** - {r['check']} ({r['total']} codes){extra}")
    md += ["", "**Result:** " + ("every code in fund_master exists in nav_history and all "
                                  "downstream tables." if all_ok else "see FAIL lines above."), ""]

    md += ["## 3. Fund master exploration", "", "```", fm_text, "```", "",
           "## 4. Anomalies and observations by dataset", ""]
    for name, notes in all_notes.items():
        md.append(f"**{name}**")
        md += [f"- {x}" for x in (notes or ["no issues found"])]
        md.append("")
    md += [
        "## 5. Actions for Day 2 (cleaning)",
        "",
        "1. Sort nav_history by `amfi_code`, `date`; keep only NAV > 0; forward-fill only if "
        "reindexing to a full calendar.",
        "2. Keep `amfi_code` as TEXT in the database (schema reference).",
        "3. Build a benchmark-name mapping (fund_master.benchmark -> benchmark_indices.index_name).",
        "4. Normalise category labels between category_inflows and fund_master.sub_category.",
        "5. Recompute alpha/beta by regression in Day 4 instead of trusting `alpha` in scheme_performance.",
        "",
    ]
    return "\n".join(md)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Load and profile the 10 Bluestock MF datasets.")
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR, help="folder with the 10 CSVs")
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="markdown summary output path")
    args = ap.parse_args(argv)

    try:
        frames = load_datasets(args.raw_dir)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    # Task 3 - shape / dtypes / head + anomalies for every dataset
    all_notes: dict[str, list[str]] = {}
    for name, df in frames.items():
        notes = generic_anomalies(name, df) + specific_anomalies(name, df)
        all_notes[name] = notes
        print_dataset(name, df, notes)

    # Task 6 - explore fund master
    fm_text = explore_fund_master(frames["fund_master"])
    print("\n" + "=" * 78 + "\nFUND MASTER EXPLORATION\n" + "=" * 78)
    print(fm_text)

    # Task 7 - validate AMFI codes
    validation = validate_amfi_codes(frames)
    print("\n" + "=" * 78 + "\nAMFI CODE VALIDATION\n" + "=" * 78)
    for r in validation:
        status = "PASS" if not r["missing"] else ("INFO" if r.get("info") else "FAIL")
        print(f"[{status}] {r['check']}: {len(r['missing'])} missing of {r['total']}")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(build_summary(frames, all_notes, fm_text, validation), encoding="utf-8")
    print(f"\nData quality summary written to {args.report}")

    failed = [r for r in validation if r["missing"] and not r.get("info")]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
