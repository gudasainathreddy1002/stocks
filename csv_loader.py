"""
Local NSE CSV file loader for ALPHA-30 MACRO GATE.

Reads index history and FII/DII exports downloaded from nseindia.com
when live API access is blocked or unreliable.
"""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

_FII_CATEGORY_RE = re.compile(r"FII|FPI", re.IGNORECASE)


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip whitespace from column names."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _parse_nse_date(value: str) -> Optional[pd.Timestamp]:
    """Parse NSE date strings like 29-MAY-2026 or 29-May-2026."""
    if pd.isna(value) or not str(value).strip():
        return None
    text = str(value).strip()
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return pd.Timestamp(pd.to_datetime(text, format=fmt))
        except (ValueError, TypeError):
            continue
    try:
        return pd.Timestamp(pd.to_datetime(text, dayfirst=True))
    except (ValueError, TypeError):
        return None


def _find_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """Find first matching column name (case-insensitive)."""
    lower_map = {c.lower(): c for c in df.columns}
    for name in candidates:
        if name.lower() in lower_map:
            return lower_map[name.lower()]
    return None


def load_nse_index_csv(path: Path) -> pd.Series:
    """
    Load NSE index historical CSV (Date, Open, High, Low, Close, ...).

    Args:
        path: Path to CSV file exported from nseindia.com.

    Returns:
        Series of closing prices indexed by date (oldest first).

    Raises:
        FileNotFoundError: If path does not exist.
        ValueError: If required columns are missing or file is empty.
    """
    if not path.exists():
        raise FileNotFoundError(f"Index CSV not found: {path}")

    df = _normalize_columns(pd.read_csv(path))
    date_col = _find_column(df, ["Date", "DATE", "Trade Date"])
    close_col = _find_column(df, ["Close", "CLOSE", "Close Price", "Last"])

    if date_col is None or close_col is None:
        raise ValueError(f"Index CSV must have Date and Close columns: {path}")

    records: List[tuple] = []
    for _, row in df.iterrows():
        dt = _parse_nse_date(row[date_col])
        if dt is None:
            continue
        try:
            close = float(str(row[close_col]).replace(",", "").strip())
        except (TypeError, ValueError):
            continue
        records.append((dt, close))

    if not records:
        raise ValueError(f"No valid rows in index CSV: {path}")

    records.sort(key=lambda x: x[0])
    series = pd.Series([r[1] for r in records], index=[r[0] for r in records])
    logger.info("Loaded %d rows from index CSV: %s", len(series), path.name)
    return series


def load_fii_dii_csv(path: Path) -> List[Dict[str, Any]]:
    """
    Load FII/DII trading CSV.

    Supports:
      - NSE export: Category, Date, Buy/Sell/Net Value columns
      - Daily summary: Date, FII_Net_Cr (and optional DII_Net_Cr)

    Returns:
        List of FII daily records sorted newest-first.
    """
    if not path.exists():
        raise FileNotFoundError(f"FII/DII CSV not found: {path}")

    df = _normalize_columns(pd.read_csv(path))
    date_col = _find_column(df, ["Date", "DATE", "Trade Date"])
    if date_col is None:
        raise ValueError(f"FII/DII CSV must have a Date column: {path}")

    # Format A: one row per day with FII_Net_Cr (user export)
    fii_net_col = _find_column(
        df,
        ["FII_Net_Cr", "FII Net Cr", "FII_Net", "FII Net (Cr)", "FII Net"],
    )
    if fii_net_col is not None:
        records = _parse_fii_daily_rows(df, date_col, fii_net_col)
        if records:
            logger.info("Loaded %d FII daily rows (FII_Net_Cr format): %s", len(records), path.name)
            return records

    # Format B: NSE Category / Net Value table
    category_col = _find_column(df, ["Category", "CATEGORY", "Type"])
    net_col = _find_column(
        df,
        [
            "Net Value (₹ Crores)",
            "Net Value(₹ Crores)",
            "NET VALUE (₹ Crores)",
            "Net Value",
            "Net",
            "Net Buy/Sell (₹ Cr)",
        ],
    )
    if net_col is None:
        raise ValueError(f"FII/DII CSV must have FII_Net_Cr or Net Value columns: {path}")

    records: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        if category_col is not None:
            category = str(row[category_col]).strip()
            if not _FII_CATEGORY_RE.search(category):
                continue

        date_str = str(row[date_col]).strip()
        dt = _parse_nse_date(date_str)
        if dt is None:
            continue

        try:
            net = float(str(row[net_col]).replace(",", "").strip())
        except (TypeError, ValueError):
            continue

        records.append({"date": dt.strftime("%d-%b-%Y"), "net_crores": net, "_sort": dt})

    if not records:
        raise ValueError(f"No FII/FPI records found in CSV: {path}")

    records.sort(key=lambda x: x["_sort"], reverse=True)
    for r in records:
        del r["_sort"]

    logger.info("Loaded %d FII records from CSV: %s", len(records), path.name)
    return records


