#!/usr/bin/env python3
"""Step 2 — verify Bank Nifty Filter 2 works from data/bank_nifty.csv."""

from config import BANK_NIFTY_CSV, BANK_NIFTY_DMA_PERIOD, TICKER_BANK_NIFTY
from data_fetcher import DataFetcher
from filters import evaluate_bank_nifty_trend


def main() -> None:
    print("=" * 50)
    print(f"STEP 2: BANK NIFTY TREND ({BANK_NIFTY_DMA_PERIOD} DMA) from CSV")
    print("=" * 50)

    if not BANK_NIFTY_CSV.exists():
        print(f"MISSING: {BANK_NIFTY_CSV}")
        print("Export NIFTY BANK history from NSE and save as data/bank_nifty.csv")
        return

    fetcher = DataFetcher()
    bank = fetcher.fetch_index_trend(
        TICKER_BANK_NIFTY, BANK_NIFTY_DMA_PERIOD, "bank_nifty_trend"
    )

    if not bank.available:
        print(f"FAILED: {bank.error}")
        return

    class _Data:
        pass

    data = _Data()
    data.bank_nifty = bank
    result = evaluate_bank_nifty_trend(data)

    print(f"CSV file : {BANK_NIFTY_CSV.name}")
    print(f"Source   : {bank.source}")
    print(f"Close    : {bank.current_close:,.2f}")
    print(f"{BANK_NIFTY_DMA_PERIOD}-DMA  : {bank.dma_value:,.2f}")
    print(f"Gap      : {result.gap_display}")
    print(f"Pass     : {result.details.get('pass_hint', 'N/A')}")
    print(f"Status   : {result.status.value}")
    print(f"Message  : {result.message}")
    print()
    if result.status.value == "FAIL":
        print(f"Note: FAIL means Bank Nifty is below {BANK_NIFTY_DMA_PERIOD}-DMA — filter is working.")
    else:
        print(f"Filter 2 PASSED — Bank Nifty is above {BANK_NIFTY_DMA_PERIOD}-DMA.")


if __name__ == "__main__":
    main()
