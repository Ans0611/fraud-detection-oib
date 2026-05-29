title: Font Analysis CLI
description: OCR-aware font fraud analysis notes for the PDF scoring CLI package and its runtime contracts.
ms.date: 2026-03-11
ms.topic: overview
------------------

## Purpose

This repository now contains an OCR-aware Python package scaffold for PDF font fraud
analysis. The current branch implements a practical MVP focused on:

* Packaging and module entry points

* Request, response, and normalized domain contracts

* Text-layer extraction with `pdfplumber`

* Image and mixed-page OCR enrichment with Azure Document Intelligence `styleFont`

* Rule-based font anomaly scoring plus Azure OpenAI summarization

## Extractor Decision

Phase 1 records the non-AGPL-safe extractor choice for native-text pages:

* Native-text extraction path: `pdfplumber`

* Raster and image-based extraction path: Azure Document Intelligence

PyMuPDF was not selected for the bootstrap because AGPL acceptability remains unresolved.
The implementation therefore avoids locking the package to an unresolved licensing decision.

## Runtime Contract

Image-based and mixed-content page analysis is fail-closed in v1:

* Missing Azure endpoint or API key causes a non-zero CLI exit with structured JSON error output

* Authentication failures, request timeouts, and service-side processing failures are reserved as fail-closed categories and must terminate the run instead of returning a partial score

* Raster-page processing errors must terminate the run instead of returning a partial score

* Default timeout is 30 seconds

* Default retry count is 1 additional attempt after the initial request

The current branch performs:

* Text-based page extraction with `pdfplumber`

* OCR word/style enrichment for image-based pages with Azure Document Intelligence

* Word and sentence-level checks for font family, style, weight, italic, size, color, and kerning where metadata supports them

- Design the solution as a **reusable fraud detection component** applicable to insurance underwriting and other document-heavy workflows.

- Demonstrate **Hyper Velocity Engineering (HVE)** practices through rapid prototyping within a 3-day hackathon.

### 2.3 Hackathon Constraints

* Scope limited to **fraud signal identification**, not automated fraud decisions.

* Focus on detection, explanation, and scoring—not workflow orchestration or persistence.

***

## 3. In-Scope Requirements

### 3.1 Functional Scope

The solution shall detect fraud signals across **three anomaly categories**:

* Metadata

* Textual

* Visual

#### A. Metadata-Based Fraud Detection

* Source mismatch and device/application inconsistencies

* Missing or deleted metadata

* Editing software detection (e.g., Photoshop, Word)

* Timestamp anomalies (creation vs modification)

* File size or document characteristic anomalies

#### B. Textual Anomaly Detection

* Spelling errors

* Grammatical anomalies

* Cross-page or cross-document value inconsistencies

* Invalid dates or page numbering

#### C. Visual & Layout Anomaly Detection

* Font, color, and style mismatches

* Word- and sentence-level layout inconsistencies

* Layout drift or spacing anomalies

* Cropped or inconsistent document edges

### 3.2 Reconciliation Requirements

* Cross-page and cross-document reconciliation

* Highlight repeated-field mismatches (names, identifiers, totals)

***

## 4. Out-of-Scope / Discussion-Only Areas

* Logo detection

* Annotation analysis

* Overlay detection

* Advanced image forgery detection

***

## 5. User Journey & Demo Flow

### 5.1 Target User

* Underwriter / Risk Analyst

### 5.2 Demo Flow

1. Document upload
2. AI-driven fraud signal detection
3. Evidence-backed signal presentation
4. Confidence score and severity assignment
5. Human review and decision

***

## 6. Risk Scoring & Explainability

* Each fraud signal must include:

  * Category (Metadata / Textual / Visual)

  * Explanation

  * Confidence score

  * Severity level (Low / Medium / High)

Explainability is mandatory to enable trust and adoption.

***

## 7. Hackathon Delivery Plan

### Day 1 – Foundations

* Document ingestion and parsing

* Detect 2–3 fraud signals

* JSON-based signal output

### Day 2 – Signal Expansion

* Additional anomaly detection

* Visualize detected signals

* Define confidence scoring logic

### Day 3 – Risk & Demo

* Severity and confidence scoring

* Explainability

* End-to-end demo

***

## 8. Success Criteria

* Clear identification and explanation of fraud signals

* Usable confidence scoring for underwriters

* Demonstrated reusability beyond the hackathon

***

## 9. Assumptions & Dependencies

* Availability of sample fraudulent and non-fraudulent documents

* Explicit definition of metadata-to-signal mapping

* Explainability prioritized over model sophistication

***

## 10. Developer Guide

### Architecture Overview

```Mermaid
flowchart TB
    User([fa:fa-user User]) -->|Upload document| UI[fa:fa-desktop Web UI]
    UI -->|POST /detect| API[fa:fa-server Fraud Detection API]

    API --> Metadata
    API --> Language
    API --> Font
    API --> SpaceDetection
    API --> Recon

    subgraph Azure AI Services
        DocIntel[fa:fa-file-alt Azure Document<br/>Intelligence OCR]
        LLM[fa:fa-brain Azure OpenAI<br/>GPT-5.2]
    end

    subgraph Parallel Analysis
        direction LR
        Metadata[fa:fa-file-alt Metadata<br/>Analysis]
        Language[fa:fa-language Language<br/>Analysis]
        Font[fa:fa-font Font & Layout<br/>Analysis]
        SpaceDetection[fa:fa-space Spacing Detection]
        Recon[fa:fa-calculator Reconciliation]
    end




    Metadata --> MetaScore[fa:fa-star Metadata Score]
    Language --> LangScore[fa:fa-star Language Score]
    Font --> FontScore[fa:fa-star Font Score]
    SpaceDetection --> SpacingScore[fa:fa-star Spacing Detection Score]
    Recon -->|Payslip| PayslipRecon[Payslip Reconciler]
    Recon -->|Credit Card| CreditCardRecon[Credit Card Reconciler]
    PayslipRecon --> ReconScore[fa:fa-star Recon Score]
    CreditCardRecon --> ReconScore

    MetaScore --> Response[fa:fa-reply API Response<br/>scores · findings · report]
    LangScore --> Response
    FontScore --> Response
    SpacingScore --> Response
    ReconScore --> Response

    Response --> UI
```


