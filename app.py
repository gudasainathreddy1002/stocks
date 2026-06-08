"""
ALPHA-30 MACRO GATE — Main Dash application.

NSE Market Regime Dashboard with 6 macro filters and capital deployment engine.
"""

import logging
from logging.handlers import RotatingFileHandler
from typing import Any, Dict, Optional, Tuple

import dash
from dash import Dash, Input, Output, State, callback, dcc, html, no_update
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import (
    AD_RATIO_THRESHOLD,
    COLOR_BACKGROUND,
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_FAIL,
    COLOR_MUTED,
    COLOR_PASS,
    COLOR_TEXT,
    COLOR_UNAVAILABLE,
    COLOR_WARNING,
    DASH_DEBUG,
    DASH_HOST,
    DASH_PORT,
    LOG_FILE,
    VIX_DEFENSIVE_MIN,
    VIX_FULL_ALLOCATION_MAX,
)
from data_fetcher import DashboardData, combined_daily_net, get_fetcher
from decision_engine import DeploymentDecision, run_decision_engine
from filters import AllFiltersResult, FilterResult, FilterStatus
from layer3_ui import build_layer3_layout, load_layer3_data, register_layer3_callbacks
from layer4_ui import build_layer4_layout, load_layer4_data, register_layer4_callbacks
from alpha_picks_ui import build_alpha_picks_layout
from notifier import send_notification
from scheduler import create_scheduler
from utils import (
    format_countdown,
    format_indian_crores,
    format_indian_currency,
    format_ist_timestamp,
    get_ist_now,
    get_next_scheduled_run,
)

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logger = logging.getLogger("alpha30")
logger.setLevel(logging.INFO)
_formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

_file_handler = RotatingFileHandler(LOG_FILE, maxBytes=5_000_000, backupCount=3)
_file_handler.setFormatter(_formatter)
logger.addHandler(_file_handler)

_console_handler = logging.StreamHandler()
_console_handler.setFormatter(_formatter)
logger.addHandler(_console_handler)

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------
_state: Dict[str, Any] = {
    "dashboard_data": None,
    "filter_results": None,
    "decision": None,
    "last_refreshed": None,
    "initialized": False,
}


def _refresh_data(is_scheduled: bool = False, use_cache: bool = True) -> None:
    """
    Fetch data, evaluate filters, compute decision, optionally send email.

    Args:
        is_scheduled: True if triggered by scheduler (sends email).
        use_cache: Whether to use 15-minute data cache.
    """
    logger.info("Refreshing dashboard data (scheduled=%s, cache=%s)", is_scheduled, use_cache)
    fetcher = get_fetcher()
    data = fetcher.fetch_all(use_cache=use_cache)
    filter_results, decision = run_decision_engine(data)

    _state["dashboard_data"] = data
    _state["filter_results"] = filter_results
    _state["decision"] = decision
    _state["last_refreshed"] = get_ist_now()

    if is_scheduled:
        send_notification(decision, filter_results)


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
BASE_STYLE = {
    "backgroundColor": COLOR_BACKGROUND,
    "color": COLOR_TEXT,
    "fontFamily": "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
    "minHeight": "100vh",
    "padding": "0",
    "margin": "0",
}

CARD_STYLE = {
    "backgroundColor": COLOR_CARD,
    "border": f"1px solid {COLOR_BORDER}",
    "borderRadius": "12px",
    "padding": "20px",
    "marginBottom": "16px",
    "height": "100%",
}


def _status_badge(status: FilterStatus, color: str) -> html.Span:
    """Render a colored status badge."""
    return html.Span(
        status.value,
        style={
            "backgroundColor": color,
            "color": "#0d1117" if status != FilterStatus.UNAVAILABLE else COLOR_TEXT,
            "padding": "4px 12px",
            "borderRadius": "20px",
            "fontWeight": "700",
            "fontSize": "12px",
            "letterSpacing": "0.5px",
        },
    )


