"""
Generates the Fraud Detection Agent (A6) Complete Code Guide PDF.
Run with:  python generate_full_guide.py
Output:    OiB_A6_Complete_Guide.pdf  (in the same folder)
"""

from __future__ import annotations
from fpdf import FPDF
import re
import datetime

# ── Sanitise text for latin-1 fpdf2 ────────────────────────────────────────
_REPLACEMENTS = {
    "—": "--", "–": "-", "’": "'", "‘": "'",
    "“": '"', "”": '"', "←": "<-", "→": "->",
    "•": "*", "●": "*", "·": ".", "≤": "<=",
    "≥": ">=", "é": "e", "è": "e", "ê": "e",
    "à": "a", "ü": "u", "ö": "o", "ä": "a",
}

def S(text: str) -> str:
    for k, v in _REPLACEMENTS.items():
        text = text.replace(k, v)
    return "".join(c if ord(c) < 256 else "?" for c in text)


# ── Colour palette ──────────────────────────────────────────────────────────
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


class Guide(FPDF):
    """Custom PDF with consistent styling helpers."""

    current_section: str = ""

    # ── Page header / footer ───────────────────────────────────────────
    def header(self):
        if self.page_no() == 1:
            return
        self.set_fill_color(*DARK_BLUE)
        self.rect(0, 0, 210, 10, "F")
        self.set_font("Helvetica", "B", 7)
        self.set_text_color(*WHITE)
        self.set_y(2)
        self.cell(0, 6, S(f"  Fraud Detection Agent A6 -- Complete Code Guide  |  {self.current_section}"), ln=True)
        self.set_text_color(*BLACK)

    def footer(self):
        self.set_y(-12)
        self.set_fill_color(*DARK_BLUE)
        self.rect(0, 285, 210, 12, "F")
        self.set_font("Helvetica", "", 7)
        self.set_text_color(*WHITE)
        self.cell(0, 10, S(f"  Page {self.page_no()}  |  OiB Document Fraud Agent (A6)  |  For HSBC Originations in a Box"), align="C")
        self.set_text_color(*BLACK)

    # ── Typography helpers ─────────────────────────────────────────────
    def chapter_title(self, num: str, title: str):
        """Big numbered chapter heading."""
        self.ln(6)
        self.set_fill_color(*DARK_BLUE)
        self.set_text_color(*WHITE)
        self.set_font("Helvetica", "B", 15)
        self.cell(0, 12, S(f"  {num}  {title}"), ln=True, fill=True)
        self.set_text_color(*BLACK)
        self.ln(3)

    def section_title(self, title: str, path: str = ""):
        """Section heading with optional file path badge."""
        self.ln(4)
        self.set_fill_color(*LIGHT_BLUE)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*MID_BLUE)
        self.cell(0, 8, S(f"  {title}"), ln=True, fill=True)
        if path:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(*TEAL)
            self.cell(0, 5, S(f"  Repo path:  {path}"), ln=True)
        self.set_text_color(*BLACK)
        self.ln(1)

    def subsection(self, title: str):
        self.ln(3)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*ORANGE)
        self.cell(0, 7, S(f">> {title}"), ln=True)
        self.set_text_color(*BLACK)

    def body(self, text: str, indent: int = 0):
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*BLACK)
        self.set_x(10 + indent)
        self.multi_cell(190 - indent, 5, S(text))
        self.ln(1)

    def bullet(self, text: str):
        self.set_font("Helvetica", "", 9)
        self.set_x(14)
        self.cell(5, 5, S("*"))
        self.set_x(19)
        self.multi_cell(181, 5, S(text))

    def note(self, text: str):
        """Highlighted tip box."""
        self.ln(2)
        self.set_fill_color(*LIGHT_BLUE)
        self.set_draw_color(*MID_BLUE)
        self.set_font("Helvetica", "I", 8.5)
        self.set_text_color(*MID_BLUE)
        self.multi_cell(0, 5, S(f"  NOTE: {text}"), border=1, fill=True)
        self.set_text_color(*BLACK)
        self.set_draw_color(0, 0, 0)
        self.ln(2)

    def code_block(self, lines: list[str], caption: str = ""):
        """Dark-background code block."""
        if caption:
            self.set_font("Helvetica", "B", 8)
            self.set_text_color(*TEAL)
            self.cell(0, 5, S(f"  Code -- {caption}"), ln=True)
        self.set_fill_color(*CODE_BG)
        self.set_text_color(*CODE_FG)
        self.set_font("Courier", "", 7.5)
        padding = 3
        total_h = len(lines) * 4.5 + padding * 2
        x0 = 10
        w  = 190
        self.rect(x0, self.get_y(), w, total_h, "F")
        self.set_y(self.get_y() + padding)
        for ln_text in lines:
            self.set_x(x0 + padding)
            self.cell(w - padding * 2, 4.5, S(ln_text))
            self.ln(4.5)
        self.set_y(self.get_y() + padding)
        self.set_text_color(*BLACK)
        self.ln(2)

    def code_explain(self, line_text: str, explanation: str):
        """Single line of code + plain-English explanation side by side."""
        self.set_fill_color(*CODE_BG)
        self.set_text_color(*CODE_FG)
        self.set_font("Courier", "", 7.5)
        self.set_x(10)
        self.cell(95, 5, S(line_text[:60]), fill=True)
        self.set_fill_color(*GREY_BG)
        self.set_text_color(*BLACK)
        self.set_font("Helvetica", "", 8)
        self.multi_cell(95, 5, S(explanation), fill=True)
        self.ln(1)

    def divider(self):
        self.ln(2)
        self.set_draw_color(*GREY_LINE)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def page_path_banner(self, path: str):
        """Full-width path banner at top of a new subsection."""
        self.set_fill_color(*TEAL)
        self.set_text_color(*WHITE)
        self.set_font("Courier", "B", 8)
        self.cell(0, 6, S(f"  FILE:  {path}"), ln=True, fill=True)
        self.set_text_color(*BLACK)
        self.ln(2)


# ════════════════════════════════════════════════════════════════════════
#   BUILD THE DOCUMENT
# ════════════════════════════════════════════════════════════════════════

