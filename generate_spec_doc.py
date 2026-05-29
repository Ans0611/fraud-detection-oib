"""Generate the Functional Specification Document for OiB A6 migration."""

from fpdf import FPDF
from fpdf.enums import XPos, YPos
import datetime

# ** Colour palette ************************************************************
RED_BEFORE   = (220, 53, 69)    # Bootstrap danger  - "before" cells
GREEN_AFTER  = (25, 135, 84)    # Bootstrap success - "after"  cells
BLUE_HEADER  = (13, 110, 253)   # Bootstrap primary - section headers
LIGHT_BLUE   = (207, 226, 255)  # Light row tint
LIGHT_RED    = (255, 220, 220)  # Before row tint
LIGHT_GREEN  = (212, 237, 218)  # After  row tint
YELLOW_WHY   = (255, 243, 205)  # Why row tint
DARK_GREY    = (52, 58, 64)
MID_GREY     = (108, 117, 125)
WHITE        = (255, 255, 255)
LIGHT_GREY   = (248, 249, 250)
TABLE_BORDER = (173, 181, 189)


class SpecDoc(FPDF):
    DOC_TITLE = "Originations in a Box (OiB)"
    DOC_SUBTITLE = "Document Fraud Agent (A6) -- Functional Specification"
    DOC_VERSION = "v1.0"
    DOC_DATE = datetime.date.today().strftime("%d %B %Y")

    def header(self):
        if self.page_no() == 1:
            return
        self.set_fill_color(*BLUE_HEADER)
        self.rect(0, 0, 210, 12, "F")
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*WHITE)
        self.set_y(3)
        self.cell(0, 6, f"  {self.DOC_TITLE} -- {self.DOC_SUBTITLE}", align="L",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(*DARK_GREY)
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*MID_GREY)
        self.set_draw_color(*TABLE_BORDER)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(1)
        self.cell(0, 6,
                  f"HSBC OiB -- Confidential   |   {self.DOC_DATE}   |   Page {self.page_no()}",
                  align="C")

    # ** helpers ***************************************************************
    def h1(self, text: str):
        self.ln(4)
        self.set_fill_color(*BLUE_HEADER)
        self.set_text_color(*WHITE)
        self.set_font("Helvetica", "B", 13)
        self.cell(0, 9, f"  {text}", fill=True,
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(*DARK_GREY)
        self.ln(3)

    def h2(self, text: str):
        self.ln(3)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*BLUE_HEADER)
        self.cell(0, 7, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*BLUE_HEADER)
        self.line(self.l_margin, self.get_y(), 200, self.get_y())
        self.set_draw_color(*TABLE_BORDER)
        self.set_text_color(*DARK_GREY)
        self.ln(2)

    def body(self, text: str, indent: float = 0):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(*DARK_GREY)
        x = self.l_margin + indent
        self.set_x(x)
        self.multi_cell(0, 5.5, text)
        self.ln(1)

    def bullet(self, text: str, indent: float = 6):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(*DARK_GREY)
        self.set_x(self.l_margin + indent)
        self.cell(4, 5.5, "*")
        self.multi_cell(0, 5.5, text)

    def kv(self, key: str, value: str):
        self.set_font("Helvetica", "B", 9.5)
        self.set_text_color(*DARK_GREY)
        self.cell(40, 5.5, key)
        self.set_font("Helvetica", "", 9.5)
        self.multi_cell(0, 5.5, value)

    def table_header(self, cols: list[tuple[str, float]]):
        self.set_fill_color(*DARK_GREY)
        self.set_text_color(*WHITE)
        self.set_font("Helvetica", "B", 9)
        self.set_draw_color(*TABLE_BORDER)
        for label, w in cols:
            self.cell(w, 7, f"  {label}", border=1, fill=True)
        self.ln()
        self.set_text_color(*DARK_GREY)

    def table_row(self, cells: list[tuple[str, float]], fill_color=None, bold=False):
        if fill_color:
            self.set_fill_color(*fill_color)
        self.set_font("Helvetica", "B" if bold else "", 9)
        self.set_draw_color(*TABLE_BORDER)
        x_start = self.get_x()
        y_start = self.get_y()
        max_h = 6
        # measure height
        for text, w in cells:
            lines = self._count_lines(text, w - 4)
            h = max(6, lines * 5)
            max_h = max(max_h, h)
        for i, (text, w) in enumerate(cells):
            self.set_xy(x_start + sum(c[1] for c in cells[:i]), y_start)
            self.multi_cell(w, max_h, f"  {text}", border=1,
                            fill=bool(fill_color), max_line_height=5)
        self.set_xy(x_start, y_start + max_h)
        self.set_fill_color(*WHITE)

    def _count_lines(self, text: str, width: float) -> int:
        if not text:
            return 1
        self.set_font("Helvetica", "", 9)
        chars_per_line = max(1, int(width / 1.9))
        lines = 0
        for para in text.split("\n"):
            lines += max(1, -(-len(para) // chars_per_line))
        return lines

    def badge(self, text: str, color: tuple, text_color=WHITE):
        self.set_fill_color(*color)
        self.set_text_color(*text_color)
        self.set_font("Helvetica", "B", 8)
        self.cell(len(text) * 2.4 + 4, 6, text, fill=True, border=0)
        self.set_text_color(*DARK_GREY)


def build(path: str):
    doc = SpecDoc(orientation="P", unit="mm", format="A4")
    doc.set_margins(10, 14, 10)
    doc.set_auto_page_break(auto=True, margin=16)

    # **************************************************************************
    # COVER PAGE
    # **************************************************************************
    doc.add_page()

    # Top colour band
    doc.set_fill_color(*BLUE_HEADER)
    doc.rect(0, 0, 210, 60, "F")

    doc.set_font("Helvetica", "B", 22)
    doc.set_text_color(*WHITE)
    doc.set_xy(10, 14)
    doc.cell(0, 10, "Originations in a Box (OiB)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.set_font("Helvetica", "", 14)
    doc.set_x(10)
    doc.cell(0, 8, "Document Fraud Agent (A6) -- Functional Specification",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.set_font("Helvetica", "", 10)
    doc.set_x(10)
    doc.cell(0, 6, "Azure to Gemini 2.5 Pro / OpenAI-compatible Migration",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Meta box
    doc.set_fill_color(*LIGHT_GREY)
    doc.set_draw_color(*TABLE_BORDER)
    doc.set_text_color(*DARK_GREY)
    doc.set_xy(10, 70)
    doc.set_font("Helvetica", "", 10)
    meta = [
        ("Document Version", SpecDoc.DOC_VERSION),
        ("Date", SpecDoc.DOC_DATE),
        ("Status", "Final"),
        ("Owner", "HSBC -- OiB Engineering Team"),
        ("Classification", "Confidential"),
    ]
    for k, v in meta:
        doc.set_x(14)
        doc.set_font("Helvetica", "B", 10)
        doc.cell(52, 7, k)
        doc.set_font("Helvetica", "", 10)
        doc.cell(0, 7, v, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Purpose box
    doc.set_xy(10, 135)
    doc.set_fill_color(*LIGHT_BLUE)
    doc.rect(10, 135, 190, 55, "F")
    doc.set_xy(14, 139)
    doc.set_font("Helvetica", "B", 11)
    doc.set_text_color(*BLUE_HEADER)
    doc.cell(0, 7, "Purpose of this Document", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.set_font("Helvetica", "", 10)
    doc.set_text_color(*DARK_GREY)
    doc.set_x(14)
    purpose = (
        "This document specifies the functional design of the Document Fraud Agent (A6) "
        "within the HSBC Originations in a Box (OiB) platform, and records the "
        "infrastructure migration from Microsoft Azure services (Azure Document "
        "Intelligence and Azure OpenAI) to a provider-agnostic LLM stack based on "
        "Google Gemini 2.5 Pro (primary) or OpenAI GPT-4.1 (alternative).\n\n"
        "It covers: module responsibilities, detection capabilities, the before/after "
        "technical architecture, migration rationale, and the new configuration model."
    )
    doc.multi_cell(182, 5.5, purpose)

    # **************************************************************************
    # PAGE 2 -- Table of Contents + Project Background
    # **************************************************************************
    doc.add_page()

    doc.h1("1.  Table of Contents")
    toc = [
        ("1.", "Table of Contents", 2),
        ("2.", "Project Background", 2),
        ("3.", "System Architecture Overview", 3),
        ("4.", "Migration Summary", 3),
        ("5.", "Module Specifications", 4),
        ("   5.1", "Font Analysis", 4),
        ("   5.2", "Spacing Detection", 5),
        ("   5.3", "Language Tool", 6),
        ("   5.4", "Metadata Analysis", 7),
        ("6.", "Before vs. After: Dependency Map", 8),
        ("7.", "Configuration & Environment Variables", 8),
        ("8.", "Fraud Signal Coverage", 9),
        ("9.", "Impact & Risk Assessment", 10),
        ("10.", "Glossary", 10),
    ]
    doc.set_font("Helvetica", "", 10)
    for num, title, pg in toc:
        doc.set_x(14)
        doc.cell(18, 6.5, num)
        doc.cell(152, 6.5, title)
        doc.cell(0, 6.5, str(pg), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    doc.h1("2.  Project Background")
    doc.body(
        "HSBC Underwriting Operations (UWS Ops) is responsible for the final "
        "verification of customer documents once a loan, credit card, or mortgage "
        "application has received conditional credit approval.  The team manually "
        "inspects submitted documents -- identity proofs, salary slips, passports, "
        "address proofs -- and checks them against customer-declared data and an "
        "internal policy & procedure (P&P) manual.\n\n"
        "Originations in a Box (OiB) is the programme to automate this process using "
        "a multi-agent AI architecture.  The Document Fraud Agent (A6) is the "
        "component responsible for detecting document-level manipulation and forgery "
        "signals before data is passed to verification rule agents."
    )

    doc.h2("2.1  Agent A6 in the OiB Architecture")
    doc.body("A6 sits between A5 (Data Extraction) and the Rule Agent bank (R1-R7):")
    flow_data = [
        ("Agent", "Role", "Notes"),
        ("A1", "Supervisor Agent", "Orchestration entry point"),
        ("A2", "Application Classification", "Classifies application type"),
        ("A3", "Document Quality Agent", "Image quality check"),
        ("A4", "Document Classification", "Identifies document type"),
        ("A5", "Data Extraction Agent", "Extracts fields from documents"),
        ("A6  *", "Document Fraud Agent", "THIS SYSTEM -- fraud signal detection"),
        ("R1-R7", "Rule Agents", "KYC, ID, address, employment, income verification"),
        ("A7", "Decision / Summary Agent", "Aggregates findings"),
        ("A8", "Correspondence Agent", "Customer communication"),
    ]
    cols = [("Agent", 20), ("Role", 70), ("Notes", 100)]
    doc.table_header(cols)
    for i, row in enumerate(flow_data):
        color = LIGHT_BLUE if row[0] == "A6  *" else (LIGHT_GREY if i % 2 == 0 else WHITE)
        bold = row[0] == "A6  *"
        doc.table_row(list(zip(row, [20, 70, 100])), fill_color=color, bold=bold)

    # **************************************************************************
    # PAGE 3 -- Architecture + Migration Summary
    # **************************************************************************
    doc.add_page()
    doc.h1("3.  System Architecture Overview")
    doc.body(
        "The Document Fraud Agent (A6) is a Python service with four detection modules, "
        "a FastAPI backend, and a React/TypeScript frontend.  Each module analyses a "
        "different forensic dimension of a submitted document and returns a scored "
        "finding with evidence."
    )
    doc.h2("3.1  Module Map")
    mod_cols = [("Module", 42), ("Forensic Dimension", 68), ("Output", 80)]
    doc.table_header(mod_cols)
    modules = [
        ("font_analysis",         "Font family / size / style / colour consistency", "Risk score 0-1, per-page findings, annotated PDF"),
        ("spacing_detection",     "Word, line, letter and paragraph spacing anomalies", "Risk score 0-1, signal breakdown"),
        ("language_tool",         "Spelling errors and grammar anomalies in document text", "Spell score, grammar score, flagged words"),
        ("metadata_analysis",     "PDF metadata: creation tool, edit history, suspicious origin", "Risk score 0-1, metadata flags"),
    ]
    for i, row in enumerate(modules):
        doc.table_row(list(zip(row, [42, 68, 80])), fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.h2("3.2  Component Diagram (Textual)")
    doc.set_fill_color(*LIGHT_GREY)
    doc.set_draw_color(*TABLE_BORDER)
    doc.rect(doc.l_margin, doc.get_y(), 190, 46, "FD")
    doc.set_xy(doc.l_margin + 4, doc.get_y() + 3)
    doc.set_font("Courier", "", 8.5)
    diagram = [
        "  [ Upstream: A5 Data Extraction Agent ]",
        "                    |",
        "            [ FastAPI Backend ]  * backend/app.py",
        "           /    |        |    \\",
        "  [font    ] [spacing] [lang ] [metadata]",
        "  [analysis] [detect ] [tool ] [analysis]",
        "           \\    |        |    /",
        "        [ Aggregated Fraud Signals ]",
        "                    |",
        "        [ Downstream: A7 Decision Agent ]",
    ]
    for line in diagram:
        doc.set_x(doc.l_margin + 4)
        doc.cell(0, 4.2, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.ln(4)

    doc.h1("4.  Migration Summary")
    doc.body(
        "The hackathon codebase that forms the basis of A6 was built for the Azure "
        "ecosystem.  HSBC does not use Azure in its production AI infrastructure; "
        "the approved LLM providers are Google Gemini 2.5 Pro (primary) and "
        "OpenAI GPT-4.1 (alternative).  All Azure SDK dependencies have been removed "
        "and replaced with a provider-agnostic OpenAI-compatible client layer."
    )

    doc.h2("4.1  High-Level Before / After")
    ba_cols = [("Concern", 50), ("Before (Azure)", 68), ("After (HSBC-compatible)", 72)]
    doc.table_header(ba_cols)
    ba_rows = [
        ("OCR -- image PDFs",      "Azure Document Intelligence SDK\n(azure-ai-documentintelligence)", "LLM vision via OpenAI-compatible API\n(Gemini 2.5 Pro or GPT-4.1)"),
        ("OCR -- text PDFs",       "Azure Document Intelligence SDK\n(azure-ai-documentintelligence)", "pymupdf -- local, zero cloud cost"),
        ("OCR -- language tool",   "Azure Form Recognizer\n(azure-ai-formrecognizer)",                "pymupdf for PDFs; LLM vision for images"),
        ("LLM inference",         "AzureOpenAI / AsyncAzureOpenAI\n(requires Azure endpoint + key)",  "openai.OpenAI / AsyncOpenAI\nwith configurable base_url"),
        ("Config / env vars",     "AZURE_OPENAI_*, AZURE_DOCUMENT_*\nLANGUAGE_TOOL_ADI_*, FOUNDRY_*",  "LLM_API_KEY, LLM_BASE_URL, LLM_MODEL\n(3 vars, shared by all modules)"),
        ("Python packages",       "azure-ai-documentintelligence\nazure-ai-formrecognizer",            "Removed -- no Azure SDK in the project"),
    ]
    for i, row in enumerate(ba_rows):
        doc.table_row(
            list(zip(row, [50, 68, 72])),
            fill_color=LIGHT_RED if i % 2 == 0 else LIGHT_GREEN,
        )

    doc.h2("4.2  Migration Rationale")
    reasons = [
        ("Infra policy",     "HSBC has not approved Azure for production AI workloads in this programme."),
        ("Single config",    "Three env vars (LLM_API_KEY, LLM_BASE_URL, LLM_MODEL) replace 8+ Azure-specific vars, reducing operational overhead."),
        ("Provider agnostic","Gemini 2.5 Pro exposes an OpenAI-compatible REST endpoint; a single openai SDK client works for both Gemini and GPT-4.1 with no code change."),
        ("Cost reduction",   "Text-based PDFs are now processed locally by pymupdf with no API call -- eliminating per-document OCR charges for the majority of submissions."),
        ("Maintainability",  "Removing the Azure SDK removes ~4,000 lines of transitive dependency and eliminates Azure-specific retry/auth logic."),
    ]
    for k, v in reasons:
        doc.bullet(f"{k}: {v}")
        doc.ln(1)

    # **************************************************************************
    # PAGES 4-7 -- Module Specifications
    # **************************************************************************
    doc.add_page()
    doc.h1("5.  Module Specifications")

    # ** 5.1 Font Analysis ****************************************************
    doc.h2("5.1  Font Analysis  (src/font_analysis/)")
    doc.body(
        "Detects typographical inconsistencies that indicate document manipulation: "
        "mixed font families, mismatched sizes, colour anomalies, and vertical "
        "baseline misalignment."
    )

    spec_cols = [("Attribute", 44), ("Detail", 146)]
    doc.table_header(spec_cols)
    font_spec = [
        ("Input",            "PDF file (text-based or image/scanned)"),
        ("Output",           "JSON: risk_score (0-1), risk_level (low/medium/high), per-page findings, annotated debug PDF with bounding-box overlays"),
        ("Scoring method",   "Statistical analysis of font-family distribution per document region (header, table, paragraph, footer) combined with pixel-level baseline alignment"),
        ("LLM role",         "1) Vision extraction for image-based pages (word-level text + font metadata)\n2) 2-sentence natural-language summary of fraud findings"),
        ("Fallback",         "When LLM_API_KEY is absent, all pages are processed via pdfplumber (native text only); image-only PDFs degrade gracefully with alignment-only analysis"),
    ]
    for i, (k, v) in enumerate(font_spec):
        doc.table_row([(k, 44), (v, 146)], fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.ln(3)
    doc.h2("  Before / After -- Font Analysis")
    ba2_cols = [("", 20), ("Before", 82), ("After", 88)]
    doc.table_header(ba2_cols)
    font_ba = [
        ("BEFORE", "azure.ai.documentintelligence.DocumentIntelligenceClient\nUsed for OCR on image-based PDF pages. Returned per-word font family, bold/italic, colour, bounding boxes. Billed per page processed.",
                   ""),
        ("AFTER",  "",
                   "openai.OpenAI(base_url=LLM_BASE_URL)\nGemini 2.5 Pro (or GPT-4.1) via OpenAI-compatible endpoint. Sends rasterised PNG of each page; returns structured JSON with word positions and font metadata."),
        ("BEFORE", "AzureOpenAI for findings summary\nEnv: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT",
                   ""),
        ("AFTER",  "",
                   "openai.OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)\nEnv: LLM_API_KEY, LLM_BASE_URL, LLM_MODEL"),
        ("WHY",    "Azure Document Intelligence not approved for HSBC OiB production. azure-ai-documentintelligence SDK removed from dependencies.",
                   "LLM vision approach works with any OpenAI-compatible endpoint. Text PDFs now use pymupdf at zero cost."),
    ]
    for row in font_ba:
        if row[0] == "BEFORE":
            color = LIGHT_RED
        elif row[0] == "AFTER":
            color = LIGHT_GREEN
        else:
            color = YELLOW_WHY
        doc.table_row([(row[0], 20), (row[1], 82), (row[2], 88)], fill_color=color)

    # ** 5.2 Spacing Detection ************************************************
    doc.add_page()
    doc.h2("5.2  Spacing Detection  (src/spacing_detection/)")
    doc.body(
        "Detects irregular word, letter, line and paragraph spacing that is characteristic "
        "of cut-and-paste forgery, AI-generated text insertion, or manual editing artefacts."
    )

    doc.table_header(spec_cols)
    spacing_spec = [
        ("Input",            "Document image (PNG/JPG/WEBP) or PDF (auto-rasterised to image)"),
        ("Output",           "JSON: fraud_score (0-1), per-signal breakdown, summary"),
        ("Scoring method",   "10 weighted signals (header spacing, body spacing, section gaps, character anomalies, overall suspicion). Power-curve amplification (exponent 0.5)."),
        ("LLM role",         "Vision model analyses document image and returns structured JSON with boolean flags and severity scores for each spacing signal"),
        ("Model",            "gemini-2.5-pro (default) or any OpenAI-compatible vision model"),
    ]
    for i, (k, v) in enumerate(spacing_spec):
        doc.table_row([(k, 44), (v, 146)], fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.ln(3)
    doc.h2("  Before / After -- Spacing Detection")
    doc.table_header(ba2_cols)
    spacing_ba = [
        ("BEFORE", "openai.AzureOpenAI\nConfig: deployment_name, api_version, azure_endpoint in config.yml\nEnv: AZURE_OPENAI_API_KEY, AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_DEPLOYMENT_NAME, AZURE_OPENAI_API_VERSION", ""),
        ("AFTER",  "", "openai.OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)\nconfig.yml: model, base_url\nEnv: LLM_API_KEY, LLM_BASE_URL, LLM_MODEL"),
        ("WHY",    "AzureOpenAI requires Azure-managed endpoint and api_version. Incompatible with HSBC infra. openai.OpenAI with base_url is a drop-in replacement with no prompt changes required.", ""),
    ]
    for row in spacing_ba:
        color = LIGHT_RED if row[0] == "BEFORE" else (LIGHT_GREEN if row[0] == "AFTER" else YELLOW_WHY)
        doc.table_row([(row[0], 20), (row[1], 82), (row[2], 88)], fill_color=color)

    # ** 5.3 Language Tool ****************************************************
    doc.ln(4)
    doc.h2("5.3  Language Tool  (src/language_tool/)")
    doc.body(
        "Analyses the extracted text of a document for spelling and grammar anomalies "
        "that are indicative of a fabricated or poorly edited document."
    )

    doc.table_header(spec_cols)
    lang_spec = [
        ("Input",            "PDF file or image"),
        ("Output",           "JSON: spell_score (0-1), grammar_score (0-1), final_language_quality_score, spelling findings list, risk level"),
        ("Text extraction",  "pymupdf for PDF files (zero cloud cost); LLM vision for image files (optional, requires LLM_API_KEY)"),
        ("Spell check",      "LLM-based: instructs model to flag only genuine spelling errors while ignoring proper nouns, codes, masked values, and financial abbreviations"),
        ("Grammar check",    "LLM-based: page-level grammar/coherence scoring with outlier detection; penalises heading errors more heavily than body errors"),
        ("Scoring",          "final_score = (spell_score + grammar_score) / 2; risk thresholds: >0.9 = low, 0.7-0.9 = medium, <0.7 = high"),
    ]
    for i, (k, v) in enumerate(lang_spec):
        doc.table_row([(k, 44), (v, 146)], fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.ln(3)
    doc.h2("  Before / After -- Language Tool")
    doc.table_header(ba2_cols)
    lang_ba = [
        ("BEFORE", "azure.ai.formrecognizer.aio.DocumentAnalysisClient\nUsed model 'prebuilt-read' for OCR on all document types.\nEnv: LANGUAGE_TOOL_ADI_ENDPOINT, LANGUAGE_TOOL_ADI_KEY", ""),
        ("AFTER",  "", "pymupdf.open(stream=bytes, filetype='pdf')\nZero-cost local extraction for PDFs.\nImage files use LLM vision via AsyncOpenAI (optional)."),
        ("BEFORE", "openai.AsyncAzureOpenAI for spell + grammar LLMs\nEnv: LANGUAGE_TOOL_FOUNDRY_ENDPOINT, LANGUAGE_TOOL_FOUNDRY_KEY, LANGUAGE_TOOL_FOUNDRY_MODEL", ""),
        ("AFTER",  "", "openai.AsyncOpenAI(api_key=llm_key, base_url=llm_endpoint)\nEnv: LLM_API_KEY, LLM_BASE_URL, LLM_MODEL"),
        ("WHY",    "azure-ai-formrecognizer not approved. pymupdf extracts text from the vast majority of submitted PDFs locally. AsyncOpenAI with base_url works identically with Gemini or GPT-4.1.", ""),
    ]
    for row in lang_ba:
        color = LIGHT_RED if row[0] == "BEFORE" else (LIGHT_GREEN if row[0] == "AFTER" else YELLOW_WHY)
        doc.table_row([(row[0], 20), (row[1], 82), (row[2], 88)], fill_color=color)

    # ** 5.4 Metadata Analysis *************************************************
    doc.add_page()
    doc.h2("5.4  Metadata Analysis  (src/metadata_analysis/)")
    doc.body(
        "Extracts and scores PDF metadata for indicators of post-creation editing, "
        "suspicious authoring tools, or mismatched creation timestamps."
    )

    doc.table_header(spec_cols)
    meta_spec = [
        ("Input",            "PDF file"),
        ("Output",           "JSON: risk_score (0-1), risk_level, metadata fields, revision history, suspicious flags"),
        ("Libraries",        "pymupdf (structural metadata, fonts, images, annotations) + pypdf (document-level XMP metadata, creation/modification dates)"),
        ("Signals",          "Creator tool mismatch, suspicious producer string, edit history (multiple revisions), future-dated creation timestamp, embedded script, annotation anomalies"),
        ("LLM role",         "None -- fully deterministic rule-based scoring, no cloud dependency"),
        ("Migration impact",  "No changes required. This module was already Azure-free."),
    ]
    for i, (k, v) in enumerate(meta_spec):
        color = LIGHT_GREEN if k == "Migration impact" else (LIGHT_GREY if i % 2 == 0 else WHITE)
        doc.table_row([(k, 44), (v, 146)], fill_color=color)

    # **************************************************************************
    # PAGE -- Dependency Map + Config
    # **************************************************************************
    doc.add_page()
    doc.h1("6.  Before vs. After: Dependency Map")

    dep_cols = [("Package", 62), ("Before", 20), ("After", 20), ("Reason for Change", 88)]
    doc.table_header(dep_cols)
    deps = [
        ("azure-ai-documentintelligence", "YES", "NO",  "Azure not approved; replaced by LLM vision via openai SDK"),
        ("azure-ai-formrecognizer",        "YES", "NO",  "Azure not approved; replaced by pymupdf for PDF OCR"),
        ("openai",                         "YES", "YES", "Kept -- now used as provider-agnostic client for Gemini + OpenAI"),
        ("pymupdf",                        "YES", "YES", "Was present; now also handles OCR replacing Form Recognizer"),
        ("pypdf",                          "YES", "YES", "Unchanged -- metadata extraction"),
        ("pdfplumber",                     "YES", "YES", "Unchanged -- native text PDF extraction in font_analysis"),
        ("pypdfium2",                      "YES", "YES", "Unchanged -- page rasterisation for vision analysis"),
        ("Pillow",                         "YES", "YES", "Unchanged -- image processing"),
        ("fastapi / uvicorn",              "YES", "YES", "Unchanged -- API layer"),
        ("pydantic",                       "YES", "YES", "Unchanged -- data models"),
    ]
    for i, row in enumerate(deps):
        if row[1] == "YES" and row[2] == "NO":
            color = LIGHT_RED
        elif row[1] == "YES" and row[2] == "YES":
            color = LIGHT_GREY if i % 2 == 0 else WHITE
        else:
            color = LIGHT_GREEN
        doc.table_row(list(zip(row, [62, 20, 20, 88])), fill_color=color)

    doc.h1("7.  Configuration & Environment Variables")
    doc.h2("7.1  New Unified Config  (all modules)")
    doc.body(
        "All four modules now share three environment variables.  Previously each module "
        "had its own set of 2-5 Azure-specific variables (8+ total)."
    )
    env_cols = [("Variable", 58), ("Required", 22), ("Default", 40), ("Description", 70)]
    doc.table_header(env_cols)
    env_vars = [
        ("LLM_API_KEY",  "Yes", "(none)", "API key for Gemini or OpenAI"),
        ("LLM_BASE_URL", "No",  "https://generativelanguage.googleapis.com/v1beta/openai/", "Base URL; set for Gemini; leave blank for standard OpenAI"),
        ("LLM_MODEL",    "No",  "gemini-2.5-pro", "Model name; change to gpt-4.1 for OpenAI"),
    ]
    for i, row in enumerate(env_vars):
        doc.table_row(list(zip(row, [58, 22, 40, 70])), fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.ln(3)
    doc.h2("7.2  Removed Variables (Azure -- no longer needed)")
    removed_cols = [("Removed Variable", 90), ("Was Used In", 100)]
    doc.table_header(removed_cols)
    removed_vars = [
        ("AZURE_OPENAI_ENDPOINT",                  "font_analysis/pipeline.py (summary), spacing_detection/signals.py"),
        ("AZURE_OPENAI_API_KEY",                   "font_analysis/pipeline.py, spacing_detection/signals.py"),
        ("AZURE_OPENAI_DEPLOYMENT / DEPLOYMENT_NAME", "font_analysis/pipeline.py, spacing_detection/signals.py"),
        ("AZURE_OPENAI_API_VERSION",               "font_analysis/pipeline.py, spacing_detection/signals.py"),
        ("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT",   "font_analysis/config.py (AzureDocumentIntelligenceConfig)"),
        ("AZURE_DOCUMENT_INTELLIGENCE_API_KEY",    "font_analysis/config.py (AzureDocumentIntelligenceConfig)"),
        ("LANGUAGE_TOOL_ADI_ENDPOINT",             "language_tool/api/dependencies.py"),
        ("LANGUAGE_TOOL_ADI_KEY",                  "language_tool/api/dependencies.py"),
        ("LANGUAGE_TOOL_FOUNDRY_ENDPOINT",         "language_tool/api/dependencies.py, orchestration/core.py"),
        ("LANGUAGE_TOOL_FOUNDRY_KEY",              "language_tool/api/dependencies.py, orchestration/core.py"),
        ("LANGUAGE_TOOL_FOUNDRY_MODEL",            "language_tool/api/dependencies.py, orchestration/core.py"),
    ]
    for i, row in enumerate(removed_vars):
        doc.table_row(list(zip(row, [90, 100])), fill_color=LIGHT_RED if i % 2 == 0 else (255, 235, 235))

    doc.ln(3)
    doc.h2("7.3  Sample .env File")
    doc.set_fill_color(*DARK_GREY)
    doc.rect(doc.l_margin, doc.get_y(), 190, 32, "F")
    doc.set_xy(doc.l_margin + 4, doc.get_y() + 3)
    doc.set_font("Courier", "", 9)
    doc.set_text_color(*WHITE)
    env_lines = [
        "# HSBC OiB -- Document Fraud Agent (A6) -- LLM Configuration",
        "",
        "# --- Gemini 2.5 Pro (primary) ---",
        "LLM_API_KEY=AIza...",
        "LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/",
        "LLM_MODEL=gemini-2.5-pro",
    ]
    for line in env_lines:
        doc.set_x(doc.l_margin + 4)
        doc.cell(0, 4.5, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.set_text_color(*DARK_GREY)
    doc.ln(2)

    # **************************************************************************
    # PAGE -- Fraud Signal Coverage + Impact
    # **************************************************************************
    doc.add_page()
    doc.h1("8.  Fraud Signal Coverage")
    doc.body(
        "The following table maps known document fraud typologies to the detection "
        "module responsible.  Coverage is unchanged by the migration."
    )
    cov_cols = [("Fraud Type", 62), ("Example", 70), ("Detecting Module", 58)]
    doc.table_header(cov_cols)
    coverage = [
        ("Font family mismatch",       "Name field in different font from rest of doc",        "font_analysis"),
        ("Font size inconsistency",     "Salary figure in larger size to draw attention",       "font_analysis"),
        ("Text colour anomaly",         "Inserted text in slightly different black shade",      "font_analysis"),
        ("Baseline misalignment",       "Pasted text not aligned to document grid",             "font_analysis"),
        ("Irregular word spacing",      "Extra spaces around modified salary figure",           "spacing_detection"),
        ("Line spacing anomaly",        "Inconsistent leading in fabricated sections",          "spacing_detection"),
        ("Character spacing artefact",  "Letter-spacing differs in copied/AI-inserted text",   "spacing_detection"),
        ("Spelling errors in labels",   "'Pensin' instead of 'Pension' in heading",             "language_tool"),
        ("Grammar incoherence",         "Clearly ungrammatical instructions or descriptions",  "language_tool"),
        ("Page-level text outlier",     "One page grammatically much worse than others",       "language_tool"),
        ("Suspicious creator tool",     "PDF edited in Photoshop instead of Word/Excel",       "metadata_analysis"),
        ("Edit history anomaly",        "Document revised 15 times before submission",         "metadata_analysis"),
        ("Future creation date",        "Document 'created' after submission date",            "metadata_analysis"),
        ("Metadata producer mismatch",  "Producer says LibreOffice but content looks MS Word", "metadata_analysis"),
    ]
    for i, row in enumerate(coverage):
        module = row[2]
        if "font" in module:       color = (235, 242, 255)
        elif "spacing" in module:  color = (235, 255, 242)
        elif "language" in module: color = (255, 250, 235)
        else:                      color = (252, 242, 255)
        doc.table_row(list(zip(row, [62, 70, 58])), fill_color=color)

    doc.add_page()
    doc.h1("9.  Impact & Risk Assessment")
    doc.h2("9.1  Functional Impact")
    impact_cols = [("Area", 52), ("Impact", 138)]
    doc.table_header(impact_cols)
    impacts = [
        ("font_analysis (native text PDF)", "No change -- pdfplumber path unchanged"),
        ("font_analysis (image-based PDF)",  "Now uses LLM vision instead of Azure DI. Font metadata accuracy is comparable; bounding-box precision is slightly lower but sufficient for consistency scoring."),
        ("language_tool (text PDF)",         "Improved -- pymupdf is faster and cheaper than Form Recognizer for text extraction from native PDFs."),
        ("language_tool (image file)",        "Requires LLM_API_KEY; falls back to empty text if not configured. Most submitted documents are PDFs."),
        ("spacing_detection",                "No functional change -- only the client initialisation changed."),
        ("metadata_analysis",                "No change -- was already Azure-free."),
        ("API contract",                     "Backend endpoints unchanged. One schema field renamed: azure_timeout_seconds * llm_timeout_seconds (internal only, not surfaced in UI)."),
    ]
    for i, row in enumerate(impacts):
        doc.table_row(list(zip(row, [52, 138])), fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.ln(3)
    doc.h2("9.2  Risk Register")
    risk_cols = [("Risk", 80), ("Likelihood", 24), ("Impact", 20), ("Mitigation", 66)]
    doc.table_header(risk_cols)
    risks = [
        ("LLM bounding boxes less precise than Azure DI for image PDFs", "Low",    "Low",    "Font consistency scoring uses relative comparison, not absolute pixel positions"),
        ("Gemini JSON response occasionally malformed",                   "Low",    "Medium", "Response validated with fallback to empty page record; pipeline continues"),
        ("Gemini rate limits under batch processing load",                "Medium", "Medium", "One document at a time per API call; exponential backoff built into openai SDK"),
        ("LLM_API_KEY not configured",                                    "Low",    "Low",    "Graceful fallback: image pages skipped; text PDFs still processed locally"),
    ]
    for i, row in enumerate(risks):
        doc.table_row(list(zip(row, [80, 24, 20, 66])), fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.h1("10.  Glossary")
    gloss = [
        ("A6",             "Document Fraud Agent -- the system described in this document"),
        ("ADI",            "Azure Document Intelligence -- the OCR service replaced by this migration"),
        ("Foundry",        "Microsoft Azure AI Foundry -- former LLM deployment platform"),
        ("Gemini",         "Google Gemini 2.5 Pro -- primary LLM for HSBC OiB"),
        ("LLM",            "Large Language Model"),
        ("OiB",            "Originations in a Box -- the HSBC underwriting automation programme"),
        ("OCR",            "Optical Character Recognition -- extracting text from image-based documents"),
        ("OpenAI-compat",  "REST API compatible with the OpenAI SDK; both Gemini and GPT-4.1 support it"),
        ("pymupdf",        "Open-source Python library for PDF text and metadata extraction (no cloud)"),
        ("UWS Ops",        "Underwriting Operations -- the HSBC team being automated by OiB"),
    ]
    gloss_cols = [("Term", 44), ("Definition", 146)]
    doc.table_header(gloss_cols)
    for i, row in enumerate(gloss):
        doc.table_row(list(zip(row, [44, 146])), fill_color=LIGHT_GREY if i % 2 == 0 else WHITE)

    doc.output(path)
    print(f"Generated: {path}")


if __name__ == "__main__":
    out = "/Users/anuragsingh/Desktop/QFI Course/fraud-detection-main/OiB_A6_Functional_Spec.pdf"
    build(out)
