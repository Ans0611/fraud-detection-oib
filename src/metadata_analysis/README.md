# PDF Metadata Fraud Detection Module

Analyzes PDF metadata to detect signs of document tampering or forgery. Returns a Pydantic-validated JSON response with a fraud likelihood score, extracted metadata fields, and human-readable reasoning.

## How It Works

```
PDF File
  │
  ├─► Extractor (pymupdf + pypdf)
  │     Extracts document metadata, XMP metadata, page/font/image/annotation info
  │
  ├─► Revision Parser (binary startxref/trailer chain)
  │     Walks the PDF's incremental update chain to find revision history
  │     Groups revisions by (CreationDate, ModDate) tuples
  │
  └─► Scorer (weighted binary features)
        Evaluates 8 fraud indicators → normalized 0–1 score + reasoning
```

### Process

1. **Extract metadata** — Reads document-level fields (author, creator, producer, dates) via pypdf and XMP/structural metadata via pymupdf.
2. **Parse revisions** — Scans the raw PDF binary for `startxref`/`trailer` chains to identify incremental updates and groups them by timestamp.
3. **Score fraud indicators** — Evaluates 8 binary features against the extracted data. Each feature fires (1) or doesn't (0), multiplied by its configurable weight.
4. **Return response** — Builds a Pydantic-validated `MetadataAnalysisResponse` with the normalized score, metadata fields (including revision history), and reasoning text.

## Scoring Weights

Each feature is binary (0 or 1). The score is computed as:

$\text{score} = \frac{\sum_{i} w_i \times f_i}{\sum_{i} w_i}$

where $w_i$ is the weight and $f_i \in \{0, 1\}$.

Default weights (defined in `metadata_config.toml`):

| Feature            | Key                         | Default Weight | What It Detects                                                                              |
| ------------------ | --------------------------- | -------------- | -------------------------------------------------------------------------------------------- |
| Suspicious tool    | `suspicious_tool`           | 15             | Creator or Producer matches the deny list (image editors, PDF editors, automation tools)     |
| No metadata        | `no_metadata`               | 10             | All identity fields (author, creator, producer, dates) are missing or empty                  |
| Creator mismatch   | `creator_mismatch`          | 20             | Creator field differs across document revisions                                              |
| Producer mismatch  | `producer_mismatch`         | 15             | Producer field differs across document revisions                                             |
| Creator ≠ Producer | `creator_producer_mismatch` | 15             | Document-level Creator differs from Producer (indicates post-processing by a different tool) |
| Date mismatch      | `date_mismatch`             | 15             | Modification date differs from creation date                                                 |
| Multiple revisions | `multiple_revisions`        | 10             | More than one revision group detected                                                        |
| Time gap           | `time_gap`                  | 15             | Creation timestamps differ across revisions                                                  |

**Total default weight**: 115. The score is always normalized to a 0–1 range.

## Configuration

All defaults live in [`metadata_config.toml`](metadata_config.toml). Edit this file to adjust weights or the suspicious tools deny list.

### Weights

```toml
[weights]
suspicious_tool = 15
no_metadata = 10
creator_mismatch = 20
producer_mismatch = 15
creator_producer_mismatch = 15
date_mismatch = 15
multiple_revisions = 10
time_gap = 15
```

Set any weight to `0` to disable that feature. Increase a weight to make that signal count more heavily.

### Suspicious Tools Deny List

```toml
[suspicious_tools]
list = [
    "photoshop", "gimp", "paint.net", "affinity photo",
    "acrobat pro", "foxit", "nitro pro",
    "4-heights", "pdf-tools",
    # ... full list in metadata_config.toml
]
```

Matching is case-insensitive substring — `"foxit"` matches `"Foxit PhantomPDF 10.1"`. Add or remove entries as needed.

### Runtime Override

Pass a custom `AnalysisConfig` to override defaults without editing the TOML file:

