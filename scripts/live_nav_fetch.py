"""
live_nav_fetch.py  --  Bluestock MF Analytics Capstone, Day 1

Covers Day 1 tasks 4 and 5:
    4. GET https://api.mfapi.in/mf/125497 (HDFC Top 100 Direct), parse the JSON
       response and save it as a raw CSV.
    5. Do the same for 5 key schemes: SBI Bluechip (119551), ICICI Bluechip
       (120503), Nippon Large Cap (118632), Axis Bluechip (119092),
       Kotak Bluechip (120841).

Usage (from the project root, needs internet access):
    python scripts/live_nav_fetch.py                    # all 6 schemes
    python scripts/live_nav_fetch.py --codes 125497     # one scheme
    python scripts/live_nav_fetch.py --out-dir data/raw

Output (in data/raw/):
    live_nav_<amfi_code>.csv      columns: amfi_code, scheme_name, date, nav
    live_nav_fetch_log.csv        one row per scheme: status, rows, first/last date, meta

mfapi.in response shape (no API key needed):
    {"meta": {"fund_house": ..., "scheme_type": ..., "scheme_category": ...,
              "scheme_code": ..., "scheme_name": ...},
     "data": [{"date": "dd-mm-yyyy", "nav": "892.45000"}, ...],   # newest first
     "status": "SUCCESS"}
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "data" / "raw"

BASE_URL = "https://api.mfapi.in/mf/{code}"

# amfi_code -> short label (the real scheme_name comes back from the API)
SCHEMES: dict[str, str] = {
    "125497": "HDFC Top 100 Fund - Direct",
    "119551": "SBI Bluechip Fund",
    "120503": "ICICI Prudential Bluechip Fund",
    "118632": "Nippon India Large Cap Fund",
    "119092": "Axis Bluechip Fund",
    "120841": "Kotak Bluechip Fund",
}

TIMEOUT_SECONDS = 30
MAX_RETRIES = 3
BACKOFF_SECONDS = 2


# --------------------------------------------------------------------------- #
# Fetch
# --------------------------------------------------------------------------- #
def fetch_scheme(code: str, session: requests.Session) -> dict:
    """Call mfapi.in for one scheme and return the decoded JSON payload.

    Retries on network errors, HTTP 429 and 5xx with exponential back-off.
    Raises RuntimeError when all attempts fail.
    """
    url = BASE_URL.format(code=code)
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(url, timeout=TIMEOUT_SECONDS)
            if resp.status_code == 429 or resp.status_code >= 500:
                raise requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:  # ValueError = bad JSON
            last_error = exc
            if attempt < MAX_RETRIES:
                wait = BACKOFF_SECONDS ** attempt
                print(f"  attempt {attempt}/{MAX_RETRIES} failed for {code} ({exc}); "
                      f"retrying in {wait}s")
                time.sleep(wait)
    raise RuntimeError(f"could not fetch {code} after {MAX_RETRIES} attempts: {last_error}")


# --------------------------------------------------------------------------- #
# Parse
# --------------------------------------------------------------------------- #
def parse_nav_payload(payload: dict, code: str) -> tuple[dict, pd.DataFrame]:
    """Turn an mfapi.in JSON payload into (meta, tidy DataFrame).

    * dates arrive as dd-mm-yyyy text -> real datetimes (stored as ISO yyyy-mm-dd)
    * nav arrives as a string -> float; rows with NAV <= 0 or unparseable are dropped
    * output is sorted oldest -> newest with duplicate dates removed
    """
    if not isinstance(payload, dict):
        raise ValueError(f"unexpected response type for {code}: {type(payload).__name__}")
    if str(payload.get("status", "")).upper() not in {"SUCCESS", ""}:
        raise ValueError(f"API returned status={payload.get('status')!r} for {code}")
    rows = payload.get("data") or []
    meta = payload.get("meta") or {}
    if not rows or not meta:
        raise ValueError(f"no NAV data / meta returned for {code} (is the code valid?)")

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.dropna(subset=["date", "nav"])
    df = df[df["nav"] > 0]
    df = df.drop_duplicates(subset="date").sort_values("date").reset_index(drop=True)
    if df.empty:
        raise ValueError(f"all NAV rows for {code} were invalid")

    df.insert(0, "scheme_name", meta.get("scheme_name", SCHEMES.get(code, "")))
    df.insert(0, "amfi_code", str(meta.get("scheme_code", code)))
    return meta, df[["amfi_code", "scheme_name", "date", "nav"]]


# --------------------------------------------------------------------------- #
# Save + orchestrate
# --------------------------------------------------------------------------- #
def save_raw_csv(df: pd.DataFrame, code: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"live_nav_{code}.csv"
    out = df.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False)
    return path


def run(codes: list[str], out_dir: Path) -> pd.DataFrame:
    """Fetch every code, save the CSVs and return the fetch-log DataFrame."""
    session = requests.Session()
    session.headers.update({"User-Agent": "bluestock-mf-capstone/1.0 (educational project)"})
    log: list[dict] = []

    for code in codes:
        label = SCHEMES.get(code, code)
        print(f"Fetching {code} - {label} ...")
        entry = {"amfi_code": code, "status": "FAILED", "rows": 0, "first_date": "",
                 "last_date": "", "latest_nav": "", "scheme_name": "", "fund_house": "",
                 "scheme_category": "", "file": "", "error": ""}
        try:
            payload = fetch_scheme(code, session)
            meta, df = parse_nav_payload(payload, code)
            path = save_raw_csv(df, code, out_dir)
            entry.update(
                status="OK", rows=len(df), first_date=df["date"].min().date(),
                last_date=df["date"].max().date(), latest_nav=df["nav"].iloc[-1],
                scheme_name=meta.get("scheme_name", ""), fund_house=meta.get("fund_house", ""),
                scheme_category=meta.get("scheme_category", ""), file=path.name,
            )
            print(f"  OK  {len(df):,} rows, {entry['first_date']} -> {entry['last_date']}, "
                  f"latest NAV {entry['latest_nav']:.4f}  -> {path.name}")
        except (RuntimeError, ValueError) as exc:
            entry["error"] = str(exc)
            print(f"  FAILED: {exc}")
        log.append(entry)
        time.sleep(0.5)  # be polite to the free API

    log_df = pd.DataFrame(log)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_df.to_csv(out_dir / "live_nav_fetch_log.csv", index=False)
    return log_df


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fetch live NAV history from mfapi.in.")
    ap.add_argument("--codes", nargs="+", default=list(SCHEMES),
                    help="AMFI scheme codes to fetch (default: the 6 key schemes)")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="where to save the CSVs")
    args = ap.parse_args(argv)

    log_df = run([str(c) for c in args.codes], args.out_dir)
    ok = int((log_df["status"] == "OK").sum())
    print(f"\nDone: {ok}/{len(log_df)} schemes fetched. Log: {args.out_dir / 'live_nav_fetch_log.csv'}")
    return 0 if ok == len(log_df) else 1


if __name__ == "__main__":
    sys.exit(main())
