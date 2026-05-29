# Payslip Fraud Detection Pipeline

Automated payslip line-item extraction and reconciliation using Azure OpenAI. Detects monetary discrepancies, spelling corruption, and document quality issues in payslip PDFs and images.

## How It Works

The pipeline runs in three stages:

1. **LLM Extraction** — Uploads the payslip file to Azure OpenAI (gpt-5.2-chat), which extracts every monetary line item, detects the currency, and self-assesses extraction quality.
2. **Normalization** — Python classifies each extracted row (earning, tax, deduction, reimbursement, employer contribution, net pay) using regex-based label matching and computes category totals.
3. **Reconciliation** — Python rules verify the gross-to-net arithmetic, flag YTD contamination, and detect ambiguous or low-confidence items. Results are written to a JSON report.

## Project Structure

```
fraud-detection/
├── main.py                          # Entry point — LLM extraction + pipeline orchestration
├── config.py                        # Centralised configuration (model, thresholds, prompt)
├── requirements.txt                 # Python dependencies
├── .env                             # Azure OpenAI API key (not committed)
├── fraud_report.json                # Output report (generated)
├── Final images/                    # Input payslip documents (PDFs, images)
└── src/fraud_detection/payslip/
    ├── adapters/ocr_text.py         # Label classification, normalization, category totals
    ├── reconciler.py                # Reconciliation orchestrator (3 rules)
    ├── rules.py                     # Tolerance logic, net pay arithmetic, ambiguity detection
    ├── findings.py                  # Finding message builders
    ├── reporting.py                 # JSON report serialization
    ├── schema.py                    # Dataclasses (PayslipDocument, PayslipLineItem, Finding, etc.)
    └── types.py                     # Enums (LineItemCategory, ReconciliationStatus, etc.)
```

## Setup

### Prerequisites

- Python 3.11+
- An Azure OpenAI deployment with gpt-5.2-chat

### Installation

```bash
pip install -r requirements.txt
```

### Configuration

Create a `.env` file in the project root:

```
AZURE_AI_FOUNDRY_API_KEY=your-api-key-here
```

All other settings (model name, tolerances, prompt) are in `config.py`.

## Usage

Pass the path to a payslip file as a CLI argument:

```bash
python main.py "Final images/Language/Payslip spacing and spelling error.pdf"
```

Or run without arguments to get an interactive prompt:

```bash
python main.py
# Enter the path to the payslip file (PDF or image):
```

### Supported Formats

PDF, PNG, JPG, JPEG, BMP, TIFF

## Output

### Console

```
Processing: Final images\Language\Payslip spacing and spelling error.pdf
======================================================================
  Detected currency: INR
  Extracted 10 row(s)
    Basic Pay                                 15238.65
    Dearness Allowance                        7619.33
    ...
  Status:         fail
  Expected net:   35433.07
  Net delta:      3.07
  Extraction conf: 93.00%
  Reasoning:      Document is legible with a clean layout but contains spelling errors in two labels.
  Quality issues: misspelled labels: Ilet Pay
  Findings (1):
    [error] Net pay mismatch: stated 35430.00 vs expected 35433.07 (delta 3.07).
```

### JSON Report

Written to `fraud_report.json` with full details including:

- Reconciliation status and findings
- Line item evidence with page numbers
- Extraction confidence score, reasoning, and quality issues
- Detected currency

## Reconciliation Rules

| Rule | Description |
|---|---|
| **Net pay check** | Compares stated net pay against `gross + reimbursements - taxes - deductions` |
| **YTD contamination** | Detects when year-to-date values are mixed into current-period totals |
| **Ambiguity detection** | Flags items with unrecognized labels or low extraction confidence |

### Tolerance Thresholds

| Threshold | Value | Outcome |
|---|---|---|
| Exact match | 0.00 | Pass |
| Rounding tolerance | ≤ 0.01 | Warning |
| Warning tolerance | ≤ 0.02 | Warning |
| Beyond tolerance | > 0.02 | Fail |

All thresholds are configurable in `config.py`.

## Python API

### Import and call

```python
from fraud_detection_recon.recon import run

response = run("Final Images/Recon/Recon_Credit card statement_fraud.pdf")

print(response.score)      # float between 0.0 and 1.0
print(response.reasoning)  # str with reconciliation details
```

### Return type

`run()` returns a `ReconResponse` Pydantic model:

```python
from pydantic import BaseModel, Field

class ReconResponse(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    reasoning: str
```

### Sample output

```json
{
  "score": 0.7,
  "reasoning": "Reconciliation status: warning. [warning] Net pay mismatch: stated 35430.00 vs expected 35433.07 (delta 3.07). Extraction note: Document is legible with a clean layout but contains spelling errors in two labels. Quality issues: misspelled labels: Ilet Pay"
}
```

### Serialization

```python
# As JSON string
print(response.model_dump_json(indent=2))

# As dict
print(response.model_dump())
```
