"""
Layer 4 — Derivatives & Momentum dashboard UI.

Loads MWPL-filtered F&O results and builds Dash layout components.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
from dash import dash_table, dcc, html
import dash_bootstrap_components as dbc

from config import (
    COLOR_BACKGROUND,
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_FAIL,
    COLOR_MUTED,
    COLOR_PASS,
    COLOR_TEXT,
    COLOR_WARNING,
    LAYER4_CSV,
)

# Layer 4 verdict colors (per spec)
L4_VERDICT_COLORS = {
    "STRONG_BUY": "#00d4aa",
    "BUY": "#3fb950",
    "CONDITIONAL": "#d29922",
    "WATCHLIST": "#8b949e",
    "AVOID": "#f85149",
    "BANNED": "#da3633",
}

L4_SIGNAL_COLORS = {
    "LONG_BUILDUP": "#3fb950",
    "SHORT_COVERING": "#3fb950",
    "ACCUMULATION_DIP": "#d29922",
    "SHORT_BUILDUP": "#f85149",
    "LONG_UNWINDING": "#f85149",
}

CARD_STYLE = {
    "backgroundColor": COLOR_CARD,
    "border": f"1px solid {COLOR_BORDER}",
    "borderRadius": "12px",
    "padding": "20px",
    "marginBottom": "16px",
}


def load_layer4_data(csv_path: Optional[Path] = None) -> pd.DataFrame:
    """Load Layer 4 MWPL-filtered results CSV."""
    path = Path(csv_path) if csv_path else LAYER4_CSV
    if not path.exists():
        raise FileNotFoundError(
            f"Layer 4 data not found: {path}\n"
            "Place Layer4_Results_MWPL_Filtered.csv in the data/ folder."
        )
    df = pd.read_csv(path)
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def _verdict_badge(verdict: str) -> html.Span:
    color = L4_VERDICT_COLORS.get(str(verdict), COLOR_MUTED)
    return html.Span(
        str(verdict),
        style={
            "backgroundColor": color,
            "color": "#0d1117",
            "padding": "2px 8px",
            "borderRadius": "12px",
            "fontSize": "12px",
            "fontWeight": "600",
        },
    )


def _status_badge(status: str) -> html.Span:
    color = COLOR_PASS if status == "PASS" else COLOR_WARNING if status == "BORDERLINE" else COLOR_FAIL
    return html.Span(
        str(status),
        style={
            "backgroundColor": color,
            "color": "#0d1117",
            "padding": "2px 6px",
            "borderRadius": "8px",
            "fontSize": "11px",
            "fontWeight": "600",
        },
    )


def _signal_label(signal: str) -> html.Span:
    color = L4_SIGNAL_COLORS.get(str(signal), COLOR_MUTED)
    return html.Span(
        str(signal).replace("_", " "),
        style={
            "color": color,
            "fontWeight": "600",
            "fontSize": "12px",
        },
    )


def _missed_filters(row: pd.Series) -> str:
    """Which of F29/F30/F33 failed for BUY stocks (score 2/3)."""
    missed: List[str] = []
    if row.get("f29_status") != "PASS":
        missed.append("CoC")
    if row.get("f30_status") != "PASS":
        missed.append("Price")
    if row.get("f33_status") != "PASS":
        missed.append("PCR")
    return ", ".join(missed) if missed else "—"


def _filter_summary(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute filter pass counts for summary cards."""
    f29 = df["f29_status"].value_counts().to_dict()
    f30 = df["f30_status"].value_counts().to_dict()
    f33 = df["f33_status"].value_counts().to_dict()
    f30_signals = df["f30_signal"].value_counts().to_dict()
    verdicts = df["layer4_verdict"].value_counts().to_dict()
    return {
        "total": len(df),
        "f29": f29,
        "f30": f30,
        "f33": f33,
        "f30_signals": f30_signals,
        "verdicts": verdicts,
        "strong_buy": int((df["layer4_verdict"] == "STRONG_BUY").sum()),
        "buy": int((df["layer4_verdict"] == "BUY").sum()),
        "conditional": int((df["layer4_verdict"] == "CONDITIONAL").sum()),
        "watchlist": int((df["layer4_verdict"] == "WATCHLIST").sum()),
        "avoid": int((df["layer4_verdict"] == "AVOID").sum()),
        "banned": int((df["layer4_verdict"] == "BANNED").sum()),
    }


