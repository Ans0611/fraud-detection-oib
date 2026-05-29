"""OCR-text normalization adapter for payslip extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from fraud_detection_recon.config import OCR_AMBIGUITY_CONFIDENCE_THRESHOLD, OCR_DEFAULT_CONFIDENCE

from fraud_detection_recon.payslip.schema import (
    DocumentMetadata,
    EvidenceReference,
    PayslipDocument,
    PayslipLineItem,
    PayslipTotals,
)
from fraud_detection_recon.payslip.types import LineItemCategory, PeriodType

# Keyword-to-category mapping for common payslip labels.
_CATEGORY_KEYWORDS: list[tuple[re.Pattern[str], LineItemCategory]] = [
    # Net pay variants: "Net Pay", "Nett Wages", "Net Wages", "Nett Pay"
    (re.compile(r"\bnett?\s*(?:pay|wages?)\b|\bnet\s+pay\b", re.IGNORECASE), LineItemCategory.NET_PAY),
    # Employer contributions (must precede generic CPF match)
    (
        re.compile(r"\bemployer\b", re.IGNORECASE),
        LineItemCategory.EMPLOYER_CONTRIBUTION,
    ),
    # Earnings — check before REIMBURSEMENT so "Dearness Allowance", "HRA",
    # "Conveyance Allowance", "Emoluments", OT patterns land here.
    (
        re.compile(
            r"\bsalary\b|\bwage|\bbonus\b|\bovertime\b|\bcommission\b"
            r"|\bearning|\bbasic\b|\bgross\b|\bperformance|\bperf\b"
            r"|\bdearness\b|\bhra\b|\bhouse\s*rent\b"
            r"|\bconveyance\b|\bemolument|\battendance\b|\bincentive\b"
            r"|\bmedical\b"
            r"|\bot[\d._]*\b|\bph[_\s]*day\b",
            re.IGNORECASE,
        ),
        LineItemCategory.EARNING,
    ),
    # Reimbursements & allowances (after earnings so "Dearness Allowance" etc.
    # are already caught above)
    (
        re.compile(r"\breimburs|\bcredit\b|\ballowances?\b|\bpetrol\b", re.IGNORECASE),
        LineItemCategory.REIMBURSEMENT,
    ),
    # Taxes
    (
        re.compile(
            r"\btax\b|\bmedicare\b|\bsocial\s*sec|\bfica\b|\besi\b"
            r"|\bprofessional\s*tax\b|\bstate\s+insurance\b",
            re.IGNORECASE,
        ),
        LineItemCategory.TAX,
    ),
    # Deductions (CPF without "employer" prefix, provident fund, insurance, etc.)
    (
        re.compile(
            r"\bdeduction|(?<!employer\s)\bcpf\b|\bcdac\b|\binsurance\b"
            r"|\bretirement\b|\b401|\bunion\b|\bgarnish"
            r"|\bprovident\s*fund\b|\bpf\b",
            re.IGNORECASE,
        ),
        LineItemCategory.DEDUCTION,
    ),
]

_YTD_PATTERN = re.compile(r"\bytd\b", re.IGNORECASE)

# Confidence floor for OCR-sourced text with clean extraction.
_DEFAULT_OCR_CONFIDENCE = OCR_DEFAULT_CONFIDENCE

# Threshold below which a row is flagged as ambiguous.
_AMBIGUITY_CONFIDENCE = OCR_AMBIGUITY_CONFIDENCE_THRESHOLD


@dataclass(slots=True)
class OcrRow:
    """Single row extracted from OCR text."""

    label: str
    amount: str
    confidence: float | None = None
    page: int | None = None


@dataclass(slots=True)
class OcrTextPayload:
    """Raw OCR-text extraction payload to be normalized."""

    document_id: str
    currency: str
    rows: list[OcrRow]
    source_id: str = "ocr-text"
    pay_date: str | None = None
    pay_period_start: str | None = None
    pay_period_end: str | None = None
    provider_name: str | None = None
    employer_name: str | None = None
    employee_identifier: str | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "OcrTextPayload":
        return cls(
            document_id=payload["document_id"],
            currency=payload["currency"],
            rows=[
                OcrRow(
                    label=r["label"],
                    amount=r["amount"],
                    confidence=r.get("confidence"),
                )
                for r in payload["rows"]
            ],
            source_id=payload.get("source_id", "ocr-text"),
            pay_date=payload.get("pay_date"),
            pay_period_start=payload.get("pay_period_start"),
            pay_period_end=payload.get("pay_period_end"),
            provider_name=payload.get("provider_name"),
            employer_name=payload.get("employer_name"),
            employee_identifier=payload.get("employee_identifier"),
        )


def _classify_label(label: str) -> LineItemCategory:
    """Map a raw label to a line item category using keyword patterns."""
    for pattern, category in _CATEGORY_KEYWORDS:
        if pattern.search(label):
            return category
    return LineItemCategory.UNKNOWN


def _detect_period_type(label: str) -> PeriodType:
    """Detect whether a row is current-period or year-to-date."""
    if _YTD_PATTERN.search(label):
        return PeriodType.YTD
    return PeriodType.CURRENT


def _parse_amount(raw: str) -> Decimal:
    """Parse a monetary string into Decimal, stripping currency symbols."""
    cleaned = re.sub(r"[^\d.\-]", "", raw.strip())
    if not cleaned:
        raise ValueError(f"Cannot parse amount from: {raw!r}")
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Cannot parse amount from: {raw!r}") from exc


def _normalize_label(raw: str) -> str:
    """Convert a raw label to a normalized snake_case identifier."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", "", raw.strip().lower())
    return re.sub(r"\s+", "_", cleaned).strip("_")


