---
title: Font Analysis CLI
description: PDF font scoring CLI for fraud-oriented document analysis. Extracts font metadata, classifies document regions, and scores anomalies.
ms.date: 2026-03-11
ms.topic: overview
---
## Purpose

A Python CLI tool that accepts a PDF file, extracts font-related evidence, classifies
document regions into roles (headers, tables, paragraphs, footers, captions, form fields),
and returns a score with supporting reasoning.

* Text-based pages are extracted locally using `pdfplumber` with per-character font metadata

* Image-based pages are processed through Azure Document Intelligence with the `styleFont` addon

* Region-role classification assigns every text region a category before scoring

* The CLI fails closed when Azure DI is unavailable for image-based pages

## Quick Start

Create the virtual environment and install the package:

```bash
uv venv .venv
uv sync --extra dev
source .venv/bin/activate
```

Configure Azure Document Intelligence credentials:

```bash
cp .env.sample .env
# Edit .env with your endpoint and API key
source .env
```

Run the CLI:

```bash
uv run python -m font_analysis score <pdf-path>
```

## CLI Usage

```bash
# Show help
uv run python -m font_analysis --help

# Score a PDF (auto-detects text vs image pages)
uv run python -m font_analysis score "Final images/Font/Payslip 2_font mismatch_spelling mistake.pdf"

# Force text-only extraction (skip Azure DI)
uv run python -m font_analysis score "document.pdf" --page-mode text-based

# Force image-based extraction (requires Azure DI credentials)
uv run python -m font_analysis score "document.pdf" --page-mode image-based

# Override scoring thresholds per run
uv run python -m font_analysis score "document.pdf" --size-delta-pt 1.0 --color-delta-e2000 5.0

# Generate an annotated debug PDF with bounding boxes and font labels
uv run python -m font_analysis score "document.pdf" --debug-pdf /tmp/debug-output.pdf
```

## Configuration

All settings can be provided via environment variables or a `.env` file. See `.env.sample`
for the full list. Key variables:

| Variable                                 | Description            | Default           |
| ---------------------------------------- | ---------------------- | ----------------- |
| `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT`   | Azure DI endpoint URL  | —                 |
| `AZURE_DOCUMENT_INTELLIGENCE_API_KEY`    | Azure DI API key       | —                 |
| `FONT_ANALYSIS_AZURE_MODEL_ID`           | Azure DI model         | `prebuilt-layout` |
| `FONT_ANALYSIS_AZURE_FONT_ADDON_ENABLED` | Enable styleFont addon | `true`            |
| `FONT_ANALYSIS_AZURE_TIMEOUT_SECONDS`    | Request timeout        | `30`              |
| `FONT_ANALYSIS_AZURE_MAX_RETRIES`        | Retry count            | `1`               |

Scoring thresholds also accept environment overrides. See `.env.sample` for defaults.

## Extractor Decision

* **Native-text pages**: `pdfplumber` (MIT) — per-character bounding boxes, font name, size,
  color, and bold/italic inference from font name strings

* **Image-based pages**: Azure Document Intelligence with `styleFont` addon — font family,
  style, weight, color, plus layout roles (tables, headings, key-value pairs)

PyMuPDF was not selected because AGPL-3.0 acceptability remains unresolved.

## Azure Document Intelligence Contract

Image-based and mixed-content page analysis is fail-closed:

* Missing Azure credentials cause a non-zero CLI exit with structured JSON error output

* Service failures terminate the run instead of returning a partial score

* Default timeout is 30 seconds with 1 retry

## Architecture

```
PDF Input
├─ Page-type detection (pdfplumber: chars present → text, else → image)
├─ Text-based pages → pdfplumber extraction → per-char font metadata
├─ Image-based pages → Azure DI + styleFont → word-level font metadata
├─ Region-role classification (header, table, paragraph, footer, caption, form, list)
└─ Scoring pipeline → line-level, category-aware, page risk, document score
```

### Scoring Pipeline

The scoring engine operates in four layers:

1. **Line-level consistency** — Each line is analyzed for style, size, color, and kerning
   uniformity using length-weighted mode comparison, MAD-based outlier detection, and
   CIEDE2000 perceptual color distance. A composite local score blends the four analyzer
   scores with configurable weights (style 0.35, size 0.25, color 0.25, kerning 0.15).

2. **Category-relative baselines** — Lines are grouped by region role (header, paragraph,
   table, footer, caption, form field) and compared against the dominant style/size/color
   of their category peers. This prevents short headers or table values from being scored
   against ordinary paragraph text.

3. **Sparse-category fallback** — When a category has fewer than 5 sibling lines or
   30 tokens, the category baseline weight is reduced. Categories with fewer than 2 lines
   or 12 tokens rely entirely on local consistency. Table cells are never compared against
   paragraph baselines.

