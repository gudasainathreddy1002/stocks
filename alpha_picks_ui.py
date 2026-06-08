"""
ALPHA PICKS — Cross-layer integration dashboard (Layer 3 + Layer 4).
"""

from typing import Any, Dict, List, Optional

import plotly.graph_objects as go
from dash import dcc, html
import dash_bootstrap_components as dbc

from config import COLOR_BORDER, COLOR_CARD, COLOR_FAIL, COLOR_MUTED, COLOR_PASS, COLOR_TEXT, COLOR_WARNING
from cross_layer import compute_alpha_tiers

ALPHA_TIER_COLORS = {
    "TIER_1": "#00d4aa",
    "TIER_2": "#3fb950",
    "TIER_3": "#d29922",
}

CARD_STYLE = {
    "backgroundColor": COLOR_CARD,
    "border": f"1px solid {COLOR_BORDER}",
    "borderRadius": "12px",
    "padding": "20px",
    "marginBottom": "16px",
}


def _alpha_badge(tier: str) -> html.Span:
    labels = {"TIER_1": "🏆 HIGHEST", "TIER_2": "✅ HIGH", "TIER_3": "🔶 MODERATE"}
    return html.Span(
        labels.get(tier, tier),
        style={
            "backgroundColor": ALPHA_TIER_COLORS.get(tier, COLOR_MUTED),
            "color": "#0d1117",
            "padding": "3px 10px",
            "borderRadius": "12px",
            "fontSize": "13px",
            "fontWeight": "700",
        },
    )


def _tier_table(tier_df, tier_key: str, title: str) -> html.Div:
    border_color = ALPHA_TIER_COLORS.get(tier_key, COLOR_MUTED)
    rows = []
    for _, r in tier_df.iterrows():
        chg = r.get("f30_price_chg_pct", 0)
        chg_color = "#3fb950" if chg > 0 else COLOR_FAIL
        rows.append(html.Tr([
            html.Td(r["ticker"], style={"fontWeight": "600", "borderLeft": f"4px solid {border_color}"}),
            html.Td(f"₹{r.get('spot_price', 0):,.2f}"),
            html.Td(f"{r.get('fii_change_qoq', 0):+.1f}%"),
            html.Td(f"{r.get('dii_change_qoq', 0):+.1f}%"),
            html.Td(r.get("l3a_signal", "").replace("_", " "), style={"fontSize": "11px"}),
            html.Td(f"{chg:+.2f}%", style={"color": chg_color}),
            html.Td(f"{r.get('f29_coc_pct', 0):.2f}%"),
            html.Td(r.get("f30_signal", "").replace("_", " "), style={"fontSize": "11px"}),
            html.Td(f"{r.get('f33_pcr', 0):.3f}"),
            html.Td(r.get("layer4_verdict", "")),
            html.Td("L3 ✅ + L4 ✅", style={"color": COLOR_PASS, "fontWeight": "600"}),
            html.Td(r.get("mwpl_status", "CLEAR")),
        ]))

    headers = [
        "Ticker", "Spot", "FII Δ", "DII Δ", "L3 Signal", "Price Δ%",
        "CoC%", "F30", "PCR", "L4 Verdict", "Score", "MWPL",
    ]
    return html.Div([
        html.Div([
            _alpha_badge(tier_key),
            html.H5(title, style={"fontWeight": "600", "margin": f"8px 0 12px 0", "display": "inline", "marginLeft": "12px"}),
            html.Span(f" ({len(tier_df)})", style={"color": COLOR_MUTED}),
        ]),
        html.Div([
            html.Table([
                html.Thead(html.Tr([html.Th(h) for h in headers])),
                html.Tbody(rows),
            ], style={"width": "100%", "fontSize": "12px", "borderCollapse": "collapse"}),
        ], style={"maxHeight": "420px", "overflowY": "auto", "overflowX": "auto"}),
    ], style=CARD_STYLE)


