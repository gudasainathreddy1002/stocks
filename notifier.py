"""
Email notification system for ALPHA-30 MACRO GATE.

Sends plain-text email after scheduled dashboard runs via Gmail SMTP.
"""

import logging
import os
import smtplib
from email.mime.text import MIMEText

from dotenv import load_dotenv

from data_fetcher import combined_daily_net
from config import ENV_FILE, SMTP_HOST, SMTP_PORT
from decision_engine import DeploymentDecision
from filters import AllFiltersResult, FilterResult
from utils import format_indian_crores, format_indian_currency, format_ist_timestamp, get_ist_now

logger = logging.getLogger(__name__)


def _load_email_config() -> tuple:
    """
    Load email configuration from .env file.

    Returns:
        Tuple of (sender_email, sender_password, recipient_email).
        Empty strings if not configured.
    """
    load_dotenv(ENV_FILE)
    sender = os.getenv("SENDER_EMAIL", "").strip()
    password = os.getenv("SENDER_PASSWORD", "").strip()
    recipient = os.getenv("RECIPIENT_EMAIL", "").strip()
    return sender, password, recipient


def _build_subject(decision: DeploymentDecision) -> str:
    """
    Build email subject line per specification.

    Args:
        decision: Deployment decision object.

    Returns:
        Formatted subject string.
    """
    date_str = get_ist_now().strftime("%d-%b-%Y")

    if decision.decision.value == "FULL DEPLOY":
        tag = f"DEPLOY {format_indian_currency(decision.capital)}"
    elif decision.decision.value == "DEFENSIVE MODE":
        tag = f"DEFENSIVE {format_indian_currency(decision.capital)}"
    elif decision.decision.value == "DEPLOY WITH CAUTION":
        tag = f"CAUTION {format_indian_currency(decision.capital)}"
    else:
        tag = "DO NOT DEPLOY"

    return f"ALPHA-30 | {tag} | {date_str}"


def _format_filter_line(f: FilterResult) -> str:
    """Format a single filter status line for email body."""
    return (
        f"  Filter {f.filter_num} — {f.name}: {f.status.value}\n"
        f"    Current: {f.current_value} | Threshold: {f.threshold_value}\n"
        f"    {f.gap_display}"
    )


def build_email_body(
    decision: DeploymentDecision,
    filter_results: AllFiltersResult,
) -> str:
    """
    Build plain-text email body with decision and filter details.

    Args:
        decision: Final deployment decision.
        filter_results: All filter evaluation results.

    Returns:
        Plain-text email body.
    """
    fii_cumulative = sum(d.get("net_crores", 0) for d in filter_results.fii_daily)
    combined_cumulative = sum(combined_daily_net(d) for d in filter_results.fii_daily)

    lines = [
        "ALPHA-30 MACRO GATE — Scheduled Run Report",
        "=" * 50,
        "",
        f"Timestamp: {format_ist_timestamp()}",
        "",
        "FINAL DECISION",
        "-" * 20,
        f"Decision: {decision.decision.value}",
        f"Capital to Deploy: {format_indian_currency(decision.capital)}",
        f"Rule Applied: {decision.rule_applied}",
        "",
    ]

    if decision.failed_filters:
        lines.append(f"Failed Filters: {', '.join(decision.failed_filters)}")
        lines.append("")

    lines.extend([
        f"VIX Zone: {decision.vix_zone}",
        f"Current VIX: {filter_results.vix_value:.2f}",
        "",
        f"10-Day FII + DII Combined Flow: {format_indian_crores(combined_cumulative)}",
        f"10-Day FII Flow: {format_indian_crores(fii_cumulative)}",
        "",
        "FILTER STATUS",
        "-" * 20,
    ])

    for f in filter_results.filters:
        lines.append(_format_filter_line(f))
        lines.append("")

    lines.extend([
        "=" * 50,
        "This is an automated message from ALPHA-30 MACRO GATE.",
        "Dashboard: http://localhost:8050",
    ])

    return "\n".join(lines)


def send_notification(
    decision: DeploymentDecision,
    filter_results: AllFiltersResult,
) -> bool:
    """
    Send email notification after scheduled run.

    Silently skips if credentials are not configured.

    Args:
        decision: Final deployment decision.
        filter_results: Filter evaluation results.

    Returns:
        True if email sent successfully, False otherwise.
    """
    sender, password, recipient = _load_email_config()

    if not all([sender, password, recipient]):
        logger.warning(
            "Email credentials not configured — skipping notification. "
            "Copy .env.example to .env and fill in SENDER_EMAIL, SENDER_PASSWORD, RECIPIENT_EMAIL."
        )
        return False

    subject = _build_subject(decision)
    body = build_email_body(decision, filter_results)

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, [recipient], msg.as_string())

        logger.info("Notification email sent to %s — subject: %s", recipient, subject)
        return True

    except smtplib.SMTPException as exc:
        logger.error("Failed to send email: %s", exc)
        return False
    except Exception as exc:
        logger.error("Unexpected error sending email: %s", exc)
        return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from decision_engine import DecisionType
    from filters import FilterResult, FilterStatus

    mock_filters = AllFiltersResult(
        filters=[
            FilterResult(
                filter_num=1,
                name="NIFTY 50 TREND",
                status=FilterStatus.PASS,
                message="",
                current_value="22,500",
                threshold_value="21,000",
                gap_display="+7.14%",
                color="#00d4aa",
            ),
        ],
        fii_daily=[{"date": "2026-05-29", "net_crores": 500}],
        vix_value=15.5,
        breadth_advances=1200,
        breadth_declines=800,
    )

    mock_decision = DeploymentDecision(
        decision=DecisionType.FULL_DEPLOY,
        capital=600_000,
        color="#00d4aa",
        banner_text="FULL DEPLOY — ₹6,00,000",
        rule_applied="Rule 1",
        vix_zone="Green Zone",
    )

    print("--- Email Preview ---")
    print(_build_subject(mock_decision))
    print(build_email_body(mock_decision, mock_filters))
