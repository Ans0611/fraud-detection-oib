"""Shared contracts for financial document fraud detection."""

from fraud_detection_recon.common.schema import (
    BoundingBox,
    DocumentMetadata,
    EvidenceReference,
    Finding,
    FinancialDocument,
    _require_non_empty_string,
    _to_decimal,
    _to_float,
    _to_optional_date,
    _to_optional_decimal,
)
from fraud_detection_recon.common.types import (
    FindingSeverity,
    ReconciliationStatus,
)

__all__ = [
    "BoundingBox",
    "DocumentMetadata",
    "EvidenceReference",
    "Finding",
    "FinancialDocument",
    "FindingSeverity",
    "ReconciliationStatus",
    "_require_non_empty_string",
    "_to_decimal",
    "_to_float",
    "_to_optional_date",
    "_to_optional_decimal",
]
