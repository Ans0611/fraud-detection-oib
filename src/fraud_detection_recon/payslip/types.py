"""Payslip-specific enums and re-exports for backward compatibility."""

from __future__ import annotations

from enum import StrEnum

# Re-export shared enums so existing imports continue to work.
from fraud_detection_recon.common.types import (  # noqa: F401
    FindingSeverity,
    ReconciliationStatus,
)


class LineItemCategory(StrEnum):
    """Normalized line item categories used across payslip providers."""

    EARNING = "earning"
    TAX = "tax"
    DEDUCTION = "deduction"
    REIMBURSEMENT = "reimbursement"
    EMPLOYER_CONTRIBUTION = "employer_contribution"
    NET_PAY = "net_pay"
    INFORMATIONAL = "informational"
    UNKNOWN = "unknown"


class PeriodType(StrEnum):
    """Distinguishes current-period values from cumulative values."""

    CURRENT = "current"
    YTD = "ytd"