def _parse_fii_daily_rows(df: pd.DataFrame, date_col: str, net_col: str) -> List[Dict[str, Any]]:
    """Parse one-row-per-day FII net flow CSV."""
    records: List[Dict[str, Any]] = []
    dii_col = _find_column(df, ["DII_Net_Cr", "DII Net Cr", "DII_Net"])
    combined_col = _find_column(df, ["Net_Combined_Cr", "Net Combined Cr", "Combined_Net"])

    for _, row in df.iterrows():
        date_str = str(row[date_col]).strip()
        dt = _parse_nse_date(date_str)
        if dt is None:
            continue
        try:
            net = float(str(row[net_col]).replace(",", "").strip())
        except (TypeError, ValueError):
            continue
        entry: Dict[str, Any] = {"date": dt.strftime("%d-%b-%Y"), "net_crores": net, "_sort": dt}
        if dii_col is not None:
            try:
                entry["dii_net_crores"] = float(str(row[dii_col]).replace(",", "").strip())
            except (TypeError, ValueError):
                pass
        if combined_col is not None:
            try:
                entry["combined_net_crores"] = float(str(row[combined_col]).replace(",", "").strip())
            except (TypeError, ValueError):
                pass
        records.append(entry)

    if not records:
        return []

    records.sort(key=lambda x: x["_sort"], reverse=True)
    for r in records:
        del r["_sort"]
    return records


def load_breadth_csv(path: Path) -> Dict[str, Any]:
    """
    Load NSE advance/decline CSV (Date, Advances, Declines, Advance_Decline_Ratio).

    Uses the most recent trading day in the file for Filter 3.

    Returns:
        Dict with date, advances, declines, ratio, and ratio_history list.
    """
    if not path.exists():
        raise FileNotFoundError(f"Breadth CSV not found: {path}")

    df = _normalize_columns(pd.read_csv(path))
    date_col = _find_column(df, ["Date", "DATE", "Trade Date"])
    adv_col = _find_column(df, ["Advances", "Advance", "ADVANCES"])
    dec_col = _find_column(df, ["Declines", "Decline", "DECLINES"])
    ratio_col = _find_column(
        df,
        ["Advance_Decline_Ratio", "Advance Decline Ratio", "A/D Ratio", "Ratio"],
    )

    if date_col is None or adv_col is None or dec_col is None:
        raise ValueError(f"Breadth CSV must have Date, Advances, Declines: {path}")

    rows: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        dt = _parse_nse_date(row[date_col])
        if dt is None:
            continue
        try:
            advances = int(float(str(row[adv_col]).replace(",", "").strip()))
            declines = int(float(str(row[dec_col]).replace(",", "").strip()))
        except (TypeError, ValueError):
            continue
        if ratio_col is not None:
            try:
                ratio = float(str(row[ratio_col]).replace(",", "").strip())
            except (TypeError, ValueError):
                ratio = advances / declines if declines > 0 else float("inf")
        else:
            ratio = advances / declines if declines > 0 else float("inf")
        rows.append({
            "date": dt.strftime("%d-%b-%Y"),
            "_sort": dt,
            "advances": advances,
            "declines": declines,
            "ratio": ratio,
        })

    if not rows:
        raise ValueError(f"No valid breadth rows in CSV: {path}")

    rows.sort(key=lambda x: x["_sort"])
    latest = rows[-1]
    del latest["_sort"]
    history = [r["ratio"] for r in rows]
    logger.info(
        "Loaded breadth CSV %s: latest %s adv=%d dec=%d ratio=%.2f",
        path.name,
        latest["date"],
        latest["advances"],
        latest["declines"],
        latest["ratio"],
    )
    return {
        "date": latest["date"],
        "advances": latest["advances"],
        "declines": latest["declines"],
        "ratio": latest["ratio"],
        "ratio_history": history,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from config import FII_DII_CSV, NIFTY50_CSV

    if NIFTY50_CSV.exists():
        close = load_nse_index_csv(NIFTY50_CSV)
        print(f"Nifty CSV: {len(close)} rows, latest close={close.iloc[-1]:.2f}")
    else:
        print(f"Nifty CSV not found at {NIFTY50_CSV}")

    if FII_DII_CSV.exists():
        fii = load_fii_dii_csv(FII_DII_CSV)
        print(f"FII CSV: {len(fii)} records, latest={fii[0]}")
    else:
        print(f"FII CSV not found at {FII_DII_CSV} — download from nseindia.com/reports/fii-dii")