def _mini_sparkline(values: Optional[list], color: str) -> dcc.Graph:
    """Create a small sparkline chart."""
    if not values:
        return html.Div("No chart data", style={"color": COLOR_MUTED, "fontSize": "12px"})

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            y=values,
            mode="lines",
            line=dict(color=color, width=2),
            fill="tozeroy",
            fillcolor=f"rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.15)",
        )
    )
    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        height=60,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=False,
    )
    return dcc.Graph(figure=fig, config={"displayModeBar": False}, style={"height": "60px"})


def _build_filter_card(f: FilterResult) -> dbc.Col:
    """Build a single filter card component."""
    fii_expand = None
    if f.filter_num == 4 and f.details.get("daily_flows"):
        has_dii = f.details.get("has_dii", False)
        rows = []
        for day in f.details["daily_flows"]:
            fii_net = day.get("net_crores", 0)
            cells = [
                html.Td(day.get("date", ""), style={"padding": "4px 8px", "fontSize": "12px"}),
                html.Td(
                    format_indian_crores(fii_net),
                    style={
                        "padding": "4px 8px",
                        "fontSize": "12px",
                        "color": COLOR_PASS if fii_net > 0 else COLOR_FAIL,
                    },
                ),
            ]
            if has_dii:
                dii_net = day.get("dii_net_crores", 0)
                cells.append(
                    html.Td(
                        format_indian_crores(dii_net),
                        style={
                            "padding": "4px 8px",
                            "fontSize": "12px",
                            "color": COLOR_PASS if dii_net > 0 else COLOR_FAIL,
                        },
                    )
                )
                combined = day.get("combined_net_crores")
                if combined is not None:
                    cells.append(
                        html.Td(
                            format_indian_crores(combined),
                            style={
                                "padding": "4px 8px",
                                "fontSize": "12px",
                                "color": COLOR_PASS if combined > 0 else COLOR_FAIL,
                            },
                        )
                    )
            rows.append(html.Tr(cells))

        headers = [
            html.Th("Date", style={"padding": "4px 8px", "fontSize": "11px"}),
            html.Th("FII Net", style={"padding": "4px 8px", "fontSize": "11px"}),
        ]
        if has_dii:
            headers.append(html.Th("DII Net", style={"padding": "4px 8px", "fontSize": "11px"}))
            if any(d.get("combined_net_crores") is not None for d in f.details["daily_flows"]):
                headers.append(html.Th("Combined", style={"padding": "4px 8px", "fontSize": "11px"}))

        fii_expand = html.Details([
            html.Summary("Daily FII & DII breakdown", style={"cursor": "pointer", "fontSize": "12px", "color": COLOR_MUTED}),
            html.Table(
                [html.Thead(html.Tr(headers))] + [html.Tbody(rows)],
                style={"width": "100%", "marginTop": "8px"},
            ),
        ])

    manual_link = None
    if f.status == FilterStatus.UNAVAILABLE and f.details.get("manual_url"):
        manual_link = html.A(
            "Check manually at nseindia.com →",
            href=f.details["manual_url"],
            target="_blank",
            style={"color": COLOR_WARNING, "fontSize": "12px"},
        )

    return dbc.Col(
        html.Div([
            html.Div([
                html.Span(f"FILTER {f.filter_num}", style={"color": COLOR_MUTED, "fontSize": "11px", "fontWeight": "600"}),
                _status_badge(f.status, f.color),
            ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "marginBottom": "8px"}),
            html.H5(f.name, style={"margin": "0 0 12px 0", "fontSize": "14px", "fontWeight": "600"}),
            html.Div([
                html.Div([
                    html.Span("Current", style={"color": COLOR_MUTED, "fontSize": "11px", "display": "block"}),
                    html.Span(f.current_value, style={"fontSize": "20px", "fontWeight": "700"}),
                ], style={"flex": "1"}),
                html.Div([
                    html.Span("Threshold", style={"color": COLOR_MUTED, "fontSize": "11px", "display": "block"}),
                    html.Span(f.threshold_value, style={"fontSize": "14px"}),
                ], style={"flex": "1"}),
            ], style={"display": "flex", "gap": "16px", "marginBottom": "8px"}),
            html.P(f.gap_display, style={"fontSize": "13px", "color": COLOR_MUTED, "margin": "4px 0"}),
            html.P(
                f"Strict DMA: {f.details['dma_strict']:,.2f}",
                style={"fontSize": "11px", "color": COLOR_MUTED, "margin": "0"},
            ) if f.filter_num in (1, 2) and f.details.get("dma_strict") is not None else html.Span(),
            html.P(
                f.details.get("pass_hint"),
                style={
                    "fontSize": "12px",
                    "color": COLOR_PASS if f.status == FilterStatus.PASS else COLOR_WARNING,
                    "margin": "4px 0",
                    "fontWeight": "600",
                },
            ) if f.filter_num in (1, 2, 3, 4) and f.details.get("pass_hint") else html.Span(),
            html.P(f.message, style={"fontSize": "12px", "margin": "4px 0 8px 0"}),
            _mini_sparkline(f.sparkline_data, f.color) if f.sparkline_data else html.Div(),
            fii_expand,
            manual_link,
            html.Span(
                f"Source: {f.details.get('source')}",
                style={"fontSize": "10px", "color": COLOR_PASS, "display": "block", "marginTop": "4px"},
            ) if f.filter_num in (1, 2, 3, 4, 5, 6) and f.details.get("source") else html.Span(),
            html.Span(
                f"Data: {f.timestamp[:19] if f.timestamp else 'N/A'}",
                style={"fontSize": "10px", "color": COLOR_MUTED, "display": "block", "marginTop": "8px"},
            ),
        ], style=CARD_STYLE),
        xs=12, md=6,
        className="mb-3",
    )


