"""LLM-based grammar/coherence analyzer (LWF-05 + LWF-06)."""

import json
import logging
import statistics
from pydantic import BaseModel, Field
from openai import AsyncOpenAI

from language_tool.contracts.extraction import ExtractionResult
from language_tool.contracts.language_scores import GrammarOutputV1

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a grammar and coherence analysis engine for financial documents such as \
payslips, bank statements, pension slips, invoices, and similar structured documents.

These documents are inherently tabular or list-based, so do NOT penalise:
- List-style or tabular layouts (these are expected)
- Abbreviated labels commonly used in financial documents (e.g. "DR", "CR", "PPO", "PAN")
- Numeric data, account numbers, or masked values
- Short label-value pairs without full sentence structure
- Lack of articles or prepositions in standard financial labels

You MUST flag ONLY major grammatical findings:
- Spelling errors in headings or key labels (e.g. "Pensin" instead of "Pension")
- Clearly incorrect or misleading phrasing that could cause confusion
- Sentences or instructions that are genuinely ungrammatical (not just terse)

SCORING RULES (0-to-1 scale, 1 = perfect, 0 = unintelligible):
- A spelling error in a heading or title: deduct 0.25 to 0.35 depending on severity
- A genuinely ungrammatical sentence or misleading phrasing: deduct 0.15 to 0.25 depending on severity
- It should ignore any spell check and grammar checks for signatures
- Normal financial document formatting is NOT a defect
- The score and reasoning MUST match — only deduct for issues you explicitly list

The document is provided as numbered pages. For each page, assess grammar quality \
and coherence on the strict 0-to-1 scale described above.

Return ONLY a JSON object with these fields:
- "global_score": float 0-1, overall grammar/coherence score for the whole document
- "page_scores": list of {"page_number": int, "score": float 0-1} objects
- "reasoning": list of short evidence strings explaining the scores

