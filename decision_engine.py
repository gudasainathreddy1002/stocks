"""
Capital deployment decision engine for ALPHA-30 MACRO GATE.

Implements the 4-rule decision logic based on filter outcomes and VIX levels.
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from config import (
    BASE_CAPITAL,
    COLOR_FAIL,
    COLOR_PASS,
    COLOR_WARNING,
    DEFENSIVE_CAPITAL,
    VIX_DEFENSIVE_MIN,
    VIX_FULL_ALLOCATION_MAX,
)
from filters import AllFiltersResult, FilterResult, FilterStatus, evaluate_all_filters
from data_fetcher import DashboardData
from utils import format_indian_currency

logger = logging.getLogger(__name__)


class DecisionType(str, Enum):
    """Final deployment decision types."""

    FULL_DEPLOY = "FULL DEPLOY"
    DEPLOY_WITH_CAUTION = "DEPLOY WITH CAUTION"
    DEFENSIVE_MODE = "DEFENSIVE MODE"
    DO_NOT_DEPLOY = "DO NOT DEPLOY"


@dataclass
class DeploymentDecision:
    """Final capital deployment decision."""

    decision: DecisionType
    capital: int
    color: str
    banner_text: str
    failed_filters: List[str] = field(default_factory=list)
    rule_applied: str = ""
    vix_zone: str = ""


def _is_core_filter_passed(f: FilterResult) -> bool:
    """Check if filters 1-4 passed (not fail or unavailable counts as not pass for deploy)."""
    return f.status == FilterStatus.PASS


def _filters_1_to_4_all_pass(filters: List[FilterResult]) -> bool:
    """Return True if filters 1 through 4 all passed."""
    core = [f for f in filters if f.filter_num in (1, 2, 3, 4)]
    return all(_is_core_filter_passed(f) for f in core)


def _filter_5_passed(filters: List[FilterResult]) -> bool:
    """Return True if filter 5 (VIX gate) passed."""
    f5 = next((f for f in filters if f.filter_num == 5), None)
    return f5 is not None and f5.status == FilterStatus.PASS


def _get_vix_value(filters: List[FilterResult]) -> Optional[float]:
    """Extract VIX value from filter 5 details."""
    f5 = next((f for f in filters if f.filter_num == 5), None)
    if f5 and f5.details.get("vix") is not None:
        return float(f5.details["vix"])
    f6 = next((f for f in filters if f.filter_num == 6), None)
    if f6 and f6.details.get("vix") is not None:
        return float(f6.details["vix"])
    return None


def _get_failed_core_filters(filters: List[FilterResult]) -> List[str]:
    """Return names of failed core filters (1-4)."""
    failed = []
    for f in filters:
        if f.filter_num in (1, 2, 3, 4) and f.status == FilterStatus.FAIL:
            failed.append(f.name)
        elif f.filter_num in (1, 2, 3, 4) and f.status == FilterStatus.UNAVAILABLE:
            failed.append(f"{f.name} (DATA UNAVAILABLE)")
    return failed


def _vix_zone_label(vix: float) -> str:
    """Return human-readable VIX zone label."""
    if vix < VIX_FULL_ALLOCATION_MAX:
        return f"Green Zone (VIX {vix:.2f} < {VIX_FULL_ALLOCATION_MAX})"
    if vix <= VIX_DEFENSIVE_MIN:
        return f"Orange Zone (VIX {vix:.2f}, caution)"
    return f"Red Zone (VIX {vix:.2f} > {VIX_DEFENSIVE_MIN})"


def compute_decision(filter_results: AllFiltersResult) -> DeploymentDecision:
    """
    Compute final capital deployment decision from filter results.

    Priority:
        1. Any core filter (1-4) fail/unavailable -> DO NOT DEPLOY
        2. VIX > 25 -> DEFENSIVE MODE
        3. Filters 1-5 pass, VIX 18-25 -> DEPLOY WITH CAUTION
        4. All 6 pass, VIX < 18 -> FULL DEPLOY

    Args:
        filter_results: Evaluated filter results.

    Returns:
        DeploymentDecision with capital amount and styling.
    """
    filters = filter_results.filters
    failed_core = _get_failed_core_filters(filters)
    vix = _get_vix_value(filters)

    # Rule 4: Core filters must pass
    if failed_core:
        capital_str = format_indian_currency(0)
        decision = DeploymentDecision(
            decision=DecisionType.DO_NOT_DEPLOY,
            capital=0,
            color=COLOR_FAIL,
            banner_text=f"DO NOT DEPLOY — {capital_str}",
            failed_filters=failed_core,
            rule_applied="Rule 4: Core filter(s) failed",
            vix_zone=_vix_zone_label(vix) if vix is not None else "Unknown",
        )
        logger.info("Decision: DO NOT DEPLOY — failed: %s", failed_core)
        return decision

    # Rule 3: Defensive mode on high VIX
    if vix is not None and vix > VIX_DEFENSIVE_MIN:
        capital_str = format_indian_currency(DEFENSIVE_CAPITAL)
        decision = DeploymentDecision(
            decision=DecisionType.DEFENSIVE_MODE,
            capital=DEFENSIVE_CAPITAL,
            color=COLOR_FAIL,
            banner_text=f"DEFENSIVE MODE — Deploy {capital_str}",
            failed_filters=[],
            rule_applied="Rule 3: VIX > 25 — 40% capital reduction",
            vix_zone=_vix_zone_label(vix),
        )
        logger.info("Decision: DEFENSIVE MODE — ₹%s", DEFENSIVE_CAPITAL)
        return decision

    # Rule 2: Caution zone
    if vix is not None and VIX_FULL_ALLOCATION_MAX <= vix <= VIX_DEFENSIVE_MIN:
        if _filters_1_to_4_all_pass(filters):
            capital_str = format_indian_currency(BASE_CAPITAL)
            decision = DeploymentDecision(
                decision=DecisionType.DEPLOY_WITH_CAUTION,
                capital=BASE_CAPITAL,
                color=COLOR_WARNING,
                banner_text=f"DEPLOY WITH CAUTION — {capital_str}",
                failed_filters=[],
                rule_applied="Rule 2: Filters 1-4 pass, VIX in caution zone (18-25)",
                vix_zone=_vix_zone_label(vix),
            )
            logger.info("Decision: DEPLOY WITH CAUTION")
            return decision

    # Rule 1: Full deploy — all filters pass including filter 5 and 6
    all_pass = all(
        f.status in (FilterStatus.PASS,)
        for f in filters
        if f.status != FilterStatus.UNAVAILABLE
    )
    f5_pass = _filter_5_passed(filters)
    f6 = next((f for f in filters if f.filter_num == 6), None)
    f6_ok = f6 is not None and f6.status == FilterStatus.PASS

    if (
        _filters_1_to_4_all_pass(filters)
        and f5_pass
        and f6_ok
        and vix is not None
        and vix < VIX_FULL_ALLOCATION_MAX
    ):
        capital_str = format_indian_currency(BASE_CAPITAL)
        decision = DeploymentDecision(
            decision=DecisionType.FULL_DEPLOY,
            capital=BASE_CAPITAL,
            color=COLOR_PASS,
            banner_text=f"FULL DEPLOY — {capital_str}",
            failed_filters=[],
            rule_applied="Rule 1: All filters pass, VIX < 18",
            vix_zone=_vix_zone_label(vix),
        )
        logger.info("Decision: FULL DEPLOY")
        return decision

    # Fallback: if filter 5 failed but VIX not in defensive (edge case VIX >= 18 handled above)
    if not f5_pass and vix is not None and vix < VIX_FULL_ALLOCATION_MAX:
        capital_str = format_indian_currency(0)
        return DeploymentDecision(
            decision=DecisionType.DO_NOT_DEPLOY,
            capital=0,
            color=COLOR_FAIL,
            banner_text=f"DO NOT DEPLOY — {capital_str}",
            failed_filters=["VOLATILITY GATE (Full Allocation)"],
            rule_applied="VIX gate failed",
            vix_zone=_vix_zone_label(vix),
        )

    # Default caution if filters 1-4 pass but mixed VIX/filter state
    if _filters_1_to_4_all_pass(filters):
        capital_str = format_indian_currency(BASE_CAPITAL)
        return DeploymentDecision(
            decision=DecisionType.DEPLOY_WITH_CAUTION,
            capital=BASE_CAPITAL,
            color=COLOR_WARNING,
            banner_text=f"DEPLOY WITH CAUTION — {capital_str}",
            failed_filters=[],
            rule_applied="Rule 2 (fallback): Partial filter pass with elevated conditions",
            vix_zone=_vix_zone_label(vix) if vix else "Unknown",
        )

    capital_str = format_indian_currency(0)
    return DeploymentDecision(
        decision=DecisionType.DO_NOT_DEPLOY,
        capital=0,
        color=COLOR_FAIL,
        banner_text=f"DO NOT DEPLOY — {capital_str}",
        failed_filters=failed_core or ["Unspecified filter failure"],
        rule_applied="Rule 4 (fallback)",
        vix_zone=_vix_zone_label(vix) if vix else "Unknown",
    )


def run_decision_engine(data: DashboardData) -> tuple:
    """
    Evaluate filters and compute deployment decision.

    Args:
        data: Dashboard data aggregate.

    Returns:
        Tuple of (AllFiltersResult, DeploymentDecision).
    """
    filter_results = evaluate_all_filters(data)
    decision = compute_decision(filter_results)
    return filter_results, decision


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from data_fetcher import DataFetcher

    fetcher = DataFetcher()
    data = fetcher.fetch_all(use_cache=False)
    filters, decision = run_decision_engine(data)
    print(f"Decision: {decision.decision.value}")
    print(f"Capital: {format_indian_currency(decision.capital)}")
    print(f"Rule: {decision.rule_applied}")
    if decision.failed_filters:
        print(f"Failed: {decision.failed_filters}")
