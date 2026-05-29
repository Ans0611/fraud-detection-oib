# User Stories — Font & Layout Analysis

## Epic: PDF Ingestion & Text Extraction

### US-008: PDF Upload and Per-Page Processing

**As a** fraud analyst
**I want to** upload a PDF document and have each page processed independently
**So that** I can detect fraud indicators on a per-page basis

**Acceptance Criteria:**

- System accepts PDF files (single and multi-page)
- Each page is extracted and queued as an independent processing unit
- System detects whether each page is text-based or image-based
- Processing status is tracked per page
- Metadata (page number, page dimensions, detected type) is recorded for each page

**Priority:** High
**Estimation:** 5 points

---

### US-009: Image Extraction from Image-Based PDF Pages

**As a** fraud analyst
**I want to** extract images from PDF pages that are image-based (scanned or photo-embedded)
**So that** the content can be passed to OCR for text and layout extraction

**Acceptance Criteria:**

- System identifies pages that are image-only or contain embedded images without a text layer
- Images are extracted at original resolution without quality loss
- Extracted images are stored with reference to source page number
- System handles mixed PDFs (some pages text-based, some image-based)
- Extraction failures are logged with page reference

**Priority:** High
**Estimation:** 5 points

---

### US-010: OCR Processing for Image-Based Pages

**As a** fraud analyst
**I want to** run OCR on extracted images to produce structured text with positional metadata
**So that** downstream font and layout analysis can operate on image-based pages

**Acceptance Criteria:**

- OCR engine (local model or LLM-based service) extracts text from images
- Output includes per-character bounding box coordinates (x, y, width, height)
- Output includes per-word and per-line groupings with positions
- Detected font attributes (style, size, color if available) are captured where the OCR engine supports it
- Confidence score is provided per word
- System falls back to an alternative model if primary OCR confidence is below a configurable threshold
- OCR results are stored in a structured format (e.g., JSON) linked to the source page

**Priority:** High
**Estimation:** 13 points

---

### US-011: Text and Metadata Extraction from Text-Based PDF Pages

**As a** fraud analyst
**I want to** extract text along with font metadata and character positions from text-based PDF pages
**So that** the extracted data can be used for word-level and character-level fraud analysis

**Acceptance Criteria:**

- System extracts all text content preserving reading order
- Per-character metadata is extracted: font name, font size, font color (RGB), character position (x, y), and bounding box
- Per-word groupings are derived from character data
- Per-sentence groupings are derived through text parsing
- Extraction handles embedded fonts and font subsets
- Output is stored in a structured format (e.g., JSON) consistent with OCR output schema

**Priority:** High
**Estimation:** 8 points

---

## Epic: Font Analysis

### US-012: Word-Level Font Style Anomaly Detection

**As a** fraud analyst
**I want to** detect words that use a different font style (family, weight, italic) compared to their surrounding context
**So that** I can identify text that may have been inserted or altered

**Acceptance Criteria:**

- System parses extracted text into individual words with their font style attributes (font family, bold, italic, regular)
- Each word's font style is compared against the dominant font style of its containing sentence
- Words with a differing font style are flagged as anomalies
- Detection operates per page, not across the whole document
- Results include: flagged word, its font style, expected font style, sentence context, and page number
- Anomaly severity is scored (e.g., different family vs. different weight)

**Priority:** High
**Estimation:** 8 points

---

### US-013: Word-Level Font Size Anomaly Detection

**As a** fraud analyst
**I want to** detect words that use a different font size compared to their surrounding context
**So that** I can identify size inconsistencies that suggest tampering

**Acceptance Criteria:**

- System compares each word's font size against the dominant font size of its containing sentence
- A configurable tolerance threshold (e.g., ±0.5pt) determines what constitutes a mismatch
- Words exceeding the tolerance are flagged as anomalies
- Detection operates per page at word level and sentence level
- Results include: flagged word, its font size, expected font size, deviation magnitude, sentence context, and page number
- Intentional formatting (headings, titles) can be excluded via configurable rules

**Priority:** High
**Estimation:** 8 points

---

### US-014: Word-Level Kerning Variance Detection

**As a** fraud analyst
**I want to** detect words with abnormal kerning (inter-character spacing) compared to surrounding text
**So that** I can identify text that may have been digitally inserted or manipulated

**Acceptance Criteria:**

- System calculates inter-character spacing for each word using character bounding box positions
- Average kerning per word is compared against the dominant kerning pattern of the containing sentence
- Words with kerning deviation beyond a configurable threshold are flagged
- Detection differentiates between natural kerning variation and anomalous spacing
- Results include: flagged word, measured kerning values, expected kerning range, sentence context, and page number
- System handles proportional and monospaced fonts appropriately

**Priority:** High
**Estimation:** 13 points

---

### US-015: Word-Level Font Color Anomaly Detection

