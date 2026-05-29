# Spacing Fraud Detection — Process Overview

## What This Does

Detects whether a document image has been digitally altered by analysing **spacing anomalies** — uneven gaps between words, letters, lines, or sections that wouldn't exist in a legitimately typeset document.

---

## Step-by-Step Pipeline

### Step 1 — Load Images

We collect all `.png` / `.jpg` images from a target folder (e.g. `Final images/Font/`).

### Step 2 — Send Each Image to GPT-4.1

Each image is base64-encoded and sent to **Azure OpenAI GPT-4.1** with a detailed forensic system prompt. The prompt tells the model to act as a document examiner and look for **9 specific spacing signals**.

### Step 3 — LLM Returns Structured Signals

The model returns a JSON object with 9 signals. For **each signal** it provides:

| Field | What it means |
|-------|---------------|
| `severity` | Integer 0-10. How bad the anomaly is. |
| `evidence` | One-line description of what was found. |
| `locations` | Which parts of the document are affected (e.g. "top header"). |
| `position_details` | Exact positions — *which words*, *which line*, and what the expected vs. observed spacing looks like. |
| `reasoning` | Why the model assigned that severity — the forensic logic behind the judgement. |

### Step 4 — Calculate Fraud Score

The 9 signal severities are combined into a single **fraud score** (0–1).

### Step 5 — Save & Visualise

Results are saved as a JSON file and visualised in the notebook with tables and charts.

---

## The 9 Spacing Signals

| # | Signal | What it checks |
|---|--------|---------------|
| 1 | `header_word_spacing_irregular` | Uneven gaps between words in headers/titles. |
| 2 | `header_letter_spacing_irregular` | Abnormal tracking/kerning within header words. |
| 3 | `header_baseline_misaligned` | Characters on the same header line not sitting on a common baseline. |
| 4 | `body_word_spacing_irregular` | Word gaps in body text varying within the same line or paragraph. |
| 5 | `body_line_spacing_inconsistent` | Vertical distance between text lines varies within a paragraph. |
| 6 | `body_paragraph_spacing_inconsistent` | Gaps between paragraphs are unequal across the document. |
| 7 | `section_gap_inconsistent` | Spacing between major sections (header→body, between fields) is uneven. |
| 8 | `character_spacing_anomaly` | Individual characters spaced oddly, suggesting per-character editing. |
| 9 | `overall_spacing_suspicion` | The model's holistic gut-feel on spacing fraud likelihood. |

---

## How the Fraud Score Is Calculated

### Signal Weights

Each signal has a **weight** that reflects how important it is. Weights sum to 1.0:

| Signal | Weight | Why |
|--------|--------|-----|
| header_word_spacing_irregular | 0.20 | Headers are structured — anomalies are very suspicious. |
| header_letter_spacing_irregular | 0.15 | Kerning issues in headers strongly suggest editing. |
| header_baseline_misaligned | 0.10 | Baseline shifts indicate character-level pasting. |
| body_word_spacing_irregular | 0.12 | Body text word gaps are tightly controlled in real documents. |
| body_line_spacing_inconsistent | 0.10 | Line spacing is usually perfectly uniform. |
| body_paragraph_spacing_inconsistent | 0.08 | Less suspicious alone, but contributes in combination. |
| section_gap_inconsistent | 0.08 | Structural gaps can vary by design, weighted lower. |
| character_spacing_anomaly | 0.07 | Subtle but telling, weighted lower. |
| overall_spacing_suspicion | 0.10 | The model's overall impression adds context. |

### Amplification (Non-Linear Scoring)

We use **aggressive, non-linear amplification** so that even a small anomaly gets a meaningful score.

The formula for each signal:

```
amplified = (severity / 10) ^ 0.5
contribution = weight × amplified
```

The exponent `0.5` means we take the **square root**. This dramatically boosts low severities:

| LLM Severity | Linear (old) | Amplified (new) | Effect |
|-------------|-------------|-----------------|--------|
| 0 | 0.00 | 0.00 | No anomaly → no score |
| 1 | 0.10 | 0.316 | Minor anomaly → **3× boost** |
| 2 | 0.20 | 0.447 | Small issue → **2.2× boost** |
| 3 | 0.30 | 0.548 | Moderate → **1.8× boost** |
| 5 | 0.50 | 0.707 | Clear issue → **1.4× boost** |
| 7 | 0.70 | 0.837 | Significant → **1.2× boost** |
| 10 | 1.00 | 1.000 | Maximum → no change |

**Key principle**: Any detected spacing anomaly (severity ≥ 1) is treated as potentially fraudulent. The amplification ensures even small oddities produce a noticeable fraud score, because in legitimate documents, spacing should be near-perfect.

### Final Score

```
fraud_score = sum of all (weight × amplified) across 9 signals
```

The result is a value from 0.0 (perfectly clean) to 1.0 (every signal at maximum severity).

### Interpreting the Score

| Score Range | Meaning |
|-------------|----------|
| 0.00–0.05 | No meaningful spacing anomalies. Document looks clean. |
| 0.05–0.25 | Minor anomalies detected. Worth a second look. |
| 0.25–0.50 | Multiple anomalies found. Suspicious — likely some form of editing. |
| 0.50–0.75 | Significant spacing issues across the document. Strong fraud indicator. |
| 0.75–1.00 | Extreme anomalies. Almost certainly digitally altered. |

---

## File Structure

```
experiments/spacing_detection/
├── config.yml        # LLM settings, signal weights, amplification exponent
├── config.py         # Loads YAML → Pydantic AppConfig
├── models.py         # All typed data models (signals, scores, results)
├── prompts.py        # System + user prompts for GPT-4.1
├── signals.py        # Sends image to Azure OpenAI, parses response
├── scorer.py         # Calculates fraud score from signals
├── detector.py       # Orchestrator: image → signals → score → result
├── utils.py          # Helpers: base64 encoding, JSON parsing, saving
├── process.md        # This file
├── results/          # Saved JSON output
│   └── spacing_analysis_results.json
└── notebooks/
    └── spacing_detection_test.ipynb   # Interactive test notebook
```
