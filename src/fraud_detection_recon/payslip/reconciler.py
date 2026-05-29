"""Reconciliation orchestration for payslip documents."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from fraud_detection_recon.payslip import findings, rules
from fraud_detection_recon.payslip.schema import Finding, PayslipDocument
from fraud_detection_recon.payslip.types import (
    LineItemCategory,
    PeriodType,
    ReconciliationStatus,
)


@dataclass(slots=True)
class ReconciliationResult:
    """Output of payslip reconciliation."""

    status: ReconciliationStatus
    expected_net_pay: Decimal
    net_delta: Decimal
    findings: list[Finding] = field(default_factory=list)
    supporting_line_item_ids: list[str] = field(default_factory=list)


def reconcile(document: PayslipDocument) -> ReconciliationResult:
    """Run all reconciliation rules against a payslip document."""
    result_findings: list[Finding] = []
    statuses: list[ReconciliationStatus] = []

    totals = document.totals
    line_items = document.line_items

    # Compute expected net pay from stated totals
    expected_net = rules.compute_expected_net_pay(totals)
    delta = rules.compute_net_delta(totals, expected_net)

    # Collect all line item IDs (all are examined by the reconciler)
    all_ids = [item.line_item_id for item in line_items]

    # IDs that participate in the employee net pay formula
    net_pay_ids = [
        item.line_item_id for item in line_items if item.affects_employee_net_pay
    ]

    # 1. YTD contamination check (takes priority over generic net mismatch)
    ytd_detected = rules.detect_ytd_contamination(totals, line_items)
    if ytd_detected:
        current_taxes_sum = sum(
            (
                item.amount
                for item in line_items
                if item.category == LineItemCategory.TAX
                and item.period_type == PeriodType.CURRENT
            ),
            Decimal("0.00"),
        )
        result_findings.append(
            findings.build_ytd_contamination_finding(
                supporting_ids=all_ids,
                observed_total_taxes=totals.employee_taxes,
                current_taxes_sum=current_taxes_sum,
            )
        )
        statuses.append(ReconciliationStatus.FAIL)
    else:
        # 2. Gross-to-net check (only when YTD contamination is absent)
        net_status, severity, rule_id = rules.classify_net_delta(delta)
        if rule_id is not None and severity is not None:
            result_findings.append(
                findings.build_net_variance_finding(
                    rule_id=rule_id,
                    status=net_status,
                    severity=severity,
                    observed=totals.stated_net_pay,
                    expected=expected_net,
                    delta=delta,
                    supporting_ids=net_pay_ids,
                )
            )
        statuses.append(net_status)

    # 3. Ambiguity / confidence check
    ambiguous = rules.detect_ambiguous_items(line_items)
    if ambiguous:
        result_findings.append(findings.build_ambiguity_finding(ambiguous))
        statuses.append(ReconciliationStatus.REVIEW_REQUIRED)

    # Determine overall status
    overall = rules.worst_status(*statuses) if statuses else ReconciliationStatus.PASS

    return ReconciliationResult(
        status=overall,
        expected_net_pay=expected_net,
        net_delta=delta,
        findings=result_findings,
        supporting_line_item_ids=all_ids,
    )