def _mini_donut(labels: List[str], values: List[int], colors: List[str]) -> dcc.Graph:
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.55, marker=dict(colors=colors)))
    fig.update_layout(
        height=140,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXT, size=10),
        showlegend=True,
        legend=dict(orientation="h", y=-0.15, font=dict(size=9)),
    )
    return dcc.Graph(figure=fig, config={"displayModeBar": False})


def _build_banner(summary: Dict[str, Any]) -> html.Div:
    return html.Div([
        html.H2("LAYER 4: DERIVATIVES MOMENTUM", style={"margin": "0", "fontSize": "26px", "fontWeight": "800"}),
        html.P(
            "Data: NSE Bhavcopy | 29-May-2026 (Expiry Day)",
            style={"color": COLOR_MUTED, "margin": "6px 0 16px 0", "fontSize": "14px"},
        ),
        html.Div([
            html.Span(
                f"{summary['strong_buy']} STRONG BUY",
                style={"fontSize": "36px", "fontWeight": "800", "color": L4_VERDICT_COLORS["STRONG_BUY"]},
            ),
        ]),
        html.P(
            f"{summary['buy']} BUY  |  {summary['conditional']} CONDITIONAL  |  "
            f"{summary['watchlist']} WATCHLIST  |  {summary['avoid']} AVOID  |  "
            f"{summary['banned']} BANNED",
            style={"fontSize": "15px", "marginTop": "12px", "color": COLOR_TEXT},
        ),
    ], style={
        **CARD_STYLE,
        "background": f"linear-gradient(135deg, {COLOR_CARD} 0%, #1a2332 100%)",
        "border": f"1px solid {L4_VERDICT_COLORS['STRONG_BUY']}",
    })


def _build_filter_cards(df: pd.DataFrame, summary: Dict[str, Any]) -> html.Div:
    f29 = summary["f29"]
    f30 = summary["f30"]
    f33 = summary["f33"]
    sig = summary["f30_signals"]
    total = summary["total"]

    f29_pass = f29.get("PASS", 0)
    f30_pass = f30.get("PASS", 0)
    f33_pass = f33.get("PASS", 0)

    card1 = html.Div([
        html.H5("FILTER 29: COST OF CARRY", style={"fontWeight": "600", "marginBottom": "8px"}),
        html.Span(f"{f29_pass}/{total} PASS", style={"color": COLOR_PASS, "fontWeight": "700", "fontSize": "18px"}),
        html.P(f"{f29_pass} stocks at futures premium", style={"fontSize": "13px", "color": COLOR_MUTED, "margin": "8px 0"}),
        _mini_donut(
            ["PASS", "BORDERLINE", "FAIL"],
            [f29.get("PASS", 0), f29.get("BORDERLINE", 0), f29.get("FAIL", 0)],
            [COLOR_PASS, COLOR_WARNING, COLOR_FAIL],
        ),
        html.P("Positive CoC = institutions paying premium = bullish", style={"fontSize": "11px", "color": COLOR_MUTED}),
    ], style=CARD_STYLE)

    card2 = html.Div([
        html.H5("FILTER 30: PRICE-OI MATRIX", style={"fontWeight": "600", "marginBottom": "8px"}),
        html.Span(f"{f30_pass}/{total} bullish", style={"color": COLOR_WARNING, "fontWeight": "700", "fontSize": "18px"}),
        html.Ul([
            html.Li(f"LONG_BUILDUP: {sig.get('LONG_BUILDUP', 0)}", style={"color": L4_SIGNAL_COLORS["LONG_BUILDUP"]}),
            html.Li(f"SHORT_COVERING: {sig.get('SHORT_COVERING', 0)}", style={"color": L4_SIGNAL_COLORS["SHORT_COVERING"]}),
            html.Li(f"ACCUMULATION_DIP: {sig.get('ACCUMULATION_DIP', 0)}", style={"color": L4_SIGNAL_COLORS["ACCUMULATION_DIP"]}),
            html.Li(f"SHORT_BUILDUP: {sig.get('SHORT_BUILDUP', 0)}", style={"color": L4_SIGNAL_COLORS["SHORT_BUILDUP"]}),
            html.Li(f"LONG_UNWINDING: {sig.get('LONG_UNWINDING', 0)}", style={"color": L4_SIGNAL_COLORS["LONG_UNWINDING"]}),
        ], style={"fontSize": "12px", "paddingLeft": "18px", "margin": "8px 0"}),
        html.P(
            "29-May was a -1.5% Nifty day. Only 22% bullish = crash-day survivors",
            style={"fontSize": "11px", "color": COLOR_MUTED},
        ),
    ], style=CARD_STYLE)

    card3 = html.Div([
        html.H5("FILTER 33: OPTIONS SENTIMENT (PCR)", style={"fontWeight": "600", "marginBottom": "8px"}),
        html.Span(f"{f33_pass}/{total} healthy zone", style={"color": COLOR_PASS, "fontWeight": "700", "fontSize": "18px"}),
        html.P(f"Healthy PCR (0.7–1.1): {f33_pass} stocks", style={"fontSize": "13px", "margin": "8px 0"}),
        _mini_donut(
            ["PASS", "BORDERLINE", "FAIL"],
            [f33.get("PASS", 0), f33.get("BORDERLINE", 0), f33.get("FAIL", 0)],
            [COLOR_PASS, COLOR_WARNING, COLOR_FAIL],
        ),
    ], style=CARD_STYLE)

    return dbc.Row([
        dbc.Col(card1, xs=12, md=4),
        dbc.Col(card2, xs=12, md=4),
        dbc.Col(card3, xs=12, md=4),
    ], className="g-3")