Do not include any explanation outside the JSON object.\
"""


class PageCoherenceScore(BaseModel):
    """Per-page coherence score."""

    page_number: int
    score: float = Field(ge=0.0, le=1.0)
    is_outlier: bool = False


class GrammarCoherenceDetail(BaseModel):
    """Internal detailed grammar/coherence result with per-page breakdown."""

    document_type: str = "unknown"
    global_score: float = Field(ge=0.0, le=1.0)
    page_scores: list[PageCoherenceScore] = Field(default_factory=list)
    outlier_pages: list[int] = Field(default_factory=list)
    reasoning: list[str] = Field(default_factory=list)


class GrammarCoherenceAnalyzer:
    """Grammar/coherence analyzer that delegates to an LLM endpoint.

    Uses the OpenAI Python SDK pointed at a Foundry / Azure OpenAI deployment.
    Implements LWF-05 (LLM grammar/coherence scoring) and LWF-06 (page-level
    comparison with outlier detection).
    """

    def __init__(
        self,
        endpoint: str,
        key: str,
        model: str,
        *,
        client: AsyncOpenAI | None = None,
    ) -> None:
        """Initialize with LLM connection parameters.

        Args:
            endpoint: Base URL for the LLM API (e.g. Gemini OpenAI-compat URL).
            key: API key for authentication.
            model: Model name (e.g. gemini-2.5-pro or gpt-4.1).
            client: Optional shared ``AsyncOpenAI`` instance.  When provided,
                *endpoint* and *key* are ignored and the caller is responsible
                for the client's lifecycle.
        """
        if client is not None:
            self._client = client
        else:
            self._client = AsyncOpenAI(
                api_key=key,
                base_url=endpoint or None,
            )
        self._model = model

    async def analyze(self, extraction: ExtractionResult) -> GrammarOutputV1:
        """Analyze grammar/coherence and return the API-level contract.

        Args:
            extraction: Canonical extraction result containing document text.

        Returns:
            Grammar output with document_type and grammar_score (0-1).
        """
        detail = await self._call_llm(extraction)
        return GrammarOutputV1(
            document_type=detail.document_type,
            grammar_score=round(detail.global_score, 4),
        )

    async def analyze_detailed(
        self, extraction: ExtractionResult
    ) -> GrammarCoherenceDetail:
        """Return full detail including per-page scores and reasoning.

        Used by the orchestration layer to extract reasoning evidence.

        Args:
            extraction: Canonical extraction result containing document text.

        Returns:
            Detailed grammar/coherence result with page breakdowns.
        """
        return await self._call_llm(extraction)

    async def _call_llm(
        self, extraction: ExtractionResult
    ) -> GrammarCoherenceDetail:
        """Shared LLM call logic for grammar/coherence analysis.

        Args:
            extraction: Canonical extraction result containing document text.

        Returns:
            Parsed and validated detail model.
        """
        document_type = extraction.document_type
        user_content = _build_user_prompt(extraction)

        logger.info(
            "Grammar/coherence analysis started for document_type=%s",
            document_type,
        )

        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0.0,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )

        raw_content = response.choices[0].message.content or ""
        logger.debug(
            "Grammar/coherence raw response for document_type=%s: %s",
            document_type,
            raw_content,
        )

        detail = _parse_response(raw_content, document_type)

        logger.info(
            "Grammar/coherence completed for document_type=%s, "
            "global_score=%.3f, outlier_pages=%s",
            document_type,
            detail.global_score,
            detail.outlier_pages,
        )

        return detail


def _build_user_prompt(extraction: ExtractionResult) -> str:
    """Build the user message with numbered page texts.

    Args:
        extraction: Extraction result containing per-page text.

    Returns:
        Formatted prompt string with page boundaries.
    """
    if not extraction.pages:
        return f"[Page 1]\n{extraction.full_text}"

    parts: list[str] = []
    for page in extraction.pages:
        parts.append(f"[Page {page.page_number}]\n{page.text}")
    return "\n\n".join(parts)


def _parse_response(raw: str, document_type: str) -> GrammarCoherenceDetail:
    """Parse the LLM JSON response into a detail model.

    Args:
        raw: Raw text response from the LLM.
        document_type: Document type for error context.

    Returns:
        Validated GrammarCoherenceDetail with outlier detection applied.

    Raises:
        ValueError: If the response cannot be parsed.
    """
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error(
            "Failed to parse LLM response as JSON for document_type=%s: %s",
            document_type,
            exc,
        )
        raise ValueError(
            f"LLM returned invalid JSON for document_type={document_type}"
        ) from exc

    global_score = _clamp(data.get("global_score", 0.0))
    reasoning = data.get("reasoning", [])

    raw_pages = data.get("page_scores", [])
    scores: list[float] = []
    page_results: list[PageCoherenceScore] = []

    for entry in raw_pages:
        score = _clamp(entry.get("score", 0.0))
        scores.append(score)
        page_results.append(
            PageCoherenceScore(
                page_number=int(entry.get("page_number", 0)),
                score=score,
            )
        )

    outlier_pages = _detect_outliers(page_results, scores)

    return GrammarCoherenceDetail(
        document_type=document_type,
        global_score=global_score,
        page_scores=page_results,
        outlier_pages=outlier_pages,
        reasoning=reasoning,
    )


def _detect_outliers(
    page_results: list[PageCoherenceScore],
    scores: list[float],
) -> list[int]:
    """Flag pages with scores more than 1 stddev below mean or below 0.5.

    Mutates ``is_outlier`` on each page result in place.

    Args:
        page_results: Page score objects to annotate.
        scores: Raw score values for statistical computation.

    Returns:
        List of outlier page numbers.
    """
    if len(scores) < 2:
        outlier_pages: list[int] = []
        for pr in page_results:
            if pr.score < 0.5:
                pr.is_outlier = True
                outlier_pages.append(pr.page_number)
        return outlier_pages

    mean = statistics.mean(scores)
    stdev = statistics.stdev(scores)
    threshold = mean - stdev

    outlier_pages = []
    for pr in page_results:
        if pr.score < 0.5 or pr.score < threshold:
            pr.is_outlier = True
            outlier_pages.append(pr.page_number)

    return outlier_pages


def _clamp(value: float) -> float:
    """Clamp a value to the 0-1 range.

    Args:
        value: Raw score value.

    Returns:
        Value clamped between 0.0 and 1.0.
    """
    return max(0.0, min(1.0, float(value)))
