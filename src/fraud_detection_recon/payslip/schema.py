"""Canonical schema models for payslip reconciliation fixtures and adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from fraud_detection_recon.common.schema import (
    BoundingBox,
    DocumentMetadata,
    EvidenceReference,
    Finding,
    _require_non_empty_string,
    _to_decimal,
    _to_float,
    _to_optional_decimal,
)
from fraud_detection_recon.common.types import ReconciliationStatus
from fraud_detection_recon.payslip.types import (
    LineItemCategory,
    PeriodType,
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
class EvidenceReference:
    """Evidence for a normalized extraction or finding."""

    source_id: str
    page_number: int | None = None
    text_excerpt: str | None = None

    def __post_init__(self) -> None:
        self.source_id = _require_non_empty_string(self.source_id, "source_id")
        if self.page_number is not None and self.page_number < 1:
            raise ValueError("page_number must be greater than or equal to 1")
        if self.text_excerpt is not None:
            self.text_excerpt = self.text_excerpt.strip()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "EvidenceReference":
        return cls(
            source_id=payload["source_id"],
            page_number=payload.get("page_number"),
            text_excerpt=payload.get("text_excerpt"),
        )


@dataclass(slots=True)
class DocumentMetadata:
    """Provider-agnostic document metadata for a payslip."""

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
class PayslipTotals:
    """Normalized totals used by reconciliation rules."""

    gross_earnings: Decimal
    employee_taxes: Decimal
    employee_deductions: Decimal
    reimbursements_or_credits: Decimal
    employer_contributions: Decimal = Decimal("0.00")
    stated_net_pay: Decimal = Decimal("0.00")
    expected_net_pay: Decimal | None = None
    net_delta: Decimal | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "gross_earnings",
            "employee_taxes",
            "employee_deductions",
            "reimbursements_or_credits",
            "employer_contributions",
            "stated_net_pay",
        ):
            if getattr(self, field_name) < Decimal("0"):
                raise ValueError(f"{field_name} must be greater than or equal to 0")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "PayslipTotals":
        return cls(
            gross_earnings=_to_decimal(payload["gross_earnings"], "gross_earnings"),
            employee_taxes=_to_decimal(payload["employee_taxes"], "employee_taxes"),
            employee_deductions=_to_decimal(
                payload["employee_deductions"], "employee_deductions"
            ),
            reimbursements_or_credits=_to_decimal(
                payload["reimbursements_or_credits"],
                "reimbursements_or_credits",
            ),
            employer_contributions=_to_decimal(
                payload.get("employer_contributions", "0.00"),
                "employer_contributions",
            ),
            stated_net_pay=_to_decimal(payload["stated_net_pay"], "stated_net_pay"),
            expected_net_pay=_to_optional_decimal(
                payload.get("expected_net_pay"), "expected_net_pay"
            ),
            net_delta=_to_optional_decimal(payload.get("net_delta"), "net_delta"),
        )


@dataclass(slots=True)
class PayslipLineItem:
    """Normalized earnings, taxes, deductions, and other payslip rows."""

    line_item_id: str
    raw_label: str
    normalized_label: str
    category: LineItemCategory
    period_type: PeriodType
    amount: Decimal
    confidence: float | None = None
    ambiguity_reasons: list[str] = field(default_factory=list)
    evidence: list[EvidenceReference] = field(default_factory=list)
    affects_employee_net_pay: bool | None = None

    def __post_init__(self) -> None:
        self.line_item_id = _require_non_empty_string(self.line_item_id, "line_item_id")
        self.raw_label = _require_non_empty_string(self.raw_label, "raw_label")
        self.normalized_label = _require_non_empty_string(
            self.normalized_label, "normalized_label"
        )
        if self.amount < Decimal("0"):
            raise ValueError("amount must be greater than or equal to 0")
        self.ambiguity_reasons = [
            reason.strip() for reason in self.ambiguity_reasons if reason
        ]
        if self.affects_employee_net_pay is None:
            self.affects_employee_net_pay = (
                self.category != LineItemCategory.EMPLOYER_CONTRIBUTION
            )

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "PayslipLineItem":
        evidence_payload = payload.get("evidence", [])
        return cls(
            line_item_id=payload["line_item_id"],
            raw_label=payload["raw_label"],
            normalized_label=payload["normalized_label"],
            category=LineItemCategory(payload["category"]),
            period_type=PeriodType(payload["period_type"]),
            amount=_to_decimal(payload["amount"], "amount"),
            confidence=_to_float(payload.get("confidence"), "confidence"),
            ambiguity_reasons=list(payload.get("ambiguity_reasons", [])),
            evidence=[EvidenceReference.from_dict(item) for item in evidence_payload],
            affects_employee_net_pay=payload.get("affects_employee_net_pay"),
        )


@dataclass(slots=True)
class PayslipDocument:
    """Canonical payslip payload consumed by later adapters and rules."""

    metadata: DocumentMetadata
    totals: PayslipTotals
    line_items: list[PayslipLineItem]
    findings: list[Finding] = field(default_factory=list)

    def __post_init__(self) -> None:
        line_item_ids = [item.line_item_id for item in self.line_items]
        if len(line_item_ids) != len(set(line_item_ids)):
            raise ValueError("line_item_id values must be unique")
        finding_ids = [finding.finding_id for finding in self.findings]
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("finding_id values must be unique")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "PayslipDocument":
        return cls(
            metadata=DocumentMetadata.from_dict(payload["metadata"]),
            totals=PayslipTotals.from_dict(payload["totals"]),
            line_items=[
                PayslipLineItem.from_dict(item)
                for item in payload.get("line_items", [])
            ],
            findings=[Finding.from_dict(item) for item in payload.get("findings", [])],
        )


@dataclass(slots=True)
class ReconciliationExpectations:
    """Fixture expectations for deterministic reconciliation scenarios."""

    expected_status: ReconciliationStatus
    expected_net_delta: Decimal
    expected_finding_ids: list[str] = field(default_factory=list)
    expected_supporting_line_item_ids: list[str] = field(default_factory=list)
    notes: str | None = None

    def __post_init__(self) -> None:
        if self.notes is not None:
            self.notes = self.notes.strip()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ReconciliationExpectations":
        return cls(
            expected_status=ReconciliationStatus(payload["expected_status"]),
            expected_net_delta=_to_decimal(
                payload["expected_net_delta"], "expected_net_delta"
            ),
            expected_finding_ids=list(payload.get("expected_finding_ids", [])),
            expected_supporting_line_item_ids=list(
                payload.get("expected_supporting_line_item_ids", [])
            ),
            notes=payload.get("notes"),
        )


@dataclass(slots=True)
class PayslipFixture:
    """Top-level fixture wrapper for labeled reconciliation scenarios."""

    case_id: str
    description: str
    document: PayslipDocument
    expectations: ReconciliationExpectations

    def __post_init__(self) -> None:
        self.case_id = _require_non_empty_string(self.case_id, "case_id")
        self.description = _require_non_empty_string(self.description, "description")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "PayslipFixture":
        return cls(
            case_id=payload["case_id"],
            description=payload["description"],
            document=PayslipDocument.from_dict(payload["document"]),
            expectations=ReconciliationExpectations.from_dict(payload["expectations"]),
        )