def _build_regime_card(summary: Dict[str, Any]) -> html.Div:
    sig = summary["f30_signals"]
    bull = sig.get("LONG_BUILDUP", 0) + sig.get("SHORT_COVERING", 0)
    amber = sig.get("ACCUMULATION_DIP", 0)
    bear = sig.get("SHORT_BUILDUP", 0) + sig.get("LONG_UNWINDING", 0)
    total = bull + amber + bear or 1
    bear_pct = int((bear / total) * 100)

    fig = go.Figure()
    fig.add_bar(orientation="h", y=["Signals"], x=[bull], name="Bullish", marker_color=COLOR_PASS)
    fig.add_bar(orientation="h", y=["Signals"], x=[amber], name="Accumulation Dip", marker_color=COLOR_WARNING)
    fig.add_bar(orientation="h", y=["Signals"], x=[bear], name="Bearish", marker_color=COLOR_FAIL)
    fig.update_layout(
        barmode="stack",
        height=80,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXT),
        showlegend=True,
        legend=dict(orientation="h", y=1.3, font=dict(size=10)),
        xaxis=dict(showticklabels=False),
        yaxis=dict(showticklabels=False),
    )

    return html.Div([
        html.H5("Market Regime — F30 Signal Distribution", style={"fontWeight": "600", "marginBottom": "8px"}),
        dcc.Graph(figure=fig, config={"displayModeBar": False}),
        html.P(
            f"Market Regime: BEARISH ({bear_pct}% stocks under selling pressure)",
            style={"fontWeight": "700", "color": COLOR_FAIL, "margin": "8px 0 4px 0"},
        ),
        html.P("FII sold ₹21,106 Cr on this day", style={"fontSize": "13px", "color": COLOR_MUTED}),
    ], style=CARD_STYLE)


