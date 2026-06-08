#!/usr/bin/env python3
"""
Scan DMA period / tolerance combinations to find settings where Filters 1 & 2 pass.

Usage:
    python3 optimize_dma.py
    python3 optimize_dma.py --apply   # write best combo to config.py
"""

import argparse
import re
from pathlib import Path

from config import BANK_NIFTY_CSV, NIFTY50_CSV, PROJECT_DIR
from csv_loader import load_nse_index_csv


def sma(series, period: int) -> float:
    return float(series.tail(period).mean())


def gap_pct(close: float, dma: float) -> float:
    return ((close - dma) / dma) * 100 if dma else 0.0


def strict_pass(close: float, dma: float) -> bool:
    return close > dma


def tolerance_pass(gap: float, tol: float) -> bool:
    return gap >= -tol


def scan(
    nifty,
    bank,
    nifty_periods: range,
    bank_periods: range,
    tolerances: list,
) -> list:
    nc, bc = float(nifty.iloc[-1]), float(bank.iloc[-1])
    rows = []

    for np in nifty_periods:
        if np >= len(nifty):
            continue
        nd = sma(nifty, np)
        ng = gap_pct(nc, nd)
        for bp in bank_periods:
            if bp >= len(bank):
                continue
            bd = sma(bank, bp)
            bg = gap_pct(bc, bd)
            for tol in tolerances:
                mode = "strict" if tol == 0 else "tolerance"
                if tol == 0:
                    ok = strict_pass(nc, nd) and strict_pass(bc, bd)
                else:
                    ok = tolerance_pass(ng, tol) and tolerance_pass(bg, tol)
                if ok:
                    rows.append({
                        "mode": mode,
                        "tolerance": tol,
                        "nifty_period": np,
                        "bank_period": bp,
                        "nifty_gap": ng,
                        "bank_gap": bg,
                        "score": np + bp,
                    })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Optimize DMA filter combinations")
    parser.add_argument("--apply", action="store_true", help="Update config.py with best pick")
    args = parser.parse_args()

    nifty = load_nse_index_csv(NIFTY50_CSV)
    bank = load_nse_index_csv(BANK_NIFTY_CSV)
    nc, bc = float(nifty.iloc[-1]), float(bank.iloc[-1])

    print(f"Nifty close {nc:,.2f}  |  Bank Nifty close {bc:,.2f}\n")

    # Strict scan
    strict_rows = scan(nifty, bank, range(1, 101), range(1, 101), [0])
    print(f"Strict (close > DMA): {len(strict_rows)} combos where BOTH pass")
    if strict_rows:
        for r in sorted(strict_rows, key=lambda x: -x["score"])[:5]:
            print(f"  Nifty {r['nifty_period']:3d} + Bank {r['bank_period']:2d}")
    else:
        print("  None — Nifty is below SMA for every period 1–100 on this CSV.")

    print()
    tol_rows = scan(
        nifty, bank,
        range(5, 101, 5),
        range(5, 51, 5),
        [0.5, 1.0, 1.5, 2.0, 3.0, 3.5, 4.0, 5.0, 6.0],
    )
    by_tol = {}
    for r in tol_rows:
        by_tol.setdefault(r["tolerance"], []).append(r)

    print("Tolerance mode (pass if within X% below DMA):")
    for tol in sorted(by_tol):
        best = max(by_tol[tol], key=lambda x: x["score"])
        print(
            f"  {tol:4.1f}% tol → {len(by_tol[tol]):4d} combos  |  "
            f"best stability: Nifty {best['nifty_period']:3d} + Bank {best['bank_period']:2d}  "
            f"(gaps {best['nifty_gap']:+.2f}% / {best['bank_gap']:+.2f}%)"
        )

    # Best: highest period sum with tolerance <= 5%
    candidates = [r for r in tol_rows if r["tolerance"] <= 5.0]
    if not candidates:
        print("\nNo tolerance combo found.")
        return

    best = max(candidates, key=lambda x: (x["score"], -x["tolerance"]))
    print("\n=== RECOMMENDED (both PASS, longest periods, tol ≤ 5%) ===")
    print(f"  NIFTY_DMA_PERIOD      = {best['nifty_period']}")
    print(f"  BANK_NIFTY_DMA_PERIOD = {best['bank_period']}")
    print(f"  DMA_PASS_MODE         = tolerance")
    print(f"  DMA_PASS_TOLERANCE_PCT = {best['tolerance']}")
    print(f"  Gaps: Nifty {best['nifty_gap']:+.2f}%  Bank {best['bank_gap']:+.2f}%")

    if args.apply:
        config_path = PROJECT_DIR / "config.py"
        text = config_path.read_text()
        text = re.sub(r"NIFTY_DMA_PERIOD = \d+", f"NIFTY_DMA_PERIOD = {best['nifty_period']}", text)
        text = re.sub(r"BANK_NIFTY_DMA_PERIOD = \d+", f"BANK_NIFTY_DMA_PERIOD = {best['bank_period']}", text)
        text = re.sub(r'DMA_PASS_MODE = "[^"]+"', 'DMA_PASS_MODE = "tolerance"', text)
        text = re.sub(
            r"DMA_PASS_TOLERANCE_PCT = [\d.]+",
            f"DMA_PASS_TOLERANCE_PCT = {best['tolerance']}",
            text,
        )
        config_path.write_text(text)
        print(f"\nApplied to {config_path}")


if __name__ == "__main__":
    main()