### HLD

```mermaid
graph LR
    subgraph UI["ui/ — React + Vite"]
        A[Browser] -->|Upload PDF| B[React App :5173]
    end

    subgraph Backend["backend/ — FastAPI"]
        B -->|POST /fraud_document_analysis| C[FastAPI :8000]
    end

    subgraph Modules["src/ — Analysis Modules"]
        C --> D[font_analysis]
        C --> E[metadata_analysis]
        C --> F[language_tool]
        C --> G[spacing_detection]
        C --> H[fraud_detection_recon]
    end

    subgraph Azure["Azure Services"]
        D & F & G -->|OCR / Layout| I[Azure Document Intelligence]
        D & F & G & H -->|LLM| J[Azure OpenAI]
    end
```
### Modules (`src/`)

| Module                      | Purpose                                                                | Key Config                                                                                                                                                                                                                                   |
| --------------------------- | ---------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **font\_analysis**          | Font anomaly scoring via pdfplumber + Azure Document Intelligence OCR. | `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT`, `AZURE_DOCUMENT_INTELLIGENCE_API_KEY`, `FONT_ANALYSIS_AZURE_MODEL_ID`, thresholds in `config.py` (`ThresholdConfig`, `AzureDocumentIntelligenceConfig`).                                             |
| **metadata\_analysis**      | Detects suspicious tools, timestamp anomalies, and missing metadata.   | Weights and suspicious-tool deny list in `metadata_config.toml`, loaded by `config.py` → `AnalysisConfig`.                                                                                                                                   |
| **language\_tool**          | Spelling, grammar, and cross-field consistency checks.                 | `LANGUAGE_TOOL_ADI_ENDPOINT`, `LANGUAGE_TOOL_ADI_KEY`, `LANGUAGE_TOOL_FOUNDRY_ENDPOINT`, `LANGUAGE_TOOL_FOUNDRY_KEY`, `LANGUAGE_TOOL_FOUNDRY_MODEL`, `LANGUAGE_TOOL_SPELL_CHECK_MODE`. Pydantic model in `config.py` → `LanguageToolConfig`. |
| **spacing\_detection**      | Layout drift and spacing anomaly detection.                            | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT_NAME`, scoring thresholds in `config.yml`, loaded by `config.py` → `AppConfig`.                                                                                    |
| **fraud\_detection\_recon** | Cross-field reconciliation for payslips and credit card statements.    | `AZURE_AI_FOUNDRY_API_KEY`, Azure OpenAI base URL and model in `config.py`.                                                                                                                                                                  |

### Backend (`backend/`)

A single FastAPI application that exposes one endpoint:

* **`POST /fraud_document_analysis`** — accepts a PDF upload (`file`) and a module name (`module`) as form data, routes to the matching `src/` module, and returns the analysis result as JSON (or multipart for font analysis with a debug PDF).

### UI (`ui/`)

A React 19 + Vite + Tailwind CSS 4 front-end. Upload a document, pick analysis modules, and view results in a split-panel layout (PDF preview on the left, module detail on the right).

***

### Getting Started

#### Prerequisites

* Python 3.12+

* Node.js 20+ and pnpm

* Azure Document Intelligence and Azure OpenAI credentials

#### 1. Backend

```bash
cd backend

# Create a .env file with the required secrets
cat > .env << 'EOF'
AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=<your-adi-endpoint>
AZURE_DOCUMENT_INTELLIGENCE_API_KEY=<your-adi-key>
FONT_ANALYSIS_AZURE_MODEL_ID=prebuilt-layout
FONT_ANALYSIS_AZURE_FONT_ADDON_ENABLED=true

LANGUAGE_TOOL_ADI_ENDPOINT=<your-adi-endpoint>
LANGUAGE_TOOL_ADI_KEY=<your-adi-key>
LANGUAGE_TOOL_FOUNDRY_ENDPOINT=<your-foundry-endpoint>
LANGUAGE_TOOL_FOUNDRY_KEY=<your-foundry-key>
LANGUAGE_TOOL_FOUNDRY_MODEL=gpt-4.1
LANGUAGE_TOOL_SPELL_CHECK_MODE=auto

AZURE_OPENAI_ENDPOINT=<your-openai-endpoint>
AZURE_OPENAI_API_KEY=<your-openai-key>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_API_VERSION=2025-04-01-preview

AZURE_AI_FOUNDRY_API_KEY=<your-foundry-key>
EOF

# Install dependencies and start the server
uv sync --all-extras
uvicorn backend.app:app --reload --port 8000
```

#### 2. UI

```bash
cd ui
pnpm install
pnpm dev          # starts Vite dev server on http://localhost:5173
```

#### 3. Run Tests

```bash
# From the project root
python -m pytest tests/ -v
```

