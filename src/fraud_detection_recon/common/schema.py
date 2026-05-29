"""Shared schema models for financial document reconciliation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from fraud_detection_recon.common.types import (
    FindingSeverity,
    ReconciliationStatus,
)


def _require_non_empty_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _to_decimal(value: Any, field_name: str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{field_name} must not be empty")
        try:
            return Decimal(normalized)
        except InvalidOperation as exc:
            raise ValueError(f"{field_name} must be a valid decimal value") from exc
    raise TypeError(f"{field_name} must be provided as a string, int, or Decimal")


def _to_optional_decimal(value: Any, field_name: str) -> Decimal | None:
    if value is None:
        return None
    return _to_decimal(value, field_name)


def _to_optional_date(value: Any, field_name: str) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"{field_name} must be an ISO-8601 date") from exc
    raise TypeError(f"{field_name} must be provided as a date or ISO-8601 string")


def _to_float(value: Any, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        result = float(value)
    elif isinstance(value, str):
        try:
            result = float(value)
        except ValueError as exc:
            raise ValueError(f"{field_name} must be numeric") from exc
    else:
        raise TypeError(f"{field_name} must be numeric")
    if result < 0 or result > 1:
        raise ValueError(f"{field_name} must be between 0 and 1")
    return result


@dataclass(slots=True)
class BoundingBox:
    """Source region metadata for a line item or finding."""

    x0: float
    y0: float
    x1: float
    y1: float
    unit: str = "px"

    def __post_init__(self) -> None:
        if self.x0 > self.x1 or self.y0 > self.y1:
            raise ValueError("bounding box coordinates must form a valid rectangle")
        self.unit = _require_non_empty_string(self.unit, "unit")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "BoundingBox":
        return cls(
            x0=float(payload["x0"]),
            y0=float(payload["y0"]),
            x1=float(payload["x1"]),
            y1=float(payload["y1"]),
            unit=payload.get("unit", "px"),
        )


@dataclass(slots=True)
class EvidenceReference:
    """Evidence for a normalized extraction or finding."""

    source_id: str
    page_number: int | None = None
    bounding_box: BoundingBox | None = None
    text_excerpt: str | None = None

    def __post_init__(self) -> None:
        self.source_id = _require_non_empty_string(self.source_id, "source_id")
        if self.page_number is not None and self.page_number < 1:
            raise ValueError("page_number must be greater than or equal to 1")
        if self.text_excerpt is not None:
            self.text_excerpt = self.text_excerpt.strip()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "EvidenceReference":
        bounding_box_payload = payload.get("bounding_box")
        return cls(
            source_id=payload["source_id"],
            page_number=payload.get("page_number"),
            bounding_box=(
                BoundingBox.from_dict(bounding_box_payload)
                if bounding_box_payload is not None
                else None
            ),
            text_excerpt=payload.get("text_excerpt"),
        )


@dataclass(slots=True)
class DocumentMetadata:
    """Provider-agnostic document metadata."""

    document_id: str
    currency: str
    pay_date: date | None = None
    pay_period_start: date | None = None
    pay_period_end: date | None = None
    provider_name: str | None = None
    employer_name: str | None = None
    employee_identifier: str | None = None
    source_type: str | None = None

    def __post_init__(self) -> None:
        self.document_id = _require_non_empty_string(self.document_id, "document_id")
        self.currency = _require_non_empty_string(self.currency, "currency").upper()
        if len(self.currency) != 3:
            raise ValueError("currency must use a three-letter ISO code")
        if self.provider_name is not None:
            self.provider_name = self.provider_name.strip()
        if self.employer_name is not None:
            self.employer_name = self.employer_name.strip()
        if self.employee_identifier is not None:
            self.employee_identifier = self.employee_identifier.strip()
        if self.source_type is not None:
            self.source_type = self.source_type.strip()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "DocumentMetadata":
        return cls(
            document_id=payload["document_id"],
            currency=payload["currency"],
            pay_date=_to_optional_date(payload.get("pay_date"), "pay_date"),
            pay_period_start=_to_optional_date(
                payload.get("pay_period_start"), "pay_period_start"
            ),
            pay_period_end=_to_optional_date(
                payload.get("pay_period_end"), "pay_period_end"
            ),
            provider_name=payload.get("provider_name"),
            employer_name=payload.get("employer_name"),
            employee_identifier=payload.get("employee_identifier"),
            source_type=payload.get("source_type"),
        )


@dataclass(slots=True)
class Finding:
    """Finding contract emitted by reconciliation rules."""

    finding_id: str
    rule_id: str
    status: ReconciliationStatus
    severity: FindingSeverity
    message: str
    observed_value: Decimal | None = None
    expected_value: Decimal | None = None
    delta: Decimal | None = None
    confidence: float | None = None
    supporting_line_item_ids: list[str] = field(default_factory=list)
    evidence: list[EvidenceReference] = field(default_factory=list)
    analyst_action: str | None = None

    def __post_init__(self) -> None:
        self.finding_id = _require_non_empty_string(self.finding_id, "finding_id")
        self.rule_id = _require_non_empty_string(self.rule_id, "rule_id")
        self.message = _require_non_empty_string(self.message, "message")
        if self.analyst_action is not None:
            self.analyst_action = self.analyst_action.strip()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Finding":
        evidence_payload = payload.get("evidence", [])
        return cls(
            finding_id=payload["finding_id"],
            rule_id=payload["rule_id"],
            status=ReconciliationStatus(payload["status"]),
            severity=FindingSeverity(payload["severity"]),
            message=payload["message"],
            observed_value=_to_optional_decimal(
                payload.get("observed_value"), "observed_value"
            ),
            expected_value=_to_optional_decimal(
                payload.get("expected_value"), "expected_value"
            ),
            delta=_to_optional_decimal(payload.get("delta"), "delta"),
            confidence=_to_float(payload.get("confidence"), "confidence"),
            supporting_line_item_ids=list(payload.get("supporting_line_item_ids", [])),
            evidence=[EvidenceReference.from_dict(item) for item in evidence_payload],
            analyst_action=payload.get("analyst_action"),
        )


@runtime_checkable
class FinancialDocument(Protocol):
    """Structural protocol for all financial document types."""

    metadata: DocumentMetadata
    findings: list[Finding]


class ReconResponse(BaseModel):
    """Final analysis result returned by the metadata fraud scorer."""

    score: float = Field(ge=0.0, le=1.0)
    reasoning: str