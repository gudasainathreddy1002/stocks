# CODE PROMPT — ALPHA-30 LAYER 4 DASHBOARD
# Give this to your coding agent along with the CSV file

---

## TASK

Build the **Layer 4: Derivatives & Momentum Dashboard** for the ALPHA-30 system.
This dashboard must match the existing Layer 1 Macro Gate dashboard already running
on Dash (Python Plotly Dash) at localhost:8050.

The Layer 1 dashboard uses:
- Dark theme (background: #0d1117, cards: #161b22, borders: #30363d)
- Teal/green accent (#00d4aa) for PASS badges and positive signals
- Red (#f85149) for FAIL badges
- Yellow/amber (#d29922) for BORDERLINE/WARNING
- Card-based layout with rounded corners
- Top banner showing overall deployment status
- Source attribution at bottom of each card

---

## INPUT FILE

**File:** `Layer4_Results_MWPL_Filtered.csv`
**Rows:** 211 F&O stocks
**Date:** 29-May-2026 (Expiry Day)

### Exact columns and types:

| Column | Type | Example | Description |
|--------|------|---------|-------------|
| ticker | str | ANGELONE | NSE stock symbol |
| spot_price | float | 337.3 | Cash market spot price |
| futures_close | float | 340.2 | Near-month futures close |
| prev_settle | float | 338.5 | Previous day settlement price |
| near_month_oi | int | 7832 | Near-month open interest (contracts) |
| next_month_oi | int | 239 | Next-month open interest |
| contracts_traded | int | 5492500 | Total contracts traded today |
| f28_rollover_pct | float | 3.0 | Rollover % (near to next month) |
| f28_status | str | EXPIRY_DAY | Rollover status (not scored on expiry) |
| f29_coc_pct | float | 0.86 | Cost of Carry % (futures premium) |
| f29_status | str | PASS | CoC filter result |
| f29_signal | str | FUTURES_PREMIUM | CoC signal label |
| f30_price_chg_pct | float | 0.5 | Daily price change % |
| f30_signal | str | LONG_BUILDUP | Price-OI matrix signal |
| f30_status | str | PASS | Price-OI filter result |
| call_oi | int | 5369 | Total call option open interest |
| put_oi | int | 3792 | Total put option open interest |
| f33_pcr | float | 0.706 | Put-Call Ratio |
| f33_status | str | PASS | PCR filter result |
| f33_signal | str | HEALTHY | PCR signal label |
| score | str | 3/3 | Filters passed out of 3 |
| layer4_verdict | str | STRONG_BUY | Final verdict |
| mwpl_status | str | CLEAR | MWPL ban status |
| mwpl_note | str | (blank) | Ban reason if applicable |
| total_oi | float | 17328.0 | Total OI across all contracts |

### Verdict distribution in the data:

| Verdict | Count | Color |
|---------|-------|-------|
| STRONG_BUY | 17 | #00d4aa (teal) |
| BUY | 41 | #3fb950 (green) |
| CONDITIONAL | 55 | #d29922 (amber) |
| WATCHLIST | 64 | #8b949e (gray) |
| AVOID | 32 | #f85149 (red) |
| BANNED | 2 | #da3633 (dark red) |

### F30 Signal distribution:

| Signal | Count | Emoji | Meaning |
|--------|-------|-------|---------|
| LONG_BUILDUP | 39 | ✅ | Price ↑ + Premium ↑ (strongest bull) |
| SHORT_COVERING | 7 | ✅ | Price ↑ + Premium ↓ (recovery) |
| ACCUMULATION_DIP | 36 | 🔶 | Price ↓ > 2% but high premium (smart money buying dip) |
| SHORT_BUILDUP | 103 | ❌ | Price ↓ + Premium ↑ (bearish pressure) |
| LONG_UNWINDING | 26 | ❌ | Price ↓ + Premium ↓ (exit/liquidation) |

---

## DASHBOARD LAYOUT

### Section 1 — TOP BANNER (full width)

Similar to Layer 1's "FULL DEPLOY ₹6,00,000" banner.

Show:
- Title: "LAYER 4: DERIVATIVES MOMENTUM"
- Subtitle: "Data: NSE Bhavcopy | 29-May-2026 (Expiry Day)"
- Large stat: "17 STRONG BUY" in teal
- Sub-stats in a row: "41 BUY | 55 CONDITIONAL | 64 WATCHLIST | 32 AVOID | 2 BANNED"

### Section 2 — FILTER SUMMARY CARDS (3 cards in a row)

Each card shows one filter's results, similar to Layer 1's Filter 1/Filter 2 cards.

**Card 1: F29 — Cost of Carry**
- Title: "FILTER 29: COST OF CARRY"
- Badge: Show overall pass rate (175/211 = 83% PASS)
- Key stat: "175 stocks at futures premium"
- Visual: Small donut or bar showing PASS/BORDERLINE/FAIL split
- Note: "Positive CoC = institutions paying premium = bullish"

**Card 2: F30 — Price-OI Matrix**
- Title: "FILTER 30: PRICE-OI MATRIX"
- Badge: Show pass rate (46/211 = 22% bullish — expected on crash day)
- Key stat: Show the 5-way signal distribution
  - LONG_BUILDUP: 39 ✅
  - SHORT_COVERING: 7 ✅
  - ACCUMULATION_DIP: 36 🔶
  - SHORT_BUILDUP: 103 ❌
  - LONG_UNWINDING: 26 ❌
- Context note: "29-May was a -1.5% Nifty day. Only 22% bullish = crash-day survivors"

**Card 3: F33 — Put-Call Ratio**
- Title: "FILTER 33: OPTIONS SENTIMENT (PCR)"
- Badge: Show pass rate (102/211 = 48% in healthy zone)
- Key stat: "Healthy PCR (0.7-1.1): 102 stocks"
- Visual: PCR distribution — how many in each zone
  - HEALTHY (0.7-1.1): 102
  - MILDLY_BEARISH (0.5-0.7): ~80
  - MILDLY_BULLISH (1.1-1.3): ~16
  - EXTREMELY_BEARISH (<0.5): ~13

### Section 3 — MARKET REGIME CARD (full width)

A horizontal card showing the F30 signal distribution as a stacked horizontal bar:
- Green portion: LONG_BUILDUP (39) + SHORT_COVERING (7)
- Amber portion: ACCUMULATION_DIP (36)
- Red portion: SHORT_BUILDUP (103) + LONG_UNWINDING (26)
- Label: "Market Regime: BEARISH (78% stocks under selling pressure)"
- Context: "FII sold ₹21,106 Cr on this day"

### Section 4 — STRONG BUY TABLE

A styled table showing the 17 STRONG_BUY stocks.
Columns to display:
- Ticker
- Spot Price (formatted as ₹XX,XXX.XX)
- Price Change % (green if +ve, red if -ve)
- Cost of Carry % (with PASS badge)
- F30 Signal (with colored label — "LONG_BUILDUP" in green)
- PCR value (with PASS badge)
- Score (3/3)
- MWPL Status (CLEAR badge)

Sort by: f29_coc_pct descending (highest premium = strongest conviction)

### Section 5 — BUY TABLE

Same format as Section 4 but for 41 BUY stocks.
Add a "Miss" column showing which filter the stock missed (CoC / Price / PCR)
Sort by: f29_coc_pct descending

### Section 6 — FULL STOCK TABLE (all 211 stocks)

A filterable, sortable table with all columns.
Add filter dropdowns at the top:
- Verdict filter: dropdown with STRONG_BUY, BUY, CONDITIONAL, WATCHLIST, AVOID, BANNED
- Signal filter: dropdown with LONG_BUILDUP, SHORT_COVERING, ACCUMULATION_DIP, SHORT_BUILDUP, LONG_UNWINDING
- MWPL filter: CLEAR / BANNED

Table columns:
- Ticker
- Spot Price
- Futures Close
- Price Δ% (colored green/red)
- CoC% (colored green/red)
- F29 Status (badge)
- F30 Signal (colored label)
- F30 Status (badge)
- PCR (numeric)
- F33 Status (badge)
- Score
- Verdict (colored badge)
- MWPL (badge)

### Section 7 — BANNED STOCKS ALERT (only if BANNED stocks exist)

A red alert card at the bottom:
- "⛔ F&O BAN LIST — 2 stocks removed"
- Show each banned stock with MWPL % and reason
- "Cannot take fresh F&O positions. Cash market trading allowed."

---

## TECHNICAL REQUIREMENTS

### Framework
- **Plotly Dash** (to match Layer 1 which already runs on Dash)
- Use dash-bootstrap-components for layout
- Use dash_table for the data tables

### File structure
```
layer4_dashboard.py          — main Dash app
Layer4_Results_MWPL_Filtered.csv  — data file (place in same directory)
```

### How to integrate with Layer 1
The Layer 1 app runs on port 8050. Options:
1. Run Layer 4 on a different port (e.g., 8051) as a separate app
2. OR add Layer 4 as a new tab/page in the existing Layer 1 app using dcc.Tabs

If building standalone:
```python
app.run_server(debug=True, port=8051)
```

### Color scheme (match Layer 1 exactly)
```python
COLORS = {
    'bg': '#0d1117',
    'card_bg': '#161b22',
    'border': '#30363d',
    'text_primary': '#e6edf3',
    'text_secondary': '#8b949e',
    'teal': '#00d4aa',        # STRONG_BUY, PASS
    'green': '#3fb950',       # BUY, positive values
    'amber': '#d29922',       # CONDITIONAL, BORDERLINE
    'red': '#f85149',         # FAIL, AVOID, negative values
    'dark_red': '#da3633',    # BANNED
    'gray': '#8b949e',        # WATCHLIST
}
```

### Badge styling
```python
def verdict_badge(verdict):
    color_map = {
        'STRONG_BUY': '#00d4aa',
        'BUY': '#3fb950',
        'CONDITIONAL': '#d29922',
        'WATCHLIST': '#8b949e',
        'AVOID': '#f85149',
        'BANNED': '#da3633',
    }
    return html.Span(
        verdict,
        style={
            'backgroundColor': color_map.get(verdict, '#8b949e'),
            'color': '#0d1117',
            'padding': '2px 8px',
            'borderRadius': '12px',
            'fontSize': '12px',
            'fontWeight': '600',
        }
    )
```

### Signal styling for F30
```python
SIGNAL_COLORS = {
    'LONG_BUILDUP': '#3fb950',       # Green
    'SHORT_COVERING': '#3fb950',     # Green
    'ACCUMULATION_DIP': '#d29922',   # Amber
    'SHORT_BUILDUP': '#f85149',      # Red
    'LONG_UNWINDING': '#f85149',     # Red
}
```

### Data loading
```python
import pandas as pd

df = pd.read_csv('Layer4_Results_MWPL_Filtered.csv')

# Derived columns for display
df['price_chg_color'] = df['f30_price_chg_pct'].apply(
    lambda x: '#3fb950' if x > 0 else '#f85149'
)
df['coc_color'] = df['f29_coc_pct'].apply(
    lambda x: '#3fb950' if x > 0 else '#f85149'
)

# Summary stats
total = len(df)
strong_buy = len(df[df['layer4_verdict'] == 'STRONG_BUY'])
buy = len(df[df['layer4_verdict'] == 'BUY'])
conditional = len(df[df['layer4_verdict'] == 'CONDITIONAL'])
watchlist = len(df[df['layer4_verdict'] == 'WATCHLIST'])
avoid = len(df[df['layer4_verdict'] == 'AVOID'])
banned = len(df[df['layer4_verdict'] == 'BANNED'])
```

---

## VALIDATION

After building, verify:
1. The top banner shows "17 STRONG BUY"
2. The STRONG_BUY table has exactly 17 rows
3. AMBER (ticker) shows as BANNED, not in buy list
4. KAYNES shows as BANNED, not in buy list
5. TCS, INFY, LT appear in STRONG_BUY
6. RELIANCE appears in BUY (not STRONG_BUY — it had ACCUMULATION_DIP)
7. HDFCBANK appears in AVOID (negative CoC, long unwinding)
8. Filter cards show correct PASS/FAIL counts:
   - F29: 175 PASS, 8 BORDERLINE, 28 FAIL
   - F30: 46 PASS, 36 BORDERLINE, 129 FAIL
   - F33: 102 PASS, 96 BORDERLINE, 13 FAIL

---

## INPUT FILES TO ATTACH

Attach this file with the prompt:
- Layer4_Results_MWPL_Filtered.csv (211 stocks, 25 columns)
