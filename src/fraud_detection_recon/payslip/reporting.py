"""Location-aware reporting contract for analyst-facing mismatch reports."""

from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
from typing import Any

from fraud_detection_recon.payslip.reconciler import ReconciliationResult
from fraud_detection_recon.payslip.schema import (
    Finding,
    PayslipDocument,
)


def _decimal_to_str(value: Any) -> Any:
    """Convert Decimal values to strings for JSON serialization."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return [_decimal_to_str(item) for item in value]
    if isinstance(value, dict):
        return {k: _decimal_to_str(v) for k, v in value.items()}
    return value


def _serialize_finding(finding: Finding) -> dict[str, Any]:
    """Serialize a single finding into the reporting contract."""
    evidence_list = []
    for ref in finding.evidence:
        entry: dict[str, Any] = {"source_id": ref.source_id}
        if ref.page_number is not None:
            entry["page_number"] = ref.page_number
        if ref.text_excerpt is not None:
            entry["text_excerpt"] = ref.text_excerpt
        evidence_list.append(entry)

    result: dict[str, Any] = {
        "finding_id": finding.finding_id,
        "rule_id": finding.rule_id,
        "status": str(finding.status),
        "severity": str(finding.severity),
        "message": finding.message,
    }
    if finding.observed_value is not None:
        result["observed_value"] = str(finding.observed_value)
    if finding.expected_value is not None:
        result["expected_value"] = str(finding.expected_value)
    if finding.delta is not None:
        result["delta"] = str(finding.delta)
    if finding.confidence is not None:
        result["confidence"] = finding.confidence
    if finding.supporting_line_item_ids:
        result["supporting_line_item_ids"] = finding.supporting_line_item_ids
    if evidence_list:
        result["evidence"] = evidence_list
    if finding.analyst_action is not None:
        result["analyst_action"] = finding.analyst_action
    return result


def build_report(
    document: PayslipDocument,
    result: ReconciliationResult,
) -> dict[str, Any]:
    """Build an analyst report from reconciliation output.

    The report preserves adapter-provided evidence locations (page, text
    excerpt) without degrading them to placeholders.
    """
    line_item_evidence: list[dict[str, Any]] = []
    for item in document.line_items:
        item_entry: dict[str, Any] = {
            "line_item_id": item.line_item_id,
            "normalized_label": item.normalized_label,
            "category": str(item.category),
            "amount": str(item.amount),
        }
        if item.evidence:
            refs = []
            for ref in item.evidence:
                ref_dict: dict[str, Any] = {"source_id": ref.source_id}
                if ref.page_number is not None:
                    ref_dict["page_number"] = ref.page_number
                if ref.text_excerpt is not None:
                    ref_dict["text_excerpt"] = ref.text_excerpt
                refs.append(ref_dict)
            item_entry["evidence"] = refs
        line_item_evidence.append(item_entry)

    return {
        "document_id": document.metadata.document_id,
        "currency": document.metadata.currency,
        "status": str(result.status),
        "expected_net_pay": str(result.expected_net_pay),
        "net_delta": str(result.net_delta),
        "findings": [_serialize_finding(f) for f in result.findings],
        "line_items": line_item_evidence,
    }
