#!/usr/bin/env python3
"""Step 3 — verify Market Breadth Filter 3 from advance_decline CSV."""

from config import AD_RATIO_THRESHOLD, BREADTH_CSV
from data_fetcher import DataFetcher
from filters import evaluate_market_breadth


def main() -> None:
    print("=" * 50)
    print(f"STEP 3: MARKET BREADTH (A/D > {AD_RATIO_THRESHOLD})")
    print("=" * 50)

    if not BREADTH_CSV.exists():
        print(f"MISSING: {BREADTH_CSV}")
        print("Save NSE advance/decline export as data/advance_decline_april2026.csv")
        return

    fetcher = DataFetcher()
    breadth = fetcher.fetch_breadth()

    if not breadth.available:
        print(f"FAILED: {breadth.error}")
        return

    class _Data:
        pass

    data = _Data()
    data.breadth = breadth
    result = evaluate_market_breadth(data)

    print(f"CSV file  : {BREADTH_CSV.name}")
    print(f"Source    : {breadth.source}")
    print(f"Advances  : {breadth.advances:,}")
    print(f"Declines  : {breadth.declines:,}")
    print(f"A/D Ratio : {breadth.ratio:.2f}")
    print(f"Threshold : > {AD_RATIO_THRESHOLD}")
    print(f"Status    : {result.status.value}")
    print(f"Message   : {result.message}")
    if result.details.get("pass_hint"):
        print(f"Pass hint : {result.details['pass_hint']}")


if __name__ == "__main__":
    main()