def _build_decision_banner(decision: Optional[DeploymentDecision]) -> html.Div:
    """Build the large color-coded decision banner."""
    if decision is None:
        return html.Div("Loading...", style={"padding": "40px", "textAlign": "center"})

    failed_msg = None
    if decision.failed_filters:
        failed_msg = html.P(
            f"Failed: {', '.join(decision.failed_filters)}",
            style={"fontSize": "16px", "marginTop": "12px", "opacity": 0.9},
        )

    return html.Div([
        html.H2(decision.decision.value, style={"fontSize": "28px", "fontWeight": "700", "margin": "0"}),
        html.P(
            format_indian_currency(decision.capital),
            style={"fontSize": "48px", "fontWeight": "800", "margin": "8px 0", "letterSpacing": "-1px"},
        ),
        html.P(decision.rule_applied, style={"fontSize": "14px", "opacity": 0.85, "margin": "0"}),
        failed_msg,
    ], style={
        "backgroundColor": decision.color,
        "color": "#0d1117",
        "padding": "32px 24px",
        "borderRadius": "12px",
        "textAlign": "center",
        "marginBottom": "24px",
        "width": "100%",
    })


def _build_vix_gauge(vix: float) -> dcc.Graph:
    """Build VIX zone indicator gauge."""
    max_vix = 40
    fig = go.Figure()

    # Zone backgrounds
    fig.add_trace(go.Bar(
        x=[VIX_FULL_ALLOCATION_MAX],
        y=["VIX"],
        orientation="h",
        marker_color=COLOR_PASS,
        showlegend=False,
        hoverinfo="skip",
    ))
    fig.add_trace(go.Bar(
        x=[VIX_DEFENSIVE_MIN - VIX_FULL_ALLOCATION_MAX],
        y=["VIX"],
        orientation="h",
        marker_color=COLOR_WARNING,
        showlegend=False,
        hoverinfo="skip",
    ))
    fig.add_trace(go.Bar(
        x=[max_vix - VIX_DEFENSIVE_MIN],
        y=["VIX"],
        orientation="h",
        marker_color=COLOR_FAIL,
        showlegend=False,
        hoverinfo="skip",
    ))

    fig.add_vline(x=vix, line_width=3, line_color="#ffffff", annotation_text=f"VIX {vix:.2f}")

    fig.update_layout(
        barmode="stack",
        height=120,
        margin=dict(l=20, r=20, t=30, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(range=[0, max_vix], title="India VIX", color=COLOR_TEXT, gridcolor=COLOR_BORDER),
        yaxis=dict(visible=False),
        showlegend=False,
        annotations=[
            dict(x=VIX_FULL_ALLOCATION_MAX / 2, y=1.15, xref="x", yref="paper", text="Full Deploy (<18)", showarrow=False, font=dict(size=10, color=COLOR_PASS)),
            dict(x=(VIX_FULL_ALLOCATION_MAX + VIX_DEFENSIVE_MIN) / 2, y=1.15, xref="x", yref="paper", text="Caution (18-25)", showarrow=False, font=dict(size=10, color=COLOR_WARNING)),
            dict(x=(VIX_DEFENSIVE_MIN + max_vix) / 2, y=1.15, xref="x", yref="paper", text="Defensive (>25)", showarrow=False, font=dict(size=10, color=COLOR_FAIL)),
        ],
    )
    return dcc.Graph(figure=fig, config={"displayModeBar": False})


def _build_fii_chart(daily_flows: list) -> dcc.Graph:
    """Build FII & DII 10-day bar chart with FII cumulative line."""
    if not daily_flows:
        fig = go.Figure()
        fig.add_annotation(text="FII/DII data unavailable", showarrow=False, font=dict(color=COLOR_MUTED))
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=250)
        return dcc.Graph(figure=fig, config={"displayModeBar": False})

    ordered = list(reversed(daily_flows))
    dates = [d.get("date", "") for d in ordered]
    fii_flows = [d.get("net_crores", 0) for d in ordered]
    has_dii = any("dii_net_crores" in d for d in ordered)
    dii_flows = [d.get("dii_net_crores", 0) for d in ordered] if has_dii else []

    cumulative_fii = []
    cumulative_combined = []
    running_fii = 0.0
    running_combined = 0.0
    for fii_v, day in zip(fii_flows, ordered):
        running_fii += fii_v
        cumulative_fii.append(running_fii)
        running_combined += combined_daily_net(day)
        cumulative_combined.append(running_combined)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=dates,
            y=fii_flows,
            name="FII Daily",
            marker_color=[COLOR_PASS if v > 0 else COLOR_FAIL for v in fii_flows],
        ),
        secondary_y=False,
    )
    if has_dii:
        fig.add_trace(
            go.Bar(
                x=dates,
                y=dii_flows,
                name="DII Daily",
                marker_color=[COLOR_WARNING if v > 0 else "#8b949e" for v in dii_flows],
                opacity=0.85,
            ),
            secondary_y=False,
        )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=cumulative_combined if has_dii else cumulative_fii,
            mode="lines+markers",
            line=dict(color="#58a6ff", width=2),
            name="FII + DII Cumulative" if has_dii else "FII Cumulative",
        ),
        secondary_y=True,
    )

    fig.update_layout(
        barmode="group",
        height=300,
        margin=dict(l=40, r=40, t=30, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_TEXT),
        legend=dict(orientation="h", y=1.14),
        xaxis=dict(gridcolor=COLOR_BORDER),
        yaxis=dict(title="Daily (₹ Cr)", gridcolor=COLOR_BORDER),
        yaxis2=dict(
            title="FII + DII Cumulative (₹ Cr)" if has_dii else "FII Cumulative (₹ Cr)",
            gridcolor=COLOR_BORDER,
        ),
    )
    return dcc.Graph(figure=fig, config={"displayModeBar": False})


