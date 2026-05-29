"""Centralised configuration for the fraud-detection pipeline.

Loads secrets from a .env file (via python-dotenv) and exposes all
tuneable settings as module-level constants.
"""

from __future__ import annotations
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

load_dotenv(PROJECT_ROOT / ".env")
SRC_PATH = PROJECT_ROOT / "src"
FINAL_IMAGES_DIR = PROJECT_ROOT / "Final images"

# ---------------------------------------------------------------------------
# Azure OpenAI
# ---------------------------------------------------------------------------
AZURE_OPENAI_BASE_URL = (
    "https://project-new-foundry-hac-resource.openai.azure.com/openai/v1/"
)
AZURE_OPENAI_MODEL = "gpt-5.2-chat"
AZURE_OPENAI_API_KEY: str = os.environ.get("AZURE_AI_FOUNDRY_API_KEY", "")

# ---------------------------------------------------------------------------
# Scan settings
# ---------------------------------------------------------------------------

IMAGE_EXTENSIONS: set[str] = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}
PDF_EXTENSIONS: set[str] = {".pdf"}
SUPPORTED_EXTENSIONS: set[str] = IMAGE_EXTENSIONS | PDF_EXTENSIONS

# Folders that contain financial statements (vs payslips).
STATEMENT_CATEGORIES: set[str] = {"Recon"}

# ---------------------------------------------------------------------------
# LLM extraction prompt
# ---------------------------------------------------------------------------
EXTRACTION_PROMPT = """\
You are a payslip data extraction assistant.

Analyse the attached payslip document and extract every monetary line item.
Return ONLY a JSON object with five keys:
  - "currency": the three-letter ISO 4217 currency code detected from the document (e.g. "SGD", "USD", "GBP", "INR", "EUR"). Detect it from currency symbols ($, £, €, ₹, S$, RM), explicit text ("SGD", "USD"), or country/employer context in the document.
    - "extraction_confidence_score": a number between 0 and 1 representing your confidence in the extraction quality for this document. Base the score on: image/scan clarity, text legibility, layout complexity, presence of overlapping or merged cells, spelling errors or character corruption, missing or ambiguous fields, and how completely the line items could be extracted.
    - "extraction_confidence_reasoning": 1-2 concise plain-text sentences (NO newlines, NO tables, NO lists, NO structured data) explaining why you assigned the confidence score — reference the document quality factors that helped or hurt extraction.
    - "extraction_quality_issues": a JSON array of short strings listing specific quality problems found in this document (e.g. ["blurry scan", "overlapping columns", "misspelled labels: Bsic, Ilet Pay", "missing deduction section"]). Return an empty array [] if no issues were found. Each issue must be a single plain-text string with NO newlines.
  - "items": a JSON array where each element has:
    - "label": the CORRECTED label — if the document contains obvious spelling errors or character corruption (e.g. "Ilet Pay" instead of "Net Pay", "Bsic" instead of "Basic"), use the corrected standard payroll term as the label.
    - "amount": the monetary value as a string with two decimal places (e.g. "3500.00"). Use the current-period amount, NOT year-to-date.
    - "page": the 1-based page number where the line item appears

Rules:
- Include individual earnings, deductions, taxes, employer contributions, reimbursements, and the net pay line.
- Extract only LEAF-LEVEL line items. If a row like "Overtime" is a subtotal of sub-items (e.g. OT1.5, OT2.0, PH_DAY), extract ONLY the sub-items, NOT the subtotal. Never extract both a parent total and its children.
- Do NOT include summary/total rows like "Total Gross", "Total CPF", "Total Earnings", "Total Deductions" unless they represent the final net pay.
- Do NOT include informational rows (dates, employee ID, account numbers, bank details).
- If a row has both current-period and YTD amounts, use only the current-period amount.
- Distinguish between "Employee CPF" and "Employer CPF" — use the exact label on the document. If two CPF entries exist, one is typically "Employee CPF" (deduction from salary) and the other is "Employer CPF" (employer contribution). Label them accordingly.
- The final net pay / take-home line (e.g. "Net Pay", "Nett Wages", "Net Pay (Rounded)") MUST always be labelled as "Net Pay" or "Nett Wages" regardless of misspellings in the document.
- Each document is unique — read each file carefully and extract the actual values from THAT specific document. Do not reuse or carry over values from other documents.
- Return valid JSON only — no markdown fences, no commentary.
- The top-level response MUST be a JSON object with "currency", "extraction_confidence_score", "extraction_confidence_reasoning", "extraction_quality_issues", and "items" keys.
"""

