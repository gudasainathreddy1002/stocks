"""
Configuration constants for ALPHA-30 MACRO GATE dashboard.

All thresholds, API settings, colors, and deployment rules are defined here.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent
LOG_FILE = PROJECT_DIR / "alpha30_macro.log"
ENV_FILE = PROJECT_DIR / ".env"
DATA_DIR = PROJECT_DIR / "data"

# Local NSE CSV exports (download from nseindia.com when API is blocked)
NIFTY50_CSV = DATA_DIR / "nifty50.csv"
BANK_NIFTY_CSV = DATA_DIR / "bank_nifty.csv"
FII_DII_CSV = DATA_DIR / "fii_dii_last10_sessions.csv"
BREADTH_CSV = DATA_DIR / "advance_decline_april2026.csv"
VIX_CSV = DATA_DIR / "hist_india_vix_-30-04-2026-to-30-05-2026.csv"

# Layer 4 — derivatives & momentum (MWPL-filtered F&O)
LAYER4_CSV = DATA_DIR / "Layer4_Results_MWPL_Filtered.csv"
LAYER3_CSV = DATA_DIR / "Layer3_Institutional_Data.csv"

# When True, only use local CSV files — no Yahoo/NSE API calls.
# Set False once all CSV exports are in place (or for live API fallback).
CSV_ONLY_MODE = True

# ---------------------------------------------------------------------------
# Timezone
# ---------------------------------------------------------------------------
IST_TIMEZONE = "Asia/Kolkata"

# ---------------------------------------------------------------------------
# Scheduler
# ---------------------------------------------------------------------------
SCHEDULE_HOUR = 15
SCHEDULE_MINUTE = 30

# ---------------------------------------------------------------------------
# Capital deployment
# ---------------------------------------------------------------------------
BASE_CAPITAL = 600_000
DEFENSIVE_CAPITAL = 360_000  # 40% reduction from base
DEFENSIVE_REDUCTION_PCT = 0.40

# ---------------------------------------------------------------------------
# Filter thresholds
# ---------------------------------------------------------------------------
NIFTY_DMA_PERIOD = 85
BANK_NIFTY_DMA_PERIOD = 45

# Trend filter pass rule:
#   strict     → close must be above DMA
#   tolerance  → close may be up to DMA_PASS_TOLERANCE_PCT below DMA and still pass
DMA_PASS_MODE = "tolerance"
DMA_PASS_TOLERANCE_PCT = 4.0  # min ~3.2% needed for 85/45 on current data; 4% gives cushion
AD_RATIO_THRESHOLD = 0.5
FII_LOOKBACK_DAYS = 10
VIX_FULL_ALLOCATION_MAX = 18
VIX_DEFENSIVE_MIN = 25

# ---------------------------------------------------------------------------
# Yahoo Finance tickers
# ---------------------------------------------------------------------------
TICKER_NIFTY_50 = "^NSEI"
TICKER_BANK_NIFTY = "^NSEBANK"
TICKER_INDIA_VIX = "^INDIAVIX"
YFINANCE_PERIOD = "1y"

# ---------------------------------------------------------------------------
# NSE API
# ---------------------------------------------------------------------------
NSE_BASE_URL = "https://www.nseindia.com"
NSE_FII_DII_URL = f"{NSE_BASE_URL}/api/fiidiiTradeReact"
NSE_ALL_INDICES_URL = f"{NSE_BASE_URL}/api/allIndices"

NSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.nseindia.com/",
    "Connection": "keep-alive",
}

# ---------------------------------------------------------------------------
# API retry and cache
# ---------------------------------------------------------------------------
API_MAX_RETRIES = 3
API_RETRY_DELAY_SECONDS = 5
CACHE_TTL_SECONDS = 900  # 15 minutes

# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
DASH_HOST = "0.0.0.0"
DASH_PORT = 8050
DASH_DEBUG = False

# ---------------------------------------------------------------------------
# UI colors (dark theme)
# ---------------------------------------------------------------------------
COLOR_BACKGROUND = "#0d1117"
COLOR_CARD = "#161b22"
COLOR_BORDER = "#30363d"
COLOR_TEXT = "#c9d1d9"
COLOR_PASS = "#00d4aa"
COLOR_FAIL = "#ff4757"
COLOR_WARNING = "#ffa502"
COLOR_UNAVAILABLE = "#8b949e"
COLOR_MUTED = "#6e7681"

# ---------------------------------------------------------------------------
# Email (SMTP)
# ---------------------------------------------------------------------------
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587

# ---------------------------------------------------------------------------
# Market breadth fallback
# ---------------------------------------------------------------------------
NIFTY_500_SAMPLE_SIZE = 50  # Sample size for yfinance fallback proxy


if __name__ == "__main__":
    print("ALPHA-30 MACRO GATE — Configuration")
    print(f"Base capital: ₹{BASE_CAPITAL:,}")
    print(f"Defensive capital: ₹{DEFENSIVE_CAPITAL:,}")
    print(f"Nifty DMA period: {NIFTY_DMA_PERIOD}")
    print(f"Bank Nifty DMA period: {BANK_NIFTY_DMA_PERIOD}")
    print(f"A/D threshold: {AD_RATIO_THRESHOLD}")
    print(f"VIX full allocation max: {VIX_FULL_ALLOCATION_MAX}")
    print(f"VIX defensive min: {VIX_DEFENSIVE_MIN}")
    print(f"Schedule: last working day at {SCHEDULE_HOUR}:{SCHEDULE_MINUTE:02d} IST")