def _build_fii_panel_content(fii_daily: list) -> html.Div:
    """FII + DII summary and chart for the last 10 trading days."""
    fii_cumulative = sum(d.get("net_crores", 0) for d in fii_daily)
    has_dii = any("dii_net_crores" in d for d in fii_daily)
    dii_cumulative = sum(d.get("dii_net_crores", 0) for d in fii_daily) if has_dii else 0.0
    combined_cumulative = sum(combined_daily_net(d) for d in fii_daily)

    children = [
        html.H5("FII + DII Cash Market Flows (Last 10 Days)", style={"marginBottom": "4px", "fontWeight": "600"}),
        html.P(
            f"FII + DII 10-Day: {format_indian_crores(combined_cumulative)}",
            style={
                "fontSize": "22px",
                "fontWeight": "800",
                "margin": "0 0 8px 0",
                "color": COLOR_PASS if combined_cumulative > 0 else COLOR_FAIL,
            },
        ),
        html.P(
            f"FII: {format_indian_crores(fii_cumulative)}  ·  DII: {format_indian_crores(dii_cumulative)}",
            style={"fontSize": "13px", "color": COLOR_MUTED, "margin": "0 0 8px 0"},
        ) if has_dii else html.Span(),
    ]
    children.append(_build_fii_chart(fii_daily))
    return html.Div(children)


