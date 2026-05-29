"""Finding builders for reconciliation outcomes."""

from __future__ import annotations

from decimal import Decimal

from fraud_detection_recon.payslip.schema import Finding, PayslipLineItem
from fraud_detection_recon.payslip.types import (
    FindingSeverity,
    ReconciliationStatus,
)

_NET_VARIANCE_TEMPLATES: dict[str, tuple[str, str]] = {
    "rounded-net-variance": (
        "Net pay differs from expected by {delta} (within rounding tolerance).",
        "Verify rounding policy with payroll provider.",
    ),
    "net-pay-warning-variance": (
        "Net pay variance of {delta} is within warning threshold.",
        "Review payroll calculations for minor discrepancies.",
    ),
    "net-pay-mismatch": (
        "Net pay mismatch: stated {observed} vs expected {expected} (delta {delta}).",
        "Review line items for missing or altered amounts.",
    ),
}


def build_net_variance_finding(
    rule_id: str,
    status: ReconciliationStatus,
    severity: FindingSeverity,
    observed: Decimal,
    expected: Decimal,
    delta: Decimal,
    supporting_ids: list[str],
) -> Finding:
    """Build a finding for gross-to-net pay variance."""
    msg_template, analyst_action = _NET_VARIANCE_TEMPLATES[rule_id]
    message = msg_template.format(observed=observed, expected=expected, delta=delta)
    return Finding(
        finding_id=rule_id,
        rule_id=rule_id,
        status=status,
        severity=severity,
        message=message,
        observed_value=observed,
        expected_value=expected,
        delta=delta,
        supporting_line_item_ids=supporting_ids,
        analyst_action=analyst_action,
    )


def build_ytd_contamination_finding(
    supporting_ids: list[str],
    observed_total_taxes: Decimal,
    current_taxes_sum: Decimal,
) -> Finding:
    """Build a finding for YTD contamination in current-period totals."""
    delta = abs(observed_total_taxes - current_taxes_sum)
    return Finding(
        finding_id="current-vs-ytd-mixup",
        rule_id="current-vs-ytd-mixup",
        status=ReconciliationStatus.FAIL,
        severity=FindingSeverity.ERROR,
        message=(
            f"Current-period totals appear contaminated by year-to-date values. "
            f"Stated taxes {observed_total_taxes} vs current-period sum "
            f"{current_taxes_sum} (gap {delta})."
        ),
        observed_value=observed_total_taxes,
        expected_value=current_taxes_sum,
        delta=delta,
        supporting_line_item_ids=supporting_ids,
        analyst_action="Separate current-period from YTD amounts and re-reconcile.",
    )


def build_ambiguity_finding(
    ambiguous_items: list[PayslipLineItem],
) -> Finding:
    """Build a finding for low-confidence or ambiguous line items."""
    ids = [item.line_item_id for item in ambiguous_items]
    labels = ", ".join(item.normalized_label for item in ambiguous_items)
    min_confidence = min(
        (item.confidence for item in ambiguous_items if item.confidence is not None),
        default=None,
    )
    return Finding(
        finding_id="ambiguous-line-item-label",
        rule_id="ambiguous-line-item-label",
        status=ReconciliationStatus.REVIEW_REQUIRED,
        severity=FindingSeverity.WARNING,
        message=(
            f"Low extraction confidence on: {labels}. " f"Manual verification required."
        ),
        confidence=min_confidence,
        supporting_line_item_ids=ids,
        analyst_action=(
            "Manually verify flagged line items against the source document."
        ),
    )