4. **Page risk and document score** — Page risk combines anomaly density, maximum severity,
   and spatial clustering (4x4 grid chi-squared). The document score blends the highest
   page risk (weight 0.6) with the mean page risk (weight 0.4).

### Scoring Thresholds

| Threshold               | Default | Env Override                         | CLI Override             |
| ----------------------- | ------- | ------------------------------------ | ------------------------ |
| Style similarity        | 0.85    | `FONT_ANALYSIS_STYLE_SIMILARITY_MIN` | `--style-similarity-min` |
| Size delta (pt)         | 0.5     | `FONT_ANALYSIS_SIZE_DELTA_PT`        | `--size-delta-pt`        |
| Color delta (CIEDE2000) | 2.3     | `FONT_ANALYSIS_COLOR_DELTA_E2000`    | `--color-delta-e2000`    |
| Kerning z-score         | 2.5     | `FONT_ANALYSIS_KERNING_ZSCORE`       | `--kerning-zscore`       |

Thresholds use built-in defaults with per-run overrides only in v1. Threshold values are
not persisted across runs.

### Risk Levels

| Score Range | Risk Level |
| ----------- | ---------- |
| 0.00 – 0.20 | Low        |
| 0.20 – 0.50 | Medium     |
| 0.50 – 0.75 | High       |
| 0.75 – 1.00 | Critical   |

### Output Schema

The CLI returns a JSON object:

```json
{
  "score": 0.38,
  "risk_level": "low",
  "reasoning": [
    "Style: 3 of 6 lines show family or weight deviations (page 1)",
    "Document score 0.38 (60% max-risk + 40% mean-risk blend)"
  ],
  "page_contributions": [
    {
      "page_number": 1,
      "risk_score": 0.38,
      "anomalous_lines": 3,
      "total_lines": 6,
      "findings": ["Font family mismatch: Courier vs dominant Helvetica"]
    }
  ],
  "findings": [...],
  "extraction": {
    "native_text_extractor": "pdfplumber",
    "raster_failure_policy": "fail_closed",
    "page_mode_hint": "auto"
  }
}
```

### Unsupported Cases

* **Cross-page consistency** — Lines are compared within their page only. Cross-page
  font consistency analysis is deferred to follow-on work.

* **Multi-language text** — Non-Latin scripts may produce unreliable font-name comparisons.
  Language-aware filtering is planned for a future iteration.

* **Handwritten content** — Handwritten regions are not filtered before scoring. Handwriting
  detection is deferred.

* **Kerning on Azure DI pages** — Azure DI does not expose character-level spacing detail.
  Kerning analysis is marked "not evaluated" for image-based pages.

### Package Layout

```
src/font_analysis/
├─ cli.py              # CLI parsing, JSON output, score command
├─ config.py           # Runtime config, thresholds, Azure DI settings
├─ debug_pdf.py        # Annotated debug PDF renderer (dev-only, requires pymupdf)
├─ models.py           # Domain models: pages, regions, words, findings
├─ pipeline.py         # Extraction orchestration, page routing, scoring entry
├─ scoring.py          # Font anomaly scoring with category-aware comparison
├─ layout.py           # Region-role classification and grouping
└─ extractors/
   ├─ text_pdf.py      # pdfplumber native-text extraction
   └─ azure_di.py      # Azure DI image-based extraction
```

## Debug PDF

The `--debug-pdf <path>` flag generates an annotated copy of the input PDF for visual
debugging. The original file is never modified — a copy is created and all overlays are
drawn on it.

The output includes:

* **Region bounding boxes** — color-coded by role (header, paragraph, table, footer)

* **Word bounding boxes** — light gray by default; highlighted yellow/orange/red for
  words flagged by the scoring engine (by severity)

* **Font labels** — small annotations beside each line showing font name, size, and style

* **Page banners** — score, page type, and finding count at the top of each page

* **Summary page** — appended final page with overall score, risk level, reasoning, and
  top findings

```bash
uv run python -m font_analysis score "document.pdf" --debug-pdf /tmp/debug.pdf
```

> **Note:** Requires `pymupdf` (AGPL-3.0), included as a dev-only dependency. The import
> is lazy — `pymupdf` is only loaded when `--debug-pdf` is used. Normal CLI operation does
> not require it.

## Testing

Run the full test suite (no live Azure calls required):

```bash
uv run pytest tests/ -v
```

Tests cover native-text extraction, Azure DI adapter (mocked), region-role classification,
scoring engine, and CLI end-to-end contracts. The fixture `tests/fixtures/sample-text.pdf`
provides a deterministic multi-font PDF for extraction and scoring validation.

## Current Status

* **Phase 1** — Complete: package scaffold, CLI contract, fail-closed policy

* **Phase 2** — Complete: extraction adapters, region-role classification, pipeline orchestration

* **Phase 3** — Complete: scoring analyzers, category-aware comparison, reasoning, CLI output

* **Phase 4** — Complete: tests, fixtures, documentation

* **Phase 5** — Not started: full validation