def _build_breadth_chart(advances: int, declines: int, ratio: float) -> html.Div:
    """Build market breadth horizontal stacked bar."""
    total = advances + declines if (advances + declines) > 0 else 1
    adv_pct = (advances / total) * 100
    dec_pct = (declines / total) * 100

    return html.Div([
        html.Div([
            html.Span(f"A/D Ratio: {ratio:.2f}", style={"fontSize": "28px", "fontWeight": "700", "color": COLOR_PASS if ratio > AD_RATIO_THRESHOLD else COLOR_FAIL}),
        ], style={"marginBottom": "16px"}),
        html.Div([
            html.Div(style={"width": f"{adv_pct}%", "backgroundColor": COLOR_PASS, "height": "32px", "borderRadius": "4px 0 0 4px"}),
            html.Div(style={"width": f"{dec_pct}%", "backgroundColor": COLOR_FAIL, "height": "32px", "borderRadius": "0 4px 4px 0"}),
        ], style={"display": "flex", "borderRadius": "4px", "overflow": "hidden", "marginBottom": "12px"}),
        html.Div([
            html.Span(f"▲ Advances: {advances:,}", style={"color": COLOR_PASS, "marginRight": "24px", "fontSize": "14px"}),
            html.Span(f"▼ Declines: {declines:,}", style={"color": COLOR_FAIL, "fontSize": "14px"}),
        ]),
    ])


def _build_layer1_content(
    decision: Optional[DeploymentDecision],
    filter_cards: list,
    vix_value: float,
    fii_daily: list,
    advances: int,
    declines: int,
    ratio: float,
) -> html.Div:
    """Layer 1 macro gate dashboard content."""
    return html.Div([
        html.Div(id="decision-banner", children=[_build_decision_banner(decision)]),
        html.H4("Macro Filters", style={"marginBottom": "16px", "fontWeight": "600"}),
        dbc.Row(filter_cards, id="filter-cards", className="g-3"),
        dbc.Row([
            dbc.Col(
                html.Div([
                    html.H5("VIX Zone Indicator", style={"marginBottom": "12px", "fontWeight": "600"}),
                    _build_vix_gauge(vix_value) if vix_value else html.P("VIX data unavailable", style={"color": COLOR_UNAVAILABLE}),
                    html.P(
                        f"Current VIX: {vix_value:.2f}" if vix_value else "",
                        style={"textAlign": "center", "fontSize": "18px", "fontWeight": "700", "marginTop": "8px"},
                    ),
                ], style=CARD_STYLE),
                xs=12, lg=4,
            ),
            dbc.Col(
                html.Div(id="fii-panel", children=[_build_fii_panel_content(fii_daily)], style=CARD_STYLE),
                xs=12, lg=4,
            ),
            dbc.Col(
                html.Div([
                    html.H5("Market Breadth", style={"marginBottom": "12px", "fontWeight": "600"}),
                    html.Div(id="breadth-panel", children=[_build_breadth_chart(advances, declines, ratio)]),
                ], style=CARD_STYLE),
                xs=12, lg=4,
            ),
        ], className="g-3 mt-2"),
    ], style={"padding": "24px", "maxWidth": "1400px", "margin": "0 auto"})