def _verdict_table(df: pd.DataFrame, title: str, show_miss: bool = False) -> html.Div:
    if df.empty:
        return html.Div([html.H5(title), html.P("No stocks", style={"color": COLOR_MUTED})], style=CARD_STYLE)

    rows = []
    for _, r in df.iterrows():
        chg = r["f30_price_chg_pct"]
        chg_color = "#3fb950" if chg > 0 else "#f85149"
        cells = [
            html.Td(r["ticker"], style={"fontWeight": "600"}),
            html.Td(f"₹{r['spot_price']:,.2f}"),
            html.Td(f"{chg:+.2f}%", style={"color": chg_color}),
            html.Td(f"{r['f29_coc_pct']:.2f}%"),
            html.Td(_status_badge(r["f29_status"])),
            html.Td(_signal_label(r["f30_signal"])),
            html.Td(f"{r['f33_pcr']:.3f}"),
            html.Td(_status_badge(r["f33_status"])),
            html.Td(r["score"]),
            html.Td(_verdict_badge(r["mwpl_status"])),
        ]
        if show_miss:
            cells.insert(-1, html.Td(_missed_filters(r)))
        rows.append(html.Tr(cells))

    headers = ["Ticker", "Spot", "Price Δ%", "CoC%", "F29", "F30 Signal", "PCR", "F33", "Score", "MWPL"]
    if show_miss:
        headers.insert(-1, "Miss")

    return html.Div([
        html.H5(f"{title} ({len(df)})", style={"fontWeight": "600", "marginBottom": "12px"}),
        html.Div([
            html.Table([
                html.Thead(html.Tr([html.Th(h) for h in headers])),
                html.Tbody(rows),
            ], style={"width": "100%", "fontSize": "13px", "borderCollapse": "collapse"}),
        ], style={"maxHeight": "360px", "overflowY": "auto"}),
    ], style=CARD_STYLE)


def _table_data(df: pd.DataFrame) -> List[Dict[str, Any]]:
    records = []
    for _, r in df.iterrows():
        records.append({
            "ticker": r["ticker"],
            "spot_price": f"₹{r['spot_price']:,.2f}",
            "futures_close": f"₹{r['futures_close']:,.2f}",
            "f30_price_chg_pct": f"{r['f30_price_chg_pct']:+.2f}%",
            "f29_coc_pct": f"{r['f29_coc_pct']:.2f}%",
            "f29_status": r["f29_status"],
            "f30_signal": r["f30_signal"],
            "f30_status": r["f30_status"],
            "f33_pcr": f"{r['f33_pcr']:.3f}",
            "f33_status": r["f33_status"],
            "score": r["score"],
            "layer4_verdict": r["layer4_verdict"],
            "mwpl_status": r["mwpl_status"],
        })
    return records


