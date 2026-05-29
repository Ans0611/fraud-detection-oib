"""Scoring pipeline with extraction, region-role classification, and policy enforcement."""

from __future__ import annotations

import os
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from openai import OpenAI

from font_analysis.config import RuntimeConfig
from font_analysis.extractors.azure_di import AzureExtractionError, AzureLayoutHints, extract_azure_di_pages
from font_analysis.extractors.text_pdf import extract_text_pages
from font_analysis.layout import classify_regions
from font_analysis.models import (
    DocumentRequest,
    ErrorPayload,
    ExtractionMetadata,
    Finding,
    PageContribution,
    PageModeHint,
    PageRecord,
    PageType,
    RegionRole,
    RiskLevel,
    ScoreResponse,
)
from font_analysis.scoring import score_pages
from font_analysis.vision import detect_compact_text_blob_alignment, detect_line_pixel_alignment, rasterize_page

logger = logging.getLogger(__name__)

EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_CONFIGURATION_ERROR = 2

EXTRACTOR_DECISION = "pdfplumber for native-text pages plus Azure Document Intelligence or local vertical-alignment fallback for raster pages"
RASTER_FAILURE_POLICY = "fail_closed"
THRESHOLD_PROFILE_POLICY = "static_defaults_and_per_run_overrides_only"
ALIGNMENT_ANALYSIS_DPI = 144
ALIGNMENT_MIN_WORDS = 3
ALIGNMENT_TOLERANCE_RATIO = 0.12
ALIGNMENT_SEVERITY_WEIGHTS = {"low": 1.0, "medium": 1.5, "high": 2.0}
ALIGNMENT_METHOD_WEIGHTS = {
    "word_coordinate_alignment_mismatch": 0.08,
    "pixel_baseline_alignment_mismatch": 0.14,
    "compact_text_blob_alignment_mismatch": 0.18,
}
SEVERITY_RANK = {"high": 3, "medium": 2, "low": 1, "warning": 0, "info": 0}
REASONING_EXCLUDED_CODES = {"extraction_complete", "empty_region", "no_regions"}
MAX_REASONING_POINTS = 8
SUMMARY_MAX_PROMPT_POINTS = 4
SUMMARY_TERMINAL_WORDS = frozenset({
    "additionally",
    "also",
    "and",
    "because",
    "but",
    "however",
    "including",
    "moreover",
    "or",
    "plus",
    "with",
})


@dataclass(slots=True)
class PipelineFailure(Exception):
    """Exception raised for structured pipeline failures."""

    payload: ErrorPayload


def extract_and_classify(
    request: DocumentRequest,
    config: RuntimeConfig,
) -> tuple[list[PageRecord], ExtractionMetadata]:
    """Extract font evidence and classify regions without scoring.

    Returns the classified pages and extraction metadata.
    """
    extraction = ExtractionMetadata(
        extractor_decision=EXTRACTOR_DECISION,
        native_text_extractor="pdfplumber",
        raster_extractor=("llm_vision" if config.llm_vision.is_configured() else "local_vertical_alignment_fallback"),
        raster_failure_policy=RASTER_FAILURE_POLICY,
        threshold_profile_policy=THRESHOLD_PROFILE_POLICY,
        llm_timeout_seconds=0,
        llm_max_retries=0,
        page_mode_hint=request.page_mode_hint,
    )

    pages, layout_hints = _extract_pages(request, config)
    pages = classify_regions(pages, layout_hints)

    return pages, extraction


def score_document(request: DocumentRequest, config: RuntimeConfig) -> ScoreResponse:
    """Extract font evidence, classify regions, and return a scored response."""

    pages, extraction = extract_and_classify(request, config)

    scoring_result = score_pages(pages, config)
    alignment_findings_by_page = {
        page.page_number: _detect_vertical_alignment_findings(page, request.pdf_path)
        for page in pages
    }

    extraction_findings = _build_findings(pages)
    scoring_page_map = {page_score.page_number: page_score for page_score in scoring_result.page_scores}
    page_contributions: list[PageContribution] = []
    combined_page_scores: list[float] = []
    for page in pages:
        base_page_score = scoring_page_map.get(page.page_number)
        base_score = base_page_score.risk_score if base_page_score is not None else 0.0
        base_findings = list(base_page_score.findings) if base_page_score is not None else []
        alignment_findings = alignment_findings_by_page.get(page.page_number, [])
        combined_score = _combine_scores(base_score, _score_alignment_findings(alignment_findings))
        combined_page_scores.append(combined_score)
        page_contributions.append(
            PageContribution(
                page_number=page.page_number,
                page_type=page.page_type,
                score=combined_score,
                findings=base_findings + alignment_findings,
            )
        )

    alignment_findings = [finding for findings in alignment_findings_by_page.values() for finding in findings]
    document_score = max(scoring_result.document_score, max(combined_page_scores, default=0.0))
    risk_level = _risk_for_score(document_score, config)
    all_findings = extraction_findings + scoring_result.findings + alignment_findings
    reasoning = _build_reasoning(
        all_findings,
        source_file=request.pdf_path,
        score=document_score,
        risk_level=risk_level,
    )

    return ScoreResponse(
        source_file=str(request.pdf_path),
        score=document_score,
        risk_level=risk_level,
        reasoning=reasoning,
        extraction=extraction,
        page_contributions=page_contributions,
        normalized_pages=pages,
        findings=all_findings,
    )


