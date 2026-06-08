"""
Layer 3 — Smart Money Flows dashboard UI.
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
    LAYER3_CSV,
)

L3_SIGNAL_COLORS = {
    "DUAL_ACCUMULATION": "#00d4aa",
    "FII_ONLY": "#58a6ff",
    "DII_ONLY": "#3fb950",
    "MILD_ACCUMULATION": "#8b949e",
    "DISTRIBUTION": "#f85149",
}

CARD_STYLE = {
    "backgroundColor": COLOR_CARD,
    "border": f"1px solid {COLOR_BORDER}",
    "borderRadius": "12px",
    "padding": "20px",
    "marginBottom": "16px",
}


def load_layer3_data(csv_path: Optional[Path] = None) -> pd.DataFrame:
    """Load Layer 3 institutional holdings CSV."""
    path = Path(csv_path) if csv_path else LAYER3_CSV
    if not path.exists():
        raise FileNotFoundError(f"Layer 3 data not found: {path}")
    df = pd.read_csv(path)
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df.drop_duplicates(subset=["ticker"], keep="last")


def _l3_summary(df: pd.DataFrame) -> Dict[str, Any]:
    signals = df["l3a_signal"].value_counts().to_dict()
    return {
        "total": len(df),
        "signals": signals,
        "dual": signals.get("DUAL_ACCUMULATION", 0),
        "fii_only": signals.get("FII_ONLY", 0),
        "dii_only": signals.get("DII_ONLY", 0),
        "mild": signals.get("MILD_ACCUMULATION", 0),
        "distribution": signals.get("DISTRIBUTION", 0),
        "fii_buying": int((df["fii_change_qoq"] > 0).sum()),
        "dii_buying": int((df["dii_change_qoq"] > 0).sum()),
        "promoter_buying": int((df["promoter_change_qoq"] > 0).sum()),
        "avg_fii_chg": float(df["fii_change_qoq"].mean()),
        "avg_dii_chg": float(df["dii_change_qoq"].mean()),
        "high_pledge": df[df["pledged_pct"] > 5].sort_values("pledged_pct", ascending=False),
        "danger_pledge": df[df["pledged_pct"] > 20],
    }


def _signal_badge(signal: str) -> html.Span:
    color = L3_SIGNAL_COLORS.get(signal, COLOR_MUTED)
    return html.Span(
        signal.replace("_", " "),
        style={
            "backgroundColor": color,
            "color": "#0d1117",
            "padding": "2px 8px",
            "borderRadius": "12px",
            "fontSize": "12px",
            "fontWeight": "600",
        },
    )


def _mini_donut(labels: List[str], values: List[int], colors: List[str]) -> dcc.Graph:
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.55, marker=dict(colors=colors)))
    fig.update_layout(
        height=130,
        margin=dict(l=5, r=5, t=5, b=5),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXT, size=9),
        showlegend=True,
        legend=dict(orientation="h", y=-0.2, font=dict(size=8)),
    )
    return dcc.Graph(figure=fig, config={"displayModeBar": False})


def _top_movers(df: pd.DataFrame, col: str, n: int = 3, ascending: bool = False) -> List[str]:
    sorted_df = df.sort_values(col, ascending=ascending)
    lines = []
    for _, r in sorted_df.head(n).iterrows():
        lines.append(f"{r['ticker']}: {r[col]:+.1f}%")
    return lines


def _flow_card(
    title: str,
    buying_count: int,
    avg_chg: float,
    top_buyers: List[str],
    top_sellers: List[str],
    donut: dcc.Graph,
) -> html.Div:
    return html.Div([
        html.H5(title, style={"fontWeight": "600", "marginBottom": "8px"}),
        html.P(f"{buying_count} stocks buying", style={"fontSize": "18px", "fontWeight": "700", "color": COLOR_PASS}),
        html.P(f"Avg change: {avg_chg:+.2f}%", style={"fontSize": "12px", "color": COLOR_MUTED}),
        html.P("Top buyers:", style={"fontSize": "11px", "marginTop": "8px", "fontWeight": "600"}),
        html.Ul([html.Li(x, style={"fontSize": "11px"}) for x in top_buyers], style={"paddingLeft": "16px", "margin": "0"}),
        html.P("Top sellers:", style={"fontSize": "11px", "marginTop": "6px", "fontWeight": "600"}),
        html.Ul([html.Li(x, style={"fontSize": "11px", "color": COLOR_FAIL}) for x in top_sellers], style={"paddingLeft": "16px", "margin": "0"}),
        donut,
    ], style=CARD_STYLE)


def _build_scatter(df: pd.DataFrame) -> dcc.Graph:
    fig = go.Figure()
    for signal in df["l3a_signal"].unique():
        sub = df[df["l3a_signal"] == signal]
        size = (sub["fii_holding_pct"] + sub["dii_holding_pct"]).clip(lower=5)
        fig.add_trace(go.Scatter(
            x=sub["fii_change_qoq"],
            y=sub["dii_change_qoq"],
            mode="markers",
            name=signal.replace("_", " "),
            marker=dict(
                size=size,
                color=L3_SIGNAL_COLORS.get(signal, COLOR_MUTED),
                opacity=0.85,
                line=dict(width=1, color=COLOR_BORDER),
            ),
            text=sub["ticker"],
            hovertemplate=(
                "<b>%{text}</b><br>"
                "FII chg: %{x:.1f}%<br>"
                "DII chg: %{y:.1f}%<br>"
                "<extra></extra>"
            ),
        ))
    fig.add_vline(x=0.3, line_dash="dash", line_color=COLOR_MUTED, annotation_text="FII 0.3%")
    fig.add_hline(y=0.5, line_dash="dash", line_color=COLOR_MUTED, annotation_text="DII 0.5%")
    fig.update_layout(
        height=420,
        margin=dict(l=40, r=20, t=30, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXT),
        xaxis=dict(title="FII Change QoQ (%)", gridcolor=COLOR_BORDER, zerolinecolor=COLOR_BORDER),
        yaxis=dict(title="DII Change QoQ (%)", gridcolor=COLOR_BORDER, zerolinecolor=COLOR_BORDER),
        legend=dict(orientation="h", y=1.12, font=dict(size=10)),
        title=dict(text="Top-right quadrant = DUAL ACCUMULATION zone", font=dict(size=12)),
    )
    return dcc.Graph(figure=fig, config={"displayModeBar": False})


def _build_signal_bar(summary: Dict[str, Any]) -> html.Div:
    sig = summary["signals"]
    order = ["DUAL_ACCUMULATION", "DII_ONLY", "FII_ONLY", "MILD_ACCUMULATION", "DISTRIBUTION"]
    fig = go.Figure()
    x_vals = []
    colors = []
    for s in order:
        count = sig.get(s, 0)
        if count:
            fig.add_bar(
                orientation="h", y=["Institutional Signals"], x=[count],
                name=s.replace("_", " "), marker_color=L3_SIGNAL_COLORS.get(s, COLOR_MUTED),
            )
    fig.update_layout(
        barmode="stack",
        height=70,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXT, size=10),
        showlegend=True,
        legend=dict(orientation="h", y=1.5),
        xaxis=dict(showticklabels=False),
        yaxis=dict(showticklabels=False),
    )
    return html.Div([
        html.H5("Institutional Signal Distribution", style={"fontWeight": "600", "marginBottom": "8px"}),
        dcc.Graph(figure=fig, config={"displayModeBar": False}),
    ], style=CARD_STYLE)


def _dual_table(df: pd.DataFrame) -> html.Div:
    dual = df[df["l3a_signal"] == "DUAL_ACCUMULATION"].copy()
    dual["combined_chg"] = dual["fii_change_qoq"] + dual["dii_change_qoq"]
    dual = dual.sort_values("combined_chg", ascending=False)

    rows = []
    for _, r in dual.iterrows():
        rows.append(html.Tr([
            html.Td(r["ticker"], style={"fontWeight": "600"}),
            html.Td(f"{r['fii_holding_pct']:.1f}%"),
            html.Td(f"{r['fii_change_qoq']:+.1f}%", style={"color": "#3fb950" if r["fii_change_qoq"] > 0 else COLOR_FAIL}),
            html.Td(f"{r['dii_holding_pct']:.1f}%"),
            html.Td(f"{r['dii_change_qoq']:+.1f}%", style={"color": "#3fb950" if r["dii_change_qoq"] > 0 else COLOR_FAIL}),
            html.Td(f"{r['promoter_pct']:.1f}%"),
            html.Td(f"{r['promoter_change_qoq']:+.1f}%", style={"color": COLOR_FAIL if r["promoter_change_qoq"] < 0 else COLOR_TEXT}),
            html.Td(f"{r['pledged_pct']:.1f}%", style={"color": COLOR_FAIL if r["pledged_pct"] > 10 else COLOR_TEXT}),
            html.Td(r["data_quarter"]),
            html.Td(_signal_badge(r["l3a_signal"])),
        ]))

    headers = ["Ticker", "FII%", "FII Δ", "DII%", "DII Δ", "Promoter%", "Prom Δ", "Pledged%", "Quarter", "Signal"]
    return html.Div([
        html.H5(f"DUAL ACCUMULATION ({len(dual)})", style={"fontWeight": "600", "marginBottom": "12px", "color": L3_SIGNAL_COLORS["DUAL_ACCUMULATION"]}),
        html.Div([
            html.Table([
                html.Thead(html.Tr([html.Th(h) for h in headers])),
                html.Tbody(rows),
            ], style={"width": "100%", "fontSize": "12px", "borderCollapse": "collapse"}),
        ], style={"maxHeight": "400px", "overflowY": "auto"}),
    ], style=CARD_STYLE)


def _table_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    return [
        {
            "ticker": r["ticker"],
            "fii_holding_pct": f"{r['fii_holding_pct']:.1f}",
            "fii_change_qoq": f"{r['fii_change_qoq']:+.1f}",
            "dii_holding_pct": f"{r['dii_holding_pct']:.1f}",
            "dii_change_qoq": f"{r['dii_change_qoq']:+.1f}",
            "promoter_pct": f"{r['promoter_pct']:.1f}",
            "pledged_pct": f"{r['pledged_pct']:.1f}",
            "l3a_signal": r["l3a_signal"],
            "l3a_status": r["l3a_status"],
            "data_quarter": r["data_quarter"],
        }
        for _, r in df.iterrows()
    ]


def build_layer3_layout(df: Optional[pd.DataFrame] = None) -> html.Div:
    """Build Layer 3 Smart Money Flows dashboard."""
    data = df if df is not None else load_layer3_data()
    summary = _l3_summary(data)

    fii_buy = int((data["fii_change_qoq"] > 0).sum())
    fii_sell = int((data["fii_change_qoq"] < 0).sum())
    fii_flat = int((data["fii_change_qoq"] == 0).sum())
    dii_buy = int((data["dii_change_qoq"] > 0).sum())
    dii_sell = int((data["dii_change_qoq"] < 0).sum())
    dii_flat = int((data["dii_change_qoq"] == 0).sum())

    danger = summary["danger_pledge"]
    pledge_warnings = []
    for _, r in danger.iterrows():
        pledge_warnings.append(html.Li([
            html.Strong(f"{r['ticker']} — Pledged {r['pledged_pct']:.1f}%"),
            html.Span(f" — {r.get('l3a_signal', '')}", style={"color": COLOR_MUTED, "marginLeft": "8px"}),
        ]))

    return html.Div([
        dcc.Store(id="layer3-data-store", data=_table_records(data)),

        html.Div([
            html.H2("LAYER 3: SMART MONEY FLOWS", style={"margin": "0", "fontSize": "26px", "fontWeight": "800"}),
            html.P("Data: Q4FY26 (Mar-26) + Q3FY26 (Dec-25) | 91 F&O stocks", style={"color": COLOR_MUTED, "margin": "6px 0 16px 0"}),
            html.Span(f"{summary['dual']} DUAL ACCUMULATION", style={"fontSize": "36px", "fontWeight": "800", "color": L3_SIGNAL_COLORS["DUAL_ACCUMULATION"]}),
            html.P(
                f"{summary['dii_only']} DII Only | {summary['fii_only']} FII Only | "
                f"{summary['mild']} Mild | {summary['distribution']} Distribution",
                style={"fontSize": "14px", "marginTop": "12px"},
            ),
        ], style={**CARD_STYLE, "background": f"linear-gradient(135deg, {COLOR_CARD} 0%, #1a2332 100%)", "border": f"1px solid {L3_SIGNAL_COLORS['DUAL_ACCUMULATION']}"}),

        dbc.Row([
            dbc.Col(_flow_card(
                "FII / FPI ACTIVITY",
                fii_buy, summary["avg_fii_chg"],
                _top_movers(data, "fii_change_qoq", ascending=False),
                _top_movers(data, "fii_change_qoq", ascending=True),
                _mini_donut(["Buying", "Selling", "Flat"], [fii_buy, fii_sell, fii_flat], [COLOR_PASS, COLOR_FAIL, COLOR_MUTED]),
            ), xs=12, md=4),
            dbc.Col(_flow_card(
                "DII / MUTUAL FUND ACTIVITY",
                dii_buy, summary["avg_dii_chg"],
                _top_movers(data, "dii_change_qoq", ascending=False),
                _top_movers(data, "dii_change_qoq", ascending=True),
                _mini_donut(["Buying", "Selling", "Flat"], [dii_buy, dii_sell, dii_flat], [COLOR_PASS, COLOR_FAIL, COLOR_MUTED]),
            ), xs=12, md=4),
            dbc.Col(html.Div([
                html.H5("PROMOTER & GOVERNANCE", style={"fontWeight": "600", "marginBottom": "8px"}),
                html.P(f"{summary['promoter_buying']} stocks with promoter buying", style={"fontSize": "16px", "fontWeight": "700"}),
                html.P(f"{len(summary['high_pledge'])} stocks with pledge > 5%", style={"fontSize": "12px", "color": COLOR_FAIL, "marginTop": "8px"}),
                html.P("High pledge (>20%):", style={"fontSize": "11px", "fontWeight": "600", "marginTop": "8px"}),
                html.Ul([
                    html.Li(f"{r['ticker']}: {r['pledged_pct']:.1f}%", style={"fontSize": "11px", "color": COLOR_FAIL})
                    for _, r in danger.iterrows()
                ], style={"paddingLeft": "16px"}),
            ], style=CARD_STYLE), xs=12, md=4),
        ], className="g-3"),

        _build_signal_bar(summary),
        html.Div([_build_scatter(data)], style=CARD_STYLE),
        _dual_table(data),

        html.Div([
            html.H5("⚠️ HIGH PLEDGE WARNINGS", style={"color": COLOR_FAIL, "fontWeight": "700"}),
            html.Ul(pledge_warnings),
        ], style={**CARD_STYLE, "border": f"2px solid {COLOR_FAIL}"}) if len(danger) > 0 else html.Span(),

        html.Div([
            html.H5("All Institutional Data (91 stocks)", style={"fontWeight": "600", "marginBottom": "12px"}),
            html.Div([
                dcc.Dropdown(id="layer3-signal-filter", options=[{"label": s.replace("_", " "), "value": s} for s in sorted(data["l3a_signal"].unique())], multi=True, placeholder="Signal filter", style={"minWidth": "180px", "marginRight": "12px"}),
                dcc.Dropdown(id="layer3-fii-dir-filter", options=[{"label": "Buying", "value": "buy"}, {"label": "Selling", "value": "sell"}, {"label": "Flat", "value": "flat"}], multi=True, placeholder="FII direction", style={"minWidth": "140px", "marginRight": "12px"}),
                dcc.Dropdown(id="layer3-dii-dir-filter", options=[{"label": "Buying", "value": "buy"}, {"label": "Selling", "value": "sell"}, {"label": "Flat", "value": "flat"}], multi=True, placeholder="DII direction", style={"minWidth": "140px", "marginRight": "12px"}),
                dcc.Dropdown(id="layer3-pledge-filter", options=[{"label": "Clean (<5%)", "value": "clean"}, {"label": "Warning (5-20%)", "value": "warn"}, {"label": "Danger (>20%)", "value": "danger"}], multi=True, placeholder="Pledged", style={"minWidth": "160px"}),
            ], style={"display": "flex", "flexWrap": "wrap", "gap": "8px", "marginBottom": "12px"}),
            dash_table.DataTable(
                id="layer3-full-table",
                columns=[
                    {"name": "Ticker", "id": "ticker"},
                    {"name": "FII%", "id": "fii_holding_pct"},
                    {"name": "FII Δ", "id": "fii_change_qoq"},
                    {"name": "DII%", "id": "dii_holding_pct"},
                    {"name": "DII Δ", "id": "dii_change_qoq"},
                    {"name": "Promoter%", "id": "promoter_pct"},
                    {"name": "Pledged%", "id": "pledged_pct"},
                    {"name": "Signal", "id": "l3a_signal"},
                    {"name": "Status", "id": "l3a_status"},
                    {"name": "Quarter", "id": "data_quarter"},
                ],
                data=_table_records(data),
                page_size=20,
                sort_action="native",
                style_table={"overflowX": "auto"},
                style_header={"backgroundColor": COLOR_CARD, "color": COLOR_TEXT, "border": f"1px solid {COLOR_BORDER}"},
                style_cell={"backgroundColor": COLOR_BACKGROUND, "color": COLOR_TEXT, "border": f"1px solid {COLOR_BORDER}", "fontSize": "12px"},
            ),
        ], style=CARD_STYLE),

        html.P(f"Source: {LAYER3_CSV.name}", style={"fontSize": "11px", "color": COLOR_PASS}),
    ], style={"padding": "24px", "maxWidth": "1400px", "margin": "0 auto"})


def register_layer3_callbacks(app) -> None:
    """Register Layer 3 table filter callbacks."""
    from dash import Input, Output

    @app.callback(
        Output("layer3-full-table", "data"),
        Input("layer3-data-store", "data"),
        Input("layer3-signal-filter", "value"),
        Input("layer3-fii-dir-filter", "value"),
        Input("layer3-dii-dir-filter", "value"),
        Input("layer3-pledge-filter", "value"),
    )
    def filter_l3_table(store, signals, fii_dirs, dii_dirs, pledge_filters):
        if not store:
            return []
        df = load_layer3_data()
        rows = store

        if signals:
            rows = [r for r in rows if r["l3a_signal"] in signals]

        if fii_dirs:
            tickers_ok = set()
            for d in fii_dirs:
                if d == "buy":
                    tickers_ok |= set(df[df["fii_change_qoq"] > 0]["ticker"])
                elif d == "sell":
                    tickers_ok |= set(df[df["fii_change_qoq"] < 0]["ticker"])
                else:
                    tickers_ok |= set(df[df["fii_change_qoq"] == 0]["ticker"])
            rows = [r for r in rows if r["ticker"] in tickers_ok]

        if dii_dirs:
            tickers_ok = set()
            for d in dii_dirs:
                if d == "buy":
                    tickers_ok |= set(df[df["dii_change_qoq"] > 0]["ticker"])
                elif d == "sell":
                    tickers_ok |= set(df[df["dii_change_qoq"] < 0]["ticker"])
                else:
                    tickers_ok |= set(df[df["dii_change_qoq"] == 0]["ticker"])
            rows = [r for r in rows if r["ticker"] in tickers_ok]

        if pledge_filters:
            tickers_ok = set()
            for p in pledge_filters:
                if p == "clean":
                    tickers_ok |= set(df[df["pledged_pct"] < 5]["ticker"])
                elif p == "warn":
                    tickers_ok |= set(df[(df["pledged_pct"] >= 5) & (df["pledged_pct"] <= 20)]["ticker"])
                else:
                    tickers_ok |= set(df[df["pledged_pct"] > 20]["ticker"])
            rows = [r for r in rows if r["ticker"] in tickers_ok]

        return rows
