#!/usr/bin/env python3
"""Step 1 — verify Nifty 50 Filter 1 works from data/nifty50.csv."""

from config import NIFTY50_CSV, NIFTY_DMA_PERIOD, TICKER_NIFTY_50
from data_fetcher import DataFetcher
from filters import evaluate_nifty_trend


def main() -> None:
    print("=" * 50)
    print(f"STEP 1: NIFTY 50 TREND ({NIFTY_DMA_PERIOD} DMA) from CSV")
    print("=" * 50)

    if not NIFTY50_CSV.exists():
        print(f"MISSING: {NIFTY50_CSV}")
        print("Export Nifty 50 history from NSE and save as data/nifty50.csv")
        return

    fetcher = DataFetcher()
    nifty = fetcher.fetch_index_trend(TICKER_NIFTY_50, NIFTY_DMA_PERIOD, "nifty_trend")

    if not nifty.available:
        print(f"FAILED: {nifty.error}")
        return

    # Minimal DashboardData-like object for filter evaluation
    class _Data:
        pass

    data = _Data()
    data.nifty = nifty
    result = evaluate_nifty_trend(data)

    print(f"CSV file : {NIFTY50_CSV.name}")
    print(f"Source   : {nifty.source}")
    print(f"Close    : {nifty.current_close:,.2f}")
    print(f"{NIFTY_DMA_PERIOD}-DMA  : {nifty.dma_value:,.2f}")
    print(f"Gap      : {result.gap_display}")
    print(f"Pass     : {result.details.get('pass_hint', 'N/A')}")
    print(f"Status   : {result.status.value}")
    print(f"Message  : {result.message}")
    print()
    if result.status.value == "FAIL":
        print(f"Note: FAIL means Nifty is below {NIFTY_DMA_PERIOD}-DMA — filter is WORKING correctly.")
        print("      The market does not pass this gate right now.")
    else:
        print(f"Filter 1 PASSED — Nifty is above {NIFTY_DMA_PERIOD}-DMA.")
    print()
    print("Next step: add data/fii_dii_last10_sessions.csv for Filter 4")


if __name__ == "__main__":
    main()