def build_layer4_layout(df: Optional[pd.DataFrame] = None) -> html.Div:
    """Build complete Layer 4 dashboard layout."""
    data = df if df is not None else load_layer4_data()
    summary = _filter_summary(data)

    strong = data[data["layer4_verdict"] == "STRONG_BUY"].sort_values("f29_coc_pct", ascending=False)
    buy = data[data["layer4_verdict"] == "BUY"].sort_values("f29_coc_pct", ascending=False)
    banned = data[data["layer4_verdict"] == "BANNED"]

    verdicts = sorted(data["layer4_verdict"].dropna().unique())
    signals = sorted(data["f30_signal"].dropna().unique())

    return html.Div([
        dcc.Store(id="layer4-data-store", data=_table_data(data)),
        _build_banner(summary),
        _build_filter_cards(data, summary),
        _build_regime_card(summary),
        _verdict_table(strong, "STRONG BUY"),
        _verdict_table(buy, "BUY", show_miss=True),
        html.Div([
            html.H5("All F&O Stocks (211)", style={"fontWeight": "600", "marginBottom": "12px"}),
            html.Div([
                html.Label("Verdict", style={"fontSize": "12px", "color": COLOR_MUTED, "marginRight": "8px"}),
                dcc.Dropdown(
                    id="layer4-verdict-filter",
                    options=[{"label": v, "value": v} for v in verdicts],
                    multi=True,
                    placeholder="All verdicts",
                    style={"minWidth": "200px", "marginRight": "16px"},
                ),
                html.Label("F30 Signal", style={"fontSize": "12px", "color": COLOR_MUTED, "marginRight": "8px"}),
                dcc.Dropdown(
                    id="layer4-signal-filter",
                    options=[{"label": s.replace("_", " "), "value": s} for s in signals],
                    multi=True,
                    placeholder="All signals",
                    style={"minWidth": "200px", "marginRight": "16px"},
                ),
                html.Label("MWPL", style={"fontSize": "12px", "color": COLOR_MUTED, "marginRight": "8px"}),
                dcc.Dropdown(
                    id="layer4-mwpl-filter",
                    options=[
                        {"label": "CLEAR", "value": "CLEAR"},
                        {"label": "BANNED", "value": "BANNED"},
                    ],
                    multi=True,
                    placeholder="All MWPL",
                    style={"minWidth": "140px"},
                ),
            ], style={"display": "flex", "flexWrap": "wrap", "gap": "12px", "alignItems": "center", "marginBottom": "16px"}),
            dash_table.DataTable(
                id="layer4-full-table",
                columns=[
                    {"name": "Ticker", "id": "ticker"},
                    {"name": "Spot", "id": "spot_price"},
                    {"name": "Futures", "id": "futures_close"},
                    {"name": "Price Δ%", "id": "f30_price_chg_pct"},
                    {"name": "CoC%", "id": "f29_coc_pct"},
                    {"name": "F29", "id": "f29_status"},
                    {"name": "F30 Signal", "id": "f30_signal"},
                    {"name": "F30", "id": "f30_status"},
                    {"name": "PCR", "id": "f33_pcr"},
                    {"name": "F33", "id": "f33_status"},
                    {"name": "Score", "id": "score"},
                    {"name": "Verdict", "id": "layer4_verdict"},
                    {"name": "MWPL", "id": "mwpl_status"},
                ],
                data=_table_data(data),
                page_size=25,
                sort_action="native",
                filter_action="native",
                style_table={"overflowX": "auto"},
                style_header={
                    "backgroundColor": COLOR_CARD,
                    "color": COLOR_TEXT,
                    "fontWeight": "600",
                    "border": f"1px solid {COLOR_BORDER}",
                },
                style_cell={
                    "backgroundColor": COLOR_BACKGROUND,
                    "color": COLOR_TEXT,
                    "border": f"1px solid {COLOR_BORDER}",
                    "fontSize": "12px",
                    "padding": "8px",
                },
                style_data_conditional=[
                    {
                        "if": {"filter_query": "{layer4_verdict} = STRONG_BUY"},
                        "color": L4_VERDICT_COLORS["STRONG_BUY"],
                        "fontWeight": "600",
                    },
                    {
                        "if": {"filter_query": "{layer4_verdict} = BUY"},
                        "color": L4_VERDICT_COLORS["BUY"],
                    },
                    {
                        "if": {"filter_query": "{layer4_verdict} = AVOID"},
                        "color": L4_VERDICT_COLORS["AVOID"],
                    },
                    {
                        "if": {"filter_query": "{layer4_verdict} = BANNED"},
                        "color": L4_VERDICT_COLORS["BANNED"],
                    },
                ],
            ),
        ], style=CARD_STYLE),
        html.Div([
            html.H5(f"⛔ F&O BAN LIST — {len(banned)} stocks removed", style={"color": L4_VERDICT_COLORS["BANNED"], "fontWeight": "700"}),
            html.P("Cannot take fresh F&O positions. Cash market trading allowed.", style={"fontSize": "13px", "marginBottom": "12px"}),
            html.Ul([
                html.Li([
                    html.Strong(f"{r['ticker']}: "),
                    html.Span(r.get("mwpl_note") or "MWPL breach", style={"color": COLOR_MUTED}),
                ])
                for _, r in banned.iterrows()
            ]),
        ], style={**CARD_STYLE, "border": f"2px solid {L4_VERDICT_COLORS['BANNED']}"}) if len(banned) > 0 else html.Span(),
        html.P(
            f"Source: {LAYER4_CSV.name}",
            style={"fontSize": "11px", "color": COLOR_PASS, "marginTop": "16px"},
        ),
    ], style={"padding": "24px", "maxWidth": "1400px", "margin": "0 auto"})


def register_layer4_callbacks(app) -> None:
    """Register Layer 4 table filter callbacks."""
    from dash import Input, Output

    @app.callback(
        Output("layer4-full-table", "data"),
        Input("layer4-data-store", "data"),
        Input("layer4-verdict-filter", "value"),
        Input("layer4-signal-filter", "value"),
        Input("layer4-mwpl-filter", "value"),
    )
    def filter_layer4_table(store_data, verdicts, signals, mwpl_list):
        if not store_data:
            return []
        rows = store_data
        if verdicts:
            rows = [r for r in rows if r["layer4_verdict"] in verdicts]
        if signals:
            rows = [r for r in rows if r["f30_signal"] in signals]
        if mwpl_list:
            rows = [r for r in rows if r["mwpl_status"] in mwpl_list]
        return rows
