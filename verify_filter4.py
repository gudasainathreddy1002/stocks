#!/usr/bin/env python3
"""Step 4 — verify FII Filter 4 works from data/fii_dii_last10_sessions.csv."""

from config import FII_DII_CSV, FII_LOOKBACK_DAYS
from data_fetcher import DataFetcher
from filters import evaluate_fii_flows


def main() -> None:
    print("=" * 50)
    print(f"STEP 4: FII + DII CASH FLOWS (last {FII_LOOKBACK_DAYS} days) from CSV")
    print("=" * 50)

    if not FII_DII_CSV.exists():
        print(f"MISSING: {FII_DII_CSV}")
        print("Download from https://www.nseindia.com/reports/fii-dii")
        print("Save as data/fii_dii_last10_sessions.csv")
        return

    fetcher = DataFetcher()
    fii = fetcher.fetch_fii()

    if not fii.available:
        print(f"FAILED: {fii.error}")
        return

    class _Data:
        pass

    data = _Data()
    data.fii = fii
    result = evaluate_fii_flows(data)

    print(f"CSV file    : {FII_DII_CSV.name}")
    flow_10d = (
        fii.combined_cumulative_10d
        if fii.has_dii
        else fii.cumulative_10d
    )
    print(f"FII 10-day sum      : ₹{fii.cumulative_10d:,.2f} Cr")
    if fii.has_dii:
        print(f"DII 10-day sum      : ₹{fii.dii_cumulative_10d:,.2f} Cr")
        print(f"FII + DII 10-day sum: ₹{flow_10d:,.2f} Cr")
    print(f"Trading days   : {len(fii.daily_flows)}")
    print(f"Status      : {result.status.value}")
    print(f"Message     : {result.message}")
    print()
    print("Latest daily flows (FII | DII | Combined):")
    for day in fii.daily_flows[:5]:
        line = f"  {day['date']}: FII ₹{day['net_crores']:,.2f} Cr"
        if "dii_net_crores" in day:
            line += f" | DII ₹{day['dii_net_crores']:,.2f} Cr"
        if "combined_net_crores" in day:
            line += f" | Combined ₹{day['combined_net_crores']:,.2f} Cr"
        print(line)


if __name__ == "__main__":
    main()
