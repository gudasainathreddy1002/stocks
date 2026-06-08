#!/usr/bin/env python3
"""Step 5 — verify India VIX Filters 5 & 6 from local CSV."""

from config import VIX_CSV, VIX_DEFENSIVE_MIN, VIX_FULL_ALLOCATION_MAX
from data_fetcher import DataFetcher
from filters import evaluate_vix_defensive, evaluate_vix_gate


def main() -> None:
    print("=" * 50)
    print("STEP 5 & 6: INDIA VIX (Volatility Gatekeeper + Risk Switch)")
    print("=" * 50)

    if not VIX_CSV.exists():
        print(f"MISSING: {VIX_CSV}")
        print("Export India VIX history from NSE and save to data/")
        return

    fetcher = DataFetcher()
    vix = fetcher.fetch_vix()

    if not vix.available:
        print(f"FAILED: {vix.error}")
        return

    class _Data:
        pass

    data = _Data()
    data.vix = vix

    f5 = evaluate_vix_gate(data)
    f6 = evaluate_vix_defensive(data)

    print(f"CSV file     : {VIX_CSV.name}")
    print(f"Source       : {vix.source}")
    print(f"Latest VIX   : {vix.current_vix:.2f}")
    print(f"History rows : {len(vix.history)}")
    print()
    print(f"Filter 5 rule: India VIX < {VIX_FULL_ALLOCATION_MAX} for 100% deploy")
    print(f"Filter 5     : {f5.status.value} — {f5.message}")
    print()
    print(f"Filter 6 rule: India VIX > {VIX_DEFENSIVE_MIN} → 40% exposure cut")
    print(f"Filter 6     : {f6.status.value} — {f6.message}")


if __name__ == "__main__":
    main()