# ---------------------------------------------------------------------------
# Statement extraction prompt
# ---------------------------------------------------------------------------
CREDIT_CARD_EXTRACTION_PROMPT = """You are a credit card statement data extraction assistant.

Analyse the attached credit card statement and extract the structured data.
Return ONLY a JSON object with these keys:
  - "currency": three-letter ISO 4217 currency code detected from the document.
  - "extraction_confidence_score": a number between 0 and 1 representing your confidence in extraction quality.
  - "extraction_confidence_reasoning": 1-2 concise plain-text sentences (NO newlines) explaining why you assigned the score.
  - "extraction_quality_issues": a JSON array of short plain-text strings listing quality problems. Empty array [] if none.
  - "summary": a JSON object with these keys (all amounts as strings with two decimal places):
    - "credit_limit": the total credit limit.
    - "previous_balance": the previous statement balance.
    - "payments_credits": total payments and credits applied.
    - "purchases_advances": total new purchases and cash advances.
    - "finance_charges": total finance charges and fees.
    - "new_balance": the new/current statement balance.
    - "minimum_payment_due": minimum payment due (or "0.00" if not found).
    - "statement_date": statement/closing date in ISO format (YYYY-MM-DD) or null.
    - "due_date": payment due date in ISO format (YYYY-MM-DD) or null.
  - "transactions": a JSON array where each element has:
    - "date": transaction date as a string (YYYY-MM-DD if possible, otherwise as shown).
    - "description": merchant or transaction description.
    - "amount": the monetary value as a string with two decimal places.
    - "type": one of "purchase", "payment", "credit", "fee", "cash_advance", "installment".
    - "page": the 1-based page number.

Rules:
- Extract ALL individual transactions listed in the statement.
- Distinguish between payments/credits (reducing balance) and purchases/charges (increasing balance).
- Do NOT duplicate transactions. If the same transaction appears in multiple sections, extract it only once.
- The "new_balance" should equal: previous_balance - payments_credits + purchases_advances + finance_charges.
- Return valid JSON only — no markdown fences, no commentary.
"""

# ---------------------------------------------------------------------------
# Document classification prompt
# ---------------------------------------------------------------------------
CLASSIFICATION_PROMPT = """\
Classify this financial document into exactly one of these types:
  - "payslip"
  - "credit_card_statement"
  - "unknown"
 
Return ONLY a JSON object with two keys:
  - "document_type": one of the three values above.
  - "classification_reasoning": one plain-text sentence explaining why (NO newlines).
 
Rules:
- A payslip contains employee salary/wages, earnings, deductions, taxes, and net pay.
- A credit card statement contains transactions, previous balance, payments, new balance, credit limit, and statement period.
- If it does not clearly match either, return "unknown".
- Return valid JSON only — no markdown fences, no commentary.
"""
 

# ---------------------------------------------------------------------------
# LLM extraction defaults
# ---------------------------------------------------------------------------
DEFAULT_LLM_CONFIDENCE = 0.95
DEFAULT_CURRENCY = "USD"

# ---------------------------------------------------------------------------
# Reconciliation and normalization thresholds
# ---------------------------------------------------------------------------
NET_TOLERANCE_EXACT = "0.00"
NET_TOLERANCE_ROUNDED = "0.01"
NET_TOLERANCE_WARNING = "0.02"

CC_BALANCE_TOLERANCE = "0.01"
CC_DUPLICATE_SIMILARITY_THRESHOLD = 0.85

REVIEW_CONFIDENCE_THRESHOLD = 0.70
OCR_DEFAULT_CONFIDENCE = 0.85
OCR_AMBIGUITY_CONFIDENCE_THRESHOLD = 0.70

# ---------------------------------------------------------------------------
# Model parameters
# ---------------------------------------------------------------------------
AZURE_OPENAI_TEMPERATURE = 0.0
AZURE_OPENAI_SEED = 42
FILE_UPLOAD_PURPOSE = "assistants"

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
OUTPUT_REPORT_FILENAME = "fraud_report.json"