def _estimate_confidence(
    row: OcrRow, category: LineItemCategory
) -> tuple[float, list[str]]:
    """Estimate extraction confidence and gather ambiguity reasons."""
    confidence = (
        row.confidence if row.confidence is not None else _DEFAULT_OCR_CONFIDENCE
    )
    reasons: list[str] = []

    if category == LineItemCategory.UNKNOWN:
        confidence = min(confidence, 0.50)
        reasons.append("unrecognized_category")

    if confidence < _AMBIGUITY_CONFIDENCE:
        if not reasons:
            reasons.append("low_ocr_confidence")

    return confidence, reasons


def normalize(payload: OcrTextPayload) -> PayslipDocument:
    """Convert an OCR-text extraction payload into a canonical payslip document."""
    line_items: list[PayslipLineItem] = []
    totals_earnings = Decimal("0.00")
    totals_taxes = Decimal("0.00")
    totals_deductions = Decimal("0.00")
    totals_reimbursements = Decimal("0.00")
    totals_employer = Decimal("0.00")
    stated_net_pay = Decimal("0.00")

    for idx, row in enumerate(payload.rows):
        category = _classify_label(row.label)
        period_type = _detect_period_type(row.label)
        try:
            amount = _parse_amount(row.amount)
        except ValueError:
            continue
        normalized_label = _normalize_label(row.label)
        confidence, ambiguity_reasons = _estimate_confidence(row, category)

        item = PayslipLineItem(
            line_item_id=f"ocr-{idx:03d}",
            raw_label=row.label,
            normalized_label=normalized_label,
            category=category,
            period_type=period_type,
            amount=amount,
            confidence=confidence,
            ambiguity_reasons=ambiguity_reasons,
            evidence=[
                EvidenceReference(
                    source_id=payload.source_id,
                    page_number=row.page,
                    text_excerpt=f"{row.label} {row.amount}",
                )
            ],
        )
        line_items.append(item)

        # Accumulate totals from current-period items only.
        if period_type == PeriodType.CURRENT:
            if category == LineItemCategory.EARNING:
                totals_earnings += amount
            elif category == LineItemCategory.TAX:
                totals_taxes += amount
            elif category == LineItemCategory.DEDUCTION:
                totals_deductions += amount
            elif category == LineItemCategory.REIMBURSEMENT:
                totals_reimbursements += amount
            elif category == LineItemCategory.EMPLOYER_CONTRIBUTION:
                totals_employer += amount
            elif category == LineItemCategory.NET_PAY:
                stated_net_pay = amount

    metadata = DocumentMetadata(
        document_id=payload.document_id,
        currency=payload.currency,
        pay_date=None,
        pay_period_start=None,
        pay_period_end=None,
        provider_name=payload.provider_name,
        employer_name=payload.employer_name,
        employee_identifier=payload.employee_identifier,
        source_type="ocr_text",
    )

    expected_net = (
        totals_earnings + totals_reimbursements - totals_taxes - totals_deductions
    )
    net_delta = abs(stated_net_pay - expected_net)

    totals = PayslipTotals(
        gross_earnings=totals_earnings,
        employee_taxes=totals_taxes,
        employee_deductions=totals_deductions,
        reimbursements_or_credits=totals_reimbursements,
        employer_contributions=totals_employer,
        stated_net_pay=stated_net_pay,
        expected_net_pay=expected_net,
        net_delta=net_delta,
    )

    return PayslipDocument(
        metadata=metadata,
        totals=totals,
        line_items=line_items,
    )
