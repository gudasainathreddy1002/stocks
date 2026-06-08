"""
Cross-layer merge logic for ALPHA PICKS (Layer 3 + Layer 4).
"""

from typing import Any, Dict, List

import pandas as pd

from layer3_ui import load_layer3_data
from layer4_ui import load_layer4_data

TIER1_EXPECTED = {
    "ANGELONE", "HYUNDAI", "KFINTECH", "MPHASIS", "PGEL", "VMM", "WAAREEENER",
}

TIER2_EXPECTED = {
    "ALKEM", "BLUESTARCO", "CAMS", "CDSL", "COFORGE", "HAL", "ICICIGI", "IEX",
    "INDIGO", "KALYANKJIL", "KEI", "LODHA", "NBCC", "PETRONET", "PHOENIXLTD",
    "POWERINDIA", "PREMIERENE", "TECHM", "TRENT", "YESBANK",
}


def merge_layer3_layer4(
    l3: pd.DataFrame | None = None,
    l4: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Inner join Layer 3 institutional data with Layer 4 derivatives."""
    l3_df = l3 if l3 is not None else load_layer3_data()
    l4_df = l4 if l4 is not None else load_layer4_data()
    return l3_df.merge(l4_df, on="ticker", how="inner", suffixes=("_l3", "_l4"))


def compute_alpha_tiers(merged: pd.DataFrame | None = None) -> Dict[str, Any]:
    """
    Compute Alpha Pick tiers and disqualified stocks.

    Returns dict with tier1, tier2, tier3 DataFrames, disqualified list, overlap stats.
    """
    df = merged if merged is not None else merge_layer3_layer4()

    clean = (df["mwpl_status"] != "BANNED") & (df["pledged_pct"] < 10)

    tier1 = df[
        (df["l3a_signal"] == "DUAL_ACCUMULATION")
        & (df["layer4_verdict"] == "STRONG_BUY")
        & clean
    ].copy()

    tier2 = df[
        (df["l3a_signal"] == "DUAL_ACCUMULATION")
        & (df["layer4_verdict"] == "BUY")
        & clean
    ].copy()

    tier1_tickers = set(tier1["ticker"])
    tier2_tickers = set(tier2["ticker"])

    tier3 = df[
        (df["l3a_status"].isin(["PASS", "BORDERLINE"]))
        & (df["layer4_verdict"].isin(["STRONG_BUY", "BUY"]))
        & clean
        & (~df["ticker"].isin(tier1_tickers))
        & (~df["ticker"].isin(tier2_tickers))
    ].copy()

    all_alpha = tier1_tickers | tier2_tickers | set(tier3["ticker"])

    # Disqualified: blocked from Alpha despite L4 BUY+ institutional interest
    disqualified: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        if row["ticker"] in all_alpha:
            continue
        reasons: List[str] = []
        if row.get("mwpl_status") == "BANNED":
            reasons.append("MWPL BANNED")
        if float(row.get("pledged_pct", 0) or 0) >= 10:
            reasons.append(f"Pledged {row['pledged_pct']:.1f}%")
        if (
            reasons
            and row["layer4_verdict"] in ("STRONG_BUY", "BUY")
            and row["l3a_status"] in ("PASS", "BORDERLINE")
        ):
            disqualified.append({
                "ticker": row["ticker"],
                "layer4_verdict": row["layer4_verdict"],
                "l3a_signal": row["l3a_signal"],
                "pledged_pct": row.get("pledged_pct", 0),
                "mwpl_status": row.get("mwpl_status", ""),
                "reasons": "; ".join(reasons),
            })

    # L4-only BANNED stocks (e.g. AMBER — not in Layer 3 CSV)
    l4_df = load_layer4_data()
    l3_tickers = set(df["ticker"].unique())
    for _, row in l4_df[l4_df["layer4_verdict"] == "BANNED"].iterrows():
        if row["ticker"] in l3_tickers or row["ticker"] in all_alpha:
            continue
        disqualified.append({
            "ticker": row["ticker"],
            "layer4_verdict": row["layer4_verdict"],
            "l3a_signal": "N/A (not in L3)",
            "pledged_pct": 0,
            "mwpl_status": row.get("mwpl_status", "BANNED"),
            "reasons": row.get("mwpl_note", "MWPL BANNED") or "MWPL BANNED",
        })

    l3_pass = df[df["l3a_status"].isin(["PASS", "BORDERLINE"])]
    l4_buy_plus = df[df["layer4_verdict"].isin(["STRONG_BUY", "BUY"])]
    overlap = df[
        (df["l3a_status"].isin(["PASS", "BORDERLINE"]))
        & (df["layer4_verdict"].isin(["STRONG_BUY", "BUY"]))
    ]

    return {
        "merged": df,
        "tier1": tier1.sort_values("f29_coc_pct", ascending=False),
        "tier2": tier2.sort_values("f29_coc_pct", ascending=False),
        "tier3": tier3.sort_values("f29_coc_pct", ascending=False),
        "disqualified": disqualified,
        "overlap_count": len(overlap),
        "l3_pass_count": len(l3_pass),
        "l4_buy_plus_count": len(l4_buy_plus),
    }
