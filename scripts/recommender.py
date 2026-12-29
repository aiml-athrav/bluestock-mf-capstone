"""
recommender.py -- Bluestock MF Analytics Capstone (Advanced Analytics)

Simple Fund Recommender:
    Input: risk appetite (Low / Moderate / High)
    Output: Top 3 funds by Sharpe ratio within matching risk_grade.

Usage:
    python scripts/recommender.py --risk Moderate
    python scripts/recommender.py --risk High --top 3
    python scripts/recommender.py              # interactive prompt
"""

import argparse
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PERF_PATH = ROOT / "data" / "processed" / "07_scheme_performance.csv"

RISK_MAPPING = {
    "low": ["Low"],
    "moderate": ["Moderate", "Moderately High"],
    "high": ["High", "Very High"],
}


def recommend_funds(risk_appetite: str, top_n: int = 3, perf_path: Path = DEFAULT_PERF_PATH) -> pd.DataFrame:
    """Return top N mutual funds by Sharpe ratio for the given risk appetite."""
    key = risk_appetite.strip().lower()
    if key not in RISK_MAPPING:
        raise ValueError(f"Invalid risk appetite '{risk_appetite}'. Choose from: Low, Moderate, High.")

    df = pd.read_csv(perf_path)
    allowed_grades = RISK_MAPPING[key]
    filtered = df[df["risk_grade"].isin(allowed_grades)].copy()
    filtered = filtered.sort_values("sharpe_ratio", ascending=False).head(top_n)

    cols = [
        "amfi_code", "scheme_name", "fund_house", "category", "plan",
        "risk_grade", "sharpe_ratio", "return_3yr_pct", "expense_ratio_pct", "aum_crore"
    ]
    return filtered[cols].reset_index(drop=True)


def print_recommendations(risk_appetite: str, top_n: int = 3, perf_path: Path = DEFAULT_PERF_PATH) -> None:
    recs = recommend_funds(risk_appetite, top_n=top_n, perf_path=perf_path)
    print(f"\n=== Top {len(recs)} Recommended Funds for '{risk_appetite.title()}' Risk Appetite ===\n")
    print(recs.to_string(index=False))
    print()


def main():
    parser = argparse.ArgumentParser(description="Simple Mutual Fund Recommender by Risk Appetite.")
    parser.add_argument("--risk", type=str, help="Risk appetite: Low, Moderate, or High")
    parser.add_argument("--top", type=int, default=3, help="Number of funds to recommend (default: 3)")
    parser.add_argument("--data", type=Path, default=DEFAULT_PERF_PATH, help="Path to 07_scheme_performance.csv")
    args = parser.parse_args()

    risk = args.risk
    if not risk:
        risk = input("Enter your risk appetite (Low / Moderate / High): ").strip()

    print_recommendations(risk, top_n=args.top, perf_path=args.data)


if __name__ == "__main__":
    main()
