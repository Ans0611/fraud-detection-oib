"""Credit card statement reconciliation logic.
 
Verifies that:
1. new_balance = previous_balance - payments_credits + purchases_advances + finance_charges
2. Sum of individual transactions matches the stated category totals.
3. No duplicate transactions exist.
"""
 
from __future__ import annotations
 
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
 
from fraud_detection_recon.config import CC_BALANCE_TOLERANCE, CC_DUPLICATE_SIMILARITY_THRESHOLD
 
 
@dataclass(slots=True)
class CCSummary:
    credit_limit: Decimal
    previous_balance: Decimal
    payments_credits: Decimal
    purchases_advances: Decimal
    finance_charges: Decimal
    new_balance: Decimal
    minimum_payment_due: Decimal
    statement_date: str | None = None
    due_date: str | None = None
 
 
@dataclass(slots=True)
class CCTransaction:
    date: str
    description: str
    amount: Decimal
    tx_type: str  # purchase, payment, credit, fee, cash_advance, installment
    page: int | None = None
 
 
@dataclass(slots=True)
class CCFinding:
    finding_id: str
    severity: str  # info, warning, error
    message: str
 
 
@dataclass(slots=True)
class CCReconciliationResult:
    status: str  # pass, warning, fail
    expected_new_balance: Decimal
    balance_delta: Decimal
    findings: list[CCFinding] = field(default_factory=list)
 
 
TOLERANCE = Decimal(CC_BALANCE_TOLERANCE)
DUPLICATE_THRESHOLD = float(CC_DUPLICATE_SIMILARITY_THRESHOLD)
 
 
def _to_decimal(val: str) -> Decimal:
    try:
        return Decimal(val.strip())
    except (InvalidOperation, AttributeError):
        return Decimal("0.00")
 
 
def parse_summary(raw: dict) -> CCSummary:
    return CCSummary(
        credit_limit=_to_decimal(raw.get("credit_limit", "0.00")),
        previous_balance=_to_decimal(raw.get("previous_balance", "0.00")),
        payments_credits=_to_decimal(raw.get("payments_credits", "0.00")),
        purchases_advances=_to_decimal(raw.get("purchases_advances", "0.00")),
        finance_charges=_to_decimal(raw.get("finance_charges", "0.00")),
        new_balance=_to_decimal(raw.get("new_balance", "0.00")),
        minimum_payment_due=_to_decimal(raw.get("minimum_payment_due", "0.00")),
        statement_date=raw.get("statement_date"),
        due_date=raw.get("due_date"),
    )
 
 
def parse_transactions(raw_list: list[dict]) -> list[CCTransaction]:
    txns: list[CCTransaction] = []
    for entry in raw_list:
        desc = entry.get("description", "").strip()
        amount_str = entry.get("amount", "0.00")
        tx_type = entry.get("type", "purchase").strip().lower()
        date = entry.get("date", "").strip()
        page = entry.get("page")
        txns.append(CCTransaction(
            date=date,
            description=desc,
            amount=_to_decimal(amount_str),
            tx_type=tx_type,
            page=int(page) if page is not None else None,
        ))
    return txns
 
 
def reconcile(summary: CCSummary, transactions: list[CCTransaction]) -> CCReconciliationResult:
    """Run all credit card reconciliation checks."""
    findings: list[CCFinding] = []
 
    # ---- Rule 1: Summary-level balance equation check ----
    summary_expected = (
        summary.previous_balance
        - summary.payments_credits
        + summary.purchases_advances
        + summary.finance_charges
    )
    summary_delta = abs(summary.new_balance - summary_expected)
 
    if summary_delta > TOLERANCE:
        findings.append(CCFinding(
            finding_id="summary-balance-mismatch",
            severity="error",
            message=(
                f"Summary balance equation mismatch: stated {summary.new_balance} vs "
                f"expected {summary_expected} (delta {summary_delta})."
            ),
        ))
 
    # ---- Rule 2: Transaction totals vs stated totals ----
    purchase_total = sum(
        (t.amount for t in transactions if t.tx_type in ("purchase", "cash_advance", "fee", "installment")),
        Decimal("0.00"),
    )
    payment_total = sum(
        (t.amount for t in transactions if t.tx_type in ("payment", "credit")),
        Decimal("0.00"),
    )
    has_payment_transactions = any(
        t.tx_type in ("payment", "credit") for t in transactions
    )
 
    purchase_delta = abs(summary.purchases_advances + summary.finance_charges - purchase_total)
    if purchase_delta > TOLERANCE:
        findings.append(CCFinding(
            finding_id="purchase-total-mismatch",
            severity="review_required",
            message=(
                f"Transaction purchases/charges total {purchase_total} vs "
                f"stated {summary.purchases_advances + summary.finance_charges} "
                f"(delta {purchase_delta})."
            ),
        ))
 
    payment_delta = abs(summary.payments_credits - payment_total)
    if has_payment_transactions and payment_delta > TOLERANCE:
        findings.append(CCFinding(
            finding_id="payment-total-mismatch",
            severity="review_required",
            message=(
                f"Transaction payments/credits total {payment_total} vs "
                f"stated {summary.payments_credits} (delta {payment_delta})."
            ),
        ))
 
    # ---- Transaction-based expected balance ----
    # Use actual transaction totals where available, fall back to summary values
    effective_purchases = purchase_total if transactions else summary.purchases_advances
    effective_payments = payment_total if has_payment_transactions else summary.payments_credits
    expected_new_balance = (
        summary.previous_balance
        - effective_payments
        + effective_purchases
        + summary.finance_charges
    )
    balance_delta = abs(summary.new_balance - expected_new_balance)
 
    if balance_delta > TOLERANCE:
        findings.append(CCFinding(
            finding_id="balance-mismatch",
            severity="error",
            message=(
                f"New balance mismatch: stated {summary.new_balance} vs "
                f"transaction-derived {expected_new_balance} (delta {balance_delta})."
            ),
        ))
 
    # ---- Rule 3: Duplicate transaction detection ----
    duplicates_found: list[tuple[int, int]] = []
    for i in range(len(transactions)):
        for j in range(i + 1, len(transactions)):
            a, b = transactions[i], transactions[j]
            if a.date != b.date:
                continue
            if a.amount == b.amount and a.tx_type == b.tx_type:
                similarity = SequenceMatcher(
                    None, a.description.lower(), b.description.lower()
                ).ratio()
                if similarity >= DUPLICATE_THRESHOLD:
                    duplicates_found.append((i, j))
 
    if duplicates_found:
        dup_details = "; ".join(
            f"#{i+1} '{transactions[i].description}' ({transactions[i].date}) and "
            f"#{j+1} '{transactions[j].description}' ({transactions[j].date})"
            for i, j in duplicates_found[:5]  # Cap at 5 to avoid noise
        )
        findings.append(CCFinding(
            finding_id="duplicate-transactions",
            severity="review_required",
            message=f"Potential duplicate transactions detected: {dup_details}.",
        ))
 
    # ---- Overall status ----
    if any(f.severity == "error" for f in findings):
        status = "fail"
    elif any(f.severity == "review_required" for f in findings):
        status = "review_required"
    else:
        status = "pass"
 
    return CCReconciliationResult(
        status=status,
        expected_new_balance=expected_new_balance,
        balance_delta=balance_delta,
        findings=findings,
    )
 
 