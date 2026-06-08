# ALPHA-30 MACRO GATE — Project Reference

> **Purpose of this file:** Single source of truth for application logic, filter formulas, and tunable parameters.
> When you want to change a threshold, edit the **Parameter Registry** section below, then ask Cursor to:
> *"Review cursor.md and sync the filter changes into config.py and the codebase, then verify and restart."*

---

## Why We Are Building This

**ALPHA-30 MACRO GATE** is a rules-based **Layer 1 macro filter** for Indian equity market deployment. It answers one question on the last working day of each month:

> *Should we deploy capital into the market this month, and if so, how much?*

### Problem it solves

- Removes emotional / discretionary timing from monthly capital deployment
- Forces a consistent, auditable checklist before deploying ₹6,00,000 base capital
- Combines **trend**, **breadth**, **institutional flows**, and **volatility** into one dashboard
- Works offline from NSE CSV exports when live APIs are blocked (403 / proxy issues)

### What Layer 1 covers (completed)

Layer 1 = **6 macro filters** → binary / graded **GO / NO-GO decision** → capital amount.

| Layer | Status | Description |
|-------|--------|-------------|
| **Layer 1 — Macro Gate** | ✅ Complete | 6 filters, decision engine, Dash dashboard, local CSV pipeline |
| **Layer 3 — Smart Money Flows** | ✅ Complete | FII/DII/promoter flows, 90 F&O stocks |
| **Layer 4 — Derivatives Momentum** | ✅ Complete | F29/F30/F33 filters, MWPL ban list, 211 F&O stocks |
| **ALPHA PICKS** | ✅ Complete | Cross-layer L3+L4 tiers (7 + 20 conviction) |

Layer 1 does **not** pick individual stocks. It only decides **whether** and **how much** capital may be deployed based on market regime.

---

## Application Overview

| Item | Value |
|------|-------|
| Name | ALPHA-30 MACRO GATE |
| Stack | Python 3.10+, Dash (Plotly), pandas |
| Run | `python3 app.py` → http://localhost:8050 |
| Schedule | Last working day of month, 15:30 IST (APScheduler) |
| Data mode | `CSV_ONLY_MODE = True` (local NSE CSVs, no live API) |

### Architecture flow

```
Local CSV files (data/)
        ↓
csv_loader.py  →  parse NSE exports
        ↓
data_fetcher.py  →  fetch_all() builds DashboardData
        ↓
filters.py  →  evaluate_all_filters() → 6 FilterResults
        ↓
decision_engine.py  →  compute_decision() → FULL DEPLOY / CAUTION / DEFENSIVE / NO-GO
        ↓
app.py  →  Dash UI (cards, charts, decision banner)
```

### Key files

| File | Role |
|------|------|
| `cursor.md` | **This file** — logic, formulas, editable parameters |
| `config.py` | **Code constants** — must stay in sync with Parameter Registry below |
| `csv_loader.py` | Parses NSE index, FII/DII, breadth CSV formats |
| `data_fetcher.py` | Loads CSVs, builds `DashboardData`, optional API fallback |
| `filters.py` | Filter 1–6 evaluation logic |
| `decision_engine.py` | Capital deployment rules (priority order) |
| `app.py` | Dashboard UI and refresh callbacks |
| `verify_filter1.py` … `verify_filter5.py` | CLI checks per filter |
| `optimize_dma.py` | Scans DMA period / tolerance combinations |

---

## Data Sources (Layer 1)

All data currently loaded from `data/` when `CSV_ONLY_MODE = True`.

| Filter | CSV file | NSE export |
|--------|----------|------------|
| 1 — Nifty 50 | `data/nifty50.csv` | Nifty 50 historical index |
| 2 — Bank Nifty | `data/bank_nifty.csv` | NIFTY BANK historical index |
| 3 — Breadth | `data/advance_decline_april2026.csv` | Advance/Decline report |
| 4 — FII + DII | `data/fii_dii_last10_sessions.csv` | FII/DII trading activity |
| 5 & 6 — VIX | `data/hist_india_vix_-30-04-2026-to-30-05-2026.csv` | India VIX historical |

**Refresh cadence:** Replace CSV files with newer NSE exports, restart dashboard (`python3 app.py`).

---

## Parameter Registry (EDIT HERE)

> ⚠️ **Workflow:** Change values in this table first. Then ask Cursor to sync into `config.py` and verify.
> Do not edit `config.py` directly unless you also update this file.

### Capital deployment

| Parameter | Current value | Code constant (`config.py`) |
|-----------|---------------|----------------------------|
| Base capital (full deploy) | ₹6,00,000 | `BASE_CAPITAL = 600_000` |
| Defensive capital | ₹3,60,000 | `DEFENSIVE_CAPITAL = 360_000` |
| Defensive reduction | 40% | `DEFENSIVE_REDUCTION_PCT = 0.40` |

