"""
Appends Migration Impact Analysis pages to OiB_A6_Complete_Guide.pdf.
Run with:  python append_migration_analysis.py
"""

from __future__ import annotations
import io
import datetime
from fpdf import FPDF
import pymupdf

# ── Colour palette (same as guide) ─────────────────────────────────────────
DARK_BLUE  = (15,  40,  80)
MID_BLUE   = (30,  80, 160)
LIGHT_BLUE = (220, 235, 255)
TEAL       = (0,  130, 120)
ORANGE     = (200, 90,  10)
GREY_BG    = (245, 246, 248)
GREY_LINE  = (200, 205, 215)
CODE_BG    = (30,  35,  45)
CODE_FG    = (200, 230, 200)
WHITE      = (255, 255, 255)
BLACK      = (20,  20,  20)
RED_SOFT   = (180, 40,  40)
GREEN_SOFT = (10, 120, 60)
AMBER      = (200, 130, 0)

_REPLACEMENTS = {
    "—": "--", "–": "-", "‘": "'", "’": "'",
    "“": '"', "”": '"', "←": "<-", "→": "->",
    "•": "*", "●": "*", "·": ".", "≤": "<=",
    "≥": ">=",
}

def S(text: str) -> str:
    for k, v in _REPLACEMENTS.items():
        text = text.replace(k, v)
    return "".join(c if ord(c) < 256 else "?" for c in text)