def _build_layout() -> html.Div:
    """Build the complete dashboard layout."""
    data: Optional[DashboardData] = _state.get("dashboard_data")
    filter_results: Optional[AllFiltersResult] = _state.get("filter_results")
    decision: Optional[DeploymentDecision] = _state.get("decision")
    last_refreshed = _state.get("last_refreshed")

    filter_cards = []
    if filter_results:
        filter_cards = [_build_filter_card(f) for f in filter_results.filters]

    vix_value = filter_results.vix_value if filter_results else 0.0
    fii_daily = filter_results.fii_daily if filter_results else []
    advances = filter_results.breadth_advances if filter_results else 0
    declines = filter_results.breadth_declines if filter_results else 0
    ratio = advances / declines if declines > 0 else 0.0

    try:
        layer4_content = build_layer4_layout(load_layer4_data())
    except FileNotFoundError as exc:
        layer4_content = html.Div(str(exc), style={"color": COLOR_FAIL, "padding": "24px"})

    try:
        layer3_content = build_layer3_layout(load_layer3_data())
    except FileNotFoundError as exc:
        layer3_content = html.Div(str(exc), style={"color": COLOR_FAIL, "padding": "24px"})

    try:
        alpha_content = build_alpha_picks_layout()
    except Exception as exc:
        alpha_content = html.Div(f"Alpha Picks error: {exc}", style={"color": COLOR_FAIL, "padding": "24px"})

    layer1_content = _build_layer1_content(
        decision, filter_cards, vix_value, fii_daily, advances, declines, ratio
    )

    return html.Div([
        # Google Fonts
        html.Link(
            rel="stylesheet",
            href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap",
        ),

        # Header
        html.Div([
            html.Div([
                html.H1("ALPHA-30 MACRO GATE", style={"margin": "0", "fontSize": "24px", "fontWeight": "800", "letterSpacing": "1px"}),
                html.P("NSE Market Regime Dashboard", style={"margin": "4px 0 0 0", "color": COLOR_MUTED, "fontSize": "14px"}),
            ]),
            html.Div([
                html.Div([
                    html.Span("Last refreshed: ", style={"color": COLOR_MUTED, "fontSize": "12px"}),
                    html.Span(
                        format_ist_timestamp(last_refreshed) if last_refreshed else "Never",
                        id="last-refreshed-text",
                        style={"fontSize": "12px"},
                    ),
                ], style={"marginBottom": "4px"}),
                html.Div([
                    html.Span("Next auto-run: ", style={"color": COLOR_MUTED, "fontSize": "12px"}),
                    html.Span(id="countdown-text", style={"fontSize": "12px", "color": COLOR_PASS}),
                ]),
            ], style={"textAlign": "right"}),
            html.Button(
                "REFRESH NOW",
                id="refresh-btn",
                n_clicks=0,
                style={
                    "backgroundColor": COLOR_PASS,
                    "color": "#0d1117",
                    "border": "none",
                    "padding": "10px 24px",
                    "borderRadius": "8px",
                    "fontWeight": "700",
                    "cursor": "pointer",
                    "fontSize": "13px",
                    "letterSpacing": "0.5px",
                    "marginLeft": "16px",
                },
            ),
        ], style={
            "display": "flex",
            "justifyContent": "space-between",
            "alignItems": "center",
            "padding": "20px 24px",
            "borderBottom": f"1px solid {COLOR_BORDER}",
            "flexWrap": "wrap",
            "gap": "16px",
        }),

        dcc.Tabs(
            id="main-tabs",
            value="layer1",
            children=[
                dcc.Tab(
                    label="Layer 1 — Macro Gate",
                    value="layer1",
                    children=[layer1_content],
                    style={"color": COLOR_MUTED},
                    selected_style={"color": COLOR_PASS, "fontWeight": "700"},
                ),
                dcc.Tab(
                    label="Layer 4 — Derivatives Momentum",
                    value="layer4",
                    children=[layer4_content],
                    style={"color": COLOR_MUTED},
                    selected_style={"color": COLOR_PASS, "fontWeight": "700"},
                ),
                dcc.Tab(
                    label="Layer 3 — Smart Money",
                    value="layer3",
                    children=[layer3_content],
                    style={"color": COLOR_MUTED},
                    selected_style={"color": COLOR_PASS, "fontWeight": "700"},
                ),
                dcc.Tab(
                    label="🏆 ALPHA PICKS",
                    value="alpha",
                    children=[alpha_content],
                    style={"color": COLOR_MUTED},
                    selected_style={"color": COLOR_PASS, "fontWeight": "700"},
                ),
            ],
            colors={
                "border": COLOR_BORDER,
                "primary": COLOR_PASS,
                "background": COLOR_BACKGROUND,
            },
        ),

        dcc.Interval(id="countdown-interval", interval=1000, n_intervals=0),
        dcc.Store(id="refresh-store"),
    ], style=BASE_STYLE)