Formula for defensive capital:

```
DEFENSIVE_CAPITAL = BASE_CAPITAL × (1 − DEFENSIVE_REDUCTION_PCT)
                  = 600,000 × 0.60
                  = 360,000
```

### Filter 1 — Nifty 50 Trend

| Parameter | Current value | Code constant |
|-----------|---------------|---------------|
| DMA period | 85 trading days | `NIFTY_DMA_PERIOD = 85` |
| Pass mode | `tolerance` | `DMA_PASS_MODE = "tolerance"` |
| Tolerance below DMA | 4.0% | `DMA_PASS_TOLERANCE_PCT = 4.0` |

**Input:** Latest Nifty 50 close from `nifty50.csv`

**Formulas:**

```
DMA₈₅ = Simple Moving Average of last 85 closing prices

gap_pct = ((Close − DMA₈₅) / DMA₈₅) × 100

Pass floor (tolerance mode):
  pass_floor = DMA₈₅ × (1 − DMA_PASS_TOLERANCE_PCT / 100)
             = DMA₈₅ × 0.96

PASS if:
  strict mode     → Close > DMA₈₅
  tolerance mode  → gap_pct ≥ −4.0   (equivalently: Close ≥ pass_floor)

FAIL otherwise
```

**Strict mode alternative:** Set `DMA_PASS_MODE = "strict"` → requires `Close > DMA₈₅` with no tolerance.

### Filter 2 — Bank Nifty Trend

| Parameter | Current value | Code constant |
|-----------|---------------|---------------|
| DMA period | 45 trading days | `BANK_NIFTY_DMA_PERIOD = 45` |
| Pass mode | `tolerance` (shared) | `DMA_PASS_MODE` |
| Tolerance below DMA | 4.0% (shared) | `DMA_PASS_TOLERANCE_PCT` |

**Input:** Latest Bank Nifty close from `bank_nifty.csv`

**Formulas:** Same as Filter 1, but using 45-day DMA:

```
DMA₄₅ = SMA of last 45 Bank Nifty closes
gap_pct = ((Close − DMA₄₅) / DMA₄₅) × 100
PASS if gap_pct ≥ −4.0  (tolerance mode)
```

### Filter 3 — Market Breadth (Advance/Decline Ratio)

| Parameter | Current value | Code constant |
|-----------|---------------|---------------|
| A/D ratio threshold | 0.50 | `AD_RATIO_THRESHOLD = 0.5` |

**Input:** Latest row from breadth CSV (Date, Advances, Declines)

**Formulas:**

```
A/D Ratio = Advances / Declines    (if Declines = 0, handled as edge case in loader)

PASS if:  A/D Ratio > 0.50
FAIL if:  A/D Ratio ≤ 0.50
```

### Filter 4 — FII + DII Cash Market Flows (10-day)

| Parameter | Current value | Code constant |
|-----------|---------------|---------------|
| Lookback window | 10 trading sessions | `FII_LOOKBACK_DAYS = 10` |
| Pass threshold | Combined net > ₹0 Cr | (hardcoded `> 0` in `filters.py`) |

**Input:** Last 10 rows from `fii_dii_last10_sessions.csv`

**Formulas:**

```
FII_10d  = Σ (FII_Net_Cr) over last 10 sessions
DII_10d  = Σ (DII_Net_Cr) over last 10 sessions
Combined = FII_10d + DII_10d

PASS if:  Combined > 0
FAIL if:  Combined ≤ 0
```

> Note: Filter 4 uses **FII + DII combined**, not FII alone.

### Filter 5 — Volatility Gatekeeper (Full Allocation)

| Parameter | Current value | Code constant |
|-----------|---------------|---------------|
| Full allocation VIX ceiling | 18 | `VIX_FULL_ALLOCATION_MAX = 18` |

**Input:** Latest India VIX close from VIX CSV

**Rule:** India VIX must remain **below 18** for the portfolio to deploy **100%** of capital.

**Formula:**

```
PASS if:  VIX < 18
FAIL if:  VIX ≥ 18
```

Filter 5 is a **hard gate** for FULL DEPLOY. VIX between 18–25 still allows caution deploy if Filters 1–4 pass.

### Filter 6 — Volatility Risk Switch (Defensive Mode)

| Parameter | Current value | Code constant |
|-----------|---------------|---------------|
| Defensive trigger | VIX > 25 | `VIX_DEFENSIVE_MIN = 25` |
| Exposure reduction | 40% | `DEFENSIVE_REDUCTION_PCT = 0.40` |