def _extract_pages(
    request: DocumentRequest,
    config: RuntimeConfig,
) -> tuple[list[PageRecord], AzureLayoutHints | None]:
    """Run extraction adapters based on page mode and detected content.

    For ``AUTO`` mode, first runs pdfplumber to detect page types, then
    routes image-based pages to Azure DI. For explicit modes, routes
    directly to the appropriate extractor.
    """
    mode = request.page_mode_hint
    layout_hints: AzureLayoutHints | None = None

    if mode == PageModeHint.TEXT_BASED:
        return extract_text_pages(request.pdf_path), None

    if mode == PageModeHint.IMAGE_BASED:
        if not config.llm_vision.is_configured():
            return extract_text_pages(request.pdf_path), None
        pages, layout_hints = _extract_via_azure(request, config)
        return pages, layout_hints

    # AUTO or MIXED: detect per-page and route accordingly
    text_pages = extract_text_pages(request.pdf_path)
    image_page_numbers = [p.page_number for p in text_pages if p.page_type == PageType.IMAGE_BASED]

    if not image_page_numbers:
        return text_pages, None

    if not config.llm_vision.is_configured():
        return text_pages, None

    try:
        azure_pages, layout_hints = extract_azure_di_pages(
            request.pdf_path,
            config.llm_vision,
            page_numbers=image_page_numbers,
        )
    except AzureExtractionError as exc:
        raise PipelineFailure(exc.payload) from exc

    # Merge: replace image-based placeholders with Azure DI results
    azure_page_map = {p.page_number: p for p in azure_pages}
    merged: list[PageRecord] = []
    for page in text_pages:
        if page.page_type == PageType.IMAGE_BASED and page.page_number in azure_page_map:
            merged.append(azure_page_map[page.page_number])
        else:
            merged.append(page)

    return merged, layout_hints


def _extract_via_azure(
    request: DocumentRequest,
    config: RuntimeConfig,
) -> tuple[list[PageRecord], AzureLayoutHints]:
    """Submit the entire PDF to LLM vision for image-based extraction."""
    try:
        return extract_azure_di_pages(request.pdf_path, config.llm_vision)
    except AzureExtractionError as exc:
        raise PipelineFailure(exc.payload) from exc


def _build_reasoning(
    findings: list[Finding],
    *,
    source_file: Path,
    score: float,
    risk_level: RiskLevel,
) -> list[str]:
    """Construct user-facing reasoning from fraud points plus a summary."""

    reasoning = _build_fraud_points(findings)
    summary = _summarize_findings_with_openai(reasoning, source_file=source_file, score=score, risk_level=risk_level)
    if summary is None:
        summary = _fallback_summary(reasoning, risk_level)
    reasoning.append(f"Summary: {summary}")
    return reasoning


def _build_fraud_points(findings: list[Finding]) -> list[str]:
    actionable_findings = [
        finding
        for finding in findings
        if finding.severity in {"high", "medium", "low"} and finding.code not in REASONING_EXCLUDED_CODES
    ]
    actionable_findings.sort(
        key=lambda finding: (
            -SEVERITY_RANK.get(finding.severity, 0),
            finding.page_number or 0,
            finding.code,
            finding.message,
        )
    )

    points: list[str] = []
    seen_messages: set[str] = set()
    for finding in actionable_findings:
        normalized_message = finding.message.strip()
        if not normalized_message or normalized_message in seen_messages:
            continue
        seen_messages.add(normalized_message)
        points.append(normalized_message)
        if len(points) >= MAX_REASONING_POINTS:
            break

    return points


