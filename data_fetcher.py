"""
Data fetching module for ALPHA-30 MACRO GATE.

Handles Yahoo Finance, NSE India API calls with retry logic, caching,
and graceful fallbacks.
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
import yfinance as yf

from config import (
    API_MAX_RETRIES,
    API_RETRY_DELAY_SECONDS,
    BANK_NIFTY_CSV,
    BANK_NIFTY_DMA_PERIOD,
    BREADTH_CSV,
    CACHE_TTL_SECONDS,
    CSV_ONLY_MODE,
    FII_DII_CSV,
    NIFTY50_CSV,
    NIFTY_DMA_PERIOD,
    NSE_ALL_INDICES_URL,
    NSE_BASE_URL,
    NSE_FII_DII_URL,
    NSE_HEADERS,
    TICKER_BANK_NIFTY,
    TICKER_INDIA_VIX,
    TICKER_NIFTY_50,
    VIX_CSV,
    YFINANCE_PERIOD,
)
from csv_loader import load_breadth_csv, load_fii_dii_csv, load_nse_index_csv
from utils import get_ist_now

logger = logging.getLogger(__name__)


def combined_daily_net(row: Dict[str, Any]) -> float:
    """FII + DII net flow for one session (uses Combined column if present)."""
    if row.get("combined_net_crores") is not None:
        return float(row["combined_net_crores"])
    return float(row.get("net_crores", 0)) + float(row.get("dii_net_crores", 0))


def sum_combined_flows(daily: List[Dict[str, Any]]) -> float:
    """Sum FII + DII net flows over the given trading days."""
    return sum(combined_daily_net(r) for r in daily)


@dataclass
class CacheEntry:
    """Cached data entry with timestamp."""

    data: Any
    timestamp: datetime


@dataclass
class IndexTrendData:
    """Historical index data with moving average."""

    ticker: str
    current_close: float
    dma_value: float
    dma_period: int
    gap_pct: float
    history: pd.Series
    timestamp: datetime
    available: bool = True
    source: str = "Yahoo Finance"
    error: Optional[str] = None


@dataclass
class VixData:
    """India VIX current value and history."""

    current_vix: float
    history: pd.Series
    timestamp: datetime
    available: bool = True
    source: str = "Yahoo Finance"
    error: Optional[str] = None


@dataclass
class BreadthData:
    """Market breadth advance/decline data."""

    advances: int
    declines: int
    ratio: float
    source: str
    timestamp: datetime
    available: bool = True
    error: Optional[str] = None
    history: List[float] = field(default_factory=list)


@dataclass
class FiiFlowData:
    """FII/DII cash market flow data."""

    daily_flows: List[Dict[str, Any]]
    cumulative_10d: float
    timestamp: datetime
    dii_cumulative_10d: float = 0.0
    combined_cumulative_10d: float = 0.0
    has_dii: bool = False
    available: bool = True
    source: str = "NSE API"
    error: Optional[str] = None
    manual_check_url: str = "https://www.nseindia.com/report-detail/fii-dii"


@dataclass
class DashboardData:
    """Aggregated dashboard data from all sources."""

    nifty: IndexTrendData
    bank_nifty: IndexTrendData
    vix: VixData
    breadth: BreadthData
    fii: FiiFlowData
    fetched_at: datetime


class DataFetcher:
    """
    Central data fetcher with caching, retries, and NSE session management.
    """

    def __init__(self) -> None:
        """Initialize fetcher with empty cache and NSE session."""
        self._cache: Dict[str, CacheEntry] = {}
        self._session: Optional[requests.Session] = None

    def _is_cache_valid(self, key: str) -> bool:
        """Check if cached entry is still within TTL."""
        if key not in self._cache:
            return False
        age = (get_ist_now() - self._cache[key].timestamp).total_seconds()
        return age < CACHE_TTL_SECONDS

    def _get_cached(self, key: str) -> Optional[Any]:
        """Return cached data if valid."""
        if self._is_cache_valid(key):
            logger.info("Cache hit for %s", key)
            return self._cache[key].data
        return None

    def _set_cache(self, key: str, data: Any) -> None:
        """Store data in cache with current timestamp."""
        self._cache[key] = CacheEntry(data=data, timestamp=get_ist_now())

    def clear_cache(self) -> None:
        """Clear all cached data (used on manual refresh)."""
        self._cache.clear()
        logger.info("Data cache cleared")

    def _retry_call(self, func, *args, **kwargs) -> Any:
        """
        Execute a function with retry logic.

        Args:
            func: Callable to execute.
            *args: Positional arguments.
            **kwargs: Keyword arguments.

        Returns:
            Function result.

        Raises:
            Last exception if all retries fail.
        """
        last_exc: Optional[Exception] = None
        for attempt in range(1, API_MAX_RETRIES + 1):
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Attempt %d/%d failed for %s: %s",
                    attempt,
                    API_MAX_RETRIES,
                    func.__name__,
                    exc,
                )
                if attempt < API_MAX_RETRIES:
                    time.sleep(API_RETRY_DELAY_SECONDS)
        raise last_exc  # type: ignore[misc]

    def _get_nse_session(self, force_new: bool = False) -> requests.Session:
        """
        Get or create NSE session with cookies established.

        Args:
            force_new: Force creation of a new session.

        Returns:
            Authenticated requests Session.
        """
        if force_new or self._session is None:
            self._session = requests.Session()
            self._session.headers.update(NSE_HEADERS)

        try:
            self._session.get(NSE_BASE_URL, timeout=15)
        except requests.RequestException as exc:
            logger.error("Failed to establish NSE session: %s", exc)
            if force_new:
                raise
        return self._session

    def _nse_get(self, url: str) -> requests.Response:
        """
        Make GET request to NSE API with session and re-auth on 401/403.

        Args:
            url: Full API URL.

        Returns:
            Response object.

        Raises:
            requests.RequestException on failure.
        """
        session = self._get_nse_session()
        response = session.get(url, timeout=20)

        if response.status_code in (401, 403):
            logger.warning("NSE returned %d, re-establishing session", response.status_code)
            session = self._get_nse_session(force_new=True)
            response = session.get(url, timeout=20)

        response.raise_for_status()
        return response

    def _download_yfinance(self, ticker: str) -> pd.DataFrame:
        """
        Download historical data from Yahoo Finance.

        Args:
            ticker: Yahoo Finance ticker symbol.

        Returns:
            DataFrame with OHLCV data.

        Raises:
            ValueError: If insufficient data returned.
        """
        df = yf.download(ticker, period=YFINANCE_PERIOD, progress=False, auto_adjust=True)

        if df.empty:
            raise ValueError(f"No data returned for {ticker}")

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        close_col = "Close" if "Close" in df.columns else "Adj Close"
        if close_col not in df.columns:
            raise ValueError(f"No close column in data for {ticker}")

        return df

    def _index_csv_path(self, ticker: str) -> Optional[Path]:
        """Return local CSV path for a Yahoo Finance index ticker, if configured."""
        mapping = {
            TICKER_NIFTY_50: NIFTY50_CSV,
            TICKER_BANK_NIFTY: BANK_NIFTY_CSV,
        }
        return mapping.get(ticker)

    def _expected_csv_name(self, ticker: str) -> str:
        """Return expected CSV filename for a ticker."""
        names = {
            TICKER_NIFTY_50: NIFTY50_CSV.name,
            TICKER_BANK_NIFTY: BANK_NIFTY_CSV.name,
        }
        return names.get(ticker, "index.csv")

    def _fetch_index_from_csv(
        self, ticker: str, dma_period: int, csv_path: Path
    ) -> IndexTrendData:
        """Build IndexTrendData from a local NSE index CSV export."""
        now = get_ist_now()
        close = load_nse_index_csv(csv_path)

        if len(close) < dma_period:
            raise ValueError(
                f"Insufficient CSV data for {ticker}: need {dma_period} rows, got {len(close)}"
            )

        current_close = float(close.iloc[-1])
        dma_value = float(close.tail(dma_period).mean())
        gap_pct = ((current_close - dma_value) / dma_value) * 100 if dma_value else 0.0

        return IndexTrendData(
            ticker=ticker,
            current_close=current_close,
            dma_value=dma_value,
            dma_period=dma_period,
            gap_pct=gap_pct,
            history=close.tail(60),
            timestamp=now,
            available=True,
            source=f"NSE CSV ({csv_path.name})",
        )

    def fetch_index_trend(
        self, ticker: str, dma_period: int, cache_key: str
    ) -> IndexTrendData:
        """
        Fetch index closing prices and compute simple moving average.

        Args:
            ticker: Yahoo Finance ticker.
            dma_period: Moving average period in days.
            cache_key: Cache key for this fetch.

        Returns:
            IndexTrendData with current price, DMA, and history.
        """
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        now = get_ist_now()
        csv_path = self._index_csv_path(ticker)
        if csv_path is not None and csv_path.exists():
            try:
                result = self._fetch_index_from_csv(ticker, dma_period, csv_path)
                self._set_cache(cache_key, result)
                logger.info(
                    "Loaded %s from CSV: close=%.2f, %d-DMA=%.2f, gap=%.2f%%",
                    ticker,
                    result.current_close,
                    dma_period,
                    result.dma_value,
                    result.gap_pct,
                )
                return result
            except Exception as exc:
                logger.warning("Local CSV failed for %s (%s)", ticker, exc)
                if CSV_ONLY_MODE:
                    return IndexTrendData(
                        ticker=ticker,
                        current_close=0.0,
                        dma_value=0.0,
                        dma_period=dma_period,
                        gap_pct=0.0,
                        history=pd.Series(dtype=float),
                        timestamp=now,
                        available=False,
                        source=f"NSE CSV ({csv_path.name})",
                        error=str(exc),
                    )

        if CSV_ONLY_MODE:
            fname = self._expected_csv_name(ticker)
            return IndexTrendData(
                ticker=ticker,
                current_close=0.0,
                dma_value=0.0,
                dma_period=dma_period,
                gap_pct=0.0,
                history=pd.Series(dtype=float),
                timestamp=now,
                available=False,
                source="CSV pending",
                error=f"Add data/{fname} — step-by-step CSV mode is on",
            )

        try:
            df = self._retry_call(self._download_yfinance, ticker)
            close = df["Close"].dropna()

            if len(close) < dma_period:
                raise ValueError(
                    f"Insufficient data for {ticker}: need {dma_period} rows, got {len(close)}"
                )

            current_close = float(close.iloc[-1])
            dma_value = float(close.tail(dma_period).mean())
            gap_pct = ((current_close - dma_value) / dma_value) * 100 if dma_value else 0.0

            result = IndexTrendData(
                ticker=ticker,
                current_close=current_close,
                dma_value=dma_value,
                dma_period=dma_period,
                gap_pct=gap_pct,
                history=close.tail(60),
                timestamp=now,
                available=True,
            )
            self._set_cache(cache_key, result)
            logger.info(
                "Fetched %s: close=%.2f, %d-DMA=%.2f, gap=%.2f%%",
                ticker,
                current_close,
                dma_period,
                dma_value,
                gap_pct,
            )
            return result

        except Exception as exc:
            logger.error("Failed to fetch index trend for %s: %s", ticker, exc)
            return IndexTrendData(
                ticker=ticker,
                current_close=0.0,
                dma_value=0.0,
                dma_period=dma_period,
                gap_pct=0.0,
                history=pd.Series(dtype=float),
                timestamp=now,
                available=False,
                error=str(exc),
            )

    def fetch_nifty_trend(self) -> IndexTrendData:
        """Fetch Nifty 50 trend with 85-day SMA."""
        return self.fetch_index_trend(TICKER_NIFTY_50, NIFTY_DMA_PERIOD, "nifty_trend")

    def fetch_bank_nifty_trend(self) -> IndexTrendData:
        """Fetch Bank Nifty trend with 45-day SMA."""
        return self.fetch_index_trend(
            TICKER_BANK_NIFTY, BANK_NIFTY_DMA_PERIOD, "bank_nifty_trend"
        )

    def fetch_vix(self) -> VixData:
        """
        Fetch current India VIX and recent history.

        Returns:
            VixData with current value and 30-day history.
        """
        cached = self._get_cached("vix")
        if cached is not None:
            return cached

        now = get_ist_now()

        if VIX_CSV.exists():
            try:
                close = load_nse_index_csv(VIX_CSV)
                if close.empty:
                    raise ValueError("No rows in VIX CSV")

                current_vix = float(close.iloc[-1])
                result = VixData(
                    current_vix=current_vix,
                    history=close.tail(30),
                    timestamp=now,
                    available=True,
                    source=f"NSE CSV ({VIX_CSV.name})",
                )
                self._set_cache("vix", result)
                logger.info(
                    "Loaded India VIX from CSV: %.2f (%s)",
                    current_vix,
                    VIX_CSV.name,
                )
                return result
            except Exception as exc:
                logger.error("Failed to load VIX CSV: %s", exc)
                if CSV_ONLY_MODE:
                    return VixData(
                        current_vix=0.0,
                        history=pd.Series(dtype=float),
                        timestamp=now,
                        available=False,
                        source=f"NSE CSV ({VIX_CSV.name})",
                        error=str(exc),
                    )

        if CSV_ONLY_MODE:
            return VixData(
                current_vix=0.0,
                history=pd.Series(dtype=float),
                timestamp=now,
                available=False,
                error=f"VIX CSV not found: {VIX_CSV}",
            )

        try:
            df = self._retry_call(self._download_yfinance, TICKER_INDIA_VIX)
            close = df["Close"].dropna()

            if close.empty:
                raise ValueError("No VIX data available")

            current_vix = float(close.iloc[-1])
            result = VixData(
                current_vix=current_vix,
                history=close.tail(30),
                timestamp=now,
                available=True,
            )
            self._set_cache("vix", result)
            logger.info("Fetched India VIX: %.2f", current_vix)
            return result

        except Exception as exc:
            logger.error("Failed to fetch VIX: %s", exc)
            return VixData(
                current_vix=0.0,
                history=pd.Series(dtype=float),
                timestamp=now,
                available=False,
                error=str(exc),
            )

    def fetch_breadth_nse(self) -> Tuple[int, int]:
        """
        Fetch advance/decline counts from NSE allIndices API.

        Returns:
            Tuple of (advances, declines).

        Raises:
            ValueError: If data cannot be parsed.
        """
        response = self._retry_call(self._nse_get, NSE_ALL_INDICES_URL)
        data = response.json()

        total_advances = 0
        total_declines = 0

        if isinstance(data, dict) and "data" in data:
            indices = data["data"]
        elif isinstance(data, list):
            indices = data
        else:
            raise ValueError("Unexpected NSE allIndices response format")

        for item in indices:
            if not isinstance(item, dict):
                continue
            adv = item.get("advances") or item.get("advance") or 0
            dec = item.get("declines") or item.get("decline") or 0
            try:
                total_advances += int(adv)
                total_declines += int(dec)
            except (TypeError, ValueError):
                continue

        if total_advances == 0 and total_declines == 0:
            raise ValueError("No advance/decline data in NSE response")

        return total_advances, total_declines

    def fetch_breadth_yfinance_fallback(self) -> Tuple[int, int]:
        """
        Fallback A/D proxy using sample Nifty 500 stocks via yfinance.

        Counts stocks where close > previous close as advances.

        Returns:
            Tuple of (advances, declines).
        """
        sample_tickers = [
            "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS",
            "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "KOTAKBANK.NS",
            "LT.NS", "AXISBANK.NS", "ASIANPAINT.NS", "MARUTI.NS", "TITAN.NS",
            "BAJFINANCE.NS", "SUNPHARMA.NS", "WIPRO.NS", "ULTRACEMCO.NS", "NESTLEIND.NS",
            "HCLTECH.NS", "POWERGRID.NS", "NTPC.NS", "TATAMOTORS.NS", "M&M.NS",
            "ADANIENT.NS", "JSWSTEEL.NS", "TECHM.NS", "INDUSINDBK.NS", "BAJAJFINSV.NS",
            "ONGC.NS", "COALINDIA.NS", "GRASIM.NS", "CIPLA.NS", "DRREDDY.NS",
            "EICHERMOT.NS", "BPCL.NS", "DIVISLAB.NS", "HEROMOTOCO.NS", "APOLLOHOSP.NS",
            "TATASTEEL.NS", "BRITANNIA.NS", "HINDALCO.NS", "SBILIFE.NS", "ADANIPORTS.NS",
            "PIDILITIND.NS", "TATACONSUM.NS", "BEL.NS", "DABUR.NS", "GODREJCP.NS",
        ]

        advances = 0
        declines = 0

        for ticker in sample_tickers:
            try:
                df = yf.download(ticker, period="5d", progress=False, auto_adjust=True)
                if df.empty or len(df) < 2:
                    continue
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                close = df["Close"].dropna()
                if len(close) >= 2:
                    if float(close.iloc[-1]) > float(close.iloc[-2]):
                        advances += 1
                    else:
                        declines += 1
            except Exception:
                continue

        if advances + declines == 0:
            raise ValueError("YFinance fallback could not compute breadth")

        return advances, declines

    def fetch_breadth(self) -> BreadthData:
        """
        Fetch market breadth with NSE primary and yfinance fallback.

        Returns:
            BreadthData with advances, declines, and A/D ratio.
        """
        cached = self._get_cached("breadth")
        if cached is not None:
            return cached

        now = get_ist_now()
        if BREADTH_CSV.exists():
            try:
                b = load_breadth_csv(BREADTH_CSV)
                result = BreadthData(
                    advances=b["advances"],
                    declines=b["declines"],
                    ratio=b["ratio"],
                    source=f"NSE CSV ({BREADTH_CSV.name}, {b['date']})",
                    timestamp=now,
                    available=True,
                    history=b["ratio_history"],
                )
                self._set_cache("breadth", result)
                logger.info(
                    "Breadth from CSV: adv=%d, dec=%d, ratio=%.2f",
                    b["advances"],
                    b["declines"],
                    b["ratio"],
                )
                return result
            except Exception as csv_exc:
                logger.warning("Breadth CSV load failed (%s)", csv_exc)
                if CSV_ONLY_MODE:
                    return BreadthData(
                        advances=0,
                        declines=0,
                        ratio=0.0,
                        source="CSV error",
                        timestamp=now,
                        available=False,
                        error=str(csv_exc),
                    )

        if CSV_ONLY_MODE:
            return BreadthData(
                advances=0,
                declines=0,
                ratio=0.0,
                source="CSV pending",
                timestamp=now,
                available=False,
                error=f"Add data/{BREADTH_CSV.name} for Filter 3",
            )

        try:
            advances, declines = self._retry_call(self.fetch_breadth_nse)
            source = "NSE India API"
            ratio = advances / declines if declines > 0 else float("inf")
            result = BreadthData(
                advances=advances,
                declines=declines,
                ratio=ratio,
                source=source,
                timestamp=now,
                available=True,
            )
            self._set_cache("breadth", result)
            logger.info("Breadth from NSE: adv=%d, dec=%d, ratio=%.2f", advances, declines, ratio)
            return result

        except Exception as nse_exc:
            logger.warning("NSE breadth failed (%s), trying yfinance fallback", nse_exc)
            try:
                advances, declines = self.fetch_breadth_yfinance_fallback()
                ratio = advances / declines if declines > 0 else float("inf")
                result = BreadthData(
                    advances=advances,
                    declines=declines,
                    ratio=ratio,
                    source="YFinance proxy (NSE unavailable)",
                    timestamp=now,
                    available=True,
                    error=f"NSE API unavailable — using proxy. Original: {nse_exc}",
                )
                self._set_cache("breadth", result)
                return result
            except Exception as fallback_exc:
                logger.error("Breadth fallback also failed: %s", fallback_exc)
                return BreadthData(
                    advances=0,
                    declines=0,
                    ratio=0.0,
                    source="Unavailable",
                    timestamp=now,
                    available=False,
                    error="NSE API unavailable — check manually at nseindia.com",
                )

    def fetch_fii_nse(self) -> List[Dict[str, Any]]:
        """
        Fetch FII/DII trading data from NSE API.

        Returns:
            List of daily FII flow records with date and net value in crores.
        """
        response = self._retry_call(self._nse_get, NSE_FII_DII_URL)
        data = response.json()

        records: List[Dict[str, Any]] = []

        if isinstance(data, dict):
            raw = data.get("data") or data.get("fiiDiiData") or []
        elif isinstance(data, list):
            raw = data
        else:
            raise ValueError("Unexpected FII/DII response format")

        for item in raw:
            if not isinstance(item, dict):
                continue
            category = str(item.get("category", "")).upper()
            if "FII" not in category and "FPI" not in category:
                continue

            date_str = item.get("date") or item.get("tradeDate") or ""
            net_val = item.get("netValue") or item.get("netBuySell") or item.get("net") or 0

            try:
                net_float = float(str(net_val).replace(",", ""))
            except (TypeError, ValueError):
                continue

            records.append({"date": date_str, "net_crores": net_float})

        if not records:
            raise ValueError("No FII records found in NSE response")

        records.sort(key=lambda x: x["date"], reverse=True)
        return records

    def fetch_fii(self) -> FiiFlowData:
        """
        Fetch FII cash market flows for last 10 trading sessions.

        Returns:
            FiiFlowData with daily breakdown and cumulative sum.
        """
        cached = self._get_cached("fii")
        if cached is not None:
            return cached

        now = get_ist_now()
        if FII_DII_CSV.exists():
            try:
                all_records = load_fii_dii_csv(FII_DII_CSV)
                daily = all_records[:10]
                cumulative = sum(r["net_crores"] for r in daily)
                has_dii = any("dii_net_crores" in r for r in daily)
                dii_cumulative = sum(r.get("dii_net_crores", 0) for r in daily) if has_dii else 0.0
                combined_cumulative = sum_combined_flows(daily)
                result = FiiFlowData(
                    daily_flows=daily,
                    cumulative_10d=cumulative,
                    dii_cumulative_10d=dii_cumulative,
                    combined_cumulative_10d=combined_cumulative,
                    has_dii=has_dii,
                    timestamp=now,
                    available=True,
                    source=f"NSE CSV ({FII_DII_CSV.name})",
                )
                self._set_cache("fii", result)
                logger.info(
                    "FII/DII 10-day from CSV: FII ₹%.2f Cr, DII ₹%.2f Cr, Combined ₹%.2f Cr",
                    cumulative,
                    dii_cumulative,
                    combined_cumulative,
                )
                return result
            except Exception as csv_exc:
                logger.warning("FII CSV load failed (%s)", csv_exc)
                if CSV_ONLY_MODE:
                    return FiiFlowData(
                        daily_flows=[],
                        cumulative_10d=0.0,
                        timestamp=now,
                        available=False,
                        error=str(csv_exc),
                    )

        if CSV_ONLY_MODE:
            return FiiFlowData(
                daily_flows=[],
                cumulative_10d=0.0,
                timestamp=now,
                available=False,
                error=f"Add data/{FII_DII_CSV.name} — coming in a later step",
            )

        try:
            all_records = self._retry_call(self.fetch_fii_nse)
            daily = all_records[:10]
            cumulative = sum(r["net_crores"] for r in daily)

            result = FiiFlowData(
                daily_flows=daily,
                cumulative_10d=cumulative,
                combined_cumulative_10d=cumulative,
                timestamp=now,
                available=True,
            )
            self._set_cache("fii", result)
            logger.info("FII 10-day cumulative: ₹%.2f Cr", cumulative)
            return result

        except Exception as exc:
            logger.error("Failed to fetch FII data: %s", exc)
            return FiiFlowData(
                daily_flows=[],
                cumulative_10d=0.0,
                timestamp=now,
                available=False,
                error=(
                    f"NSE API blocked — download FII/DII CSV from nseindia.com/reports/fii-dii "
                    f"and save as data/{FII_DII_CSV.name}"
                ),
            )

    def fetch_all(self, use_cache: bool = True) -> DashboardData:
        """
        Fetch all dashboard data from all sources.

        Args:
            use_cache: Whether to use cached data. Set False for forced refresh.

        Returns:
            DashboardData aggregate object.
        """
        if not use_cache:
            self.clear_cache()

        return DashboardData(
            nifty=self.fetch_nifty_trend(),
            bank_nifty=self.fetch_bank_nifty_trend(),
            vix=self.fetch_vix(),
            breadth=self.fetch_breadth(),
            fii=self.fetch_fii(),
            fetched_at=get_ist_now(),
        )


# Module-level singleton
_fetcher = DataFetcher()


def get_fetcher() -> DataFetcher:
    """Return the shared DataFetcher instance."""
    return _fetcher


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    fetcher = DataFetcher()
    data = fetcher.fetch_all(use_cache=False)
    print("Nifty:", data.nifty.current_close, "available:", data.nifty.available)
    print("Bank Nifty:", data.bank_nifty.current_close, "available:", data.bank_nifty.available)
    print("VIX:", data.vix.current_vix, "available:", data.vix.available)
    print("Breadth:", data.breadth.ratio, "source:", data.breadth.source)
    print("FII 10d:", data.fii.cumulative_10d, "available:", data.fii.available)