**Input:** Same VIX value as Filter 5

**Rule:** If India VIX rises **above 25**, trigger defensive mechanism → reduce total portfolio exposure by **40%**.

**Formula:**

```
Status = PASS       if VIX ≤ 25   (no defensive action)
Status = WARNING    if 18 ≤ VIX ≤ 25   (caution zone, Filter 6 UI only)
Status = TRIGGERED  if VIX > 25   (defensive mode in decision engine)

defensive_triggered = (VIX > 25)
```

---

## Decision Engine (Layer 1 Output)

Evaluated in **priority order** (`decision_engine.py`):

| Priority | Condition | Decision | Capital |
|----------|-----------|----------|---------|
| 1 (highest) | Any of Filters **1–4** FAIL or DATA UNAVAILABLE | **DO NOT DEPLOY** | ₹0 |
| 2 | VIX **> 25** (Filter 6 triggered) | **DEFENSIVE MODE** | ₹3,60,000 |
| 3 | Filters **1–4** PASS and VIX in **[18, 25]** | **DEPLOY WITH CAUTION** | ₹6,00,000 |
| 4 | Filters **1–6** all PASS and VIX **< 18** | **FULL DEPLOY** | ₹6,00,000 |

### VIX zones (informational)

| Zone | VIX range | Meaning |
|------|-----------|---------|
| Green | VIX < 18 | Full allocation eligible |
| Orange | 18 ≤ VIX ≤ 25 | Caution — deploy allowed if core filters pass |
| Red | VIX > 25 | Defensive — 40% capital cut |

### Decision logic (pseudocode)

```python
if any(filter_1_to_4 in [FAIL, UNAVAILABLE]):
    return DO_NOT_DEPLOY, ₹0

if VIX > 25:
    return DEFENSIVE_MODE, ₹360,000

if filters_1_to_4_pass and 18 <= VIX <= 25:
    return DEPLOY_WITH_CAUTION, ₹600,000

if filters_1_to_6_pass and VIX < 18:
    return FULL_DEPLOY, ₹600,000
```

---

## Filter Status Summary (reference snapshot)

Last verified: **May 2026** (local CSV data)

| # | Filter | Latest reading | Status |
|---|--------|----------------|--------|
| 1 | Nifty 50 Trend | Close ~23,548 vs 85-DMA ~24,323 | PASS (4% tolerance) |
| 2 | Bank Nifty Trend | Close ~54,239 vs 45-DMA ~54,489 | PASS (4% tolerance) |
| 3 | Market Breadth | A/D ratio 0.64 | PASS |
| 4 | FII + DII (10d) | Combined +₹10,814 Cr | PASS |
| 5 | VIX Gatekeeper | VIX 16.19 | PASS |
| 6 | VIX Risk Switch | VIX 16.19 | PASS |

**Combined Layer 1 decision:** FULL DEPLOY — ₹6,00,000

> Re-run verify scripts after updating CSVs or parameters to refresh this snapshot.

---

## How to Change Filter Values (step-by-step)

1. **Edit this file** — update the **Parameter Registry** table(s) above
2. **Ask Cursor:**
   ```
   Review cursor.md and sync filter parameter changes into config.py
   and any affected logic in filters.py / decision_engine.py.
   Run verify scripts and restart the dashboard.
   ```
3. **Cursor should:**
   - Update `config.py` constants to match `cursor.md`
   - Check if formulas in `filters.py` / `decision_engine.py` need changes (e.g. new pass mode, different combined flow rule)
   - Run `python3 verify_filter1.py` … `verify_filter5.py`
   - Run `python3 decision_engine.py` for full decision check
   - Restart `python3 app.py`

### Parameters that require code changes beyond `config.py`

| Change type | Files likely affected |
|-------------|----------------------|
| New DMA period | `config.py`, possibly re-run `optimize_dma.py` |
| Switch strict ↔ tolerance | `config.py` only (`DMA_PASS_MODE`) |
| Change FII rule (e.g. FII-only) | `filters.py`, `data_fetcher.py`, this file |
| New filter / remove filter | `filters.py`, `decision_engine.py`, `app.py`, this file |
| New CSV format | `csv_loader.py`, `data/README.txt` |

---

## Verify & Run Commands

```bash
cd /Users/sreddy/alpha30_macro

# Per-filter checks
python3 verify_filter1.py   # Nifty 50 trend
python3 verify_filter2.py   # Bank Nifty trend
python3 verify_filter3.py   # Market breadth
python3 verify_filter4.py   # FII + DII flows
python3 verify_filter5.py   # India VIX (Filters 5 & 6)

# Full decision engine
python3 decision_engine.py

# DMA optimization (optional tuning)
python3 optimize_dma.py

# Dashboard
python3 app.py
# → http://localhost:8050
```

