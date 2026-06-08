"""
Filter evaluation logic for ALPHA-30 MACRO GATE.

Evaluates all 6 macro filters and returns structured pass/fail results.
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from config import (
    AD_RATIO_THRESHOLD,
    BANK_NIFTY_DMA_PERIOD,
    COLOR_FAIL,
    COLOR_PASS,
    COLOR_UNAVAILABLE,
    COLOR_WARNING,
    DMA_PASS_MODE,
    DMA_PASS_TOLERANCE_PCT,
    NIFTY_DMA_PERIOD,
    VIX_DEFENSIVE_MIN,
    VIX_FULL_ALLOCATION_MAX,
)
from data_fetcher import DashboardData, combined_daily_net
from utils import format_indian_crores, format_pct

logger = logging.getLogger(__name__)


def _dma_pass_hint(close: float, dma: float, passed: bool) -> str:
    """Human-readable pass level and distance from DMA."""
    if passed:
        if close > dma:
            return f"Cleared DMA by {close - dma:,.2f} pts"
        return f"Within {DMA_PASS_TOLERANCE_PCT:.1f}% tolerance ({close - dma:+,.2f} pts vs DMA)"
    points_needed = dma - close
    pct_needed = ((dma / close) - 1) * 100 if close else 0.0
    if DMA_PASS_MODE == "tolerance":
        return (
            f"Pass if close > {dma * (1 - DMA_PASS_TOLERANCE_PCT / 100):,.2f} "
            f"(+{points_needed:,.2f} pts, +{pct_needed:.2f}% to strict DMA)"
        )
    return f"Pass if close > {dma:,.2f} (+{points_needed:,.2f} pts, +{pct_needed:.2f}%)"


def _trend_filter_passed(close: float, dma: float, gap_pct: float) -> bool:
    """Evaluate index trend filter using strict or tolerance mode."""
    if DMA_PASS_MODE == "strict":
        return close > dma
    return gap_pct >= -DMA_PASS_TOLERANCE_PCT


def _dma_pass_floor(dma: float) -> float:
    """Minimum close to pass when tolerance mode is enabled."""
    if DMA_PASS_MODE == "strict":
        return dma
    return dma * (1 - DMA_PASS_TOLERANCE_PCT / 100)


def _dma_threshold_label(dma: float, period: int) -> str:
    """Dashboard threshold text for trend filters."""
    if DMA_PASS_MODE == "strict":
        return f">{dma:,.2f} ({period} DMA)"
    floor = _dma_pass_floor(dma)
    return f">{floor:,.2f} ({period} DMA, {DMA_PASS_TOLERANCE_PCT:.0f}% tol)"


class FilterStatus(str, Enum):
    """Possible filter evaluation statuses."""

    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"
    TRIGGERED = "TRIGGERED"
    UNAVAILABLE = "DATA UNAVAILABLE"


@dataclass
class FilterResult:
    """Result of a single filter evaluation."""

    filter_num: int
    name: str
    status: FilterStatus
    message: str
    current_value: str
    threshold_value: str
    gap_display: str
    color: str
    details: Dict[str, Any] = field(default_factory=dict)
    sparkline_data: Optional[List[float]] = None
    timestamp: str = ""


@dataclass
class AllFiltersResult:
    """Aggregated results for all 6 filters."""

    filters: List[FilterResult]
    fii_daily: List[Dict[str, Any]]
    vix_value: float
    breadth_advances: int
    breadth_declines: int


def evaluate_nifty_trend(data: DashboardData) -> FilterResult:
    """
    Filter 1: Nifty 50 closing price > 85-day SMA.

    Args:
        data: Dashboard data aggregate.

    Returns:
        FilterResult for Nifty 50 trend.
    """
    nifty = data.nifty
    if not nifty.available:
        return FilterResult(
            filter_num=1,
            name="NIFTY 50 TREND",
            status=FilterStatus.UNAVAILABLE,
            message=nifty.error or "Data unavailable",
            current_value="N/A",
            threshold_value=f">{nifty.dma_period}-day SMA",
            gap_display="N/A",
            color=COLOR_UNAVAILABLE,
            timestamp=str(nifty.timestamp),
        )

    passed = _trend_filter_passed(nifty.current_close, nifty.dma_value, nifty.gap_pct)
    strict = nifty.current_close > nifty.dma_value
    if strict:
        msg = f"Nifty above {nifty.dma_period} DMA"
    elif passed:
        msg = f"Nifty within {DMA_PASS_TOLERANCE_PCT:.1f}% of {nifty.dma_period} DMA (tolerance pass)"
    else:
        msg = f"Nifty below {nifty.dma_period} DMA"
    return FilterResult(
        filter_num=1,
        name="NIFTY 50 TREND",
        status=FilterStatus.PASS if passed else FilterStatus.FAIL,
        message=msg,
        current_value=f"{nifty.current_close:,.2f}",
        threshold_value=_dma_threshold_label(nifty.dma_value, nifty.dma_period),
        gap_display=format_pct(nifty.gap_pct),
        color=COLOR_PASS if passed else COLOR_FAIL,
        details={
            "close": nifty.current_close,
            "dma": nifty.dma_value,
            "dma_strict": nifty.dma_value,
            "pass_floor": _dma_pass_floor(nifty.dma_value),
            "tolerance_pct": DMA_PASS_TOLERANCE_PCT if DMA_PASS_MODE == "tolerance" else 0,
            "gap_pct": nifty.gap_pct,
            "source": nifty.source,
            "pass_hint": _dma_pass_hint(nifty.current_close, nifty.dma_value, passed),
        },
        sparkline_data=nifty.history.tolist() if not nifty.history.empty else None,
        timestamp=str(nifty.timestamp),
    )


def evaluate_bank_nifty_trend(data: DashboardData) -> FilterResult:
    """
    Filter 2: Bank Nifty closing price > 45-day SMA.

    Args:
        data: Dashboard data aggregate.

    Returns:
        FilterResult for Bank Nifty trend.
    """
    bank = data.bank_nifty
    if not bank.available:
        return FilterResult(
            filter_num=2,
            name="BANK NIFTY TREND",
            status=FilterStatus.UNAVAILABLE,
            message=bank.error or "Data unavailable",
            current_value="N/A",
            threshold_value=f">{bank.dma_period}-day SMA",
            gap_display="N/A",
            color=COLOR_UNAVAILABLE,
            timestamp=str(bank.timestamp),
        )

    passed = _trend_filter_passed(bank.current_close, bank.dma_value, bank.gap_pct)
    strict = bank.current_close > bank.dma_value
    if strict:
        msg = f"Bank Nifty above {bank.dma_period} DMA"
    elif passed:
        msg = f"Bank Nifty within {DMA_PASS_TOLERANCE_PCT:.1f}% of {bank.dma_period} DMA (tolerance pass)"
    else:
        msg = f"Bank Nifty below {bank.dma_period} DMA"
    return FilterResult(
        filter_num=2,
        name="BANK NIFTY TREND",
        status=FilterStatus.PASS if passed else FilterStatus.FAIL,
        message=msg,
        current_value=f"{bank.current_close:,.2f}",
        threshold_value=_dma_threshold_label(bank.dma_value, bank.dma_period),
        gap_display=format_pct(bank.gap_pct),
        color=COLOR_PASS if passed else COLOR_FAIL,
        details={
            "close": bank.current_close,
            "dma": bank.dma_value,
            "dma_strict": bank.dma_value,
            "pass_floor": _dma_pass_floor(bank.dma_value),
            "tolerance_pct": DMA_PASS_TOLERANCE_PCT if DMA_PASS_MODE == "tolerance" else 0,
            "gap_pct": bank.gap_pct,
            "source": bank.source,
            "pass_hint": _dma_pass_hint(bank.current_close, bank.dma_value, passed),
        },
        sparkline_data=bank.history.tolist() if not bank.history.empty else None,
        timestamp=str(bank.timestamp),
    )


def evaluate_market_breadth(data: DashboardData) -> FilterResult:
    """
    Filter 3: NSE Advance/Decline Ratio > 0.5.

    Args:
        data: Dashboard data aggregate.

    Returns:
        FilterResult for market breadth.
    """
    breadth = data.breadth
    if not breadth.available:
        return FilterResult(
            filter_num=3,
            name="MARKET BREADTH (A/D Ratio)",
            status=FilterStatus.UNAVAILABLE,
            message=breadth.error or "Data unavailable",
            current_value="N/A",
            threshold_value=f"> {AD_RATIO_THRESHOLD}",
            gap_display="N/A",
            color=COLOR_UNAVAILABLE,
            timestamp=str(breadth.timestamp),
        )

    passed = breadth.ratio > AD_RATIO_THRESHOLD
    gap_to_pass = AD_RATIO_THRESHOLD - breadth.ratio
    pass_hint = None
    if passed:
        pass_hint = f"Cleared threshold by {breadth.ratio - AD_RATIO_THRESHOLD:.2f}"
    else:
        pass_hint = f"Pass if ratio > {AD_RATIO_THRESHOLD} (+{gap_to_pass:.2f} needed)"
    return FilterResult(
        filter_num=3,
        name="MARKET BREADTH (A/D Ratio)",
        status=FilterStatus.PASS if passed else FilterStatus.FAIL,
        message=f"A/D Ratio {'above' if passed else 'below'} {AD_RATIO_THRESHOLD} (NSE total market)",
        current_value=f"{breadth.ratio:.2f}",
        threshold_value=f"> {AD_RATIO_THRESHOLD}",
        gap_display=f"Adv: {breadth.advances:,} | Dec: {breadth.declines:,}",
        color=COLOR_PASS if passed else COLOR_FAIL,
        details={
            "advances": breadth.advances,
            "declines": breadth.declines,
            "ratio": breadth.ratio,
            "source": breadth.source,
            "pass_hint": pass_hint,
        },
        timestamp=str(breadth.timestamp),
    )


def evaluate_fii_flows(data: DashboardData) -> FilterResult:
    """
    Filter 4: Cumulative 10-day net FII + DII cash flow > 0.

    Args:
        data: Dashboard data aggregate.

    Returns:
        FilterResult for FII + DII combined flows.
    """
    fii = data.fii
    if not fii.available:
        return FilterResult(
            filter_num=4,
            name="FII + DII CASH MARKET FLOWS (10D)",
            status=FilterStatus.UNAVAILABLE,
            message=fii.error or "Data unavailable",
            current_value="N/A",
            threshold_value="FII + DII 10-day sum > 0",
            gap_display="N/A",
            color=COLOR_UNAVAILABLE,
            details={"manual_url": fii.manual_check_url},
            timestamp=str(fii.timestamp),
        )

    flow_10d = fii.combined_cumulative_10d if fii.has_dii else fii.cumulative_10d
    passed = flow_10d > 0
    breakdown = (
        f"FII: {format_indian_crores(fii.cumulative_10d)} | "
        f"DII: {format_indian_crores(fii.dii_cumulative_10d)}"
        if fii.has_dii
        else f"{len(fii.daily_flows)} trading days"
    )
    return FilterResult(
        filter_num=4,
        name="FII + DII CASH MARKET FLOWS (10D)",
        status=FilterStatus.PASS if passed else FilterStatus.FAIL,
        message=(
            "Net FII + DII buying over 10 days"
            if passed
            else "Net FII + DII selling over 10 days"
        ),
        current_value=format_indian_crores(flow_10d),
        threshold_value="> ₹0 Cr (FII + DII, 10 days)",
        gap_display=breakdown,
        color=COLOR_PASS if passed else COLOR_FAIL,
        details={
            "cumulative_10d": fii.cumulative_10d,
            "dii_cumulative_10d": fii.dii_cumulative_10d,
            "combined_cumulative_10d": flow_10d,
            "has_dii": fii.has_dii,
            "daily_flows": fii.daily_flows,
            "source": fii.source,
        },
        timestamp=str(fii.timestamp),
    )


def evaluate_vix_gate(data: DashboardData) -> FilterResult:
    """
    Filter 5: Volatility Gatekeeper — India VIX must stay below 18 for 100% capital.

    Args:
        data: Dashboard data aggregate.

    Returns:
        FilterResult for VIX full allocation gate.
    """
    vix = data.vix
    if not vix.available:
        return FilterResult(
            filter_num=5,
            name="VOLATILITY GATEKEEPER (Full Allocation)",
            status=FilterStatus.UNAVAILABLE,
            message=vix.error or "Data unavailable",
            current_value="N/A",
            threshold_value=f"India VIX < {VIX_FULL_ALLOCATION_MAX} for 100% deploy",
            gap_display="N/A",
            color=COLOR_UNAVAILABLE,
            sparkline_data=None,
            timestamp=str(vix.timestamp),
        )

    passed = vix.current_vix < VIX_FULL_ALLOCATION_MAX
    zone = (
        "VIX below 18 — eligible for 100% capital deployment"
        if passed
        else "VIX at or above 18 — full allocation gate closed"
    )
    return FilterResult(
        filter_num=5,
        name="VOLATILITY GATEKEEPER (Full Allocation)",
        status=FilterStatus.PASS if passed else FilterStatus.FAIL,
        message=zone,
        current_value=f"{vix.current_vix:.2f}",
        threshold_value=f"India VIX < {VIX_FULL_ALLOCATION_MAX} for 100% deploy",
        gap_display=f"{'Below' if passed else 'Above'} threshold by {abs(vix.current_vix - VIX_FULL_ALLOCATION_MAX):.2f}",
        color=COLOR_PASS if passed else COLOR_FAIL,
        details={"vix": vix.current_vix, "zone": zone, "source": vix.source},
        sparkline_data=vix.history.tolist() if not vix.history.empty else None,
        timestamp=str(vix.timestamp),
    )


def evaluate_vix_defensive(data: DashboardData) -> FilterResult:
    """
    Filter 6: Volatility risk switch — VIX > 25 triggers 40% exposure reduction.

    PASS if VIX <= 25, TRIGGERED if VIX > 25 (defensive mode).

    Args:
        data: Dashboard data aggregate.

    Returns:
        FilterResult for VIX defensive mode.
    """
    vix = data.vix
    if not vix.available:
        return FilterResult(
            filter_num=6,
            name="VOLATILITY RISK SWITCH (Defensive Mode)",
            status=FilterStatus.UNAVAILABLE,
            message=vix.error or "Data unavailable",
            current_value="N/A",
            threshold_value=f"India VIX > {VIX_DEFENSIVE_MIN} → 40% exposure cut",
            gap_display="N/A",
            color=COLOR_UNAVAILABLE,
            timestamp=str(vix.timestamp),
        )

    current = vix.current_vix
    if current > VIX_DEFENSIVE_MIN:
        status = FilterStatus.TRIGGERED
        message = "DEFENSIVE MODE — VIX above 25, portfolio exposure reduced by 40%"
        color = COLOR_FAIL
    elif current >= VIX_FULL_ALLOCATION_MAX:
        status = FilterStatus.WARNING
        message = "CAUTION ZONE — VIX elevated (18–25) but defensive switch not triggered"
        color = COLOR_WARNING
    else:
        status = FilterStatus.PASS
        message = "Normal volatility — no defensive reduction"
        color = COLOR_PASS

    return FilterResult(
        filter_num=6,
        name="VOLATILITY RISK SWITCH (Defensive Mode)",
        status=status,
        message=message,
        current_value=f"{current:.2f}",
        threshold_value=f"India VIX > {VIX_DEFENSIVE_MIN} → 40% exposure cut",
        gap_display=f"Defensive trigger at VIX > {VIX_DEFENSIVE_MIN}",
        color=color,
        details={
            "vix": current,
            "defensive_triggered": current > VIX_DEFENSIVE_MIN,
            "adjusted_capital_note": "₹3,60,000 if triggered (40% reduction)",
            "source": vix.source,
        },
        sparkline_data=vix.history.tolist() if not vix.history.empty else None,
        timestamp=str(vix.timestamp),
    )


def evaluate_all_filters(data: DashboardData) -> AllFiltersResult:
    """
    Evaluate all 6 macro filters.

    Args:
        data: Dashboard data aggregate.

    Returns:
        AllFiltersResult with all filter evaluations.
    """
    filters = [
        evaluate_nifty_trend(data),
        evaluate_bank_nifty_trend(data),
        evaluate_market_breadth(data),
        evaluate_fii_flows(data),
        evaluate_vix_gate(data),
        evaluate_vix_defensive(data),
    ]

    logger.info(
        "Filters evaluated: %s",
        ", ".join(f"F{f.filter_num}={f.status.value}" for f in filters),
    )

    return AllFiltersResult(
        filters=filters,
        fii_daily=data.fii.daily_flows if data.fii.available else [],
        vix_value=data.vix.current_vix if data.vix.available else 0.0,
        breadth_advances=data.breadth.advances,
        breadth_declines=data.breadth.declines,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from data_fetcher import DataFetcher

    fetcher = DataFetcher()
    dashboard_data = fetcher.fetch_all(use_cache=False)
    results = evaluate_all_filters(dashboard_data)
    for f in results.filters:
        print(f"Filter {f.filter_num}: {f.name} -> {f.status.value} ({f.message})")