def build() -> Guide:
    pdf = Guide(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(10, 14, 10)

    # ── 0. Cover page ────────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_fill_color(*DARK_BLUE)
    pdf.rect(0, 0, 210, 297, "F")

    pdf.set_y(40)
    pdf.set_font("Helvetica", "B", 28)
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 14, "Fraud Detection Agent", ln=True, align="C")
    pdf.set_font("Helvetica", "B", 22)
    pdf.cell(0, 12, "Complete Code Guide", ln=True, align="C")

    pdf.ln(6)
    pdf.set_fill_color(*TEAL)
    pdf.rect(30, pdf.get_y(), 150, 1, "F")
    pdf.ln(8)

    pdf.set_font("Helvetica", "", 13)
    pdf.cell(0, 8, "OiB Agent A6  |  HSBC Originations in a Box", ln=True, align="C")
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 11)
    pdf.cell(0, 7, "Plain English + Code + Repo Navigation", ln=True, align="C")
    pdf.cell(0, 7, "Written so that even a 5th grader who knows basic Python", ln=True, align="C")
    pdf.cell(0, 7, "can understand every single line.", ln=True, align="C")

    pdf.ln(20)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(180, 220, 255)
    boxes = [
        ("Module 1", "Font Analysis"),
        ("Module 2", "Language Tool"),
        ("Module 3", "Spacing Detection"),
        ("Module 4", "Metadata Analysis"),
    ]
    pdf.set_x(20)
    for short, long_ in boxes:
        pdf.set_fill_color(*MID_BLUE)
        pdf.cell(40, 8, S(short), border=1, align="C", fill=True)
    pdf.ln()
    pdf.set_x(20)
    pdf.set_font("Helvetica", "", 8)
    for short, long_ in boxes:
        pdf.cell(40, 6, S(long_), align="C")
    pdf.ln(16)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(150, 200, 255)
    today = datetime.date.today().strftime("%B %Y")
    pdf.cell(0, 6, S(f"Generated: {today}"), ln=True, align="C")
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 6, "HSBC  |  Originations in a Box  |  Document Fraud Agent", ln=True, align="C")

    # ── 1. What are we building? ─────────────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Introduction"
    pdf.chapter_title("1", "What Are We Building? (The Big Picture)")

    pdf.body(
        "Imagine you work at a bank. Every day people send you documents -- payslips, "
        "bank statements, invoices -- to prove they earn money. You want to make sure "
        "those documents are REAL and not fake.\n\n"
        "This software is a 'Document Fraud Detective'. It looks at each document from "
        "FOUR different angles, each one looking for different clues that the document "
        "might have been tampered with."
    )
    pdf.ln(2)

    cards = [
        ("Font Detective",     "font_analysis",    "Are all letters the same style and size? A faker often copies text from somewhere else and the fonts don't match."),
        ("Spelling Detective", "language_tool",    "Are there spelling mistakes or weird grammar that a real company document wouldn't have?"),
        ("Spacing Detective",  "spacing_detection","Does the space between words look natural? When someone edits a document, the spacing sometimes goes wrong."),
        ("Hidden-Info Detective","metadata_analysis","Every PDF secretly stores information about WHEN it was created and by WHAT program. Does that look suspicious?"),
    ]
    for title, mod, desc in cards:
        pdf.set_fill_color(*LIGHT_BLUE)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*MID_BLUE)
        pdf.cell(0, 7, S(f"  {title}  ({mod})"), ln=True, fill=True)
        pdf.set_text_color(*BLACK)
        pdf.body(desc, indent=4)

    pdf.ln(2)
    pdf.set_fill_color(*GREY_BG)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(0, 5, S(
        "  Each detector gives a SCORE from 0.0 (looks totally fine) to 1.0 (very suspicious). "
        "The scores are then combined to give one final FRAUD RISK LEVEL: LOW, MEDIUM, or HIGH."
    ), fill=True)

    # ── 2. Repo map ──────────────────────────────────────────────────────
    pdf.ln(4)
    pdf.chapter_title("2", "How the Repository is Organised")

    pdf.body(
        "A repository (or 'repo') is just a folder on a computer that holds all the code files. "
        "Think of it like a school folder system: each subject has its own folder inside."
    )

    tree = [
        ("fraud-detection-main/",           "The ROOT folder -- everything lives here"),
        ("  src/",                           "All the Python CODE that does the real work"),
        ("    font_analysis/",               "Module 1: checks font styles and sizes"),
        ("      config.py",                  "Settings and default values"),
        ("      models.py",                  "Data shapes (like form templates)"),
        ("      pipeline.py",                "The main conveyor belt connecting everything"),
        ("      cli.py",                     "The command you type in the terminal"),
        ("      scoring.py",                 "Maths that turns observations into a score"),
        ("      layout.py",                  "Understands regions: header, paragraph, footer"),
        ("      debug_pdf.py",               "Draws coloured boxes on PDFs so you can see findings"),
        ("      extractors/text_pdf.py",     "Reads text directly from a PDF file"),
        ("      extractors/azure_di.py",     "Reads image-based PDFs using an AI model"),
        ("      vision.py",                  "Converts PDF pages to images (pixels)"),
        ("    language_tool/",               "Module 2: checks spelling and grammar"),
        ("      adapters/adi_adapter.py",    "Extracts raw text from documents"),
        ("      analyzers/llm_spell_check.py","Asks an AI to find spelling mistakes"),
        ("      analyzers/grammar_coherence.py","Asks an AI to score the grammar"),
        ("      orchestration/core.py",      "Runs spell check and grammar check together"),
        ("      api/app.py",                 "An HTTP server so other systems can call this"),
        ("    spacing_detection/",           "Module 3: checks spacing patterns"),
        ("      signals.py",                 "Sends the document image to an AI for spacing analysis"),
        ("      models.py",                  "Data shapes for spacing scores"),
        ("      config.yml",                 "Settings file (in YAML format, not Python)"),
        ("    metadata_analysis/",           "Module 4: reads hidden PDF metadata"),
        ("      extractor.py",               "Opens the PDF and pulls out all hidden info"),
        ("  tests/",                         "Automated tests -- make sure nothing is broken"),
        ("  pyproject.toml",                 "List of all libraries this project needs"),
        ("  .env",                           "Secret keys (never shared publicly!)"),
    ]
    pdf.set_fill_color(*CODE_BG)
    pdf.rect(10, pdf.get_y(), 190, len(tree) * 4.8 + 6, "F")
    pdf.ln(3)
    for path, desc in tree:
        depth = len(path) - len(path.lstrip(" "))
        is_folder = path.strip().endswith("/")
        pdf.set_x(13 + depth * 0.5)
        if is_folder:
            pdf.set_font("Courier", "B", 7.5)
            pdf.set_text_color(255, 220, 100)
        else:
            pdf.set_font("Courier", "", 7.5)
            pdf.set_text_color(*CODE_FG)
        pdf.cell(75, 4.8, S(path.rstrip()))
        pdf.set_font("Helvetica", "I", 7)
        pdf.set_text_color(160, 180, 160)
        pdf.cell(0, 4.8, S(f"  <-- {desc}"), ln=True)
    pdf.set_text_color(*BLACK)
    pdf.ln(4)

    # ── 3. Module 1: font_analysis ───────────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Module 1: font_analysis"
    pdf.chapter_title("3", "Module 1: font_analysis -- The Font Detective")

    pdf.body(
        "This is the most important module. It opens a PDF, reads every word, "
        "notes what FONT and SIZE each word is written in, then looks for words "
        "that look different from the rest. If someone pasted a sentence from "
        "another document, the font will often be subtly different -- and this "
        "module catches that."
    )

    # 3.1 config.py
    pdf.section_title("3.1  config.py -- The Settings File", "src/font_analysis/config.py")
    pdf.body(
        "Every piece of software has settings -- things like 'how different does "
        "the font need to be before we call it suspicious?' This file holds all "
        "those default values and lets you override them."
    )

    pdf.subsection("Key constant: what counts as 'too different'?")
    pdf.code_block([
        "DEFAULT_STYLE_SIMILARITY_MIN = 0.8",
        "DEFAULT_SIZE_DELTA_PT        = 0.5",
        "DEFAULT_COLOR_DELTA_E2000    = 5.0",
        "DEFAULT_KERNING_ZSCORE       = 2.5",
    ], "config.py -- default thresholds")
    exps = [
        ("DEFAULT_STYLE_SIMILARITY_MIN = 0.8",
         "Two fonts must be at least 80% similar to be considered the same family. Below 80% = suspicious."),
        ("DEFAULT_SIZE_DELTA_PT = 0.5",
         "Font size can only differ by 0.5 points before we flag it. That's smaller than 1/72 of an inch!"),
        ("DEFAULT_COLOR_DELTA_E2000 = 5.0",
         "Colour difference is measured using a special science formula. A difference of 5.0 is barely visible to the human eye but we still catch it."),
        ("DEFAULT_KERNING_ZSCORE = 2.5",
         "Kerning = the tiny gaps between letters. A Z-score of 2.5 means 'this gap is 2.5 standard deviations from normal' -- very unusual."),
    ]
    for code, exp in exps:
        pdf.code_explain(code, exp)

    pdf.ln(3)
    pdf.subsection("The LLMVisionConfig dataclass")
    pdf.body(
        "A dataclass is like a form with named boxes. This one holds all the "
        "settings needed to talk to an AI model (like Gemini 2.5 Pro)."
    )
    pdf.code_block([
        "@dataclass(slots=True)",
        "class LLMVisionConfig:",
        "    api_key: str | None = None",
        "    base_url: str = 'https://generativelanguage...'",
        "    model: str = 'gemini-2.5-pro'",
        "    font_family_aliases: dict = ...",
        "",
        "    def is_configured(self) -> bool:",
        "        return bool(self.api_key)",
    ], "config.py -- LLMVisionConfig")
    exps2 = [
        ("@dataclass(slots=True)",
         "Python decorator that turns this class into a simple data container. 'slots=True' makes it use less memory."),
        ("api_key: str | None = None",
         "The secret key needed to talk to the AI. 'str | None' means it can be a text string OR empty (None). Default is empty."),
        ("base_url: str = '...'",
         "The web address (URL) where the AI lives. We point this at Gemini's server."),
        ("model: str = 'gemini-2.5-pro'",
         "Which exact AI model to use. Like choosing 'GPT-4' vs 'GPT-3'."),
        ("def is_configured(self) -> bool:",
         "A method (function inside a class) that returns True only if an API key has been provided."),
        ("    return bool(self.api_key)",
         "bool() converts anything to True/False. An empty string or None becomes False. A real key becomes True."),
    ]
    for code, exp in exps2:
        pdf.code_explain(code, exp)

    # 3.2 models.py
    pdf.add_page()
    pdf.section_title("3.2  models.py -- The Data Shapes", "src/font_analysis/models.py")
    pdf.body(
        "Before we can write code that processes documents, we need to define "
        "SHAPES for our data -- like designing a form before people fill it in. "
        "These shapes (called dataclasses) describe exactly what information we "
        "store about each word, line, region, and page."
    )

    pdf.subsection("The hierarchy: Document -> Page -> Region -> Line -> Word -> Character")
    hierarchy = [
        ("PageRecord",     "One page of the PDF. Stores: page number, width, height, and its regions."),
        ("RegionRecord",   "A rectangle on the page: a header block, a paragraph block, a table, etc."),
        ("LineRecord",     "One line of text inside a region. Contains multiple words."),
        ("WordToken",      "One word. Stores: the text, its position (bbox), font info, confidence."),
        ("CharacterToken", "One letter. Stores: the character, its exact pixel position."),
        ("FontMetadata",   "Font details for a word: name, size, bold?, italic?, colour."),
        ("BoundingBox",    "A rectangle described by (x, y, width, height) in points."),
    ]
    for name, desc in hierarchy:
        pdf.set_fill_color(*GREY_BG)
        pdf.set_font("Courier", "B", 8.5)
        pdf.set_text_color(*TEAL)
        pdf.cell(45, 5.5, S(f"  {name}"), fill=True)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(*BLACK)
        pdf.cell(0, 5.5, S(f"  {desc}"), fill=True, ln=True)

    pdf.ln(3)
    pdf.subsection("Example: WordToken in code")
    pdf.code_block([
        "@dataclass(slots=True)",
        "class WordToken:",
        "    text: str",
        "    bbox: BoundingBox | None = None",
        "    confidence: float | None = None",
        "    font: FontMetadata | None = None",
        "    region_role: RegionRole = RegionRole.UNKNOWN",
        "    characters: list[CharacterToken] = field(default_factory=list)",
    ], "models.py -- WordToken")
    exps3 = [
        ("text: str",
         "The actual word as a Python string. e.g. 'Hello' or '$5,000'."),
        ("bbox: BoundingBox | None = None",
         "Where on the page this word sits. None if we don't know the position."),
        ("confidence: float | None = None",
         "How sure the AI is that it read this word correctly. 0.0 = not sure, 1.0 = completely sure."),
        ("font: FontMetadata | None = None",
         "All the font details for this word (name, size, colour, etc.)."),
        ("region_role: RegionRole = ...",
         "Is this word part of a HEADER? A PARAGRAPH? A TABLE? This gets filled in by layout.py."),
        ("characters: list[...] = field(default_factory=list)",
         "A list of individual letters. 'default_factory=list' means 'start with an empty list'."),
    ]
    for code, exp in exps3:
        pdf.code_explain(code, exp)

    pdf.ln(3)
    pdf.subsection("The ScoreResponse -- the final answer")
    pdf.body(
        "After analysing a document, everything gets wrapped up into one "
        "ScoreResponse object that gets printed out as JSON."
    )
    pdf.code_block([
        "@dataclass(slots=True)",
        "class ScoreResponse:",
        "    source_file: str           # path to the PDF",
        "    score: float               # 0.0 = clean, 1.0 = very suspicious",
        "    risk_level: RiskLevel      # LOW / MEDIUM / HIGH",
        "    reasoning: list[str]       # human-readable explanation",
        "    extraction: ExtractionMetadata",
        "    page_contributions: list[PageContribution]",
        "    findings: list[Finding]    # specific suspicious items found",
        "    annotated_output: str | None",
    ], "models.py -- ScoreResponse")

    # 3.3 pipeline.py
    pdf.add_page()
    pdf.section_title("3.3  pipeline.py -- The Conveyor Belt", "src/font_analysis/pipeline.py")
    pdf.body(
        "Imagine a factory conveyor belt. A PDF comes in on one end, goes "
        "through several machines (extract text, classify regions, score fonts, "
        "summarise findings), and a fraud score comes out the other end. "
        "pipeline.py is that conveyor belt -- it connects all the machines together."
    )

    pdf.subsection("The two main functions")
    funcs = [
        ("extract_and_classify(request, config)",
         "Step 1: Opens the PDF and reads all the words and their fonts. Then figures out which part of the page each word belongs to (header, paragraph, etc.)."),
        ("score_document(request, config)",
         "Step 2: Calls extract_and_classify, then sends the result to the scoring engine, then builds the final ScoreResponse with a risk level and reasoning."),
    ]
    for fname, desc in funcs:
        pdf.set_font("Courier", "B", 8)
        pdf.set_text_color(*TEAL)
        pdf.multi_cell(0, 5, S(f"  {fname}"))
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*BLACK)
        pdf.body(desc, indent=4)

    pdf.subsection("How the pipeline decides whether to use text extraction or AI vision")
    pdf.code_block([
        "def extract_and_classify(request, config):",
        "    # Step 1: Try to read text directly from the PDF",
        "    text_pages = extract_text_pages(request.pdf_path)",
        "",
        "    # Step 2: If the page has real text, use it",
        "    if page_mode_hint == PageModeHint.TEXT_BASED:",
        "        pages = text_pages",
        "",
        "    # Step 3: If the page is a scanned image, use AI vision",
        "    elif config.llm_vision.is_configured():",
        "        pages = extract_azure_di_pages(pdf_path, config.llm_vision)",
        "",
        "    # Step 4: If no AI key, use a simple pixel-alignment fallback",
        "    else:",
        "        pages = _local_alignment_fallback(pdf_path)",
    ], "pipeline.py -- extraction decision")

    exps4 = [
        ("text_pages = extract_text_pages(...)",
         "Tries to read the PDF like a text file. Works great for PDFs made by Word, Excel, etc."),
        ("if page_mode_hint == PageModeHint.TEXT_BASED:",
         "If the user told us 'this is a text PDF', skip the AI step entirely."),
        ("config.llm_vision.is_configured():",
         "Checks if an LLM_API_KEY has been provided. If yes, we can use AI vision."),
        ("extract_azure_di_pages(pdf_path, config.llm_vision)",
         "Sends the page as an image to Gemini/GPT and asks it to read all the words."),
        ("_local_alignment_fallback(pdf_path)",
         "A cheaper backup plan: look at pixel rows to detect text lines, no AI needed."),
    ]
    for code, exp in exps4:
        pdf.code_explain(code, exp)

    pdf.ln(3)
    pdf.subsection("Building the final summary with an LLM")
    pdf.body(
        "After scoring, the pipeline calls an LLM (AI) to write a plain-English "
        "explanation of WHY the document is suspicious. Think of it like asking "
        "a teacher to explain their marking."
    )
    pdf.code_block([
        "def _summarize_findings_with_openai(points, score):",
        "    api_key  = os.getenv('LLM_API_KEY')",
        "    base_url = os.getenv('LLM_BASE_URL')",
        "    model    = os.getenv('LLM_MODEL', 'gemini-2.5-pro')",
        "    client = OpenAI(api_key=api_key, base_url=base_url or None)",
        "    response = client.chat.completions.create(",
        "        model=model,",
        "        messages=[{'role': 'user', 'content': prompt}],",
        "    )",
        "    return response.choices[0].message.content",
    ], "pipeline.py -- AI summary generation")

    # 3.4 extractors/text_pdf.py
    pdf.add_page()
    pdf.section_title("3.4  extractors/text_pdf.py -- Reading Normal PDFs", "src/font_analysis/extractors/text_pdf.py")
    pdf.body(
        "When a PDF is created by Word or Excel, the text is stored digitally inside "
        "the file -- you can copy-paste it. This extractor reads that digital text "
        "directly using a library called 'pdfplumber'. It gets each word's exact "
        "position, font name, and size with no AI needed."
    )
    pdf.code_block([
        "import pdfplumber",
        "",
        "def extract_text_pages(pdf_path: Path) -> list[PageRecord]:",
        "    pages = []",
        "    with pdfplumber.open(pdf_path) as pdf:",
        "        for page in pdf.pages:",
        "            words = page.extract_words(extra_attrs=['fontname','size'])",
        "            pages.append(_build_page_record(page, words))",
        "    return pages",
    ], "extractors/text_pdf.py -- main function")
    exps5 = [
        ("import pdfplumber",
         "Load the pdfplumber library -- a free tool that can read PDF text with font info."),
        ("with pdfplumber.open(pdf_path) as pdf:",
         "'with' means: open the file, do some work, then close it automatically even if an error happens."),
        ("for page in pdf.pages:",
         "Loop through every page in the PDF. Like flipping through a book one page at a time."),
        ("page.extract_words(extra_attrs=['fontname','size'])",
         "Get every word on the page. 'extra_attrs' tells pdfplumber to also grab the font name and font size."),
        ("pages.append(_build_page_record(...))",
         "Convert the raw word data into our standard PageRecord shape and add it to the list."),
    ]
    for code, exp in exps5:
        pdf.code_explain(code, exp)

    # 3.5 extractors/azure_di.py (new LLM vision version)
    pdf.add_page()
    pdf.section_title("3.5  extractors/azure_di.py -- AI Vision for Scanned PDFs", "src/font_analysis/extractors/azure_di.py")
    pdf.body(
        "Some PDFs are just scanned images -- like a photo of a document. "
        "pdfplumber cannot read those because there's no digital text inside. "
        "Instead, we send the page image to an AI (like Gemini 2.5 Pro) and ask "
        "it to read all the words and identify their fonts. The AI is basically "
        "doing OCR (Optical Character Recognition) + font analysis at once."
    )

    pdf.subsection("Step 1: Check if the AI is configured")
    pdf.code_block([
        "def extract_azure_di_pages(pdf_path, config):",
        "    if not config.is_configured():",
        "        raise AzureExtractionError(",
        "            ErrorPayload(",
        "                error_code='llm_vision_not_configured',",
        "                message='LLM_API_KEY is required for image-based extraction.',",
        "            )",
        "        )",
    ], "azure_di.py -- configuration check")
    pdf.body(
        "Before doing any work, the function checks if an API key is available. "
        "If not, it raises an error immediately with a clear message. This is "
        "called 'fail fast' -- better to crash early with a good message than "
        "silently produce wrong results."
    )

    pdf.subsection("Step 2: Convert the PDF page to an image")
    pdf.code_block([
        "    # Open the PDF to get page sizes",
        "    with pymupdf.open(pdf_path) as doc:",
        "        for i, page in enumerate(doc):",
        "            page_size_map[i+1] = (float(page.rect.width),",
        "                                  float(page.rect.height))",
        "",
        "    # Convert each page to a PNG image at 144 DPI",
        "    rendered = rasterize_page(pdf_path, page_number=page_num, dpi=144)",
        "    buf = io.BytesIO()                    # an in-memory file",
        "    rendered.image.save(buf, format='PNG')",
        "    b64 = base64.b64encode(buf.getvalue()).decode()",
    ], "azure_di.py -- page rasterization")
    exps6 = [
        ("with pymupdf.open(pdf_path) as doc:",
         "Open the PDF with pymupdf library to read page dimensions."),
        ("page.rect.width, page.rect.height",
         "The size of the page in 'points'. 1 point = 1/72 inch."),
        ("rasterize_page(pdf_path, page_number, dpi=144)",
         "Convert one page of the PDF to a pixel image at 144 DPI (dots per inch). Higher DPI = better quality image."),
        ("buf = io.BytesIO()",
         "Create an empty in-memory file (like a RAM file). We save the image here instead of to disk."),
        ("base64.b64encode(buf.getvalue()).decode()",
         "Convert the image bytes to base64 text. This is the standard way to send image data inside JSON or API calls."),
    ]
    for code, exp in exps6:
        pdf.code_explain(code, exp)

    pdf.subsection("Step 3: Ask the AI to read the words")
    pdf.code_block([
        "    client = OpenAI(api_key=config.api_key,",
        "                    base_url=config.base_url or None)",
        "    response = client.chat.completions.create(",
        "        model=config.model,",
        "        messages=[{",
        "            'role': 'user',",
        "            'content': [",
        "                {'type': 'image_url',",
        "                 'image_url': {'url': f'data:image/png;base64,{b64}'}},",
        "                {'type': 'text', 'text': EXTRACTION_PROMPT},",
        "            ],",
        "        }],",
        "        response_format={'type': 'json_object'},",
        "    )",
    ], "azure_di.py -- LLM API call")
    exps7 = [
        ("client = OpenAI(api_key=..., base_url=...)",
         "Create an AI client. base_url lets us point to Gemini instead of OpenAI by using Gemini's OpenAI-compatible endpoint."),
        ("model=config.model",
         "Which AI model to use (e.g. 'gemini-2.5-pro')."),
        ("'type': 'image_url', 'url': f'data:image/png;base64,...'",
         "Send the page image to the AI as a base64-encoded data URL. The AI can 'see' the image."),
        ("'type': 'text', 'text': EXTRACTION_PROMPT",
         "Also send a text prompt telling the AI exactly what to look for and what JSON format to return."),
        ("response_format={'type': 'json_object'}",
         "Tell the AI: please return ONLY valid JSON, not free text. This makes it easy to parse."),
    ]
    for code, exp in exps7:
        pdf.code_explain(code, exp)

    pdf.subsection("Step 4: Parse the AI's response")
    pdf.code_block([
        "    raw  = response.choices[0].message.content or '{}'",
        "    data = json.loads(raw)",
        "    pages.append(_parse_llm_page(data, page_num, width_pt, height_pt))",
        "",
        "# If the AI fails, fall back to an empty page (don't crash!)",
        "except Exception as exc:",
        "    logger.warning('LLM extraction failed for page %d: %s', page_num, exc)",
        "    pages.append(_empty_page(page_num, width_pt, height_pt))",
    ], "azure_di.py -- response parsing")
    exps8 = [
        ("response.choices[0].message.content",
         "The AI's reply. 'choices[0]' takes the first option (there's usually only one)."),
        ("json.loads(raw)",
         "Convert the AI's text reply (which is in JSON format) into a Python dictionary."),
        ("pages.append(_parse_llm_page(...))",
         "Convert the raw dictionary into our proper PageRecord format and add it to the list."),
        ("except Exception as exc:",
         "If ANYTHING goes wrong (network error, AI timeout, bad JSON), catch the error."),
        ("pages.append(_empty_page(...))",
         "Instead of crashing, add an empty placeholder page. The pipeline continues gracefully."),
    ]
    for code, exp in exps8:
        pdf.code_explain(code, exp)

    # 3.6 layout.py
    pdf.add_page()
    pdf.section_title("3.6  layout.py -- Understanding Document Structure", "src/font_analysis/layout.py")
    pdf.body(
        "Once we have all the words, we need to understand WHERE they are on the "
        "page. A word at the top-centre is probably a HEADER. Words near the "
        "bottom are probably a FOOTER. This matters because we compare fonts "
        "WITHIN a region (not across the whole document)."
    )

    pdf.code_block([
        "def classify_regions(pages, layout_hints=None):",
        "    for page in pages:",
        "        height = page.height_pt or 792.0  # default A4 height",
        "        for region in page.regions:",
        "            top_y = region.bbox.y",
        "            # Top 15% of page = header",
        "            if top_y < height * 0.15:",
        "                region.region_role = RegionRole.HEADER",
        "            # Bottom 10% of page = footer",
        "            elif top_y > height * 0.90:",
        "                region.region_role = RegionRole.FOOTER",
        "            # Everything else = paragraph",
        "            else:",
        "                region.region_role = RegionRole.PARAGRAPH",
    ], "layout.py -- region classification")
    exps9 = [
        ("height = page.height_pt or 792.0",
         "Get the page height. '792.0' is the default (A4 paper = 792 points tall). The 'or' means: use 792 if height_pt is empty."),
        ("top_y = region.bbox.y",
         "Get the Y coordinate (vertical position) of the top of this region. Y=0 is the top of the page."),
        ("if top_y < height * 0.15:",
         "If this region starts in the top 15% of the page, it's a header. 792 * 0.15 = 118.8 points from the top."),
        ("elif top_y > height * 0.90:",
         "If this region starts in the bottom 10% of the page, it's a footer."),
        ("region.region_role = RegionRole.PARAGRAPH",
         "Everything in the middle of the page is treated as body text (paragraph)."),
    ]
    for code, exp in exps9:
        pdf.code_explain(code, exp)

    # 3.7 scoring.py
    pdf.add_page()
    pdf.section_title("3.7  scoring.py -- Turning Observations into a Number", "src/font_analysis/scoring.py")
    pdf.body(
        "This is the maths engine. It takes all the word font data and computes "
        "a SUSPICION SCORE between 0 and 1 for each line, then each region, "
        "then each page, then the whole document. The score is built from four "
        "sub-scores: STYLE (font family), SIZE, COLOR, and KERNING (letter spacing)."
    )

    pdf.subsection("The four analysis dimensions")
    dims = [
        ("Style analysis",   "W_SCORE_STYLE = 0.35",  "35%", "Are all words using the same font family? 'Arial' vs 'Courier' = mismatch."),
        ("Size analysis",    "W_SCORE_SIZE  = 0.25",  "25%", "Are all words the same font size? An outlier of +3pt is suspicious."),
        ("Color analysis",   "W_SCORE_COLOR = 0.25",  "25%", "Are all words the same colour? Even a slight RGB difference is measured."),
        ("Kerning analysis", "W_SCORE_KERNING= 0.15", "15%", "Are the gaps between letters consistent? Copied text often has different kerning."),
    ]
    for dname, code, pct, desc in dims:
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*MID_BLUE)
        pdf.cell(55, 5, S(f"  {dname} ({pct})"))
        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(*TEAL)
        pdf.cell(55, 5, S(code))
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*BLACK)
        pdf.cell(0, 5, S(desc), ln=True)

    pdf.ln(3)
    pdf.subsection("How the style score is calculated")
    pdf.code_block([
        "def _analyze_style(words, page_number):",
        "    # Count how often each font family appears",
        "    families = Counter(w.font.name for w in words if w.font)",
        "    if not families:",
        "        return 1.0, []   # no font data = assume clean",
        "",
        "    # The most common font is the 'dominant' one",
        "    dominant, dom_count = families.most_common(1)[0]",
        "    total = sum(families.values())",
        "",
        "    # Similarity = fraction of words using the dominant font",
        "    similarity = dom_count / total",
        "    return similarity, findings",
    ], "scoring.py -- style analysis")
    exps10 = [
        ("Counter(w.font.name for w in words)",
         "Counter counts how many times each font appears. Like 'Arial: 18, Courier: 2'."),
        ("families.most_common(1)[0]",
         "Get the single most common font. '[0]' gets the first result, which is a (name, count) pair."),
        ("similarity = dom_count / total",
         "If 18 out of 20 words use Arial, similarity = 18/20 = 0.9 (very similar, probably fine)."),
        ("return similarity, findings",
         "Return the score (0.0-1.0) and a list of Finding objects describing what was suspicious."),
    ]
    for code, exp in exps10:
        pdf.code_explain(code, exp)

    pdf.ln(3)
    pdf.subsection("Converting line scores to a document score")
    pdf.body(
        "Each line gets a score. Then those line scores are combined into region "
        "scores, page scores, and finally one document score. The formula gives "
        "more weight to the MAX page score (the worst page) than the average:"
    )
    pdf.code_block([
        "# W_DOC_MAX = 0.6,  W_DOC_MEAN = 0.4",
        "document_score = W_DOC_MAX  * max(page_scores)",
        "               + W_DOC_MEAN * mean(page_scores)",
        "",
        "# Convert score to risk level",
        "if document_score >= 0.75:",
        "    risk = RiskLevel.HIGH",
        "elif document_score >= 0.40:",
        "    risk = RiskLevel.MEDIUM",
        "else:",
        "    risk = RiskLevel.LOW",
    ], "scoring.py -- final document score")

    # 3.8 debug_pdf.py
    pdf.add_page()
    pdf.section_title("3.8  debug_pdf.py -- Drawing on the PDF", "src/font_analysis/debug_pdf.py")
    pdf.body(
        "After scoring, this module creates a NEW copy of the original PDF with "
        "coloured rectangles drawn around each region and word. Green = clean, "
        "Orange = medium concern, Red = high concern. This helps a human reviewer "
        "see exactly WHERE the suspicious text is on the page."
    )
    pdf.code_block([
        "# Colour map: each region role gets its own colour",
        "ROLE_COLORS = {",
        "    RegionRole.HEADER:     (100, 180, 255),  # blue",
        "    RegionRole.PARAGRAPH:  (100, 220, 100),  # green",
        "    RegionRole.TABLE:      (255, 200,  80),  # yellow",
        "    RegionRole.FOOTER:     (180, 180, 180),  # grey",
        "    ...",
        "}",
        "",
        "def render_debug_pdf(response, pdf_path, output_path):",
        "    src = pymupdf.open(pdf_path)        # open original PDF",
        "    for page in src:",
        "        _draw_region_boxes(page, ...)   # draw coloured boxes",
        "        _draw_word_boxes(page, ...)     # draw word-level boxes",
        "    _append_summary_page(src, response) # add a summary page at the end",
        "    src.save(output_path)               # save the annotated copy",
    ], "debug_pdf.py -- core render function")

    # 3.9 cli.py
    pdf.add_page()
    pdf.section_title("3.9  cli.py -- The Command You Type", "src/font_analysis/cli.py")
    pdf.body(
        "CLI stands for Command Line Interface. This is the file that lets you "
        "run the fraud detector by typing a command in your terminal. It parses "
        "the arguments you type (like --page-mode or --llm-model) and calls "
        "the pipeline."
    )
    pdf.subsection("How to use the CLI")
    pdf.code_block([
        "# Score a PDF and get JSON output",
        "python -m font_analysis score my_payslip.pdf",
        "",
        "# Score with a specific AI model",
        "python -m font_analysis score my_payslip.pdf --llm-model gemini-2.5-pro",
        "",
        "# Just draw bounding boxes without scoring",
        "python -m font_analysis annotate my_payslip.pdf -o annotated.pdf",
        "",
        "# Force image-based mode (useful for scanned documents)",
        "python -m font_analysis score scan.pdf --page-mode image-based",
    ], "Terminal commands")

    pdf.subsection("How argparse works (the argument parser)")
    pdf.code_block([
        "def create_parser():",
        "    parser = argparse.ArgumentParser(prog='font_analysis')",
        "    subparsers = parser.add_subparsers(dest='command')",
        "",
        "    # 'score' subcommand",
        "    score_p = subparsers.add_parser('score')",
        "    score_p.add_argument('pdf_path', type=Path)",
        "    score_p.add_argument('--page-mode', choices=['auto','text-based','image-based'])",
        "    score_p.add_argument('--llm-api-key', help='LLM API key')",
        "    score_p.add_argument('--llm-base-url', help='LLM base URL')",
        "    score_p.add_argument('--llm-model',   help='LLM model name')",
    ], "cli.py -- argument parser")
    exps11 = [
        ("argparse.ArgumentParser(prog='font_analysis')",
         "Create a parser. This is the thing that reads what you type and figures out what you want."),
        ("add_subparsers(dest='command')",
         "Allow multiple sub-commands like 'score' and 'annotate'. Like 'git commit' vs 'git push'."),
        ("add_argument('pdf_path', type=Path)",
         "A REQUIRED argument: the path to the PDF file. type=Path converts the text to a Path object."),
        ("add_argument('--llm-api-key', ...)",
         "An OPTIONAL argument (starts with --). If the user doesn't provide it, we fall back to the LLM_API_KEY environment variable."),
    ]
    for code, exp in exps11:
        pdf.code_explain(code, exp)

    # ── 4. Module 2: language_tool ───────────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Module 2: language_tool"
    pdf.chapter_title("4", "Module 2: language_tool -- The Spelling & Grammar Detective")

    pdf.body(
        "Real company documents (payslips, invoices, contracts) are written "
        "carefully with correct spelling and grammar. Fake documents made "
        "quickly often have mistakes. This module uses AI to check the "
        "language quality of the extracted text."
    )

    # 4.1 adi_adapter.py
    pdf.section_title("4.1  adapters/adi_adapter.py -- Extracting Text from Documents", "src/language_tool/adapters/adi_adapter.py")
    pdf.body(
        "Before we can check spelling, we need to READ the document. "
        "This adapter uses pymupdf to extract all the text from a PDF. "
        "It also guesses the document type from the filename (e.g. 'payslip.pdf' -> type = payslip)."
    )
    pdf.code_block([
        "# Keyword map: filename keywords -> document types",
        "_DOCUMENT_TYPE_KEYWORDS = {",
        "    'payslip': 'payslip',",
        "    'salary':  'payslip',",
        "    'invoice': 'invoice',",
        "    'receipt': 'receipt',",
        "}",
        "",
        "def infer_document_type(file_name: str) -> str:",
        "    name_lower = file_name.lower()",
        "    for keyword, doc_type in _DOCUMENT_TYPE_KEYWORDS.items():",
        "        if keyword in name_lower:",
        "            return doc_type",
        "    return 'unknown'",
    ], "adi_adapter.py -- document type inference")
    exps12 = [
        ("name_lower = file_name.lower()",
         "Convert the filename to lowercase so 'Payslip.pdf' and 'payslip.pdf' both match."),
        ("for keyword, doc_type in _DOCUMENT_TYPE_KEYWORDS.items():",
         "Loop through each keyword-type pair. .items() gives both the key and value together."),
        ("if keyword in name_lower:",
         "Check if the keyword appears anywhere in the filename. 'salary' in 'my_salary_slip.pdf' = True."),
        ("return 'unknown'",
         "If no keyword matched, we don't know the document type. 'unknown' is a safe fallback."),
    ]
    for code, exp in exps12:
        pdf.code_explain(code, exp)

    pdf.subsection("Extracting text with pymupdf")
    pdf.code_block([
        "async def _extract_pdf(self, request):",
        "    doc = pymupdf.open(stream=io.BytesIO(request.file_content),",
        "                       filetype='pdf')",
        "    pages = []",
        "    for page_num, page in enumerate(doc, start=1):",
        "        text = page.get_text()     # get all text on this page",
        "        pages.append(PageText(page_number=page_num, text=text))",
        "    full_text = '\\n'.join(p.text for p in pages)",
        "    return ExtractionResult(full_text=full_text, pages=pages)",
    ], "adi_adapter.py -- PDF text extraction")
    exps13 = [
        ("pymupdf.open(stream=io.BytesIO(...))",
         "Open the PDF from bytes in memory (not from a file path). BytesIO wraps the bytes as a file-like object."),
        ("for page_num, page in enumerate(doc, start=1):",
         "enumerate() adds a counter. start=1 means count pages from 1, not 0."),
        ("text = page.get_text()",
         "pymupdf's method to extract all text on a page as one big string."),
        ("full_text = '\\n'.join(p.text for p in pages)",
         "Combine all page texts into one document-wide text, with a newline between pages."),
    ]
    for code, exp in exps13:
        pdf.code_explain(code, exp)

    # 4.2 spell check
    pdf.add_page()
    pdf.section_title("4.2  analyzers/llm_spell_check.py -- AI Spell Checker", "src/language_tool/analyzers/llm_spell_check.py")
    pdf.body(
        "This sends the extracted text to an LLM (Gemini or GPT-4) with a prompt "
        "like: 'Here is a payslip. Find all the spelling mistakes. Return JSON.' "
        "The LLM replies with a list of misspelled words and their corrections."
    )
    pdf.code_block([
        "async def analyze(self, extraction: ExtractionResult):",
        "    prompt = _build_spell_prompt(extraction.full_text,",
        "                                 extraction.document_type)",
        "    response = await self._client.chat.completions.create(",
        "        model=self._model,",
        "        messages=[{'role': 'user', 'content': prompt}],",
        "        response_format={'type': 'json_object'},",
        "    )",
        "    raw = response.choices[0].message.content",
        "    score, findings = _parse_spell_score(raw, extraction.document_type, ...)",
        "    return SpellCheckerOutputV1(spell_score=score, spell_findings=findings)",
    ], "llm_spell_check.py -- main analyze method")

    pdf.subsection("Parsing the LLM's JSON response")
    pdf.code_block([
        "def _parse_spell_score(raw_json, document_type, full_text):",
        "    data = json.loads(raw_json)           # parse JSON text -> dict",
        "    total_words = data.get('total_words', 0)",
        "    misspelled  = data.get('misspelled', [])",
        "",
        "    # Trust the LLM's score if it provided one",
        "    if 'spell_score' in data:",
        "        score = max(0.0, min(1.0, float(data['spell_score'])))",
        "    else:",
        "        # Fallback: calculate it ourselves",
        "        errors = len(misspelled)",
        "        score = (total_words - errors) / total_words if total_words else 1.0",
        "    return score, findings",
    ], "llm_spell_check.py -- score parsing")
    exps14 = [
        ("data = json.loads(raw_json)",
         "Convert the LLM's text reply into a Python dict we can work with."),
        ("data.get('total_words', 0)",
         ".get() safely fetches a value. If 'total_words' is missing, return 0 as a default."),
        ("max(0.0, min(1.0, float(...)))",
         "Clamp the score between 0.0 and 1.0. The LLM might return 1.5 by mistake -- this prevents that."),
        ("score = (total_words - errors) / total_words",
         "Fallback formula: if 100 words and 3 mistakes, score = 97/100 = 0.97 (97% correct)."),
    ]
    for code, exp in exps14:
        pdf.code_explain(code, exp)

    # 4.3 grammar
    pdf.section_title("4.3  analyzers/grammar_coherence.py -- AI Grammar Checker", "src/language_tool/analyzers/grammar_coherence.py")
    pdf.body(
        "Similar to spell checking, but this asks the AI to evaluate grammar "
        "coherence: do the sentences make sense? Is the document internally "
        "consistent? It scores each page separately and also gives a global score."
    )
    pdf.code_block([
        "async def analyze_detailed(self, extraction):",
        "    pages_text = [f'Page {p.page_number}: {p.text}'",
        "                  for p in extraction.pages]",
        "    prompt = GRAMMAR_PROMPT.format(",
        "        document_type=extraction.document_type,",
        "        text='\\n'.join(pages_text)",
        "    )",
        "    # ... send to LLM ...",
        "    return _parse_response(raw, extraction.document_type)",
    ], "grammar_coherence.py -- analyze_detailed")

    # 4.4 orchestration
    pdf.add_page()
    pdf.section_title("4.4  orchestration/core.py -- Running Everything Together", "src/language_tool/orchestration/core.py")
    pdf.body(
        "The orchestrator is like a project manager. It says: "
        "'First extract the text, then run spell check, then run grammar check, "
        "then combine the results.' It runs in the correct order and handles errors."
    )
    pdf.code_block([
        "class LanguageOrchestrator:",
        "    async def run(self, request):",
        "        # Step 1: Extract text from document",
        "        extraction = await self._adi_adapter.extract(request)",
        "",
        "        # Step 2: Run spell check (in parallel with grammar check)",
        "        spell_task   = self._spell_analyzer.analyze(extraction)",
        "        grammar_task = self._grammar_analyzer.analyze_detailed(extraction)",
        "        spell_result, grammar_result = await asyncio.gather(",
        "            spell_task, grammar_task",
        "        )",
        "",
        "        # Step 3: Combine results into one score",
        "        return _merge_scores(extraction.document_type,",
        "                             spell_result, grammar_result)",
    ], "core.py -- orchestrator run method")
    exps15 = [
        ("await self._adi_adapter.extract(request)",
         "'await' pauses here until text extraction is done. This is async programming."),
        ("asyncio.gather(spell_task, grammar_task)",
         "Run BOTH spell check and grammar check AT THE SAME TIME (in parallel). Faster than doing one then the other."),
        ("_merge_scores(document_type, spell_result, grammar_result)",
         "Combine the spell score and grammar score into one final language quality score."),
    ]
    for code, exp in exps15:
        pdf.code_explain(code, exp)

    pdf.subsection("The merge formula")
    pdf.code_block([
        "def _merge_scores(document_type, spell, grammar, detail):",
        "    final = round((spell.spell_score + grammar.grammar_score) / 2, 4)",
        "",
        "    if final >= 0.85:",
        "        risk = 'low'",
        "        reason = f'Language quality score {final} indicates minimal issues.'",
        "    elif final >= 0.65:",
        "        risk = 'medium'",
        "    else:",
        "        risk = 'high'",
        "",
        "    return LanguageScoresV1(final_language_quality_score=final, risk=risk)",
    ], "core.py -- score merging")

    # 4.5 API
    pdf.section_title("4.5  api/app.py -- The HTTP Server", "src/language_tool/api/app.py")
    pdf.body(
        "Other systems in the HSBC platform can send documents to this module "
        "via HTTP (the same protocol used by websites). This file creates a "
        "FastAPI server that listens for file uploads."
    )
    pdf.code_block([
        "from fastapi import FastAPI, UploadFile, File",
        "",
        "app = FastAPI(title='Language Tool API')",
        "",
        "@app.post('/api/v1/analyze')",
        "async def analyze_document(file: UploadFile = File(...),",
        "                           adapter = Depends(get_orchestration_adapter)):",
        "    content = await file.read()          # read the uploaded file",
        "    result  = await adapter.process(",
        "        file_content=content,",
        "        file_name=file.filename,",
        "        content_type=file.content_type,",
        "    )",
        "    return result",
    ], "api/app.py -- HTTP endpoint")
    exps16 = [
        ("@app.post('/api/v1/analyze')",
         "This 'decorator' registers the function below as the handler for HTTP POST requests to /api/v1/analyze."),
        ("file: UploadFile = File(...)",
         "FastAPI automatically reads the uploaded file from the HTTP request body."),
        ("Depends(get_orchestration_adapter)",
         "Dependency injection: FastAPI calls get_orchestration_adapter() and passes the result in. Clean and testable."),
        ("content = await file.read()",
         "Asynchronously read all the file bytes. 'await' means: wait for this to finish before continuing."),
    ]
    for code, exp in exps16:
        pdf.code_explain(code, exp)

    # ── 5. Module 3: spacing_detection ──────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Module 3: spacing_detection"
    pdf.chapter_title("5", "Module 3: spacing_detection -- The Spacing Detective")

    pdf.body(
        "When someone modifies a document (deleting text, retyping amounts), "
        "the spacing between words and lines often changes subtly. This module "
        "takes a picture of the document and asks an AI to analyse whether "
        "the spacing looks natural or has anomalies."
    )

    pdf.section_title("5.1  signals.py -- Sending the Image to AI", "src/spacing_detection/signals.py")
    pdf.code_block([
        "class SpacingSignalExtractor:",
        "    def __init__(self, api_key=None, config=None):",
        "        self.cfg = config or load_config()",
        "        self.client = OpenAI(",
        "            api_key = api_key or os.environ.get('LLM_API_KEY'),",
        "            base_url= os.environ.get('LLM_BASE_URL') or None,",
        "        )",
        "        self._deployment = os.environ.get('LLM_MODEL') or self.cfg.llm.model",
        "",
        "    def extract(self, image_path):",
        "        b64 = encode_image_to_base64(image_path)  # image -> base64",
        "        response = self.client.chat.completions.create(",
        "            model=self._deployment,",
        "            messages=[..., image as base64 ...],",
        "        )",
        "        return parse_llm_json(response.choices[0].message.content)",
    ], "signals.py -- SpacingSignalExtractor")
    exps17 = [
        ("api_key or os.environ.get('LLM_API_KEY')",
         "Use the api_key passed in directly, OR read it from the LLM_API_KEY environment variable. The OR means: use the first one that's not empty."),
        ("self._deployment = os.environ.get('LLM_MODEL') or ...",
         "Similarly, the model name comes from an environment variable or from the config file."),
        ("encode_image_to_base64(image_path)",
         "Read the image file and convert it to a base64 string so it can be sent in the API call."),
        ("parse_llm_json(...)",
         "Parse the AI's JSON response into a Python data object."),
    ]
    for code, exp in exps17:
        pdf.code_explain(code, exp)

    pdf.section_title("5.2  config.yml -- YAML Config File", "src/spacing_detection/config.yml")
    pdf.body(
        "YAML is a human-friendly way to write configuration. It looks like a "
        "structured list of settings. Python reads it with the 'yaml' library."
    )
    pdf.code_block([
        "llm:",
        "  model: 'gemini-2.5-pro'  # which AI model to use",
        "  base_url: ''             # leave blank to use default",
        "  api_key: ''              # blank = use LLM_API_KEY env var",
        "",
        "scoring:",
        "  signal_weights:",
        "    header_word_spacing_irregular: 0.20   # 20% weight",
        "    body_word_spacing_irregular:   0.12   # 12% weight",
        "    character_spacing_anomaly:     0.07   # 7% weight",
        "    overall_spacing_suspicion:     0.10   # 10% weight",
    ], "config.yml -- spacing weights")
    pdf.body(
        "The signal weights tell us how much each type of spacing anomaly "
        "contributes to the final spacing suspicion score. Header spacing "
        "anomalies get more weight (0.20) because headers are highly structured."
    )

    # ── 6. Module 4: metadata_analysis ──────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Module 4: metadata_analysis"
    pdf.chapter_title("6", "Module 4: metadata_analysis -- The Hidden-Info Detective")

    pdf.body(
        "Every PDF secretly stores information about itself. Like a passport "
        "has a creation date and an issuing country, a PDF stores when it was "
        "created, what program made it, and when it was last modified. "
        "If a payslip claims to be from January but the PDF was created in "
        "March, that's suspicious!"
    )

    pdf.section_title("6.1  extractor.py -- Reading PDF Metadata", "src/metadata_analysis/extractor.py")
    pdf.code_block([
        "def extract_metadata(pdf_path: str) -> dict:",
        "    # Use pypdf to read document-level metadata",
        "    reader = PdfReader(pdf_path)",
        "    info = reader.metadata",
        "    metadata['document_metadata'] = {",
        "        'title':             info.title,",
        "        'author':            info.author,",
        "        'creator':           info.creator,    # e.g. 'Microsoft Word'",
        "        'producer':          info.producer,   # e.g. 'macOS Quartz'",
        "        'creation_date':     str(info.creation_date),",
        "        'modification_date': str(info.modification_date),",
        "    }",
        "    # Use pymupdf to read fonts, images, annotations",
        "    doc = pymupdf.open(pdf_path)",
        "    for page in doc:",
        "        metadata['font_metadata'] += _extract_page_fonts(page)",
        "    return metadata",
    ], "extractor.py -- extract_metadata")
    exps18 = [
        ("reader = PdfReader(pdf_path)",
         "Open the PDF with pypdf. pypdf is specialised in reading PDF metadata and structure."),
        ("info.creator",
         "The 'creator' field tells us what SOFTWARE made the PDF. 'Adobe Photoshop' creating a payslip is suspicious!"),
        ("info.modification_date",
         "When was the file last changed? If a March 2025 payslip was modified in April 2025, why?"),
        ("_extract_page_fonts(page)",
         "Get the list of fonts embedded in this page. Real company documents use consistent fonts."),
    ]
    for code, exp in exps18:
        pdf.code_explain(code, exp)

    # ── 7. The Tests ────────────────────────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Tests"
    pdf.chapter_title("7", "The Tests -- How We Know the Code Works")

    pdf.body(
        "Imagine building a calculator and wanting to make sure 2+2=4. "
        "You write a small program that tries 2+2 and checks the answer. "
        "That's exactly what automated tests do. Every time we change the code, "
        "we run the tests to make sure we didn't break anything. "
        "We have 222 tests -- they all passed!"
    )

    tests = [
        ("tests/test_scoring.py",        "Tests the maths engine. Makes sure font mismatches increase the score and clean documents score low."),
        ("tests/test_azure_di_extractor.py","Tests the LLM vision extractor. Uses fake (mocked) AI responses to verify the code handles them correctly."),
        ("tests/test_layout_roles.py",   "Tests that regions are classified correctly as header/paragraph/footer based on Y position."),
        ("tests/test_debug_pdf.py",      "Tests that annotated PDFs are generated with the correct number of pages and content."),
        ("tests/test_cli.py",            "Tests the command-line interface -- checks that JSON output has the right fields."),
        ("tests/test_language_e2e.py",   "End-to-end test: sends a fake document through the whole language pipeline and checks the result."),
        ("tests/test_pipeline.py",       "Tests that the pipeline handles errors gracefully (e.g. AI timeout returns null, not a crash)."),
        ("tests/test_review_fixes.py",   "Tests for specific bug fixes -- spell scoring, file size limits, error format."),
    ]
    for fname, desc in tests:
        pdf.set_x(10)
        pdf.set_fill_color(*GREY_BG)
        pdf.set_font("Courier", "B", 8)
        pdf.set_text_color(*TEAL)
        pdf.cell(85, 5.5, S(f"  {fname}"), fill=True)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(*BLACK)
        pdf.multi_cell(105, 5.5, S(f"  {desc}"), fill=True)

    pdf.ln(4)
    pdf.subsection("How a test works -- simple example")
    pdf.code_block([
        "# File: tests/test_scoring.py",
        "",
        "def test_consistent_document_scores_low():",
        "    # CREATE: a fake document where all words use Helvetica 12pt",
        "    words  = [_word('a'), _word('b'), _word('c'), _word('d')]",
        "    region = RegionRecord(region_id='r0', lines=[_line(words)])",
        "    page   = _page([region])",
        "",
        "    # ACT: run the real scoring engine on our fake data",
        "    result = score_pages([page], _config())",
        "",
        "    # ASSERT: a consistent document should score LOW",
        "    assert result.document_score < 0.4",
        "    assert result.risk_level == RiskLevel.LOW",
    ], "tests/test_scoring.py -- example test")
    exps19 = [
        ("def test_consistent_document_scores_low():",
         "Test function names always start with 'test_'. pytest finds them automatically."),
        ("words = [_word('a'), _word('b'), _word('c'), _word('d')]",
         "_word() is a helper that creates a WordToken with default Helvetica 12pt font. All the same = consistent."),
        ("result = score_pages([page], _config())",
         "Run the REAL scoring code with our fake data. No AI needed because the test data is predefined."),
        ("assert result.document_score < 0.4",
         "'assert' means: 'I promise this is true. If it's not, fail the test.' 0.4 = MEDIUM threshold."),
        ("assert result.risk_level == RiskLevel.LOW",
         "Also check the risk level label is 'low'. The test fails if it's 'medium' or 'high'."),
    ]
    for code, exp in exps19:
        pdf.code_explain(code, exp)

    # ── 8. The Changes: Azure to Gemini migration ────────────────────────
    pdf.add_page()
    pdf.current_section = "Changes Made: Azure to Gemini"
    pdf.chapter_title("8", "Changes Made: Azure to Gemini/GPT Migration")

    pdf.body(
        "The original hackathon code was built to run on Microsoft Azure's cloud. "
        "HSBC's infrastructure uses Gemini 2.5 Pro (Google's AI) or GPT-4.1 "
        "(OpenAI's AI) -- NOT Azure. We migrated every Azure-specific call to "
        "work with any OpenAI-compatible endpoint instead. This is like switching "
        "from one brand of phone charger to a universal USB-C charger that works "
        "with everything."
    )

    pdf.note(
        "The key insight: Gemini 2.5 Pro has an OpenAI-compatible API. "
        "That means by just changing the base_url and api_key, the same "
        "Python openai library works for both Gemini AND GPT-4.1!"
    )

    # Change 1: pyproject.toml
    pdf.section_title("Change 1: Remove Azure Libraries", "pyproject.toml")
    pdf.body(
        "The first thing we did was remove the two Azure-specific Python "
        "packages from the dependency list. These packages only work with "
        "Azure and would have caused errors on HSBC's servers."
    )
    pdf.subsection("BEFORE (broken on HSBC infrastructure)")
    pdf.code_block([
        "# pyproject.toml -- dependencies",
        "dependencies = [",
        "    'azure-ai-documentintelligence>=1.0.2',   # REMOVED",
        "    'azure-ai-formrecognizer',                  # REMOVED",
        "    'openai>=2.26.0',",
        "    'pymupdf>=1.27.2',",
        "    ...",
        "]",
    ], "Before: pyproject.toml")
    pdf.subsection("AFTER (works on HSBC infrastructure)")
    pdf.code_block([
        "# pyproject.toml -- dependencies",
        "dependencies = [",
        "    # Azure packages REMOVED -- using openai + pymupdf instead",
        "    'openai>=2.26.0',   # works with Gemini AND GPT-4.1 AND OpenAI",
        "    'pymupdf>=1.27.2',  # free local PDF text extraction",
        "    ...",
        "]",
    ], "After: pyproject.toml")
    pdf.body(
        "WHY: The azure-ai-documentintelligence and azure-ai-formrecognizer packages "
        "only work with Azure credentials. HSBC does not use Azure. The openai "
        "package is vendor-neutral -- it can talk to ANY OpenAI-compatible endpoint."
    )

    # Change 2: config.py
    pdf.add_page()
    pdf.section_title("Change 2: Replace Azure Config with LLM Config", "src/font_analysis/config.py")
    pdf.subsection("BEFORE")
    pdf.code_block([
        "# font_analysis/config.py -- OLD",
        "@dataclass(slots=True)",
        "class AzureDocumentIntelligenceConfig:",
        "    endpoint: str = ''     # Azure-specific URL",
        "    api_key: str = ''      # Azure-specific key",
        "    timeout_seconds: int = 30",
        "    max_retries: int = 3",
        "    model_id: str = 'prebuilt-layout'",
        "    font_addon_enabled: bool = True",
        "",
        "class RuntimeConfig:",
        "    azure_di: AzureDocumentIntelligenceConfig  # OLD field name",
    ], "Before: AzureDocumentIntelligenceConfig")
    pdf.subsection("AFTER")
    pdf.code_block([
        "# font_analysis/config.py -- NEW",
        "@dataclass(slots=True)",
        "class LLMVisionConfig:           # new, provider-agnostic name",
        "    api_key: str | None = None   # works for Gemini or GPT-4.1",
        "    base_url: str = 'https://generativelanguage.googleapis.com/v1beta/openai/'",
        "    model: str = 'gemini-2.5-pro'",
        "    font_family_aliases: dict = ...",
        "",
        "class RuntimeConfig:",
        "    llm_vision: LLMVisionConfig  # NEW field name",
    ], "After: LLMVisionConfig")
    pdf.body(
        "WHY: The old AzureDocumentIntelligenceConfig had Azure-specific fields "
        "(endpoint, model_id, font_addon_enabled) that don't apply to Gemini or GPT. "
        "LLMVisionConfig only needs api_key, base_url, and model -- the three "
        "things any LLM provider needs."
    )

    # Change 3: azure_di.py rewrite
    pdf.section_title("Change 3: Rewrite the Image Extractor", "src/font_analysis/extractors/azure_di.py")
    pdf.subsection("BEFORE -- Called Azure Document Intelligence SDK")
    pdf.code_block([
        "# azure_di.py -- OLD (Azure-specific)",
        "from azure.ai.documentintelligence import DocumentIntelligenceClient",
        "from azure.core.credentials import AzureKeyCredential",
        "",
        "client = DocumentIntelligenceClient(",
        "    endpoint=config.endpoint,",
        "    credential=AzureKeyCredential(config.api_key)",
        ")",
        "poller = client.begin_analyze_document('prebuilt-layout', document)",
        "result = poller.result()   # Azure's proprietary response format",
    ], "Before: Azure DI client")
    pdf.subsection("AFTER -- Calls any OpenAI-compatible vision endpoint")
    pdf.code_block([
        "# azure_di.py -- NEW (provider-agnostic)",
        "from openai import OpenAI",
        "",
        "client = OpenAI(",
        "    api_key=config.api_key,",
        "    base_url=config.base_url or None,   # point to Gemini or GPT",
        ")",
        "# Rasterize the page to PNG, encode as base64, send to vision AI",
        "rendered = rasterize_page(pdf_path, page_number=page_num, dpi=144)",
        "response = client.chat.completions.create(",
        "    model=config.model,",
        "    messages=[{'role':'user', 'content': [image_b64, prompt]}]",
        ")",
        "data = json.loads(response.choices[0].message.content)",
    ], "After: OpenAI-compatible vision call")
    pdf.body(
        "WHY: The Azure SDK uses Azure-specific authentication (AzureKeyCredential) "
        "and a proprietary API format (begin_analyze_document). The new code uses "
        "the standard openai library with an image sent as base64 -- this works "
        "with Gemini, GPT-4.1, or any other OpenAI-compatible vision model."
    )

    # Change 4: language_tool
    pdf.add_page()
    pdf.section_title("Change 4: Replace Azure Form Recognizer with pymupdf", "src/language_tool/adapters/adi_adapter.py")
    pdf.subsection("BEFORE -- Used Azure Form Recognizer for text extraction")
    pdf.code_block([
        "# adi_adapter.py -- OLD",
        "from azure.ai.formrecognizer import DocumentAnalysisClient",
        "from azure.core.credentials import AzureKeyCredential",
        "",
        "class AdiAdapter:",
        "    def __init__(self, endpoint, key, ...):",
        "        self.client = DocumentAnalysisClient(",
        "            endpoint=endpoint,",
        "            credential=AzureKeyCredential(key),",
        "        )",
        "    async def extract(self, request):",
        "        poller = self.client.begin_analyze_document('prebuilt-read', ...)",
        "        result = await poller.result()",
        "        return ExtractionResult(full_text=result.content, ...)",
    ], "Before: Azure Form Recognizer")
    pdf.subsection("AFTER -- Uses free local pymupdf")
    pdf.code_block([
        "# adi_adapter.py -- NEW",
        "import pymupdf   # free, no cloud needed",
        "",
        "class AdiAdapter:",
        "    def __init__(self, endpoint='', key='', *,",
        "                 api_key='', base_url='', model='gemini-2.5-pro'):",
        "        # No Azure credentials needed!",
        "        self._api_key  = api_key",
        "        self._base_url = base_url",
        "        self._model    = model",
        "",
        "    async def _extract_pdf(self, request):",
        "        doc = pymupdf.open(stream=io.BytesIO(request.file_content))",
        "        pages = [PageText(p+1, page.get_text()) for p, page in enumerate(doc)]",
        "        return ExtractionResult(full_text='\\n'.join(p.text for p in pages))",
    ], "After: pymupdf local extraction")
    pdf.body(
        "WHY: Azure Form Recognizer costs money per page and requires Azure credentials. "
        "For HSBC's use case (mostly native PDFs from borrowers), pymupdf can extract "
        "text locally at ZERO cost with no internet connection needed. Image files "
        "(less common) can optionally use LLM vision if an API key is provided."
    )

    # Change 5: env vars
    pdf.section_title("Change 5: Three Universal Environment Variables", "src/font_analysis/config.py, src/language_tool/api/dependencies.py, src/spacing_detection/signals.py")
    pdf.body(
        "Before, different modules used different environment variables for "
        "different Azure services. This was messy. Now all modules use the "
        "same three variables:"
    )

    envs = [
        ("LLM_API_KEY",  "Your API key for Gemini (Google AI) or GPT-4.1 (OpenAI). Put this in the .env file."),
        ("LLM_BASE_URL", "The web address of the AI server. For Gemini: https://generativelanguage.googleapis.com/v1beta/openai/  For OpenAI: leave blank."),
        ("LLM_MODEL",    "The exact model to use. e.g. 'gemini-2.5-pro' or 'gpt-4.1'. Defaults to 'gemini-2.5-pro'."),
    ]
    for var, desc in envs:
        pdf.set_x(10)
        pdf.set_fill_color(*CODE_BG)
        pdf.set_font("Courier", "B", 9)
        pdf.set_text_color(255, 220, 100)
        pdf.cell(45, 6, S(f"  {var}"), fill=True)
        pdf.set_fill_color(*GREY_BG)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(*BLACK)
        pdf.multi_cell(145, 6, S(f"  {desc}"), fill=True)

    pdf.ln(3)
    pdf.code_block([
        "# .env file (in the project root) -- NEVER commit this to git!",
        "LLM_API_KEY=AIzaSy...your_gemini_key_here...",
        "LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/",
        "LLM_MODEL=gemini-2.5-pro",
        "",
        "# How Python reads these:",
        "import os",
        "api_key  = os.getenv('LLM_API_KEY')    # reads from environment",
        "base_url = os.getenv('LLM_BASE_URL')",
        "model    = os.getenv('LLM_MODEL', 'gemini-2.5-pro')  # default if not set",
    ], ".env usage")

    pdf.body("BEFORE there were 8+ different Azure variables:")
    pdf.code_block([
        "# OLD -- confusing, Azure-specific",
        "AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=https://...cognitive...",
        "AZURE_DOCUMENT_INTELLIGENCE_API_KEY=...",
        "AZURE_OPENAI_ENDPOINT=https://...openai.azure.com/",
        "AZURE_OPENAI_API_KEY=...",
        "AZURE_OPENAI_DEPLOYMENT=gpt-4o",
        "AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o",
        "LANGUAGE_TOOL_ADI_ENDPOINT=...",
        "LANGUAGE_TOOL_ADI_KEY=...",
        "LANGUAGE_TOOL_FOUNDRY_ENDPOINT=...",
        "LANGUAGE_TOOL_FOUNDRY_KEY=...",
    ], "Before: 10 Azure environment variables")

    # Change 6: models.py
    pdf.add_page()
    pdf.section_title("Change 6: Rename Azure Fields in ExtractionMetadata", "src/font_analysis/models.py")
    pdf.subsection("BEFORE")
    pdf.code_block([
        "# models.py -- OLD",
        "@dataclass(slots=True)",
        "class ExtractionMetadata:",
        "    azure_timeout_seconds: int   # Azure-specific",
        "    azure_max_retries:     int   # Azure-specific",
        "    ...",
    ], "Before: azure_* field names")
    pdf.subsection("AFTER")
    pdf.code_block([
        "# models.py -- NEW",
        "@dataclass(slots=True)",
        "class ExtractionMetadata:",
        "    llm_timeout_seconds: int   # provider-agnostic",
        "    llm_max_retries:     int   # provider-agnostic",
        "    ...",
    ], "After: llm_* field names")
    pdf.body(
        "WHY: These fields describe the LLM runtime settings, not Azure settings. "
        "Renaming them makes the code honest about what it actually does."
    )

    # Change 7: spacing_detection
    pdf.section_title("Change 7: spacing_detection Models and Config", "src/spacing_detection/models.py, config.yml")
    pdf.subsection("BEFORE (spacing_detection/models.py)")
    pdf.code_block([
        "class LLMConfig:",
        "    deployment_name: str = 'gpt-4o'   # Azure deployment name",
        "    api_version: str = '2024-02-01'    # Azure API version",
        "    azure_endpoint: str = ''           # Azure-specific",
        "    api_key: str = ''",
    ], "Before: Azure-flavoured LLMConfig")
    pdf.subsection("AFTER (spacing_detection/models.py)")
    pdf.code_block([
        "class LLMConfig:",
        "    model: str = 'gemini-2.5-pro'   # standard model name",
        "    base_url: str = ''              # standard base URL",
        "    api_key: str = ''              # standard API key",
        "    temperature: float = 0.1",
        "    max_tokens: int = 4096",
    ], "After: provider-agnostic LLMConfig")

    # Change 8: tests
    pdf.add_page()
    pdf.section_title("Change 8: Fix All Broken Tests", "tests/")
    pdf.body(
        "After migrating the source code, all 8 test files still had old Azure "
        "references. We fixed each one so that all 222 tests pass."
    )

    test_changes = [
        ("test_azure_di_extractor.py",
         "Complete rewrite",
         "The old test mocked DocumentIntelligenceClient. The new test mocks openai.OpenAI and pymupdf.open instead.",
         [
             "# OLD -- mocked Azure DI SDK",
             "@patch('font_analysis.extractors.azure_di.DocumentIntelligenceClient')",
             "def test_extract(mock_client): ...",
             "",
             "# NEW -- mocks LLM client and page rasterizer",
             "@patch('font_analysis.extractors.azure_di.OpenAI')",
             "@patch('pymupdf.open')",
             "def test_extract(mock_open, mock_openai): ...",
         ]),
        ("test_scoring.py",
         "Import + constructor fix",
         "Replace AzureDocumentIntelligenceConfig with LLMVisionConfig.",
         [
             "# OLD",
             "from font_analysis.config import AzureDocumentIntelligenceConfig",
             "RuntimeConfig(azure_di=AzureDocumentIntelligenceConfig(), ...)",
             "",
             "# NEW",
             "from font_analysis.config import LLMVisionConfig",
             "RuntimeConfig(llm_vision=LLMVisionConfig(), ...)",
         ]),
        ("test_debug_pdf.py",
         "Field rename",
         "The ExtractionMetadata constructor used old azure_* field names.",
         [
             "# OLD",
             "ExtractionMetadata(azure_timeout_seconds=30, azure_max_retries=1, ...)",
             "",
             "# NEW",
             "ExtractionMetadata(llm_timeout_seconds=0, llm_max_retries=0, ...)",
         ]),
        ("test_layout_roles.py",
         "Restore _TableCellHint",
         "_TableCellHint was removed from azure_di.py during migration. Added it back.",
         [
             "# _TableCellHint added back to azure_di.py as a dataclass:",
             "@dataclass(frozen=True)",
             "class _TableCellHint:",
             "    page_number: int",
             "    bbox: BoundingBox | None",
             "    table_index: int",
             "    row_index: int",
             "    column_index: int",
         ]),
        ("test_language_e2e.py / test_pipeline.py / test_review_fixes.py",
         "Config constructor fix",
         "LanguageToolConfig no longer has Azure fields. Updated to new field names.",
         [
             "# OLD",
             "LanguageToolConfig(adi_endpoint='https://...azure...', adi_key='...',",
             "                   foundry_endpoint='...', foundry_key='...', foundry_model='gpt-4o')",
             "",
             "# NEW",
             "LanguageToolConfig(llm_key='test-key', llm_model='gpt-4o')",
         ]),
        ("test_cli.py",
         "Environment variable names",
         "The image-mode fallback test set Azure env vars to empty. Changed to LLM env vars.",
         [
             "# OLD",
             "'AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT': '',",
             "'AZURE_DOCUMENT_INTELLIGENCE_API_KEY': '',",
             "",
             "# NEW",
             "'LLM_API_KEY': '',",
             "'LLM_BASE_URL': '',",
             "'LLM_MODEL': '',",
         ]),
    ]

    for tname, change_type, reason, code_lines in test_changes:
        pdf.ln(2)
        pdf.set_fill_color(*DARK_BLUE)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*WHITE)
        pdf.cell(0, 6, S(f"  {tname}  [{change_type}]"), ln=True, fill=True)
        pdf.set_text_color(*BLACK)
        pdf.body(reason, indent=2)
        pdf.code_block(code_lines)

    # Also add _normalize_font_family restoration
    pdf.section_title("Change 9: Restore _normalize_font_family to azure_di.py", "src/font_analysis/extractors/azure_di.py")
    pdf.body(
        "The font normalization function was used in tests but got dropped during "
        "migration. We added it back so the 12 font normalization tests still pass."
    )
    pdf.code_block([
        "# Added back to azure_di.py",
        "def _normalize_font_family(font_name, aliases):",
        "    if not aliases:",
        "        return font_name",
        "    # Handle CSS font stacks: 'Arial, Helvetica, sans-serif'",
        "    if ',' in font_name:",
        "        candidates = [f.strip() for f in font_name.split(',')]",
        "        real = [c for c in candidates",
        "                if c.lower() not in GENERIC_CSS_FAMILIES]",
        "        if not real:",
        "            return font_name   # only generic keywords, return as-is",
        "        return _lookup_alias(real[0], aliases)  # map first real font",
        "    return _lookup_alias(font_name, aliases)",
    ], "azure_di.py -- restored _normalize_font_family")

    # ── 9. Quick-start guide ─────────────────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Quick Start"
    pdf.chapter_title("9", "Quick-Start Guide: Running the Code")

    pdf.body(
        "Here is the complete step-by-step guide to get this code running "
        "on a fresh computer, written for someone who has basic Python knowledge."
    )

    steps = [
        ("Step 1: Download the code",
         "git clone <repo-url>\ncd fraud-detection-main",
         "Clone the repository to your computer. 'cd' changes into that folder."),
        ("Step 2: Install the libraries",
         "pip install -e '.[dev]'",
         "This reads pyproject.toml and installs every library listed there. '-e' means 'editable' -- changes to src/ take effect immediately."),
        ("Step 3: Create your .env file",
         "# Create a file called .env in the fraud-detection-main/ folder\nLLM_API_KEY=your_gemini_api_key_here\nLLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/\nLLM_MODEL=gemini-2.5-pro",
         "Replace 'your_gemini_api_key_here' with your actual Gemini API key from Google AI Studio."),
        ("Step 4: Run the tests (check everything works)",
         "python -m pytest tests/ -q",
         "Should say '222 passed'. If some fail, check that your Python version is 3.11+."),
        ("Step 5: Score a PDF",
         "python -m font_analysis score my_document.pdf",
         "Replace my_document.pdf with any PDF on your computer. The output is JSON showing the fraud risk score."),
        ("Step 6: See the annotated PDF",
         "# The annotated PDF is created automatically at:\n# artifacts/annotated/<document_name>/<document_name>_annotated.pdf\n# Or specify your own location:\npython -m font_analysis score my_document.pdf --debug-pdf output.pdf",
         "Open the annotated PDF to see coloured boxes around each region and word."),
    ]
    for sname, code_text, explanation in steps:
        pdf.set_fill_color(*MID_BLUE)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*WHITE)
        pdf.cell(0, 6, S(f"  {sname}"), ln=True, fill=True)
        pdf.set_text_color(*BLACK)
        pdf.body(explanation, indent=2)
        pdf.code_block(code_text.split("\n"))

    # ── 10. Glossary ──────────────────────────────────────────────────────
    pdf.add_page()
    pdf.current_section = "Glossary"
    pdf.chapter_title("10", "Glossary -- Words Explained Simply")

    terms = [
        ("API",             "Application Programming Interface. A way for one program to talk to another over the internet. Like a waiter taking your order to the kitchen."),
        ("async / await",   "A way of writing code that can do multiple things at once without waiting. Like ordering food and chatting while waiting for it."),
        ("base64",          "A way of encoding any file (image, PDF) as plain text characters. Used to send files inside JSON messages."),
        ("BoundingBox",     "A rectangle that describes WHERE on a page something is: (x, y, width, height)."),
        ("CLI",             "Command Line Interface. Running a program by typing commands in a terminal/console window."),
        ("dataclass",       "A Python shortcut for creating classes that mostly just hold data (like a form with named fields)."),
        ("DPI",             "Dots Per Inch. How many pixels per inch in an image. 144 DPI = sharper than screen, good for AI vision."),
        ("environment variable","A setting stored in the operating system, not in the code. Used for secrets like API keys."),
        ("JSON",            "JavaScript Object Notation. A standard text format for data. Looks like: {\"name\": \"Alice\", \"score\": 0.85}"),
        ("kerning",         "The spacing between individual letters. 'A V' vs 'AV' -- the gap between A and V is kerning."),
        ("LLM",             "Large Language Model. An AI trained on huge amounts of text that can understand and generate language. Gemini and GPT-4 are LLMs."),
        ("OCR",             "Optical Character Recognition. Using AI to read text from images (like a scanned document)."),
        ("OpenAI-compatible","An API that follows the same format as OpenAI's API. Gemini offers this so you can use the openai Python library to call Gemini."),
        ("PDF",             "Portable Document Format. A file format for documents. Can contain real text (native) or just images (scanned)."),
        ("points (pt)",     "A unit of length. 1 point = 1/72 inch. Font sizes (12pt, 14pt) and PDF coordinates use points."),
        ("pytest",          "A Python testing framework. Finds all functions starting with 'test_' and runs them automatically."),
        ("rasterize",       "Convert a vector PDF page into a pixel image (like taking a screenshot of one page)."),
        ("regex",           "Regular Expression. A pattern for matching text. r'^[A-Z]{6}+' means '6 uppercase letters followed by +'."),
        ("risk level",      "LOW / MEDIUM / HIGH. The final verdict. LOW = probably real, HIGH = very suspicious."),
        ("Z-score",         "A statistical measure of how far a value is from the average. Z-score of 2.5 means 'unusually far from normal'."),
    ]
    cols = 2
    half = len(terms) // 2 + len(terms) % 2
    for i, (term, definition) in enumerate(terms):
        pdf.set_x(10)
        pdf.set_fill_color(*LIGHT_BLUE)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(*MID_BLUE)
        pdf.cell(35, 5.5, S(f"  {term}"), fill=True)
        pdf.set_fill_color(*GREY_BG)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*BLACK)
        pdf.multi_cell(155, 5.5, S(f"  {definition}"), fill=True)

    # ── Back cover ──────────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_fill_color(*DARK_BLUE)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_y(80)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 12, "Document Fraud Agent (A6)", ln=True, align="C")
    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 8,  "Complete Code Guide", ln=True, align="C")
    pdf.ln(10)
    pdf.set_font("Helvetica", "I", 10)
    pdf.set_text_color(180, 220, 255)
    pdf.cell(0, 7, "HSBC  |  Originations in a Box", ln=True, align="C")
    pdf.cell(0, 7, "Agent A6 -- Font / Language / Spacing / Metadata Detection", ln=True, align="C")
    pdf.ln(15)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(150, 200, 255)
    pdf.cell(0, 6, "Modules: font_analysis  *  language_tool  *  spacing_detection  *  metadata_analysis", ln=True, align="C")
    pdf.cell(0, 6, "222 tests passing  *  Zero Azure dependencies  *  Gemini 2.5 Pro / GPT-4.1 ready", ln=True, align="C")

    return pdf


if __name__ == "__main__":
    out = "OiB_A6_Complete_Guide.pdf"
    pdf = build()
    pdf.output(out)
    import os
    size_kb = os.path.getsize(out) // 1024
    print(f"Generated: {out}  ({size_kb} KB,  {pdf.page_no()} pages)")