```python
from metadata_analysis import analyze_pdf_metadata
from metadata_analysis.config import AnalysisConfig

config = AnalysisConfig(
    weights={
        "suspicious_tool": 25,     # increase this signal
        "no_metadata": 10,
        "creator_mismatch": 20,
        "producer_mismatch": 15,
        "creator_producer_mismatch": 15,
        "date_mismatch": 15,
        "multiple_revisions": 10,
        "time_gap": 15,
    },
    suspicious_tools=["photoshop", "gimp", "custom-tool"],
)

result = analyze_pdf_metadata("document.pdf", config=config)
```

## Output Schema

```json
{
  "score": 0.39,
  "metadata_fields": {
    "author": "Sayantan Das",
    "creator": "Microsoft® PowerPoint® 2019",
    "producer": "4-Heights™ PDF Library 3.4.0.6904",
    "creation_date": "2026-03-08 09:56:09+05:30",
    "mod_date": "2026-03-11 10:39:26+00:00",
    "revisions": [
      {
        "revision_number": 1,
        "author": "Sayantan Das",
        "creator": "Microsoft® PowerPoint® 2019",
        "producer": "Microsoft® PowerPoint® 2019",
        "creation_date": "2026-03-08 09:56:09 UTC+05:30",
        "mod_date": "2026-03-08 09:56:09 UTC+05:30"
      }
    ]
  },
  "reasoning": "Creator/Producer tool 'Microsoft® PowerPoint® 2019' matches suspicious software list. Creator ('Microsoft® PowerPoint® 2019') differs from Producer ('4-Heights™ PDF Library 3.4.0.6904'). Document modification date (2026-03-11 10:39:26+00:00) differs from creation date (2026-03-08 09:56:09+05:30)"
}
```

| Field             | Type              | Description                                                                 |
| ----------------- | ----------------- | --------------------------------------------------------------------------- |
| `score`           | `float` (0.0–1.0) | Weighted fraud likelihood. 0 = no indicators, 1 = all indicators triggered. |
| `metadata_fields` | `MetadataFields`  | Extracted document metadata and revision history.                           |
| `reasoning`       | `string`          | Human-readable explanation of which features fired.                         |

## Module Structure

```
src/metadata_analysis/
├── __init__.py            # Public API: analyze_pdf_metadata()
├── config.py              # AnalysisConfig dataclass, loads TOML defaults
├── metadata_config.toml   # Default weights and suspicious tools deny list
├── models.py              # Pydantic response models
├── extractor.py           # Metadata extraction (pymupdf + pypdf)
├── revisions.py           # Binary revision chain parsing
├── scorer.py              # Weighted fraud scoring
├── example.py             # Usage example
└── README.md              # This file
```

## Usage

```python
from metadata_analysis import analyze_pdf_metadata

result = analyze_pdf_metadata("path/to/document.pdf")
print(result.score)            # 0.0 – 1.0
print(result.reasoning)        # human-readable explanation
print(result.model_dump())     # full JSON-serializable dict
```

See [`example.py`](example.py) for a complete working sample.

## Testing

Unit tests live in `tests/` at the project root. All external dependencies (pymupdf, pypdf, file I/O) are mocked.

### Run Tests

```bash
python -m pytest tests/ -v
```

### Run Tests with Coverage

```bash
python -m pytest tests/ -v --cov=metadata_analysis --cov-report=term-missing
```

> Requires `pytest-cov` (`pip install pytest-cov`).

### Current Coverage

| Name                                 | Stmts   | Miss   | Cover   | Missing         |
| ------------------------------------ | ------- | ------ | ------- | --------------- |
| `src/metadata_analysis/__init__.py`  | 19      | 0      | 100%    | <br />          |
| `src/metadata_analysis/config.py`    | 12      | 0      | 100%    | <br />          |
| `src/metadata_analysis/example.py`   | 12      | 12     | 0%      | 3-24            |
| `src/metadata_analysis/extractor.py` | 33      | 0      | 100%    | <br />          |
| `src/metadata_analysis/models.py`    | 19      | 0      | 100%    | <br />          |
| `src/metadata_analysis/revisions.py` | 81      | 4      | 95%     | 46, 72, 75, 118 |
| `src/metadata_analysis/scorer.py`    | 74      | 3      | 96%     | 29-31           |
| **TOTAL**                            | **250** | **19** | **92%** | <br />          |