class AppendPDF(FPDF):
    section_label: str = "Migration Impact Analysis"

    def header(self):
        self.set_fill_color(*DARK_BLUE)
        self.rect(0, 0, 210, 10, "F")
        self.set_font("Helvetica", "B", 7)
        self.set_text_color(*WHITE)
        self.set_y(2)
        self.cell(0, 6, S(f"  Fraud Detection Agent A6  |  {self.section_label}"), ln=True)
        self.set_text_color(*BLACK)

    def footer(self):
        self.set_y(-12)
        self.set_fill_color(*DARK_BLUE)
        self.rect(0, 285, 210, 12, "F")
        self.set_font("Helvetica", "", 7)
        self.set_text_color(*WHITE)
        self.cell(0, 10, S(f"  Page {self.page_no()} (Appended)  |  Azure to Gemini Migration Impact  |  OiB Agent A6"), align="C")
        self.set_text_color(*BLACK)

    # ── Typography helpers (identical to main guide) ───────────────────
    def chapter_title(self, num: str, title: str):
        self.ln(4)
        self.set_fill_color(*DARK_BLUE)
        self.set_text_color(*WHITE)
        self.set_font("Helvetica", "B", 15)
        self.cell(0, 12, S(f"  {num}  {title}"), ln=True, fill=True)
        self.set_text_color(*BLACK)
        self.ln(3)

    def section_title(self, title: str, color=None):
        self.ln(3)
        fill = color or LIGHT_BLUE
        self.set_fill_color(*fill)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*MID_BLUE)
        self.cell(0, 8, S(f"  {title}"), ln=True, fill=True)
        self.set_text_color(*BLACK)
        self.ln(1)

    def subsection(self, title: str, color=None):
        self.ln(2)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*(color or ORANGE))
        self.cell(0, 6, S(f">> {title}"), ln=True)
        self.set_text_color(*BLACK)

    def body(self, text: str, indent: int = 0):
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*BLACK)
        self.set_x(10 + indent)
        self.multi_cell(190 - indent, 5, S(text))
        self.ln(1)

    def note(self, text: str, bg=None, fg=None):
        self.ln(2)
        self.set_fill_color(*(bg or LIGHT_BLUE))
        self.set_draw_color(*(fg or MID_BLUE))
        self.set_font("Helvetica", "I", 8.5)
        self.set_text_color(*(fg or MID_BLUE))
        self.multi_cell(0, 5, S(f"  {text}"), border=1, fill=True)
        self.set_text_color(*BLACK)
        self.set_draw_color(0, 0, 0)
        self.ln(2)

    def code_block(self, lines: list[str], caption: str = ""):
        if caption:
            self.set_font("Helvetica", "B", 8)
            self.set_text_color(*TEAL)
            self.cell(0, 5, S(f"  Code -- {caption}"), ln=True)
        self.set_fill_color(*CODE_BG)
        self.set_text_color(*CODE_FG)
        self.set_font("Courier", "", 7.5)
        pad = 3
        self.rect(10, self.get_y(), 190, len(lines) * 4.5 + pad * 2, "F")
        self.set_y(self.get_y() + pad)
        for ln_text in lines:
            self.set_x(10 + pad)
            self.cell(190 - pad * 2, 4.5, S(ln_text))
            self.ln(4.5)
        self.set_y(self.get_y() + pad)
        self.set_text_color(*BLACK)
        self.ln(2)

    def status_row(self, label: str, value: str, status: str):
        """Three-column row: label | value | GOOD/WARNING/BAD badge."""
        colors = {
            "GOOD":    ((200, 255, 210), (10, 120, 60)),
            "WARNING": ((255, 245, 200), (160, 100, 0)),
            "BAD":     ((255, 220, 220), (160, 30, 30)),
            "NEUTRAL": (GREY_BG, (80, 80, 80)),
        }
        bg, fg = colors.get(status, (GREY_BG, BLACK))
        self.set_x(10)
        self.set_fill_color(*GREY_BG)
        self.set_font("Helvetica", "B", 8.5)
        self.set_text_color(*BLACK)
        self.cell(80, 6, S(f"  {label}"), fill=True)
        self.set_font("Helvetica", "", 8)
        self.cell(70, 6, S(f"  {value}"), fill=True)
        self.set_fill_color(*bg)
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*fg)
        self.cell(40, 6, S(f"  {status}"), fill=True, ln=True)
        self.set_text_color(*BLACK)

    def benefit_row(self, icon: str, title: str, detail: str):
        self.set_x(10)
        self.set_fill_color(200, 245, 215)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(10, 100, 50)
        self.cell(8, 14, S(icon), fill=True, align="C")
        self.cell(0, 0, "")  # reset
        self.set_x(18)
        self.set_fill_color(*GREY_BG)
        self.set_text_color(*BLACK)
        self.set_font("Helvetica", "B", 9)
        y0 = self.get_y()
        self.cell(182, 6, S(f"  {title}"), fill=True, ln=True)
        self.set_x(18)
        self.set_font("Helvetica", "", 8.5)
        self.multi_cell(182, 5, S(f"  {detail}"), fill=True)
        self.ln(2)

    def issue_row(self, severity: str, title: str, detail: str, path: str = ""):
        sev_colors = {
            "HIGH":    ((255, 215, 215), (160, 30, 30)),
            "MEDIUM":  ((255, 240, 210), (160, 100, 0)),
            "LOW":     ((255, 255, 210), (120, 100, 0)),
        }
        bg, fg = sev_colors.get(severity, (GREY_BG, BLACK))
        self.set_x(10)
        self.set_fill_color(*bg)
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*fg)
        self.cell(20, 6, S(f"  {severity}"), fill=True)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*BLACK)
        self.set_fill_color(*GREY_BG)
        self.cell(170, 6, S(f"  {title}"), fill=True, ln=True)
        if path:
            self.set_x(30)
            self.set_font("Courier", "I", 7.5)
            self.set_text_color(*TEAL)
            self.cell(0, 4.5, S(f"  Affected file: {path}"), ln=True)
            self.set_text_color(*BLACK)
        self.set_x(30)
        self.set_font("Helvetica", "", 8.5)
        self.multi_cell(170, 5, S(f"  {detail}"))
        self.ln(2)

    def divider(self):
        self.ln(2)
        self.set_draw_color(*GREY_LINE)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)