def _summarize_findings_with_openai(
    fraud_points: list[str],
    *,
    source_file: Path,
    score: float,
    risk_level: RiskLevel,
) -> str | None:
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL") or None
    deployment = os.getenv("LLM_MODEL", "gemini-2.5-pro")
    if not api_key:
        return None

    try:
        client = OpenAI(api_key=api_key, base_url=base_url)
    except Exception:
        logger.exception("LLM summary generation failed")
        return None

    prompt_points = fraud_points[:SUMMARY_MAX_PROMPT_POINTS] or ["No actionable fraud indicators identified."]
    prompt = _build_summary_prompt(prompt_points, source_file=source_file, score=score, risk_level=risk_level)
    summary = _request_summary(client, deployment=deployment, prompt=prompt)
    if _is_complete_summary(summary):
        return summary

    if len(prompt_points) > 2:
        retry_prompt = _build_summary_prompt(prompt_points[:2], source_file=source_file, score=score, risk_level=risk_level)
        retry_summary = _request_summary(client, deployment=deployment, prompt=retry_prompt)
        if _is_complete_summary(retry_summary):
            return retry_summary

    return None


def _build_summary_prompt(
    fraud_points: list[str],
    *,
    source_file: Path,
    score: float,
    risk_level: RiskLevel,
) -> str:
    return (
        "You are summarizing document fraud evidence for an investigator. "
        "Write exactly 2 concise, complete sentences totaling no more than 60 words. "
        "Use only the provided fraud points. Do not mention extraction internals, thresholds, or missing evidence. "
        "End with a full stop.\n\n"
        f"Document: {source_file.name}\n"
        f"Fraud score: {score:.3f}\n"
        f"Risk level: {risk_level.value}\n"
        f"Fraud points: {fraud_points}"
    )


def _request_summary(client: OpenAI, *, deployment: str, prompt: str) -> str | None:
    try:
        response = client.responses.create(model=deployment, input=prompt, max_output_tokens=220)
    except Exception:
        logger.exception("Azure OpenAI summary request failed")
        return None

    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    for item in getattr(response, "output", []) or []:
        for content in getattr(item, "content", []) or []:
            text = getattr(content, "text", None)
            if isinstance(text, str) and text.strip():
                return text.strip()

    return None


def _is_complete_summary(summary: str | None) -> bool:
    if not summary:
        return False

    normalized = re.sub(r"\s+", " ", summary).strip()
    if len(normalized) < 20:
        return False
    if normalized[-1] not in ".!?":
        return False

    last_word = normalized.rstrip(".!?").split()[-1].strip(",:;").lower()
    if last_word in SUMMARY_TERMINAL_WORDS:
        return False

    return True


def _fallback_summary(fraud_points: list[str], risk_level: RiskLevel) -> str:
    if not fraud_points:
        return "No actionable fraud indicators were identified in the document."
    return (
        f"The document shows {len(fraud_points)} identified fraud indicator(s), with an overall {risk_level.value} risk assessment. "
        f"The strongest concerns come from {fraud_points[0]}"
    )


def _build_findings(pages: list[PageRecord]) -> list[Finding]:
    """Generate informational findings from extraction metadata."""
    findings: list[Finding] = []
    for page in pages:
        if not page.regions:
            findings.append(
                Finding(
                    code="no_regions",
                    message=f"Page {page.page_number} yielded no extractable regions.",
                    severity="warning",
                    page_number=page.page_number,
                )
            )
        for region in page.regions:
            if not region.lines:
                findings.append(
                    Finding(
                        code="empty_region",
                        message=f"Region {region.region_id} on page {page.page_number} has no lines.",
                        severity="info",
                        page_number=page.page_number,
                        region_role=region.region_role,
                    )
                )
    if not findings:
        findings.append(
            Finding(
                code="extraction_complete",
                message="Extraction and region classification completed without issues.",
                severity="info",
            )
        )
    return findings


def _detect_vertical_alignment_findings(page: PageRecord, source_file: Path) -> list[Finding]:
    findings: list[Finding] = []
    rendered_page = None
    try:
        rendered_page = rasterize_page(source_file, page_number=page.page_number, dpi=ALIGNMENT_ANALYSIS_DPI)
    except Exception:
        rendered_page = None

    if rendered_page is not None and page.page_type == PageType.IMAGE_BASED:
        findings.extend(_detect_compact_blob_alignment_findings(page.page_number, rendered_page))

    for region in page.regions:
        for line in region.lines:
            line_words = [word for word in line.words if word.bbox is not None and word.text.strip()]
            if len(line_words) < ALIGNMENT_MIN_WORDS:
                continue
            findings.extend(_detect_word_coordinate_alignment_issues(page.page_number, line_words))

            if rendered_page is None:
                continue

            pixel_finding = _detect_pixel_baseline_alignment_issue(page.page_number, line_words, rendered_page)
            if pixel_finding is not None:
                findings.append(pixel_finding)

    return findings


