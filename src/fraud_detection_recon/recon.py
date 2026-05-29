"""Fraud-detection recon pipeline module.

Uses Azure OpenAI GPT-5.2 to extract structured payslip / statement
data from PDF/image files. Feeds results through the existing ocr_text
adapter, then reconciles and reports.

Usage::

    from fraud_detection_recon.main import run
    response = run("/path/to/document.pdf")
    print(response.score, response.reasoning)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fraud_detection_recon.common.schema import ReconResponse
from fraud_detection_recon.config import (
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_BASE_URL,
    AZURE_OPENAI_MODEL,
    CLASSIFICATION_PROMPT,
    DEFAULT_CURRENCY,
    DEFAULT_LLM_CONFIDENCE,
    EXTRACTION_PROMPT,
    FILE_UPLOAD_PURPOSE,
    PROJECT_ROOT,
    SRC_PATH,
    CREDIT_CARD_EXTRACTION_PROMPT,
    SUPPORTED_EXTENSIONS,
)

if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

# ---------------------------------------------------------------------------
# Dependency check
# ---------------------------------------------------------------------------
try:
    from openai import OpenAI
except ImportError as exc:
    raise ImportError(
        "Missing required package: openai. Install with: pip install openai"
    ) from exc

from fraud_detection_recon.payslip.adapters.ocr_text import (
    OcrRow,
    OcrTextPayload,
    normalize as ocr_normalize,
)
from fraud_detection_recon.payslip.reconciler import reconcile as payslip_reconcile
from fraud_detection_recon.payslip.reporting import build_report as payslip_build_report
from fraud_detection_recon.credit_card.reconciler import (
    parse_summary as cc_parse_summary,
    parse_transactions as cc_parse_transactions,
    reconcile as cc_reconcile,
)


# ---------------------------------------------------------------------------
# Azure OpenAI client (lazy singleton)
# ---------------------------------------------------------------------------
_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not AZURE_OPENAI_API_KEY:
            raise RuntimeError(
                "AZURE_AI_FOUNDRY_API_KEY environment variable is not set. "
                "Set it in the .env file at the project root."
            )
        _client = OpenAI(base_url=AZURE_OPENAI_BASE_URL, api_key=AZURE_OPENAI_API_KEY)
    return _client


def _safe_relpath(file_path: Path) -> Path:
    """Return a project-relative path when possible, else the original path."""
    try:
        return file_path.relative_to(PROJECT_ROOT)
    except ValueError:
        return file_path


# ---------------------------------------------------------------------------
# File upload
# ---------------------------------------------------------------------------

def _upload_file(file_path: Path) -> str:
    """Upload a file and return the file ID."""
    client = _get_client()
    print("  Uploading file to Azure OpenAI...")
    with open(file_path, "rb") as fh:
        uploaded = client.files.create(file=fh, purpose=FILE_UPLOAD_PURPOSE)
    print(f"  File uploaded (id={uploaded.id}).")
    return uploaded.id

# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------

def _call_llm(file_id: str, prompt: str) -> str:
    """Send a file + prompt to the LLM and return the raw text response."""
    client = _get_client()
    print(f"  Calling {AZURE_OPENAI_MODEL}...")
    response = client.responses.create(
        model=AZURE_OPENAI_MODEL,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_file", "file_id": file_id},
                    {"type": "input_text", "text": prompt},
                ],
            },
        ],
    )
    raw_text = ""
    for item in response.output:
        if item.type == "message":
            for block in item.content:
                if block.type == "output_text":
                    raw_text += block.text
    return raw_text


def _parse_json_response(raw_text: str) -> dict | list | None:
    """Strip markdown fences and parse JSON from LLM response."""
    if not raw_text.strip():
        return None
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[: text.rfind("```")]
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"  WARNING: Failed to parse LLM JSON: {exc}")
        print(f"  Raw response:\n{raw_text[:500]}")
        return None


# ---------------------------------------------------------------------------
# Document classification via LLM
# ---------------------------------------------------------------------------

def _classify_document(file_path: Path) -> str:
    """Classify a document as 'payslip', 'credit_card_statement', or 'unknown'.

    Uses the CLASSIFICATION_PROMPT with Azure OpenAI to determine the
    document type from its content.
    """
    client = _get_client()

    print("  Classifying document type...")
    with open(file_path, "rb") as fh:
        uploaded = client.files.create(file=fh, purpose=FILE_UPLOAD_PURPOSE)

    response = client.responses.create(
        model=AZURE_OPENAI_MODEL,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_file", "file_id": uploaded.id},
                    {"type": "input_text", "text": CLASSIFICATION_PROMPT},
                ],
            },
        ],
    )

    raw_text = ""
    for item in response.output:
        if item.type == "message":
            for block in item.content:
                if block.type == "output_text":
                    raw_text += block.text

    if not raw_text.strip():
        print("  WARNING: Classifier returned empty response. Defaulting to 'unknown'.")
        return "unknown"

    text = raw_text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[: text.rfind("```")]
    text = text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"  WARNING: Failed to parse classifier JSON: {exc}")
        return "unknown"

    doc_type = data.get("document_type", "unknown").strip().lower()
    reasoning = data.get("classification_reasoning", "")
    if reasoning:
        print(f"  Classification: {doc_type} — {reasoning}")
    else:
        print(f"  Classification: {doc_type}")

    if doc_type not in ("payslip", "credit_card_statement", "unknown"):
        print(f"  WARNING: Unexpected document type '{doc_type}'. Defaulting to 'unknown'.")
        return "unknown"

    return doc_type


# ---------------------------------------------------------------------------
# Extraction metadata helpers
# ---------------------------------------------------------------------------

def _extract_metadata(parsed: dict) -> tuple[str, float | None, str | None, list[str]]:
    """Extract currency, confidence score, reasoning, and quality issues from parsed LLM response."""
    detected_currency = parsed.get("currency", DEFAULT_CURRENCY).upper().strip()
    if len(detected_currency) != 3 or not detected_currency.isalpha():
        detected_currency = DEFAULT_CURRENCY

    llm_confidence_score: float | None = None
    raw_confidence_score = parsed.get("extraction_confidence_score")
    if isinstance(raw_confidence_score, (int, float)):
        llm_confidence_score = max(0.0, min(1.0, float(raw_confidence_score)))
    elif isinstance(raw_confidence_score, str):
        try:
            llm_confidence_score = max(0.0, min(1.0, float(raw_confidence_score.strip())))
        except ValueError:
            pass

    raw_reasoning = parsed.get("extraction_confidence_reasoning")
    llm_reasoning: str | None = (
        raw_reasoning.strip() if isinstance(raw_reasoning, str) and raw_reasoning.strip() else None
    )

    raw_issues = parsed.get("extraction_quality_issues", [])
    llm_quality_issues: list[str] = [
        str(issue).strip() for issue in raw_issues
        if isinstance(issue, str) and issue.strip()
    ] if isinstance(raw_issues, list) else []

    return detected_currency, llm_confidence_score, llm_reasoning, llm_quality_issues


def _print_extraction_metadata(
    llm_confidence_score: float | None,
    llm_reasoning: str | None,
    llm_quality_issues: list[str],
) -> None:
    if llm_confidence_score is not None:
        print(f"  Extraction conf: {llm_confidence_score * 100:.2f}%")
    if llm_reasoning:
        reasoning_line = " ".join(
            part.strip() for part in llm_reasoning.splitlines() if part.strip()
        )
        print(f"  Reasoning:      {reasoning_line}")
    if llm_quality_issues:
        print(f"  Quality issues: {', '.join(llm_quality_issues)}")


# ---------------------------------------------------------------------------
# Payslip extraction
# ---------------------------------------------------------------------------

def _extract_payslip(file_id: str) -> tuple[list[OcrRow], str, float | None, str | None, list[str]]:
    """Extract payslip rows from an already-uploaded file."""
    raw_text = _call_llm(file_id, EXTRACTION_PROMPT)
    parsed = _parse_json_response(raw_text)

    if parsed is None:
        return [], DEFAULT_CURRENCY, None, None, []

    if isinstance(parsed, dict):
        currency, score, reasoning, issues = _extract_metadata(parsed)
        items = parsed.get("items", [])
    elif isinstance(parsed, list):
        currency, score, reasoning, issues = DEFAULT_CURRENCY, None, None, []
        items = parsed
    else:
        return [], DEFAULT_CURRENCY, None, None, []

    if not isinstance(items, list):
        return [], currency, score, reasoning, issues

    rows: list[OcrRow] = []
    for entry in items:
        label = entry.get("label", "").strip()
        amount = entry.get("amount", "").strip()
        if not label or not amount:
            continue
        page = entry.get("page")
        rows.append(OcrRow(
            label=label,
            amount=amount,
            confidence=DEFAULT_LLM_CONFIDENCE,
            page=int(page) if page is not None else None,
        ))

    return rows, currency, score, reasoning, issues


# ---------------------------------------------------------------------------
# Credit card extraction
# ---------------------------------------------------------------------------

def _extract_credit_card(file_id: str) -> tuple[dict | None, str, float | None, str | None, list[str]]:
    """Extract credit card statement data from an already-uploaded file."""
    raw_text = _call_llm(file_id, CREDIT_CARD_EXTRACTION_PROMPT)
    parsed = _parse_json_response(raw_text)

    if not isinstance(parsed, dict):
        return None, DEFAULT_CURRENCY, None, None, []

    currency, score, reasoning, issues = _extract_metadata(parsed)
    return parsed, currency, score, reasoning, issues


# ---------------------------------------------------------------------------
# Process: Payslip
# ---------------------------------------------------------------------------

def _process_payslip(file_id: str, file_path: Path) -> dict | None:
    """Payslip extraction + reconciliation."""
    rows, currency, score, reasoning, issues = _extract_payslip(file_id)

    if not rows:
        print("  No line items extracted.")
        return None

    print(f"  Detected currency: {currency}")
    print(f"  Extracted {len(rows)} row(s)")
    for r in rows:
        print(f"    {r.label:40s}  {r.amount}")

    rel = _safe_relpath(file_path)
    payload = OcrTextPayload(
        document_id=file_path.stem,
        currency=currency,
        source_id=str(rel),
        rows=rows,
    )

    document = ocr_normalize(payload)
    result = payslip_reconcile(document)
    report = payslip_build_report(document, result)
    report["document_type"] = "payslip"
    report["extraction_confidence_score"] = (
        round(score, 4) if score is not None else None
    )
    report["extraction_confidence_percent"] = (
        round(score * 100, 2) if score is not None else None
    )
    report["extraction_quality_issues"] = issues
    report["extraction_confidence_reasoning"] = reasoning

    print(f"  Status:         {result.status}")
    print(f"  Expected net:   {result.expected_net_pay}")
    print(f"  Net delta:      {result.net_delta}")
    _print_extraction_metadata(score, reasoning, issues)
    if result.findings:
        print(f"  Findings ({len(result.findings)}):")
        for f in result.findings:
            print(f"    [{f.severity}] {f.message}")
    else:
        print("  No findings.")

    return report


# ---------------------------------------------------------------------------
# Process: Credit card statement
# ---------------------------------------------------------------------------

def _process_credit_card(file_id: str, file_path: Path) -> dict | None:
    """Credit card extraction + reconciliation."""
    parsed, currency, score, reasoning, issues = _extract_credit_card(file_id)

    if parsed is None:
        print("  No data extracted.")
        return None

    print(f"  Detected currency: {currency}")

    raw_summary = parsed.get("summary", {})
    raw_transactions = parsed.get("transactions", [])

    summary = cc_parse_summary(raw_summary)
    transactions = cc_parse_transactions(raw_transactions)

    print(f"  Previous balance:   {summary.previous_balance}")
    print(f"  Payments/credits:   {summary.payments_credits}")
    print(f"  Purchases/advances: {summary.purchases_advances}")
    print(f"  Finance charges:    {summary.finance_charges}")
    print(f"  New balance:        {summary.new_balance}")
    print(f"  Transactions:       {len(transactions)} row(s)")
    for t in transactions:
        print(f"    {t.date:12s}  {t.description:35s}  {str(t.amount):>10s}  ({t.tx_type})")

    result = cc_reconcile(summary, transactions)

    report: dict = {
        "document_type": "credit_card_statement",
        "document_id": file_path.stem,
        "currency": currency,
        "status": result.status,
        "expected_new_balance": str(result.expected_new_balance),
        "balance_delta": str(result.balance_delta),
        "summary": {
            "credit_limit": str(summary.credit_limit),
            "previous_balance": str(summary.previous_balance),
            "payments_credits": str(summary.payments_credits),
            "purchases_advances": str(summary.purchases_advances),
            "finance_charges": str(summary.finance_charges),
            "new_balance": str(summary.new_balance),
            "minimum_payment_due": str(summary.minimum_payment_due),
            "statement_date": summary.statement_date,
            "due_date": summary.due_date,
        },
        "transactions": [
            {
                "date": t.date,
                "description": t.description,
                "amount": str(t.amount),
                "type": t.tx_type,
                "page": t.page,
            }
            for t in transactions
        ],
        "findings": [
            {"finding_id": f.finding_id, "severity": f.severity, "message": f.message}
            for f in result.findings
        ],
        "extraction_confidence_score": round(score, 4) if score is not None else None,
        "extraction_confidence_percent": round(score * 100, 2) if score is not None else None,
        "extraction_quality_issues": issues,
        "extraction_confidence_reasoning": reasoning,
    }

    print(f"  Status:             {result.status}")
    print(f"  Expected balance:   {result.expected_new_balance}")
    print(f"  Balance delta:      {result.balance_delta}")
    _print_extraction_metadata(score, reasoning, issues)
    if result.findings:
        print(f"  Findings ({len(result.findings)}):")
        for f in result.findings:
            print(f"    [{f.severity}] {f.message}")
    else:
        print("  No findings.")

    return report


# ---------------------------------------------------------------------------
# Pipeline per file (classify → route)
# ---------------------------------------------------------------------------

def process_file(file_path: Path) -> dict | None:
    """Classify the document, then route to the appropriate pipeline."""
    rel = _safe_relpath(file_path)
    print(f"\n{'='*70}")
    print(f"Processing: {rel}")
    print(f"{'='*70}")

    ext = file_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        print(f"  Skipped (unsupported format: {ext})")
        return None

    # Step 1: Upload once, reuse file_id for classification + extraction
    file_id = _upload_file(file_path)

    # Step 2: Classify
    doc_type = _classify_document(file_path)

    # Step 3: Route to the correct pipeline
    if doc_type == "payslip":
        return _process_payslip(file_id ,file_path)
    elif doc_type == "credit_card_statement":
        return _process_credit_card(file_id ,file_path)
    else:
        print(f"  Unsupported document type: {doc_type}. Skipping.")
        return None



# ---------------------------------------------------------------------------
# Public module API
# ---------------------------------------------------------------------------

def _build_recon_response(report: dict) -> ReconResponse:
    """Convert a reconciliation report dict into a ReconResponse.

    The score represents FRAUD LIKELIHOOD (0.0 = clean, 1.0 = high fraud).
    A reconciliation failure (balance mismatch) indicates potential
    document tampering, so it maps to a HIGH fraud score.
    """
    status = report.get("status", "fail")
    findings = report.get("findings", [])

    # Fraud score: reconciliation failures indicate tampering / fraud.
    if status == "pass":
        score = 0.0
    elif status == "review_required":
        score = 0.5
    else:
        score = 1.0

    # Factor in extraction confidence — lower extraction confidence
    # should push the fraud score higher (less trustworthy extraction).
    extraction_conf = report.get("extraction_confidence_score")
    if extraction_conf is not None:
        score = round(max(score, 1.0 - extraction_conf), 4)

    # Build reasoning from status + findings.
    doc_type = report.get("document_type", "unknown")
    parts: list[str] = [
        f"Reconciliation status: {status.upper()}.",
        f"Document type: {doc_type}.",
    ]

    # Include statement summary details when available.
    summary = report.get("summary")
    if summary:
        detail_fields = [
            ("Previous balance", summary.get("previous_balance")),
            ("Payments/credits", summary.get("payments_credits")),
            ("Purchases/advances", summary.get("purchases_advances")),
            ("Finance charges", summary.get("finance_charges")),
            ("New balance", summary.get("new_balance")),
            ("Credit limit", summary.get("credit_limit")),
            ("Statement date", summary.get("statement_date")),
            ("Due date", summary.get("due_date")),
        ]
        detail_parts = [
            f"{label}: {value}" for label, value in detail_fields if value
        ]
        if detail_parts:
            parts.append("Statement details — " + "; ".join(detail_parts) + ".")

    expected_balance = report.get("expected_new_balance")
    balance_delta = report.get("balance_delta")
    if expected_balance is not None:
        parts.append(f"Expected new balance: {expected_balance} (delta: {balance_delta}).")

    if findings:
        for f in findings:
            severity = f.get("severity", "info")
            message = f.get("message", "")
            parts.append(f"[{severity}] {message}")
    else:
        parts.append("No findings.")

    reasoning_extra = report.get("extraction_confidence_reasoning")
    if reasoning_extra:
        parts.append(f"Extraction note: {reasoning_extra}")

    quality_issues = report.get("extraction_quality_issues", [])
    if quality_issues:
        parts.append(f"Quality issues: {', '.join(quality_issues)}")

    return ReconResponse(score=score, reasoning=" ".join(parts))

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run(file_path: str | Path) -> ReconResponse:
    """Pipeline entry point: analyse a single document and return a ReconResponse.

    Parameters
    ----------
    file_path:
        Path to a PDF or image file (payslip or credit-card statement).

    Returns
    -------
    ReconResponse
        Structured reconciliation response with a score and reasoning.

    Raises
    ------
    FileNotFoundError
        If *file_path* does not exist.
    ValueError
        If the file extension is not supported or no data could be extracted.
    """
    file_path = Path(file_path).resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported format: {file_path.suffix}. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    report = process_file(file_path)
    if report is None:
        raise ValueError(f"No data could be extracted from: {file_path.name}")

    return _build_recon_response(report)