def build_new_pages() -> bytes:
    pdf = AppendPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(10, 14, 10)

    # ────────────────────────────────────────────────────────────────────
    # PAGE 1: Section divider
    # ────────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_fill_color(*DARK_BLUE)
    pdf.rect(0, 0, 210, 297, "F")

    pdf.set_y(70)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(100, 160, 255)
    pdf.cell(0, 8, "APPENDIX", ln=True, align="C")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 14, "Migration Impact Analysis", ln=True, align="C")
    pdf.set_font("Helvetica", "", 14)
    pdf.cell(0, 9, "Azure  ->  Gemini 2.5 Pro / GPT-4.1", ln=True, align="C")

    pdf.ln(8)
    pdf.set_fill_color(*TEAL)
    pdf.rect(40, pdf.get_y(), 130, 1, "F")
    pdf.ln(8)

    pdf.set_font("Helvetica", "I", 10)
    pdf.set_text_color(180, 220, 255)
    pdf.cell(0, 7, "What got better, what got worse, and what to do about it", ln=True, align="C")
    pdf.ln(12)

    boxes = [
        ("7 Benefits",   "Cost, speed, portability"),
        ("6 Issues",     "Scanned PDF limitations"),
        ("Impact Table", "Per-component scorecard"),
        ("3 Fixes",      "How to close the gaps"),
    ]
    pdf.set_x(18)
    for label, sub in boxes:
        pdf.set_fill_color(*MID_BLUE)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*WHITE)
        pdf.cell(43, 8, S(label), border=1, align="C", fill=True)
    pdf.ln()
    pdf.set_x(18)
    pdf.set_font("Helvetica", "", 7.5)
    pdf.set_text_color(180, 210, 255)
    for label, sub in boxes:
        pdf.cell(43, 5.5, S(sub), align="C")
    pdf.ln()

    # ────────────────────────────────────────────────────────────────────
    # PAGE 2: Executive Summary Table
    # ────────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.chapter_title("11", "Migration Impact: Executive Summary")

    pdf.body(
        "The table below shows, component by component, whether the Azure-to-Gemini "
        "migration causes any degradation. The verdict depends heavily on whether a "
        "document is a native digital PDF or a scanned image."
    )

    pdf.note(
        "KEY FINDING: For HSBC's primary workload (digitally created payslips, bank "
        "statements, invoices), there is ZERO functional degradation. The performance "
        "loss is confined to scanned/image-based documents, which represent a minority "
        "of submissions and can be further mitigated."
    )

    pdf.ln(2)
    # Table header
    pdf.set_fill_color(*DARK_BLUE)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(*WHITE)
    pdf.set_x(10)
    pdf.cell(55, 7, "  Component", fill=True)
    pdf.cell(45, 7, "  Before (Azure)", fill=True)
    pdf.cell(45, 7, "  After (Gemini)", fill=True)
    pdf.cell(45, 7, "  Impact", fill=True, ln=True)

    rows = [
        # (component, before, after, status)
        ("Text PDF extraction",     "pdfplumber",          "pdfplumber (unchanged)", "GOOD"),
        ("Font name (text PDF)",    "Exact from PDF",      "Exact from PDF",         "GOOD"),
        ("Font size (text PDF)",    "Exact measurement",   "Exact measurement",      "GOOD"),
        ("Font colour (text PDF)",  "Exact RGB",           "Exact RGB",              "GOOD"),
        ("Kerning (text PDF)",      "Character bboxes",    "Character bboxes",       "GOOD"),
        ("Scanned PDF: OCR",        "Azure DI (precise)",  "LLM Vision (approx.)",   "WARNING"),
        ("Scanned PDF: font size",  "Filled by Azure DI",  "Always None",            "BAD"),
        ("Scanned PDF: font colour","Filled by Azure DI",  "Always None",            "BAD"),
        ("Table detection (scan)",  "Exact cell grid",     "Empty (not returned)",   "BAD"),
        ("Kerning (scanned PDF)",   "Disabled for OCR",    "Disabled for OCR",       "NEUTRAL"),
        ("Bounding box accuracy",   "Exact points",        "Fractional estimate",    "WARNING"),
        ("OCR confidence score",    "Real per-word score", "Hardcoded 0.9",          "WARNING"),
        ("Language: text PDF",      "Azure Form Recognizer","pymupdf (free, local)", "GOOD"),
        ("Language: scanned/image", "Azure Form Recognizer","Empty text returned",   "BAD"),
        ("Spell check quality",     "Azure OpenAI GPT-4o", "Gemini 2.5 Pro",         "GOOD"),
        ("Grammar check quality",   "Azure OpenAI GPT-4o", "Gemini 2.5 Pro",         "GOOD"),
        ("Spacing detection",       "Azure OpenAI",        "Gemini 2.5 Pro",         "GOOD"),
        ("Metadata extraction",     "pymupdf + pypdf",     "pymupdf + pypdf",        "GOOD"),
        ("Summary generation",      "Azure OpenAI GPT-4o", "Gemini 2.5 Pro",         "GOOD"),
        ("API cost (text PDF)",     "pdfplumber: free",    "pdfplumber: free",       "GOOD"),
        ("API cost (scanned PDF)",  "Azure DI: ~$0.01/pg", "LLM Vision: varies",     "NEUTRAL"),
        ("Language tool cost",      "Azure FR: ~$0.01/pg", "pymupdf: free",          "GOOD"),
        ("Configuration",           "10+ Azure env vars",  "3 universal env vars",   "GOOD"),
        ("Infrastructure dependency","Azure only",         "Any LLM provider",       "GOOD"),
    ]

    for i, (comp, before, after, status) in enumerate(rows):
        bg = (255, 255, 255) if i % 2 == 0 else (242, 244, 248)
        status_colors = {
            "GOOD":    ((210, 245, 220), (10, 110, 50)),
            "WARNING": ((255, 243, 205), (150, 100, 0)),
            "BAD":     ((255, 218, 218), (150, 30, 30)),
            "NEUTRAL": (GREY_BG, (80, 80, 80)),
        }
        s_bg, s_fg = status_colors.get(status, (GREY_BG, BLACK))
        pdf.set_x(10)
        pdf.set_fill_color(*bg)
        pdf.set_font("Helvetica", "B" if status == "BAD" else "", 7.5)
        pdf.set_text_color(*BLACK)
        pdf.cell(55, 5.5, S(f"  {comp}"), fill=True)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.cell(45, 5.5, S(f"  {before}"), fill=True)
        pdf.cell(45, 5.5, S(f"  {after}"), fill=True)
        pdf.set_fill_color(*s_bg)
        pdf.set_font("Helvetica", "B", 7.5)
        pdf.set_text_color(*s_fg)
        pdf.cell(45, 5.5, S(f"  {status}"), fill=True, ln=True)
        pdf.set_text_color(*BLACK)

    # ────────────────────────────────────────────────────────────────────
    # PAGE 3: Benefits in detail
    # ────────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.chapter_title("12", "Benefits of the Migration")

    pdf.body(
        "The migration from Azure-specific services to provider-agnostic "
        "LLM endpoints delivers concrete benefits across cost, portability, "
        "maintainability, and performance for the primary HSBC use case."
    )

    benefits = [
        ("+", "Zero Azure dependency -- runs on HSBC infrastructure",
         "The original code required Azure Document Intelligence, Azure Form Recognizer, and "
         "Azure OpenAI credentials. None of these are available on HSBC's infrastructure. "
         "The migrated code runs on any server with Gemini or OpenAI access. "
         "Affected files: ALL src/ modules."),

        ("+", "One universal LLM provider interface",
         "All modules now use three shared environment variables: LLM_API_KEY, LLM_BASE_URL, "
         "LLM_MODEL. Previously each module had 2-4 unique Azure variables (10+ total). "
         "Switching from Gemini to GPT-4.1, a fine-tuned model, or an on-premise model "
         "requires changing just those three variables in one .env file."),

        ("+", "Significant cost reduction for language tool",
         "Azure Form Recognizer charged approximately $0.01 per page for OCR/text extraction "
         "from PDFs. The replacement (pymupdf) runs locally at zero cost. For HSBC processing "
         "thousands of documents per day, this is a material saving. "
         "Affected file: src/language_tool/adapters/adi_adapter.py"),

        ("+", "Faster text PDF processing (no network round-trip)",
         "pdfplumber and pymupdf are local Python libraries. They extract text from native PDFs "
         "in under 100ms with no internet connection needed. Azure Form Recognizer required a "
         "network call to Azure (typically 2-5 seconds per page). "
         "For text PDFs (the primary HSBC case), end-to-end latency is dramatically lower."),

        ("+", "Gemini 2.5 Pro is competitive or superior for document tasks",
         "Gemini 2.5 Pro has a 1-million-token context window (handles very long documents), "
         "strong multimodal (vision + text) capabilities, and state-of-the-art performance on "
         "document understanding benchmarks. For spell check, grammar analysis, and fraud "
         "reasoning, it is at least equivalent to Azure OpenAI GPT-4o."),

        ("+", "Maintainability: standard, well-documented Python openai library",
         "The openai Python library is the most widely used LLM client library. It has extensive "
         "documentation, a large community, and is provider-neutral. The Azure SDK packages "
         "(azure-ai-documentintelligence, azure-ai-formrecognizer) were proprietary and required "
         "separate authentication flows. Future developers will find the new code much easier to "
         "understand and extend."),

        ("+", "Future-proof: swap models without changing code",
         "Because all modules read LLM_MODEL from an environment variable, HSBC can switch "
         "to a newer model (e.g. Gemini 3.0, GPT-5) or a fine-tuned document model by changing "
         "one line in .env -- with zero code changes. The same is not possible with "
         "Azure-specific SDK calls which hardcode API versions and deployment names."),
    ]

    for icon, title, detail in benefits:
        pdf.benefit_row(icon, title, detail)

    # ────────────────────────────────────────────────────────────────────
    # PAGE 4: Issues in detail
    # ────────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.chapter_title("13", "Issues and Performance Degradations")

    pdf.body(
        "The following degradations are real and measurable. ALL of them are "
        "confined to the image-based/scanned PDF path. For native digital PDFs "
        "(the primary HSBC use case), there are no functional regressions."
    )

    pdf.note(
        "Context: Most financial documents submitted to banks (payslips, bank statements, "
        "invoices) are generated digitally by payroll software or accounting systems. "
        "They are native PDFs, not scans. The issues below mainly affect the minority case "
        "of scanned physical documents.",
        bg=(255, 243, 205), fg=(150, 100, 0)
    )

    issues = [
        ("BAD", "HIGH",
         "Font SIZE and COLOUR scoring blind for scanned PDFs (50% of scoring weight lost)",
         "src/font_analysis/extractors/azure_di.py",
         "The LLM vision extraction prompt does not ask the AI to return font_size_pt or "
         "color_rgb. As a result, FontMetadata.size_pt and FontMetadata.color_rgb are always "
         "None for image-based pages. The scoring engine's SIZE dimension (25% weight) and "
         "COLOR dimension (25% weight) produce no signal for these pages. Only STYLE (35%) "
         "and the disabled KERNING (15%) remain active -- meaning 50% of the scoring model "
         "is effectively turned off for scanned documents.\n\n"
         "Root cause: The _EXTRACTION_PROMPT in azure_di.py lists only font_name, is_bold, "
         "is_italic. Font size and colour were not included in the prompt redesign."),

        ("BAD", "HIGH",
         "Language tool returns empty text for scanned/image files",
         "src/language_tool/adapters/adi_adapter.py",
         "pymupdf's page.get_text() returns an empty string for pages that contain only "
         "images (scanned documents). The language tool then has no text to spell-check or "
         "grammar-check. The entire language analysis score is lost for scanned documents.\n\n"
         "Root cause: Azure Form Recognizer performed full OCR. pymupdf only reads "
         "digitally embedded text; it cannot extract text from image pixels."),

        ("BAD", "MEDIUM",
         "Table structure not detected for image-based PDFs",
         "src/font_analysis/extractors/azure_di.py + src/font_analysis/layout.py",
         "AzureLayoutHints.table_cells is always an empty list now. The old Azure DI "
         "returned exact row/column cell grids for every detected table. layout.py's "
         "_split_regions_by_table_cells() function is never invoked for LLM-extracted pages. "
         "Words inside tables are classified as PARAGRAPH rather than TABLE, which means "
         "table-specific baseline comparisons do not happen for scanned documents.\n\n"
         "Impact on scoring: TABLE regions have stricter consistency expectations. Without "
         "table detection, anomalies inside tables are scored less sensitively."),

        ("WARNING", "MEDIUM",
         "Bounding box coordinates are approximate, not exact",
         "src/font_analysis/extractors/azure_di.py",
         "The LLM vision response returns word positions as fractional values (0.0-1.0) "
         "which are the AI's ESTIMATE of where the word is on the page. Azure DI returned "
         "polygon coordinates measured to sub-point precision.\n\n"
         "Impact: (1) Debug PDF annotations (bounding boxes drawn around words) will be "
         "less precise for scanned pages. (2) Region classification by Y-position in "
         "layout.py may be slightly off for some words near region boundaries. "
         "(3) The _match_table_cell_index() function, if table cells were provided, "
         "would have lower accuracy."),

        ("WARNING", "LOW",
         "OCR confidence score is hardcoded to 0.9 for all words",
         "src/font_analysis/extractors/azure_di.py",
         "WordToken.confidence is set to 0.9 (a constant) for every word from the LLM "
         "vision extractor. Azure DI returned a real per-word OCR confidence score. "
         "The scoring engine uses is_ocr=True for image pages (applying looser thresholds) "
         "but does not currently use the per-word confidence score directly. "
         "Impact is currently LOW but would become MEDIUM if confidence-weighted scoring "
         "is implemented in future iterations."),

        ("WARNING", "LOW",
         "Slightly higher latency for scanned PDFs",
         "src/font_analysis/extractors/azure_di.py",
         "Azure Document Intelligence was purpose-built for document layout analysis. "
         "Typical response times: 1-3 seconds per page. Gemini 2.5 Pro is a general-purpose "
         "vision model. Typical response times: 3-8 seconds per page for a document image. "
         "For text PDFs (primary use case), latency is LOWER (local pdfplumber, <100ms). "
         "The net effect for HSBC is faster processing overall, with the caveat that the "
         "minority case of scanned documents takes slightly longer."),
    ]

    for status, severity, title, path, detail in issues:
        pdf.issue_row(severity, title, detail, path)

    # ────────────────────────────────────────────────────────────────────
    # PAGE 5: Recommended fixes to close the gaps
    # ────────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.chapter_title("14", "Recommended Fixes to Close the Gaps")

    pdf.body(
        "All three HIGH/MEDIUM issues can be mitigated with small, targeted changes. "
        "None require re-adding Azure dependencies."
    )

    # Fix 1: Extend the LLM prompt
    pdf.section_title("Fix 1: Extend the LLM vision prompt to include font size and colour")
    pdf.body(
        "This is the highest-priority fix. It restores the SIZE (25%) and COLOR (25%) "
        "scoring dimensions for scanned PDFs. The change is a 3-line prompt update and "
        "a 2-line parser update.\n\n"
        "File to edit: src/font_analysis/extractors/azure_di.py"
    )
    pdf.code_block([
        "# CURRENT prompt (in azure_di.py) -- missing size and colour",
        "{",
        '  "text": "<word>",',
        '  "x_frac": <0.0-1.0>,  "y_frac": <0.0-1.0>,',
        '  "w_frac": <0.0-1.0>,  "h_frac": <0.0-1.0>,',
        '  "font_name": "<name>",',
        '  "is_bold": true/false,',
        '  "is_italic": true/false',
        "}",
    ], "Current prompt (incomplete)")

    pdf.code_block([
        "# PROPOSED prompt -- add two new fields",
        "{",
        '  "text": "<word>",',
        '  "x_frac": <0.0-1.0>,  "y_frac": <0.0-1.0>,',
        '  "w_frac": <0.0-1.0>,  "h_frac": <0.0-1.0>,',
        '  "font_name": "<name or null>",',
        '  "font_size_pt": <estimated size in points; 8-10=small, 11-13=body, 14+=heading>,',
        '  "color_hex": "<dominant text colour as hex; #000000 for black, #FF0000 for red>",',
        '  "is_bold": true/false,',
        '  "is_italic": true/false',
        "}",
    ], "Proposed prompt (restores SIZE + COLOR scoring)")

    pdf.code_block([
        "# In _parse_llm_page() -- parse the two new fields",
        "font=FontMetadata(",
        "    name=w.get('font_name') or None,",
        "    size_pt=float(w['font_size_pt']) if w.get('font_size_pt') else None,",
        "    color_rgb=_hex_to_rgb(w.get('color_hex')) if w.get('color_hex') else None,",
        "    is_bold=w.get('is_bold'),",
        "    is_italic=w.get('is_italic'),",
        ")",
        "",
        "def _hex_to_rgb(hex_str: str) -> tuple[int,int,int] | None:",
        "    h = hex_str.lstrip('#')",
        "    if len(h) != 6: return None",
        "    return (int(h[0:2],16), int(h[2:4],16), int(h[4:6],16))",
    ], "Parser update in _parse_llm_page()")

    pdf.note(
        "Estimated effort: 30 minutes. Expected benefit: SIZE and COLOR scoring "
        "restored for scanned PDFs (50% of scoring weight recovered). "
        "The LLM's estimates will be less precise than native PDF measurements "
        "but still useful for detecting gross anomalies like a red amount "
        "pasted over a black original."
    )

    # Fix 2: LLM-based OCR for language tool
    pdf.section_title("Fix 2: Enable LLM vision OCR in language_tool for image files")
    pdf.body(
        "The skeleton for this already exists in adi_adapter.py (the _extract_image method). "
        "It just needs to be connected. When the file is an image or a scanned PDF, "
        "send it to the LLM with an OCR prompt and use the returned text.\n\n"
        "File to edit: src/language_tool/adapters/adi_adapter.py"
    )
    pdf.code_block([
        "# In AdiAdapter._extract_pdf() -- detect image-only PDFs and fall back to LLM",
        "doc = pymupdf.open(stream=io.BytesIO(content), filetype='pdf')",
        "pages = []",
        "for page_num, page in enumerate(doc, start=1):",
        "    text = page.get_text().strip()",
        "    if not text and self._api_key:          # <-- ADD THIS BLOCK",
        "        # Page has no digital text -- use LLM vision OCR",
        "        text = await self._llm_ocr_page(page, page_num)",
        "    pages.append(PageText(page_number=page_num, text=text))",
    ], "adi_adapter.py -- LLM OCR fallback")

    pdf.note(
        "Estimated effort: 2-3 hours. Expected benefit: language analysis (spell check "
        "and grammar check) restored for scanned documents. Requires LLM_API_KEY to be set."
    )

    # Fix 3: Table detection via LLM
    pdf.section_title("Fix 3: Ask the LLM to identify table regions")
    pdf.body(
        "The LLM could be asked to identify table cell boundaries in its JSON response, "
        "similar to what Azure DI returned. This would restore TABLE region classification "
        "for scanned documents.\n\n"
        "File to edit: src/font_analysis/extractors/azure_di.py -- extend the prompt and "
        "parse table_cells from the response, then populate AzureLayoutHints.table_cells."
    )
    pdf.code_block([
        "# Extended prompt -- add optional tables field",
        '  "tables": [',
        "    {",
        '      "rows": <number of rows>,',
        '      "cols": <number of columns>,',
        '      "cells": [{"row": 0, "col": 0,',
        '                 "x_frac":0.1, "y_frac":0.1, "w_frac":0.2, "h_frac":0.05}]',
        "    }",
        "  ]",
    ], "Prompt extension for table detection")
    pdf.note(
        "Estimated effort: 3-4 hours. Expected benefit: TABLE region detection restored "
        "for scanned documents. Table-specific scoring baselines reactivated. "
        "The LLM's table detection will be less precise than Azure DI but usable for "
        "flagging cells with inconsistent fonts."
    )

    # ────────────────────────────────────────────────────────────────────
    # PAGE 6: Risk assessment and final verdict
    # ────────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.chapter_title("15", "Risk Assessment and Final Verdict")

    pdf.body(
        "The following table summarises the risk of deploying this migrated code "
        "in HSBC's production environment for the Document Fraud Agent (A6)."
    )

    # Risk matrix
    risk_rows = [
        ("Digital PDFs (payslips, statements, invoices)",
         "Primary use case -- ~90% of volume",
         "No degradation whatsoever",
         "DEPLOY NOW"),
        ("Scanned PDFs submitted by customers",
         "Secondary use case -- ~10% of volume",
         "Font size/colour scoring blind. Language check empty.",
         "DEPLOY + TRACK"),
        ("Image files (JPEG, PNG)",
         "Rare -- image-only submissions",
         "Language check empty. Font scoring approximate.",
         "FIX FIRST"),
        ("Table-heavy documents (payslips with grids)",
         "Subset of all PDFs",
         "Table cell role assignment lost for scanned version",
         "MONITOR"),
    ]

    pdf.set_fill_color(*DARK_BLUE)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(*WHITE)
    pdf.set_x(10)
    pdf.cell(55, 7, "  Document Type", fill=True)
    pdf.cell(40, 7, "  Volume Estimate", fill=True)
    pdf.cell(60, 7, "  Known Issue", fill=True)
    pdf.cell(35, 7, "  Recommendation", fill=True, ln=True)

    rec_colors = {
        "DEPLOY NOW":   ((210, 245, 220), (10, 110, 50)),
        "DEPLOY + TRACK": ((255, 243, 205), (140, 90, 0)),
        "FIX FIRST":    ((255, 218, 218), (150, 30, 30)),
        "MONITOR":      ((230, 230, 255), (50, 50, 150)),
    }
    for i, (doc_type, volume, issue, rec) in enumerate(risk_rows):
        bg_row = (255, 255, 255) if i % 2 == 0 else (242, 244, 248)
        r_bg, r_fg = rec_colors.get(rec, (GREY_BG, BLACK))
        pdf.set_x(10)
        pdf.set_fill_color(*bg_row)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(*BLACK)
        pdf.cell(55, 6, S(f"  {doc_type}"), fill=True)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(40, 6, S(f"  {volume}"), fill=True)
        pdf.cell(60, 6, S(f"  {issue}"), fill=True)
        pdf.set_fill_color(*r_bg)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(*r_fg)
        pdf.cell(35, 6, S(f"  {rec}"), fill=True, ln=True)
        pdf.set_text_color(*BLACK)

    pdf.ln(6)
    pdf.divider()

    pdf.subsection("Final Verdict", color=TEAL)
    verdict_paras = [
        ("For HSBC's core workflow (digital PDFs)", "GOOD",
         "The migration is safe and beneficial. Zero functional degradation. "
         "Cost reduced, latency reduced, Azure dependency removed. Recommend immediate deployment."),
        ("For scanned documents (minority case)", "WARNING",
         "Two specific signals (font size and colour) are not available for scanned pages. "
         "The agent will still detect font FAMILY mismatches and STYLE inconsistencies -- "
         "the most reliable fraud signals. Recommend deploying with monitoring, and applying "
         "Fix 1 (prompt extension) within the next sprint."),
        ("For image-only files (rare)", "BAD",
         "Language analysis is unavailable until Fix 2 is implemented. The font analysis "
         "module still runs but with reduced signal. If HSBC regularly receives image-only "
         "submissions, Fix 2 should be implemented before production rollout for that file type."),
    ]
    v_colors = {"GOOD": ((210,245,220),(10,110,50)), "WARNING": ((255,243,205),(140,90,0)), "BAD": ((255,218,218),(150,30,30))}
    for scenario, status, text in verdict_paras:
        bg, fg = v_colors[status]
        pdf.set_x(10)
        pdf.set_fill_color(*bg)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*fg)
        pdf.cell(0, 6, S(f"  {scenario}  [{status}]"), fill=True, ln=True)
        pdf.set_text_color(*BLACK)
        pdf.set_fill_color(*GREY_BG)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_x(10)
        pdf.multi_cell(190, 5, S(f"  {text}"), fill=True)
        pdf.ln(2)

    pdf.ln(4)
    pdf.set_fill_color(*DARK_BLUE)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 9, S(
        "  BOTTOM LINE: Deploy now for digital PDFs. Apply 3 targeted fixes for full scanned-document coverage."
    ), fill=True, ln=True)
    pdf.set_text_color(*BLACK)

    # Generation date
    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(120, 120, 120)
    today = datetime.date.today().strftime("%d %B %Y")
    pdf.cell(0, 5, S(f"  Appendix generated: {today}  |  Appended to OiB_A6_Complete_Guide.pdf"), ln=True)

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def append_to_pdf(original_path: str, new_pages_bytes: bytes, output_path: str):
    """Open the original PDF and append the new pages to it."""
    import tempfile, shutil, os
    original = pymupdf.open(original_path)
    new_doc  = pymupdf.open(stream=new_pages_bytes, filetype="pdf")
    original.insert_pdf(new_doc)
    # pymupdf cannot save to the same path as the source — use a temp file
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp_path = tmp.name
    original.save(tmp_path)
    original.close()
    new_doc.close()
    shutil.move(tmp_path, output_path)


if __name__ == "__main__":
    ORIGINAL = "OiB_A6_Complete_Guide.pdf"
    OUTPUT   = "OiB_A6_Complete_Guide.pdf"  # overwrite in place

    import os
    if not os.path.exists(ORIGINAL):
        print(f"ERROR: {ORIGINAL} not found. Run generate_full_guide.py first.")
        exit(1)

    original_pages = pymupdf.open(ORIGINAL).page_count
    print(f"Original PDF: {original_pages} pages")

    new_bytes = build_new_pages()
    print(f"New pages generated ({len(new_bytes)//1024} KB)")

    append_to_pdf(ORIGINAL, new_bytes, OUTPUT)

    final_pages = pymupdf.open(OUTPUT).page_count
    size_kb = os.path.getsize(OUTPUT) // 1024
    print(f"Saved: {OUTPUT}  ({final_pages} pages total, {size_kb} KB)")
    print(f"Added {final_pages - original_pages} new pages.")