def _build_venn(overlap: int, l3_count: int, l4_count: int) -> html.Div:
    """Venn-style overlap visualization using Plotly circles."""
    fig = go.Figure()
    fig.add_shape(type="circle", xref="x", yref="y", x0=-1.5, y0=-1, x1=0.5, y1=1.5,
                  line=dict(color="#58a6ff", width=2), fillcolor="rgba(88,166,255,0.15)")
    fig.add_shape(type="circle", xref="x", yref="y", x0=-0.5, y0=-1, x1=1.5, y1=1.5,
                  line=dict(color="#00d4aa", width=2), fillcolor="rgba(0,212,170,0.15)")
    fig.add_annotation(x=-0.6, y=0.5, text=f"Layer 3 PASS<br>{l3_count} stocks", showarrow=False, font=dict(size=11, color=COLOR_TEXT))
    fig.add_annotation(x=0.6, y=0.5, text=f"Layer 4 BUY+<br>{l4_count} stocks", showarrow=False, font=dict(size=11, color=COLOR_TEXT))
    fig.add_annotation(x=0, y=0.2, text=f"<b>OVERLAP</b><br>{overlap} stocks<br>= ALPHA", showarrow=False, font=dict(size=13, color=COLOR_PASS))
    fig.update_layout(
        height=220,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False, range=[-2, 2]),
        yaxis=dict(visible=False, range=[-1.5, 2]),
    )
    return html.Div([
        html.H5("Layer 3 ∩ Layer 4 Overlap", style={"fontWeight": "600", "marginBottom": "8px"}),
        dcc.Graph(figure=fig, config={"displayModeBar": False}),
    ], style=CARD_STYLE)


def build_alpha_picks_layout() -> html.Div:
    """Build ALPHA PICKS cross-layer dashboard."""
    tiers = compute_alpha_tiers()
    t1, t2, t3 = tiers["tier1"], tiers["tier2"], tiers["tier3"]
    disq = tiers["disqualified"]

    disq_items = []
    for d in disq:
        disq_items.append(html.Li([
            html.Strong(d["ticker"]),
            f": L4 {d['layer4_verdict']} + L3 {d['l3a_signal']} — ",
            html.Span(d["reasons"], style={"color": COLOR_FAIL}),
        ]))

    return html.Div([
        html.Div([
            html.H2("🏆 ALPHA PICKS — CROSS-LAYER CONVICTION", style={"margin": "0", "fontSize": "26px", "fontWeight": "800"}),
            html.P("Stocks passing Layer 3 (Smart Money) + Layer 4 (Derivatives)", style={"color": COLOR_MUTED, "margin": "6px 0 16px 0"}),
            html.Span(f"{len(t1)} HIGHEST CONVICTION", style={"fontSize": "28px", "fontWeight": "800", "color": ALPHA_TIER_COLORS["TIER_1"], "display": "block"}),
            html.Span("L3 DUAL + L4 STRONG_BUY", style={"fontSize": "12px", "color": COLOR_MUTED}),
            html.P(f"{len(t2)} HIGH CONVICTION (L3 DUAL + L4 BUY)", style={"fontSize": "16px", "marginTop": "12px", "color": ALPHA_TIER_COLORS["TIER_2"]}),
        ], style={**CARD_STYLE, "background": f"linear-gradient(135deg, {COLOR_CARD} 0%, #1a2a1a 100%)", "border": f"1px solid {ALPHA_TIER_COLORS['TIER_1']}"}),

        _build_venn(tiers["overlap_count"], tiers["l3_pass_count"], tiers["l4_buy_plus_count"]),

        _tier_table(t1, "TIER_1", "HIGHEST CONVICTION"),
        _tier_table(t2, "TIER_2", "HIGH CONVICTION"),
        _tier_table(t3, "TIER_3", "MODERATE CONVICTION") if len(t3) > 0 else html.Span(),

        html.Div([
            html.H5("⛔ DISQUALIFIED — Would-be Alpha Picks", style={"color": COLOR_FAIL, "fontWeight": "700"}),
            html.Ul(disq_items),
        ], style={**CARD_STYLE, "border": f"2px solid {COLOR_FAIL}"}) if disq_items else html.Span(),

        html.P("Cross-layer merge: Layer3_Institutional_Data.csv ∩ Layer4_Results_MWPL_Filtered.csv", style={"fontSize": "11px", "color": COLOR_PASS}),
    ], style={"padding": "24px", "maxWidth": "1400px", "margin": "0 auto"})
