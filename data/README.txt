NSE CSV data files for ALPHA-30 MACRO GATE
============================================

Place CSV exports from nseindia.com in this folder. The dashboard reads
local files first, then falls back to live APIs.

Required files
--------------

1. nifty50.csv  (already included)
   Download: NSE India → Market Data → Historical Data → NIFTY 50
   Export 1 year of daily data.

3. advance_decline_april2026.csv  (Filter 3 — NSE total market A/D ratio)
   Save as: data/advance_decline_april2026.csv
   Columns: Date, Advances, Declines, Advance_Decline_Ratio
   Uses the latest date row in the file.

2. fii_dii_last10_sessions.csv  (Filter 4 — last 10 sessions)
   Save your export as: data/fii_dii_last10_sessions.csv

   Supported formats:
   A) Date, FII_Net_Cr, DII_Net_Cr  (daily summary — your file)
   B) NSE table: Category, Date, Net Value (₹ Crores)

Optional (already included if you exported from NSE)
----------------------------------------------------

3. bank_nifty.csv  — NIFTY BANK historical export (Filter 2, 45 DMA)

After adding or updating CSVs, click REFRESH NOW in the dashboard.