**As a** fraud analyst
**I want to** detect words that use a different font color compared to their surrounding context
**So that** I can identify color inconsistencies that suggest content was added or altered

**Acceptance Criteria:**

- System extracts font color (RGB values) per word from text metadata or OCR output
- Each word's color is compared against the dominant color of its containing sentence
- A configurable color distance threshold (e.g., Euclidean distance in RGB space) determines what constitutes a mismatch
- Words exceeding the threshold are flagged as anomalies
- Detection operates per page at word level and sentence level
- Results include: flagged word, its color value, expected color value, color distance, sentence context, and page number

**Priority:** High
**Estimation:** 8 points

---

### US-016: Sentence-Level Font Consistency Analysis

**As a** fraud analyst
**I want to** analyze font consistency across all words within each sentence
**So that** I can get a sentence-level summary of font anomalies for efficient review

**Acceptance Criteria:**

- System groups words into sentences using text parsing (punctuation, line breaks)
- For each sentence, a consistency score is computed across font style, font size, kerning, and font color
- Sentences with consistency scores below a configurable threshold are flagged
- Flagged sentences include a breakdown of which font attributes are inconsistent and which words are anomalous
- Results are aggregated per page with sentence-level summaries
- Output links to the underlying word-level detection results (US-012 through US-015)

**Priority:** High
**Estimation:** 8 points

---

### US-017: Per-Page Font Anomaly Report

**As a** fraud analyst
**I want to** view a consolidated font anomaly report for each page
**So that** I can quickly assess which pages have the highest risk of tampering

**Acceptance Criteria:**

- Report aggregates all word-level and sentence-level font anomalies per page
- Each page displays: total anomaly count, anomaly breakdown by type (style, size, kerning, color), and an overall risk score
- Anomalous regions are mapped to visual coordinates on the page for overlay display
- Report supports sorting and filtering by anomaly type and severity
- Pages with zero anomalies are marked as clean

**Priority:** Medium
**Estimation:** 8 points

---

## Epic: Layout & Alignment Analysis

### US-018: Character-Level Position Extraction and Baseline Mapping

**As a** fraud analyst
**I want to** have precise character-level positions extracted and baseline geometry computed
**So that** layout drift and alignment anomalies can be detected at the finest granularity

**Acceptance Criteria:**

- System extracts bounding box (x, y, width, height) for each character from text extraction or OCR output
- Text baselines are computed per line by fitting character bottom positions
- Character midpoints and spacing intervals are calculated and stored
- Position data is normalized against page dimensions to handle varying DPI and page sizes
- Output is stored in a structured format linked to the source page

**Priority:** High
**Estimation:** 8 points

---

### US-019: Layout Drift Detection

**As a** fraud analyst
**I want to** detect layout drifts where characters or words deviate from expected baseline alignment
**So that** I can identify regions where text may have been pasted or repositioned

**Acceptance Criteria:**

- System computes each character's vertical deviation from its computed text baseline
- Characters with deviation exceeding a configurable threshold are flagged
- Horizontal drift is detected by comparing character x-positions against expected uniform spacing progression
- Flagged regions include: character(s), measured position, expected position, drift magnitude and direction
- Detection distinguishes between intentional formatting (subscript, superscript) and anomalous drift
- Results are reported per line and per page

**Priority:** High
**Estimation:** 13 points

---

### US-020: Extra Spacing and Gap Anomaly Detection

**As a** fraud analyst
**I want to** detect abnormal spacing between characters, words, and lines
**So that** I can identify areas where content may have been inserted, deleted, or shifted

**Acceptance Criteria:**

- System calculates inter-character spacing within each word using bounding box positions
- System calculates inter-word spacing within each line
- System calculates inter-line spacing (leading) across the page
- Spacing values outside a configurable standard-deviation threshold from the line/page median are flagged
- Flagged gaps include: location, measured spacing, expected spacing, and deviation magnitude
- System handles justified text by accounting for variable word spacing
- Results are reported at character level, word level, and line level

**Priority:** High
**Estimation:** 13 points

---

### US-021: Format Anomaly Detection at Character Level

**As a** fraud analyst
**I want to** detect format anomalies such as misaligned columns, inconsistent indentation, and irregular character scaling
**So that** I can identify structural tampering that is not captured by font or spacing checks alone

**Acceptance Criteria:**

- System detects column misalignment by comparing character x-positions across lines in tabular or columnar regions
- Indentation anomalies are flagged when line-start x-positions deviate from the established pattern
- Character scaling anomalies are detected by comparing character width-to-height ratios against expected values for the detected font
- Rotation or skew anomalies are detected by analyzing character bounding box angles relative to the baseline
- Results include: anomaly type, location (page, line, character), measured value, expected value, and severity
- Detection is performed per page using character-level position data from US-018

**Priority:** Medium
**Estimation:** 13 points