def _detect_word_coordinate_alignment_issues(page_number: int, line_words: list) -> list[Finding]:
    alpha_words = [word for word in line_words if _is_alpha_word(word.text)]
    if len(alpha_words) < ALIGNMENT_MIN_WORDS:
        return []

    top_positions = [word.bbox.y for word in alpha_words if word.bbox is not None]
    bottom_positions = [word.bbox.y + word.bbox.height for word in alpha_words if word.bbox is not None]
    heights = [word.bbox.height for word in alpha_words if word.bbox is not None]
    if not top_positions or not bottom_positions or not heights:
        return []

    median_top = median(top_positions)
    median_bottom = median(bottom_positions)
    median_height = median(heights)
    tolerance = max(0.5, median_height * ALIGNMENT_TOLERANCE_RATIO)
    findings: list[Finding] = []
    for word in alpha_words:
        top_deviation = abs(word.bbox.y - median_top)
        bottom_deviation = abs((word.bbox.y + word.bbox.height) - median_bottom)
        deviation = max(top_deviation, bottom_deviation)
        if deviation <= tolerance:
            continue
        findings.append(
            Finding(
                code="word_coordinate_alignment_mismatch",
                message=f"Word '{word.text}' is vertically misaligned relative to the other words in its line.",
                severity=_severity_from_ratio(deviation / max(tolerance, 0.001)),
                page_number=page_number,
                region_role=word.region_role,
                word_bbox=word.bbox,
            )
        )
    return findings


def _detect_pixel_baseline_alignment_issue(page_number: int, line_words: list, rendered_page) -> Finding | None:
    alignment = detect_line_pixel_alignment(
        rendered_page,
        line_words=line_words,
        tolerance_ratio=ALIGNMENT_TOLERANCE_RATIO,
    )
    if alignment is None or alignment.max_deviation_px <= alignment.tolerance_px:
        return None

    return Finding(
        code="pixel_baseline_alignment_mismatch",
        message=f"Sentence '{_line_preview(line_words)}' shows vertical pixel-baseline misalignment.",
        severity=_severity_from_ratio(alignment.max_deviation_px / max(alignment.tolerance_px, 0.001)),
        page_number=page_number,
        region_role=line_words[0].region_role if line_words else RegionRole.UNKNOWN,
    )


def _score_alignment_findings(findings: list[Finding]) -> float:
    score = 0.0
    for finding in findings:
        method_weight = ALIGNMENT_METHOD_WEIGHTS.get(finding.code, 0.0)
        severity_weight = ALIGNMENT_SEVERITY_WEIGHTS.get(finding.severity, 0.0)
        score += method_weight * severity_weight
    return min(0.9, score)


def _combine_scores(base_score: float, supplemental_score: float) -> float:
    return min(1.0, 1.0 - ((1.0 - base_score) * (1.0 - supplemental_score)))


def _risk_for_score(score: float, config: RuntimeConfig) -> RiskLevel:
    if score >= config.thresholds.page_risk_high:
        return RiskLevel.HIGH
    if score >= config.thresholds.page_risk_medium:
        return RiskLevel.MEDIUM
    if score > 0:
        return RiskLevel.LOW
    return RiskLevel.UNKNOWN


def _severity_from_ratio(ratio: float) -> str:
    if ratio >= 2.0:
        return "high"
    if ratio >= 1.25:
        return "medium"
    return "low"


def _is_alpha_word(text: str) -> bool:
    return any(character.isalpha() for character in text)


def _line_preview(line_words: list) -> str:
    preview = " ".join(word.text for word in line_words[:4])
    if len(line_words) > 4:
        preview += " ..."
    return preview


def _detect_compact_blob_alignment_findings(page_number: int, rendered_page) -> list[Finding]:
    findings: list[Finding] = []
    for blob_alignment in detect_compact_text_blob_alignment(rendered_page)[:3]:
        if blob_alignment.max_deviation_px <= blob_alignment.tolerance_px:
            continue
        findings.append(
            Finding(
                code="compact_text_blob_alignment_mismatch",
                message="A compact raster-text region shows vertical guide misalignment.",
                severity=_severity_from_ratio(blob_alignment.max_deviation_px / max(blob_alignment.tolerance_px, 0.001)),
                page_number=page_number,
                region_role=RegionRole.HEADER,
            )
        )
    return findings
