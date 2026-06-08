# ALPHA-30 MACRO GATE

**NSE Market Regime Dashboard** — monitors 6 macro-level market filters for the Indian stock market and produces a binary GO / NO-GO capital deployment decision on the last working day of each month.

---

## Overview

ALPHA-30 MACRO GATE evaluates:

1. **Nifty 50 Trend** — Close within 4% of 85-day SMA (or above)
2. **Bank Nifty Trend** — Close within 4% of 45-day SMA (or above)
3. **Market Breadth** — Advance/Decline Ratio > 0.50
4. **FII + DII Cash Flows** — 10-day cumulative net FII + DII flow > 0
5. **Volatility Gate** — India VIX < 18
6. **Volatility Risk Switch** — Defensive mode if VIX > 25

Based on these filters, it decides whether to deploy **₹6,00,000** (full), **₹3,60,000** (defensive), or **₹0** (do not deploy).

---

## Requirements

- Python 3.10+
- Internet access (Yahoo Finance + NSE India API)

---

## Setup

### 1. Install dependencies

```bash
cd alpha30_macro
pip install -r requirements.txt
```

### 2. Configure email notifications (optional)

```bash
cp .env.example .env
```

Edit `.env` with your Gmail credentials:

```
SENDER_EMAIL=your_gmail@gmail.com
SENDER_PASSWORD=your_app_password
RECIPIENT_EMAIL=your_email@gmail.com
```

> Use a [Gmail App Password](https://support.google.com/accounts/answer/185833), not your regular password. If email is not configured, the dashboard runs normally and skips notifications with a log warning.

### 3. Add local NSE CSV files (recommended if API is blocked)

The dashboard reads CSV exports from nseindia.com before calling live APIs.

```bash
mkdir -p data
# Copy your Nifty 50 export:
cp ~/Downloads/NIFTY*.csv data/nifty50.csv

# Download FII/DII from https://www.nseindia.com/reports/fii-dii
# Save as data/fii_dii.csv
```

See `data/README.txt` for column format and optional Bank Nifty CSV.

### 4. Run the dashboard

```bash
python app.py
```

### 5. Open in browser

Navigate to: **http://localhost:8050**

The dashboard runs continuously in the background. The scheduler auto-triggers on the **last working day of each month at 3:30 PM IST**. Use the **REFRESH NOW** button for manual updates anytime.

---

## Project Structure

```
alpha30_macro/
├── app.py                  # Main Dash app, layout, callbacks
├── data_fetcher.py         # API calls and data processing
├── filters.py              # Filter logic and pass/fail evaluation
├── decision_engine.py      # Capital deployment decision rules
├── scheduler.py            # APScheduler setup and job definitions
├── notifier.py             # Email notification system
├── utils.py                # Indian number formatter, date helpers
├── config.py               # Constants, thresholds, settings
├── .env.example            # Template for environment variables
├── requirements.txt        # Python dependencies
└── README.md               # This file
```

---

## Decision Rules

| Rule | Condition | Decision | Capital |
|------|-----------|----------|---------|
| 1 | All 6 filters pass, VIX < 18 | FULL DEPLOY | ₹6,00,000 |
| 2 | Filters 1–4 pass, VIX 18–25 | DEPLOY WITH CAUTION | ₹6,00,000 |
| 3 | VIX > 25 | DEFENSIVE MODE | ₹3,60,000 |
| 4 | Any of Filters 1–4 fail | DO NOT DEPLOY | ₹0 |

---

## Data Sources

| Data | Primary Source | Fallback |
|------|---------------|----------|
| Nifty 50, Bank Nifty, VIX | Yahoo Finance (`yfinance`) | — |
| FII/DII flows | NSE India API | Manual check link |
| Market breadth (A/D) | NSE India API | YFinance proxy sample |

All API calls include 3× retry with 5-second delay and 15-minute caching on manual refresh.

---

## Logging

Logs are written to `alpha30_macro.log` in the project directory at INFO level. Errors are logged with full stack traces.

---

## Testing Individual Modules

Each module includes a standalone test block:

```bash
python config.py      # prints constants
python utils.py       # tests Indian formatting and date helpers
python data_fetcher.py
python filters.py
python decision_engine.py
python scheduler.py
python notifier.py
```

---

## Troubleshooting

**NSE API returns 403:** The dashboard automatically re-establishes the session. If NSE remains unavailable, FII data shows a manual check link and breadth uses a YFinance proxy.

**Insufficient yfinance data:** Filters show "DATA UNAVAILABLE" in grey without crashing the dashboard.

**Email not sending:** Verify `.env` credentials and that 2FA App Password is enabled on Gmail.

---

## License

For personal/educational use. Not financial advice.
