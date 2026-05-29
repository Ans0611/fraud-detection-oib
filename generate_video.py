"""
generate_video.py
Generates a narrated video walkthrough of OiB_A6_Complete_Guide.pdf.
Each PDF page is rendered as an image, narration audio is generated via gTTS,
and moviepy assembles everything into OiB_A6_Walkthrough.mp4.

Run: python generate_video.py
Output: OiB_A6_Walkthrough.mp4  (~35-40 minutes, ~500 MB)
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pymupdf
from gtts import gTTS
from moviepy import AudioFileClip, ImageClip, concatenate_videoclips

PDF_PATH   = "OiB_A6_Complete_Guide.pdf"
OUTPUT_MP4 = "OiB_A6_Walkthrough.mp4"
DPI        = 150          # render quality (150 = 1240×1754 px for A4)
PAUSE_SEC  = 1.0          # silent padding appended after each narration

# ─── Per-page narration scripts (1 entry = 1 PDF page) ────────────────────────

NARRATION: list[str] = [

    # ── PAGE 1 · Cover ────────────────────────────────────────────────────────
    (
        "Welcome to the Complete Code Guide for the Fraud Detection Agent, also known as Agent A6. "
        "This agent is part of HSBC's Originations in a Box project — a system that automatically "
        "checks whether documents submitted by loan applicants are genuine or fake. "
        "In this video we will walk through all four modules of the codebase: "
        "Font Analysis, Language Tool, Spacing Detection, and Metadata Analysis, "
        "explaining every key piece of code in plain English. "
        "Even if you are learning Python for the first time, you will be able to follow along. "
        "Let's begin."
    ),

    # ── PAGE 2 · What Are We Building? ────────────────────────────────────────
    (
        "Let's start with the big picture. Imagine you work at a bank. "
        "Every day people send you documents — payslips, bank statements, invoices — "
        "to prove they earn enough money to qualify for a loan. "
        "You need to make sure those documents are real and not faked. "
        "This software is a Document Fraud Detective. It examines each document from four angles. "
        "First, the Font Detective checks whether all letters look the same style and size, "
        "because a fraudster who pastes text from another document will often use a different font. "
        "Second, the Spelling Detective checks whether the language is correct, "
        "because fake documents made quickly often have spelling or grammar mistakes. "
        "Third, the Spacing Detective checks whether the gaps between words look natural, "
        "because editing a document usually disturbs the spacing. "
        "Fourth, the Metadata Detective reads the hidden information stored inside the PDF itself, "
        "like when it was created and what software made it — "
        "a payslip created in Photoshop rather than payroll software is very suspicious."
    ),

    # ── PAGE 3 · Repo Structure ────────────────────────────────────────────────
    (
        "Before diving into the code, let's look at how the project is organised. "
        "Think of it like a building with four floors, each floor being one module. "
        "The source code lives in a folder called src. "
        "Inside that you have font_analysis for font checking, "
        "language_tool for spelling and grammar, "
        "spacing_detection for word spacing, "
        "and metadata_analysis for PDF metadata. "
        "A tests folder contains automated checks that run every time the code changes. "
        "The pyproject.toml file is like a shopping list of every Python library this project needs. "
        "The dot-env file stores secret API keys and is never shared publicly or committed to Git. "
        "The extractor.py file at the top level opens a PDF and pulls out all of its hidden metadata."
    ),

    # ── PAGE 4 · Module 1 Intro + config.py ───────────────────────────────────
    (
        "We now enter Module 1: font_analysis — the most important module in the system. "
        "Its job is to open a PDF, read every single word, note what font and size each word uses, "
        "and then find words that look different from the rest. "
        "If someone pasted a sentence copied from another document, "
        "the font will often be subtly different — and this module catches exactly that. "
        "The first file is config.py, found at src/font_analysis/config.py. "
        "Every piece of software needs settings — like how different must a font be "
        "before the system considers it suspicious? "
        "Config.py is where all those thresholds live. "
        "It defines a dataclass called LLMVisionConfig which stores "
        "the AI model name, the API key, and the server address "
        "needed to connect to Gemini or GPT-4. "
        "A dataclass is Python's way of creating a simple named container for related data, "
        "like a form with labelled fields."
    ),

    # ── PAGE 5 · config.py — is_configured ────────────────────────────────────
    (
        "Still in config.py, we see the is_configured method. "
        "This tiny function answers one question: does the user actually have a valid API key set? "
        "It checks whether the api_key field is not empty by calling Python's built-in bool function. "
        "Bool converts any value to True or False. "
        "An empty string or the special value None becomes False, meaning not configured. "
        "A real API key — a long sequence of letters and numbers — becomes True, "
        "meaning the system is ready to call the AI. "
        "This small check is important because without it, "
        "the code would try to contact the AI with no key and produce a confusing authentication error. "
        "By checking first, it can give a clear helpful message instead."
    ),

    # ── PAGE 6 · models.py ────────────────────────────────────────────────────
    (
        "Next is models.py at src/font_analysis/models.py. "
        "Before writing code that processes documents, we need to define the SHAPE of our data — "
        "like designing a form before people fill it in. "
        "These shapes are called dataclasses. "
        "The hierarchy works like this: a Document contains Pages. "
        "Each Page contains Regions — rectangular sections like a header, body text, or footer. "
        "Each Region contains Lines. Each Line contains Words. "
        "Each Word has a FontMetadata object storing the font name, size in points, "
        "whether it is bold, whether it is italic, and the text colour. "
        "This nested structure means we can always trace any suspicious word "
        "back to exactly which page, which region, and which line it came from."
    ),

    # ── PAGE 7 · pipeline.py ──────────────────────────────────────────────────
    (
        "Now let's look at pipeline.py, the central file in font_analysis. "
        "Think of a factory conveyor belt: a PDF comes in one end, "
        "passes through several processing machines, and a fraud score comes out the other end. "
        "Pipeline.py IS that conveyor belt — it connects all the machines together. "
        "There are two main functions. "
        "The first, extract_and_classify, opens the PDF, reads all words and their fonts, "
        "then figures out which part of the page each word belongs to — "
        "is it a header, footer, body text, or table cell? "
        "The second function, score_pages, takes those classified words "
        "and runs the maths to compute a suspicion score. "
        "Together these two functions form the complete pipeline "
        "from raw PDF file to a numeric fraud score."
    ),

    # ── PAGE 8 · pipeline.py — vision API call ────────────────────────────────
    (
        "Here we see the vision API call inside pipeline.py. "
        "When a PDF page is a scanned image rather than a digital document, "
        "the code uses an AI model like Gemini 2.5 Pro to read it. "
        "It sends the page as an image along with a prompt "
        "asking the AI to identify all the words and their fonts. "
        "The AI responds with a JSON object containing "
        "word positions, font names, boldness, and italic flags. "
        "This response is then parsed and converted into the same "
        "Word and FontMetadata data structures we saw in models.py. "
        "The beauty of this design is that the same processing pipeline works "
        "for both digital PDFs and scanned images — "
        "the only difference is where the words come from."
    ),

    # ── PAGE 9 · extractors/text_pdf.py ──────────────────────────────────────
    (
        "Now let's look at the text extractor for normal digital PDFs, "
        "found at src/font_analysis/extractors/text_pdf.py. "
        "When a PDF is created by Word, Excel, or payroll software, "
        "the text is stored digitally inside the file — you can actually copy and paste it. "
        "This extractor reads that digital text directly using a library called pdfplumber. "
        "For each word, pdfplumber gives us its exact position on the page as coordinates, "
        "its font name like Arial or Times New Roman, "
        "and its font size in points — a unit where 12 points equals about 4 millimetres. "
        "No AI is needed at all for this case "
        "because all the information already exists inside the PDF file. "
        "This makes it very fast — processing an entire ten-page payslip takes under one second."
    ),

    # ── PAGE 10 · extractors/azure_di.py intro ────────────────────────────────
    (
        "Some PDFs are just scanned images — like a photo taken of a printed document and saved as PDF. "
        "The text extractor we just saw cannot read those "
        "because there is no digital text inside, just pixels. "
        "For these we use the file azure_di.py, "
        "at src/font_analysis/extractors/azure_di.py. "
        "Despite the name, it no longer uses Azure. "
        "Instead it uses any AI with an OpenAI-compatible API, such as Gemini 2.5 Pro. "
        "The AI acts as both an OCR engine — reading the text from the image — "
        "and a font analyser — identifying which font each word appears to use. "
        "The first thing the code does is check whether the AI is configured: "
        "is there a valid API key? "
        "If not, the code gracefully falls back to a simpler local analysis "
        "instead of crashing with an unhelpful error."
    ),

    # ── PAGE 11 · azure_di.py — vision call detail ────────────────────────────
    (
        "Here we see the actual AI vision call in detail. "
        "The code first rasterizes the PDF page — converts it from PDF format into a PNG image. "
        "Then it encodes that image as base64, which is a way of converting binary image data "
        "into plain text characters so it can be included in a JSON message. "
        "It creates an OpenAI client pointing to the configured AI service — "
        "this could be Gemini, GPT-4, or any compatible AI. "
        "The message sent to the AI has two parts: the image data and the extraction prompt "
        "asking it to return all words with their fonts in JSON format. "
        "The response_format parameter tells the AI to always reply with valid JSON, "
        "which makes parsing reliable. "
        "The base_url parameter is the key to provider-agnosticism — "
        "by changing this one setting, the same code works with Gemini, GPT-4, "
        "or any future AI model that supports the OpenAI API format."
    ),

    # ── PAGE 12 · layout.py ───────────────────────────────────────────────────
    (
        "Once we have all the words from the PDF, "
        "we need to understand WHERE on the page each word is located. "
        "This is the job of layout.py at src/font_analysis/layout.py. "
        "A word at the top centre is probably a HEADER. "
        "Words near the bottom are probably a FOOTER. "
        "Words inside a table have a different role than flowing paragraph text. "
        "This matters because we compare fonts WITHIN a region, "
        "not across the whole document. "
        "It would be wrong to compare the large bold title font "
        "with the small body text font and call it suspicious — "
        "they are simply performing different roles on the page. "
        "The classify_regions function uses the Y-coordinate of each word — "
        "its vertical position — to decide which region it belongs to. "
        "Words in the top ten percent go to the header zone. "
        "Words in the bottom ten percent go to the footer zone. "
        "Everything in between is body text."
    ),

    # ── PAGE 13 · scoring.py ──────────────────────────────────────────────────
    (
        "Now we reach the maths engine: scoring.py at src/font_analysis/scoring.py. "
        "This is where all the font observations get turned into a single number "
        "between 0 and 1. "
        "Zero means the document looks perfectly clean and genuine. "
        "One means everything looks suspicious and likely tampered with. "
        "The overall score is built from four sub-scores with different weights. "
        "Style analysis contributes 35 percent and checks "
        "whether all words use the same font family — "
        "Arial mixed with Courier New would be suspicious. "
        "Size analysis contributes 25 percent and checks "
        "whether font sizes are consistent within each document region. "
        "Colour analysis also contributes 25 percent and checks "
        "whether all text uses the same colour — most professional documents use pure black. "
        "Kerning analysis contributes the final 15 percent and checks "
        "the spacing between individual letters, "
        "since fabricated or pasted text sometimes has unusual letter spacing."
    ),

    # ── PAGE 14 · scoring.py — risk levels ───────────────────────────────────
    (
        "The scoring code categorises the final score into three risk levels. "
        "If the overall score is below 0.3, the risk level is LOW "
        "and the document appears genuinely clean. "
        "If the score is between 0.3 and 0.6, the risk level is MEDIUM — "
        "there are anomalies worth a human reviewer looking at, "
        "but the evidence is not conclusive on its own. "
        "If the score is above 0.6, the risk level is HIGH — "
        "the document shows significant signs of tampering. "
        "These thresholds are configurable in config.py, "
        "meaning a bank could make the system more strict or more lenient "
        "depending on their specific risk appetite. "
        "For image-based scanned PDFs, the thresholds are automatically loosened "
        "because AI vision analysis is inherently less precise than direct digital extraction."
    ),

    # ── PAGE 15 · debug_pdf.py ────────────────────────────────────────────────
    (
        "After calculating the fraud score, debug_pdf.py creates a visual report. "
        "It opens the original PDF and draws coloured rectangles "
        "around every region and every suspicious word. "
        "Green rectangles mean the text looks clean. "
        "Orange rectangles mean there are medium-level concerns. "
        "Red rectangles mean the system found highly suspicious text. "
        "A human fraud investigator can open this annotated PDF "
        "and immediately see exactly which words or sections triggered the alert, "
        "rather than having to read through a long technical report. "
        "This is really important in a banking context "
        "where investigators need to quickly decide whether to escalate a case. "
        "The annotated file is saved as a completely separate new PDF — "
        "the original document is never modified."
    ),

    # ── PAGE 16 · cli.py ─────────────────────────────────────────────────────
    (
        "The cli.py file at src/font_analysis/cli.py "
        "is what lets you use the fraud detector by simply typing a command in your terminal. "
        "CLI stands for Command Line Interface. "
        "Instead of writing Python code each time, "
        "you just type something like: python -m font_analysis score payslip.pdf. "
        "The CLI parses whatever arguments you type — "
        "which AI model to use, whether the PDF is image-based or text-based, "
        "and where to save the annotated output. "
        "It then calls the pipeline with those settings "
        "and prints the fraud score as structured JSON to the screen. "
        "This JSON output is what other systems — like HSBC's loan processing pipeline — "
        "can read and act on automatically. "
        "The score subcommand produces the full JSON report. "
        "The annotate subcommand creates only the annotated visual PDF without printing JSON."
    ),

    # ── PAGE 17 · Module 2 intro + adi_adapter ────────────────────────────────
    (
        "We now move to Module 2: language_tool — the Spelling and Grammar Detective. "
        "Real professional documents — payslips, invoices, contracts — "
        "are written carefully with correct spelling and proper grammar. "
        "Fake documents made quickly often have mistakes. "
        "This module uses an AI language model to check the overall language quality "
        "of the text extracted from the document. "
        "The first step is extracting that text, handled by adi_adapter.py "
        "at src/language_tool/adapters/adi_adapter.py. "
        "Despite its name, this adapter no longer uses Azure Document Intelligence. "
        "It now uses pymupdf — a free open-source Python library — "
        "to extract all the text from the PDF. "
        "It reads each page and combines the text together into a full document string "
        "that the spell checker and grammar checker can work with."
    ),

    # ── PAGE 18 · adi_adapter — text joining ─────────────────────────────────
    (
        "Here we see the text-combining step. "
        "After extracting text from each page separately, "
        "the code joins all the pages together into one large string "
        "using a newline character between each page. "
        "This full document text is then passed to both the spell checker and the grammar checker. "
        "Having the complete text rather than just individual pages "
        "allows the AI to detect patterns that span across page boundaries — "
        "which is important for spotting copy-pasted content "
        "that may be grammatically disconnected from its surrounding text. "
        "For example, if the salary description on page one uses very formal language "
        "but page two suddenly switches to informal phrasing, "
        "the grammar analyser can flag that inconsistency."
    ),

    # ── PAGE 19 · llm_spell_check.py ─────────────────────────────────────────
    (
        "The spell checker lives at src/language_tool/analyzers/llm_spell_check.py. "
        "It sends the extracted text to an AI language model — Gemini or GPT-4 — "
        "with a carefully crafted prompt that says something like: "
        "Here is a payslip document. Find all the spelling mistakes. "
        "Return the results as JSON with a list of misspelled words and their corrections. "
        "The AI responds with a structured list, "
        "and the code parses that response into a spell score between 0 and 1. "
        "A score of 1.0 means perfect spelling with no errors found. "
        "A score of 0.5 means roughly half the checked words appear misspelled. "
        "The code also saves the specific list of misspellings "
        "so they can be included in the fraud investigation report."
    ),

    # ── PAGE 20 · grammar_coherence.py ───────────────────────────────────────
    (
        "The grammar coherence checker works similarly. "
        "It sends the document text to the AI with a prompt asking it "
        "to evaluate the overall grammatical coherence — "
        "does the text flow naturally like a genuine professional document, "
        "or does it feel disconnected and awkward "
        "like text that has been modified or stitched together from different sources? "
        "The AI returns a score per page and one overall global score. "
        "It also returns a list of reasoning notes — brief explanations of "
        "why certain sections seemed unusual. "
        "For example, it might note that a salary figure is expressed "
        "in an unusual way compared to standard payslip formatting, "
        "or that a sentence abruptly changes tense in the middle."
    ),

    # ── PAGE 21 · orchestration/core.py ──────────────────────────────────────
    (
        "The orchestrator at src/language_tool/orchestration/core.py "
        "is like a project manager. "
        "It coordinates the entire language analysis workflow in the correct order. "
        "First it extracts the text from the document. "
        "Then it runs the spell checker. "
        "Then it runs the grammar coherence checker. "
        "Finally it combines both results into a single language quality score. "
        "The async and await keywords you see throughout this file "
        "are Python's way of doing multiple tasks efficiently. "
        "While waiting for the AI to respond to the spell-check request, "
        "the code can handle other incoming documents "
        "rather than just sitting idle. "
        "This makes the system much faster when processing many documents simultaneously."
    ),

    # ── PAGE 22 · api_server.py ───────────────────────────────────────────────
    (
        "The API server file exposes the language analysis as a web service — "
        "a URL that other systems can call over the internet. "
        "The at-sign app.post decorator tells the web framework "
        "that when an HTTP POST request arrives at the address slash api slash v1 slash analyze, "
        "run this particular function. "
        "The function receives the uploaded file, reads its bytes, "
        "passes them to the orchestrator, and returns the language quality score as JSON. "
        "This is exactly how HSBC's loan processing pipeline uses the fraud detector — "
        "it uploads a document file to this URL and gets back a fraud assessment in return. "
        "The web framework used here is FastAPI, "
        "which automatically handles file uploads, JSON formatting, and error responses."
    ),

    # ── PAGE 23 · Module 3 — spacing_detection ────────────────────────────────
    (
        "Module 3 is spacing_detection — the Spacing Detective. "
        "When someone modifies a document — for example retyping a salary amount — "
        "the spacing between the remaining words and lines often changes subtly. "
        "A legitimate document created by payroll software "
        "will have perfectly uniform spacing because a computer generated it. "
        "A tampered document will have slightly irregular spacing "
        "because a human re-typed or pasted new content. "
        "The SpacingSignalExtractor in signals.py takes a picture of each document page "
        "and sends it to an AI with a prompt asking: "
        "does the spacing in this document look natural and uniform, "
        "or are there anomalies? "
        "The AI returns its assessment, which is added to the overall fraud evaluation."
    ),

    # ── PAGE 24 · Module 4 — metadata_analysis ────────────────────────────────
    (
        "Module 4 is metadata_analysis — the Hidden Information Detective. "
        "Every PDF file secretly stores information about itself, called metadata. "
        "This includes when the document was created, "
        "what software program created it, who the author was, and when it was last modified. "
        "If a payslip claims to be from January "
        "but the PDF metadata shows it was created in March, that is suspicious. "
        "If a payslip says it was generated by payroll software called Sage "
        "but the metadata shows it was created in Adobe Photoshop — "
        "which is image editing software — that is extremely suspicious. "
        "The extractor.py file in this module reads all this hidden metadata "
        "and converts it into a structured report "
        "that becomes part of the overall fraud assessment."
    ),

    # ── PAGE 25 · Tests ───────────────────────────────────────────────────────
    (
        "Testing is how we know the code actually works correctly. "
        "Imagine building a calculator and wanting to be sure that two plus two equals four. "
        "You would write a small program that tries that calculation and checks the answer. "
        "That is exactly what automated tests do. "
        "Every time we change the code, we run all the tests "
        "to make sure nothing got broken. "
        "This project has 222 tests and they all pass. "
        "The test files live in the tests folder. "
        "test_scoring.py makes sure the maths engine gives the right fraud scores "
        "for known clean and known tampered inputs. "
        "test_azure_di_extractor.py verifies the AI vision extractor "
        "handles both successful responses and error cases correctly. "
        "test_cli.py makes sure the command line interface accepts the right arguments "
        "and produces properly formatted JSON output. "
        "test_review_fixes.py covers the language tool's spell and grammar scoring logic."
    ),

    # ── PAGE 26 · Changes intro — Azure to Gemini ─────────────────────────────
    (
        "We now come to the most significant recent change in this codebase: "
        "the migration from Microsoft Azure to Gemini 2.5 Pro and GPT-4.1. "
        "The original fraud detection agent was built during a hackathon "
        "designed to run on Microsoft's Azure cloud platform. "
        "However, HSBC's infrastructure uses Google's Gemini 2.5 Pro and OpenAI's GPT-4.1 — "
        "NOT Azure. "
        "So we had to migrate every Azure-specific API call "
        "to work with a provider-agnostic interface instead. "
        "The key insight that made this clean migration possible "
        "is that Gemini 2.5 Pro has an OpenAI-compatible API. "
        "This means that by just changing two settings — the base_url and the api_key — "
        "the exact same code can now talk to Gemini, GPT-4, or any future AI provider. "
        "Think of it like switching from a proprietary phone charger "
        "to a universal USB-C charger that works with everything."
    ),

    # ── PAGE 27 · Change 2 — LLMVisionConfig ──────────────────────────────────
    (
        "Change 2 was replacing the Azure-specific configuration class "
        "with a provider-agnostic one. "
        "Before the migration, there was a class called AzureDocumentIntelligenceConfig "
        "with Azure-specific fields like endpoint, model_id for Azure's prebuilt-layout model, "
        "and font_addon_enabled which was an Azure-specific feature toggle. "
        "After the migration, this was replaced with LLMVisionConfig "
        "which has just three fields: api_key, base_url, and model. "
        "These three fields work with any AI provider. "
        "The api_key is your secret authentication token. "
        "The base_url tells the code where to send requests — "
        "for Gemini this is Google's API endpoint, for GPT-4 it is OpenAI's endpoint. "
        "And model specifies which AI model to use, such as gemini-2.5-pro."
    ),

    # ── PAGE 28 · Change 3 — vision call ──────────────────────────────────────
    (
        "Change 3 was replacing the Azure Document Intelligence API call "
        "with an OpenAI-compatible vision call. "
        "Before the migration, the code used Azure's proprietary Python SDK "
        "with classes like DocumentIntelligenceClient "
        "that only work with Azure services. "
        "After the migration, the code uses the standard openai Python library "
        "which works with any compatible AI service. "
        "The new code creates a client pointing to the configured base_url, "
        "rasterizes the PDF page to a PNG image, "
        "encodes it as base64 text, "
        "and sends it to the AI along with the extraction prompt. "
        "The AI returns a JSON response containing all the words it could read "
        "and their font information. "
        "This approach works identically with Gemini, GPT-4, "
        "or any local AI model that implements the OpenAI API format."
    ),

    # ── PAGE 29 · Change 4 — Form Recognizer → pymupdf ───────────────────────
    (
        "Change 4 was replacing Azure Form Recognizer with pymupdf "
        "for text extraction in the language_tool module. "
        "Before the migration, the code used DocumentAnalysisClient "
        "from Azure's Form Recognizer service to extract text from PDFs. "
        "This required an active Azure subscription and charges per page processed. "
        "After the migration, the code uses pymupdf, "
        "which is a free, open-source Python library. "
        "Pymupdf reads text directly from digital PDFs just as fast "
        "but with no external API calls, no per-page costs, and no Azure dependency. "
        "The extracted text is identical in quality for digital PDFs "
        "because both approaches are reading the same underlying digital content "
        "that was embedded in the file when it was created."
    ),

    # ── PAGE 30 · Change 5 — env vars ─────────────────────────────────────────
    (
        "Change 5 dramatically simplified the environment variables — "
        "the secret settings stored in the dot-env file. "
        "Before the migration, you needed ten different environment variables "
        "for all the different Azure services: "
        "the Azure Document Intelligence endpoint and API key, "
        "the Azure OpenAI endpoint, key, and deployment name, "
        "the Azure Form Recognizer endpoint and key, and so on. "
        "After the migration, you need just three variables: "
        "LLM_API_KEY for your Gemini or OpenAI authentication key, "
        "LLM_BASE_URL for the server address, "
        "and LLM_MODEL for the model name like gemini-2.5-pro. "
        "This simplification makes setup dramatically easier — "
        "especially for new team members setting up the project for the first time."
    ),

    # ── PAGE 31 · Change 6 — field rename ─────────────────────────────────────
    (
        "Change 6 was renaming fields in the ExtractionMetadata dataclass. "
        "Before the migration, the metadata tracking class had fields named "
        "azure_timeout_seconds and azure_max_retries — "
        "names that are specific to Azure. "
        "After the migration, these were renamed to "
        "llm_timeout_seconds and llm_max_retries. "
        "The names now correctly reflect that these settings apply "
        "to any LLM provider, not just Azure. "
        "This is a small change but important for code clarity — "
        "future developers reading the code will not be confused "
        "by Azure-specific references in a codebase "
        "that no longer has any Azure dependency."
    ),

    # ── PAGE 32 · Change 8 — fixing tests ────────────────────────────────────
    (
        "Change 8 was fixing all eight test files "
        "that still had old Azure references after the source code migration. "
        "Tests are critical — if they break, we lose our safety net. "
        "For test_azure_di_extractor.py, the entire test class was rewritten. "
        "The old tests mocked the Azure DocumentIntelligenceClient class. "
        "The new tests mock openai.OpenAI and pymupdf.open instead — "
        "the two libraries that the new code actually uses. "
        "Mock objects are fake versions of real objects used in tests "
        "so that tests run fast and cheaply without making real API calls. "
        "The test creates a fake AI response with predetermined word data, "
        "runs the extractor, and checks that it produces the correct output. "
        "This approach tests the real logic without needing an actual AI subscription."
    ),

    # ── PAGE 33 · remaining test fixes + Change 9 ─────────────────────────────
    (
        "The remaining test fixes updated the LanguageToolConfig constructor calls "
        "across multiple test files. "
        "Before the migration, creating a config required passing six Azure-specific parameters. "
        "After the migration, you just pass llm_key and llm_model. "
        "The CLI test was also updated — it used to set Azure environment variables to empty strings "
        "to test the fallback behaviour for image-only documents. "
        "Now it sets the three LLM variables to empty strings instead. "
        "Change 9 restored two functions that were accidentally dropped during the migration. "
        "The first, _normalize_font_family, handles CSS font stack notation "
        "like Arial comma Helvetica comma sans-serif "
        "and collapses it down to just the first real font family, Arial. "
        "The second, _TableCellHint, is a dataclass needed by layout.py "
        "for detecting and classifying table cells within the document layout."
    ),

    # ── PAGE 34 · Quick Start ─────────────────────────────────────────────────
    (
        "Let's look at the complete step-by-step guide to running this code "
        "on a fresh computer. "
        "Step 1: Clone the repository to your computer using git clone, "
        "then navigate into the project folder with cd fraud-detection-main. "
        "Step 2: Install all the required libraries "
        "using pip install -e with the dev option in square brackets. "
        "The -e flag means editable mode, so any changes you make to the source code "
        "take effect immediately without reinstalling. "
        "Step 3: Create a dot-env file in the project root "
        "with your three API variables: LLM_API_KEY, LLM_BASE_URL, and LLM_MODEL. "
        "Step 4: Run the fraud detector by typing "
        "python -m font_analysis score followed by the path to your PDF file. "
        "The output will be a JSON object with the fraud score, risk level, "
        "detailed findings, and the path to the annotated visual PDF."
    ),

    # ── PAGE 35 · Glossary ────────────────────────────────────────────────────
    (
        "Let's go through the key technical terms used throughout this codebase. "
        "API stands for Application Programming Interface — "
        "a way for one program to talk to another over the internet, "
        "like a waiter taking your order to the kitchen. "
        "Async and await are Python keywords for writing code that can handle "
        "multiple tasks at once without waiting for each one to finish. "
        "Base64 is a way of encoding any binary file as plain text characters "
        "so it can be sent inside a JSON message — used here to send page images to the AI. "
        "A BoundingBox is a rectangle describing where on a page something is located. "
        "A dataclass is Python's simple named container for related data. "
        "An LLM, or Large Language Model, is an AI like Gemini or GPT-4 "
        "that understands and generates human language. "
        "PyMuPDF is the Python library used to read and write PDF files. "
        "OCR stands for Optical Character Recognition — reading text from an image."
    ),

    # ── PAGE 36 · Back Cover ──────────────────────────────────────────────────
    (
        "We have now covered every module and every major file "
        "in the Fraud Detection Agent A6 codebase. "
        "To summarise: the system has four detection modules. "
        "Font Analysis checks font consistency across the document. "
        "Language Tool checks spelling and grammar quality. "
        "Spacing Detection checks whether word and line spacing looks natural. "
        "Metadata Analysis checks the hidden information stored in the PDF file itself. "
        "The system runs 222 automated tests which all pass. "
        "It has zero Azure dependencies, "
        "meaning it runs cleanly on HSBC's infrastructure "
        "using Gemini 2.5 Pro or GPT-4.1. "
        "The code is well structured, thoroughly tested, "
        "and ready for production deployment "
        "for HSBC's primary use case of digitally created financial documents."
    ),

    # ── PAGE 37 · Appendix Cover ──────────────────────────────────────────────
    (
        "We now move to the Appendix — a detailed analysis of the migration's impact. "
        "This section answers the critical business question: "
        "does switching from Azure to Gemini degrade the performance "
        "of the fraud detection agent? "
        "The short answer is: it depends entirely on the type of document. "
        "For digital PDFs, which represent the vast majority of financial documents "
        "submitted to banks, there is absolutely no degradation whatsoever. "
        "For scanned physical documents — which are a minority case — "
        "there are some limitations that are worth understanding and planning for. "
        "This appendix covers seven benefits of the migration, "
        "six identified issues, "
        "three recommended targeted fixes, "
        "and a final risk assessment to guide deployment decisions."
    ),

    # ── PAGE 38 · Chapter 11 — Executive Summary ──────────────────────────────
    (
        "The executive summary table shows, component by component, "
        "the impact of the migration. "
        "The key finding is that for HSBC's primary workload — "
        "digitally created payslips, bank statements, and invoices — "
        "there is zero functional degradation. "
        "The pdfplumber text extractor works exactly as well as before. "
        "The font consistency scoring, language analysis, "
        "and all metadata checks are unaffected. "
        "The performance loss is entirely confined to scanned image-based documents. "
        "For those, the font size and colour scoring dimensions are no longer populated "
        "because the AI vision prompt does not currently ask for that information. "
        "The language checker also returns empty results for image-only files "
        "because it relies on pymupdf text extraction "
        "which cannot read text from scanned images."
    ),

    # ── PAGE 39 · Chapter 12 — Benefits ───────────────────────────────────────
    (
        "There are seven concrete benefits from this migration. "
        "First and most important: the system now runs on HSBC's actual infrastructure. "
        "The original code required Azure credentials that HSBC does not have. "
        "Now it runs on any server with Gemini or OpenAI access. "
        "Second: the cost structure is more predictable "
        "because Azure's per-page API pricing is eliminated for digital PDFs. "
        "Third: configuration was simplified from ten environment variables down to three. "
        "Fourth: vendor lock-in was eliminated — "
        "switching from Gemini to GPT-4 or any future AI is now a one-line config change. "
        "Fifth: processing speed improved for text PDFs "
        "because local pymupdf extraction replaces Azure round-trip API calls. "
        "Sixth: the code is more maintainable without Azure SDK quirks and version conflicts. "
        "Seventh: the hackathon code is now production-ready for the HSBC environment."
    ),

    # ── PAGE 40 · Chapter 13 — Issues ─────────────────────────────────────────
    (
        "There are six identified issues from the migration, "
        "all of them confined to the scanned image PDF path. "
        "The highest severity issue is that font SIZE and COLOR scoring "
        "are completely blind for image-based PDFs. "
        "The AI vision prompt currently only asks the AI to return "
        "font name, boldness, and italic flag. "
        "It does not ask for size or colour. "
        "Size and colour together account for 50 percent of the total fraud score weight. "
        "So for scanned documents, the system is effectively running at half capacity. "
        "The second high-severity issue is that language analysis "
        "returns empty results for image-only files "
        "because pymupdf cannot extract text from scanned images. "
        "The third issue is slower response times for image pages — "
        "3 to 8 seconds per page with Gemini versus under 2 seconds with Azure's "
        "specialised document intelligence service."
    ),

    # ── PAGE 41 · Chapter 13 continued — latency context ─────────────────────
    (
        "To give more context on the latency issue: "
        "Gemini 2.5 Pro is a general-purpose vision model "
        "with typical response times of 3 to 8 seconds per page for document images. "
        "However, for text PDFs — HSBC's primary use case — "
        "latency is actually LOWER than before "
        "because the code now uses local pdfplumber processing "
        "which completes in under 100 milliseconds. "
        "No API call needed at all for digital documents. "
        "So the net effect for HSBC overall is faster processing, "
        "with the caveat that the minority case of scanned documents "
        "takes somewhat longer per page. "
        "The other three lower-severity issues are: "
        "table detection accuracy may be reduced since Azure was specifically trained on documents, "
        "font family aliases may need manual tuning, "
        "and OCR accuracy depends on Gemini's general vision performance "
        "rather than a specialised document AI."
    ),

    # ── PAGE 42 · Chapter 14 — Fix 1 ──────────────────────────────────────────
    (
        "Here are the three recommended fixes to close the identified gaps. "
        "Fix 1 is the highest priority: "
        "extend the LLM vision prompt to include font size and colour. "
        "This is a small change — just 3 extra lines in the prompt "
        "and 2 extra lines in the response parser. "
        "The current prompt asks the AI to return text position, font name, is_bold, and is_italic "
        "for each word. "
        "The fix adds two more requested fields: "
        "font_size_pt for the estimated font size in points, "
        "and color_hex for the text colour as a hex code like hash-000000 for black. "
        "With these two fields populated, "
        "the SIZE and COLOR scoring dimensions are fully restored, "
        "bringing the scanned document fraud detection back up to full strength. "
        "The file to edit is src/font_analysis/extractors/azure_di.py."
    ),

    # ── PAGE 43 · Chapter 14 — Fix 2 + Fix 3 ─────────────────────────────────
    (
        "Fix 2 is connecting the LLM OCR fallback for image files in the language tool. "
        "The skeleton code for this already exists in adi_adapter.py — "
        "there is a method called _extract_image that was written but never connected. "
        "When a PDF contains no extractable text, the code should detect this "
        "and fall back to sending the page images to the AI with an OCR prompt. "
        "This would restore language spell and grammar analysis for scanned documents. "
        "The file to edit is src/language_tool/adapters/adi_adapter.py. "
        "Fix 3 updates the font size normalisation logic "
        "to use the AI's estimated values rather than returning None for image pages. "
        "Together, these three fixes — extending the vision prompt, "
        "connecting the OCR fallback, and using estimated sizes — "
        "would bring scanned document analysis up to near-full capability "
        "without adding any Azure dependencies back into the codebase."
    ),

    # ── PAGE 44 · Chapter 15 — Risk Assessment + Final Verdict ───────────────
    (
        "The final risk assessment table summarises deployment recommendations "
        "by document type. "
        "For digital PDFs — payslips, bank statements, and invoices generated by software — "
        "which represent approximately 90 percent of HSBC's submission volume, "
        "the verdict is DEPLOY NOW. "
        "There is zero degradation for this use case "
        "and the system is fully ready for production. "
        "For scanned PDFs submitted by customers — about 10 percent of volume — "
        "the verdict is DEPLOY AND TRACK. "
        "The system will still flag many fraud indicators "
        "through font family and kerning analysis, "
        "but font size, colour scoring, and language analysis will be absent. "
        "For image files in JPEG or PNG format, the verdict is PLAN AHEAD — "
        "implement the three recommended fixes before relying on this path. "
        "Overall, this migration is a clear positive step. "
        "It makes the system deployable on HSBC's actual infrastructure, "
        "dramatically simpler to configure, "
        "and far more flexible for the future. "
        "Thank you for watching the complete walkthrough of the Fraud Detection Agent A6."
    ),
]


# ─── Core generation logic ─────────────────────────────────────────────────────

def render_page_to_png(doc: pymupdf.Document, page_index: int, dpi: int, out_path: str) -> None:
    page = doc[page_index]
    mat  = pymupdf.Matrix(dpi / 72, dpi / 72)
    pix  = page.get_pixmap(matrix=mat, alpha=False)
    pix.save(out_path)


def make_audio(text: str, out_path: str) -> None:
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(out_path)


def build_clip(img_path: str, audio_path: str, pause: float) -> ImageClip:
    audio = AudioFileClip(audio_path)
    clip  = ImageClip(img_path, duration=audio.duration + pause)
    return clip.with_audio(audio)


def main() -> None:
    assert len(NARRATION) == 44, f"Expected 44 narrations, got {len(NARRATION)}"

    doc = pymupdf.open(PDF_PATH)
    assert doc.page_count == 44, f"PDF has {doc.page_count} pages, expected 44"

    work_dir = Path(tempfile.mkdtemp(prefix="oib_video_"))
    print(f"Working directory: {work_dir}")

    clips: list[ImageClip] = []

    for i in range(44):
        page_num = i + 1
        img_path   = str(work_dir / f"page_{page_num:02d}.png")
        audio_path = str(work_dir / f"page_{page_num:02d}.mp3")

        print(f"  [{page_num:02d}/44] Rendering page …", end=" ", flush=True)
        render_page_to_png(doc, i, DPI, img_path)
        print("done | Generating audio …", end=" ", flush=True)
        make_audio(NARRATION[i], audio_path)
        print("done | Building clip …", end=" ", flush=True)
        clip = build_clip(img_path, audio_path, PAUSE_SEC)
        clips.append(clip)
        print(f"done  ({clip.duration:.1f}s)")

    doc.close()

    print("\nConcatenating all clips …")
    final = concatenate_videoclips(clips, method="compose")

    total_min = final.duration / 60
    print(f"Total duration: {total_min:.1f} minutes  ({final.duration:.0f}s)")
    print(f"Writing {OUTPUT_MP4} …")

    final.write_videofile(
        OUTPUT_MP4,
        fps=24,
        codec="libx264",
        audio_codec="aac",
        logger="bar",
    )

    print(f"\nDone!  Saved: {OUTPUT_MP4}")

    # clean up temp files
    shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
