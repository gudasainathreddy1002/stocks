#!/usr/bin/env python3
"""Validate Layer 4 MWPL-filtered results against spec checkpoints."""

from layer4_ui import _filter_summary, load_layer4_data

CHECKPOINTS = {
    "HDFCBANK": "AVOID",
    "ICICIBANK": None,  # not in strong buy list — banking N/A
    "INFY": "STRONG_BUY",
    "TCS": "STRONG_BUY",
    "LT": "STRONG_BUY",
    "RELIANCE": "BUY",
    "MARUTI": "PASS",  # verdict PASS? spec says PASS in strong buy table context — check STRONG_BUY not required
    "HINDUNILVR": None,
    "BAJAJ_AUTO": None,
    "NTPC": None,
    "VEDL": None,
    "ADANIENT": "BORDERLINE",  # verdict in OTHERS
    "JSWSTEEL": None,
    "BHARTIARTL": None,
    "TATAPOWER": None,
    "ADANIGREEN": None,
    "IDEA": None,
    "INDIGO": None,
    "ABFRL": None,
    "AMBER": "BANNED",
    "KAYNES": "BANNED",
}

# Explicit verdict checks from prompt
VERDICT_CHECKS = {
    "HDFCBANK": "AVOID",
    "INFY": "STRONG_BUY",
    "TCS": "STRONG_BUY",
    "LT": "STRONG_BUY",
    "RELIANCE": "BUY",
    "AMBER": "BANNED",
    "KAYNES": "BANNED",
}


def main() -> None:
    df = load_layer4_data()
    summary = _filter_summary(df)

    print("=" * 60)
    print("LAYER 4 VALIDATION")
    print("=" * 60)
    print(f"Total stocks: {summary['total']}")
    print(f"STRONG_BUY: {summary['strong_buy']} (expected 17)")
    print(f"BUY: {summary['buy']} (expected 41)")
    print(f"BANNED: {summary['banned']} (expected 2)")
    print()

    f29 = summary["f29"]
    f30 = summary["f30"]
    f33 = summary["f33"]
    print(f"F29 PASS/BORDERLINE/FAIL: {f29.get('PASS',0)}/{f29.get('BORDERLINE',0)}/{f29.get('FAIL',0)}")
    print("  expected: 175/8/28")
    print(f"F30 PASS/BORDERLINE/FAIL: {f30.get('PASS',0)}/{f30.get('BORDERLINE',0)}/{f30.get('FAIL',0)}")
    print("  expected: 46/36/129")
    print(f"F33 PASS/BORDERLINE/FAIL: {f33.get('PASS',0)}/{f33.get('BORDERLINE',0)}/{f33.get('FAIL',0)}")
    print("  expected: 102/96/13")
    print()

    strong = df[df["layer4_verdict"] == "STRONG_BUY"]
    print(f"STRONG_BUY table rows: {len(strong)} (expected 17)")
    print()

    mismatches = 0
    for ticker, expected in VERDICT_CHECKS.items():
        row = df[df["ticker"] == ticker]
        if row.empty:
            print(f"  {ticker}: MISSING ✗")
            mismatches += 1
            continue
        actual = row.iloc[0]["layer4_verdict"]
        ok = actual == expected
        if not ok:
            mismatches += 1
        print(f"  {ticker}: {actual} (expected {expected}) {'✓' if ok else '✗'}")

    # ADANIENT borderline verdict
    adani = df[df["ticker"] == "ADANIENT"]
    if not adani.empty:
        v = adani.iloc[0]["layer4_verdict"]
        ok = v != "STRONG_BUY" and v != "BUY"
        print(f"  ADANIENT not in buy lists: {v} {'✓' if ok else '✗'}")
        if not ok:
            mismatches += 1

    if summary["strong_buy"] != 17:
        mismatches += 1
    if len(strong) != 17:
        mismatches += 1
    if f29.get("PASS", 0) != 175:
        mismatches += 1

    print()
    if mismatches:
        print(f"FAILED: {mismatches} check(s)")
    else:
        print("All key validations passed.")


if __name__ == "__main__":
    main()
