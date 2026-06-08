#!/usr/bin/env python3
"""Validate Layer 3 and ALPHA PICKS checkpoints."""

from cross_layer import TIER1_EXPECTED, TIER2_EXPECTED, compute_alpha_tiers
from layer3_ui import load_layer3_data, _l3_summary

VERDICT_CHECKS = {
    "NATIONALUM": ("DISTRIBUTION", "l3a_signal"),
    "NUVAMA": (62.8, "pledged_pct"),
    "INDUSINDBK": (50.9, "pledged_pct"),
    "IDFCFIRSTB": (12.1, "fii_change_qoq"),
    "VOLTAS": (18.4, "fii_change_qoq"),
}


def main() -> None:
    l3 = load_layer3_data()
    summary = _l3_summary(l3)
    tiers = compute_alpha_tiers()
    mismatches = 0

    print("=" * 60)
    print("LAYER 3 + ALPHA PICKS VALIDATION")
    print("=" * 60)

    print(f"\nL3 dual accumulation: {summary['dual']} (90 unique tickers in file)")

    nat = l3[l3["ticker"] == "NATIONALUM"]
    if len(nat) and nat.iloc[0]["l3a_signal"] == "DISTRIBUTION":
        print("NATIONALUM: DISTRIBUTION ✓")
    else:
        print("NATIONALUM: FAIL ✗")
        mismatches += 1

    for ticker, (expected, col) in VERDICT_CHECKS.items():
        row = l3[l3["ticker"] == ticker]
        if row.empty:
            print(f"{ticker}: MISSING ✗")
            mismatches += 1
            continue
        val = row.iloc[0][col]
        if col == "l3a_signal":
            ok = val == expected
        else:
            ok = abs(float(val) - float(expected)) < 0.15
        print(f"{ticker} {col}={val} (expected {expected}) {'✓' if ok else '✗'}")
        if not ok:
            mismatches += 1

    t1 = set(tiers["tier1"]["ticker"])
    t2 = set(tiers["tier2"]["ticker"])
    print(f"\nTier 1: {len(t1)} stocks — match expected: {t1 == TIER1_EXPECTED}")
    print(f"Tier 2: {len(t2)} stocks — match expected: {t2 == TIER2_EXPECTED}")
    if t1 != TIER1_EXPECTED or t2 != TIER2_EXPECTED:
        mismatches += 1
        print(f"  T1 diff: {t1 ^ TIER1_EXPECTED}")
        print(f"  T2 diff: {t2 ^ TIER2_EXPECTED}")

    disq_tickers = {d["ticker"] for d in tiers["disqualified"]}
    for banned in ("NUVAMA", "AMBER"):
        ok = banned in disq_tickers
        print(f"{banned} disqualified: {'✓' if ok else '✗'}")
        if not ok:
            mismatches += 1

    for name, tdf in [("tier1", tiers["tier1"]), ("tier2", tiers["tier2"]), ("tier3", tiers["tier3"])]:
        if len(tdf) and (tdf["pledged_pct"] >= 10).any():
            print(f"{name}: pledged > 10% found ✗")
            mismatches += 1
        if len(tdf) and (tdf["mwpl_status"] == "BANNED").any():
            print(f"{name}: BANNED found ✗")
            mismatches += 1

    print()
    if mismatches:
        print(f"FAILED: {mismatches} check(s)")
    else:
        print("All validations passed.")


if __name__ == "__main__":
    main()
