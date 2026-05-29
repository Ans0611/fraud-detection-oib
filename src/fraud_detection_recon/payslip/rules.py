"""Arithmetic rules and tolerance helpers for payslip reconciliation."""

from __future__ import annotations

from decimal import Decimal

from fraud_detection_recon.config import (
    NET_TOLERANCE_EXACT,
    NET_TOLERANCE_ROUNDED,
    NET_TOLERANCE_WARNING,
    REVIEW_CONFIDENCE_THRESHOLD,
)

from fraud_detection_recon.payslip.schema import PayslipLineItem, PayslipTotals
from fraud_detection_recon.payslip.types import (
    FindingSeverity,
    LineItemCategory,
    PeriodType,
    ReconciliationStatus,
)

TOLERANCE_EXACT = Decimal(NET_TOLERANCE_EXACT)
TOLERANCE_ROUNDED = Decimal(NET_TOLERANCE_ROUNDED)
TOLERANCE_WARNING = Decimal(NET_TOLERANCE_WARNING)

CONFIDENCE_REVIEW_THRESHOLD = REVIEW_CONFIDENCE_THRESHOLD


def compute_expected_net_pay(totals: PayslipTotals) -> Decimal:
    """Calculate expected net pay: gross + reimbursements - taxes - deductions."""
    return (
        totals.gross_earnings
        + totals.reimbursements_or_credits
        - totals.employee_taxes
        - totals.employee_deductions
    )


def compute_net_delta(totals: PayslipTotals, expected_net: Decimal) -> Decimal:
    """Absolute difference between stated and expected net pay."""
    return abs(totals.stated_net_pay - expected_net)


def classify_net_delta(
    delta: Decimal,
) -> tuple[ReconciliationStatus, FindingSeverity | None, str | None]:
    """Map a net delta to a reconciliation status, severity, and rule ID."""
    if delta == TOLERANCE_EXACT:
        return ReconciliationStatus.PASS, None, None
    if delta <= TOLERANCE_ROUNDED:
        return (
            ReconciliationStatus.WARNING,
            FindingSeverity.WARNING,
            "rounded-net-variance",
        )
    if delta <= TOLERANCE_WARNING:
        return (
            ReconciliationStatus.WARNING,
            FindingSeverity.WARNING,
            "net-pay-warning-variance",
        )
    return ReconciliationStatus.FAIL, FindingSeverity.ERROR, "net-pay-mismatch"


def detect_ytd_contamination(
    totals: PayslipTotals,
    line_items: list[PayslipLineItem],
) -> bool:
    """Return True when current-period totals appear contaminated by YTD values."""
    current_taxes = sum(
        (
            item.amount
            for item in line_items
            if item.category == LineItemCategory.TAX
            and item.period_type == PeriodType.CURRENT
        ),
        Decimal("0.00"),
    )
    if current_taxes > Decimal("0") and totals.employee_taxes > Decimal("0"):
        tax_gap = abs(totals.employee_taxes - current_taxes)
        if tax_gap > TOLERANCE_WARNING:
            ytd_items = [
                item
                for item in line_items
                if item.category == LineItemCategory.TAX
                and item.period_type == PeriodType.YTD
            ]
            if ytd_items:
                return True
    return False


def detect_ambiguous_items(
    line_items: list[PayslipLineItem],
) -> list[PayslipLineItem]:
    """Return line items with low confidence or ambiguity reasons."""
    ambiguous: list[PayslipLineItem] = []
    for item in line_items:
        if item.ambiguity_reasons:
            ambiguous.append(item)
        elif (
            item.confidence is not None
            and item.confidence < CONFIDENCE_REVIEW_THRESHOLD
        ):
            ambiguous.append(item)
    return ambiguous


def worst_status(*statuses: ReconciliationStatus) -> ReconciliationStatus:
    """Return the most severe status from the given values."""
    priority = {
        ReconciliationStatus.PASS: 0,
        ReconciliationStatus.WARNING: 1,
        ReconciliationStatus.REVIEW_REQUIRED: 2,
        ReconciliationStatus.FAIL: 3,
    }
    return max(statuses, key=lambda s: priority[s])