# ---------------------------------------------------------------------------
# Dash app
# ---------------------------------------------------------------------------
app: Dash = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.DARKLY],
    suppress_callback_exceptions=True,
    title="ALPHA-30 MACRO GATE",
)
app.layout = _build_layout


@callback(
    Output("decision-banner", "children"),
    Output("filter-cards", "children"),
    Output("last-refreshed-text", "children"),
    Output("fii-panel", "children"),
    Output("breadth-panel", "children"),
    Input("refresh-btn", "n_clicks"),
    prevent_initial_call=False,
)
def on_refresh(n_clicks: int) -> Tuple:
    """Handle manual refresh button click and initial page load."""
    if not _state.get("initialized") or (n_clicks and n_clicks > 0):
        force = bool(n_clicks and n_clicks > 0)
        if force:
            logger.info("Manual refresh requested (n_clicks=%d)", n_clicks)
        else:
            logger.info("Initial dashboard data load")
        try:
            _refresh_data(is_scheduled=False, use_cache=not force)
        except Exception as exc:
            logger.error("Refresh failed: %s", exc, exc_info=True)
        _state["initialized"] = True

    data = _state.get("dashboard_data")
    filter_results: Optional[AllFiltersResult] = _state.get("filter_results")
    decision: Optional[DeploymentDecision] = _state.get("decision")
    last_refreshed = _state.get("last_refreshed")

    if filter_results is None:
        return no_update, no_update, no_update, no_update, no_update

    filter_cards = [_build_filter_card(f) for f in filter_results.filters]
    vix_value = filter_results.vix_value
    fii_daily = filter_results.fii_daily
    fii_cumulative = sum(d.get("net_crores", 0) for d in fii_daily)
    advances = filter_results.breadth_advances
    declines = filter_results.breadth_declines
    ratio = advances / declines if declines > 0 else 0.0

    return (
        [_build_decision_banner(decision)],
        filter_cards,
        format_ist_timestamp(last_refreshed) if last_refreshed else "Never",
        [_build_fii_panel_content(fii_daily)],
        [_build_breadth_chart(advances, declines, ratio)],
    )


register_layer4_callbacks(app)
register_layer3_callbacks(app)


@callback(
    Output("countdown-text", "children"),
    Input("countdown-interval", "n_intervals"),
)
def update_countdown(_: int) -> str:
    """Update countdown timer every second."""
    next_run = get_next_scheduled_run()
    countdown = format_countdown(next_run)
    return f"{format_ist_timestamp(next_run)} ({countdown})"


def main() -> None:
    """Entry point — start scheduler and Dash server."""
    scheduler = create_scheduler(lambda is_scheduled: _refresh_data(is_scheduled=is_scheduled, use_cache=False))
    scheduler.start()
    logger.info("Starting ALPHA-30 MACRO GATE on http://%s:%d", DASH_HOST, DASH_PORT)

    try:
        app.run(host=DASH_HOST, port=DASH_PORT, debug=DASH_DEBUG)
    finally:
        scheduler.stop()


if __name__ == "__main__":
    main()
