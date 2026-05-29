"""Shared enums for provider-agnostic financial document reconciliation."""

from __future__ import annotations

from enum import StrEnum


class ReconciliationStatus(StrEnum):
    """High-level reconciliation outcomes for a document or finding."""

    PASS = "pass"
    WARNING = "warning"
    FAIL = "fail"
    REVIEW_REQUIRED = "review_required"


class FindingSeverity(StrEnum):
    """Severity levels for analyst-facing findings."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