### Restart dashboard

```bash
# Kill existing process on port 8050, then:
python3 app.py
```

---

## Operational Settings

| Setting | Current value | Code constant |
|---------|---------------|---------------|
| CSV-only mode | `True` | `CSV_ONLY_MODE` |
| Dashboard host | `0.0.0.0` | `DASH_HOST` |
| Dashboard port | `8050` | `DASH_PORT` |
| Cache TTL | 15 minutes | `CACHE_TTL_SECONDS = 900` |
| Auto-schedule | 15:30 IST, last working day | `SCHEDULE_HOUR`, `SCHEDULE_MINUTE` |
| Timezone | Asia/Kolkata | `IST_TIMEZONE` |

---

## Future Layers (not built yet)

- **Layer 2 / 3:** Stock screening filters (Filter 7 D/E removed from app)
- **Layer 5+:** Position sizing, exit rules, rebalancing overlays

When adding new layers, extend this file with new sections and parameter tables before implementing code.

---

## Layer 3 — Smart Money Flows

> **Tab:** `Layer 3 — Smart Money` | Data: `data/Layer3_Institutional_Data.csv` (90 unique tickers)

### Signals

| Signal | Meaning |
|--------|---------|
| DUAL_ACCUMULATION | FII + DII both rising (strongest) |
| FII_ONLY / DII_ONLY | Single institutional buyer |
| MILD_ACCUMULATION | Small positive, below thresholds |
| DISTRIBUTION | Both declining (NATIONALUM) |

### Verify

```bash
python3 verify_layer3.py
```

---

## ALPHA PICKS — Cross-Layer Integration

> **Tab:** `🏆 ALPHA PICKS` | Merges Layer 3 + Layer 4 on `ticker`

| Tier | Rule | Count |
|------|------|-------|
| Tier 1 | L3 DUAL + L4 STRONG_BUY, pledge <10%, not BANNED | 7 |
| Tier 2 | L3 DUAL + L4 BUY, pledge <10%, not BANNED | 20 |
| Tier 3 | L3 PASS/BORDERLINE + L4 BUY/STRONG_BUY (remainder) | varies |

**Disqualified:** NUVAMA (pledge 62.8%), AMBER (MWPL BANNED)

### Code files

| File | Role |
|------|------|
| `layer3_ui.py` | Layer 3 dashboard |
| `alpha_picks_ui.py` | ALPHA PICKS tab |
| `cross_layer.py` | Merge + tier logic |

---

## Layer 4 — Derivatives & Momentum Dashboard

> **Tab in main app:** `Layer 4 — Derivatives Momentum` (same port 8050 as Layer 1)

### Objective

Screen 211 F&O stocks using derivatives momentum filters (F29 Cost of Carry, F30 Price-OI Matrix, F33 PCR) with MWPL ban enforcement. Data date: **29-May-2026 (Expiry Day)**.

### Data file

| File | Purpose |
|------|---------|
| `data/Layer4_Results_MWPL_Filtered.csv` | 211 stocks, 25 columns, pre-scored verdicts |

### Code files

| File | Role |
|------|------|
| `layer4_ui.py` | Layout builders, filter cards, tables, callbacks |
| `Layer4_Dashboard_Code_Prompt.md` | Full spec / prompt reference |
| `verify_layer4.py` | Validation checkpoints |

### Filters (F28 not scored on expiry day)

| Filter | Rule | Pass counts (29-May data) |
|--------|------|---------------------------|
| **F29 — Cost of Carry** | Positive CoC = futures premium = bullish | 175 PASS / 8 BORDERLINE / 28 FAIL |
| **F30 — Price-OI Matrix** | LONG_BUILDUP, SHORT_COVERING = pass | 46 PASS / 36 BORDERLINE / 129 FAIL |
| **F33 — Put-Call Ratio** | Healthy zone 0.7–1.1 | 102 PASS / 96 BORDERLINE / 13 FAIL |

### Verdict distribution

| Verdict | Count | Color |
|---------|-------|-------|
| STRONG_BUY | 17 | `#00d4aa` |
| BUY | 41 | `#3fb950` |
| CONDITIONAL | 55 | `#d29922` |
| WATCHLIST | 64 | `#8b949e` |
| AVOID | 32 | `#f85149` |
| BANNED | 2 | `#da3633` (AMBER, KAYNES — MWPL breach) |

### Verify

```bash
python3 verify_layer4.py
python3 app.py   # → Layer 4 tab at http://localhost:8050
```

---

## Disclaimer

This system is for **personal/educational use**. It implements rule-based macro screening only. It is **not financial advice**. Past filter passes do not guarantee future returns.
