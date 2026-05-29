"""ORCH-01 — Orchestration core combining spell-check and grammar/coherence analyzers."""

import asyncio
import logging
import time

from openai import AsyncOpenAI

from language_tool.adapters.adi_adapter import AdiAdapter
from language_tool.analyzers.base import SpellCheckAnalyzer
from language_tool.analyzers.grammar_coherence import (
    GrammarCoherenceAnalyzer,
    GrammarCoherenceDetail,
)
from language_tool.analyzers.spell_check_router import SpellCheckRouter
from language_tool.config import LanguageToolConfig
from language_tool.contracts.extraction import ExtractionRequest, ExtractionResult
from language_tool.contracts.language_scores import (
    GrammarOutputV1,
    LanguageScoresV1,
    SpellCheckerOutputV1,
)

logger = logging.getLogger(__name__)


def _build_llm_client(config: LanguageToolConfig) -> AsyncOpenAI:
    """Create a shared ``AsyncOpenAI`` client from config."""
    return AsyncOpenAI(
        api_key=config.llm_key,
        base_url=config.llm_endpoint or None,
    )


class LanguageOrchestrator:
    """Language analysis module entry-point.

    Receives a raw uploaded file, extracts text via ADI, then runs
    spell-check and grammar/coherence analyzers in parallel.

    Args:
        config: Runtime configuration for the language tool pipeline.
        spell_analyzer: Optional spell-check analyzer to use instead of building from config.
        grammar_analyzer: Optional grammar/coherence analyzer to use instead of building from config.
        llm_client: Optional shared LLM client.  When omitted a new one is created.
        adi_adapter: Optional ADI adapter.  When omitted a new one is created from config.
    """

    def __init__(
        self,
        config: LanguageToolConfig,
        *,
        spell_analyzer: SpellCheckAnalyzer | None = None,
        grammar_analyzer: GrammarCoherenceAnalyzer | None = None,
        llm_client: AsyncOpenAI | None = None,
        adi_adapter: AdiAdapter | None = None,
    ) -> None:
        self._adi_adapter = adi_adapter or AdiAdapter(
            api_key=config.llm_key,
            base_url=config.llm_endpoint,
            model=config.llm_model,
        )

        # Build a single shared client when callers don't inject analyzers.
        if spell_analyzer is None or grammar_analyzer is None:
            shared_client = llm_client or _build_llm_client(config)
        else:
            shared_client = None

        self._llm_client = shared_client
        self._spell_analyzer = spell_analyzer or SpellCheckRouter(
            config, client=shared_client).get_analyzer()
        self._grammar_analyzer = grammar_analyzer or GrammarCoherenceAnalyzer(
            endpoint=config.llm_endpoint,
            key=config.llm_key,
            model=config.llm_model,
            client=shared_client,
        )

    async def close(self) -> None:
        """Close the ADI adapter and the shared LLM client."""
        await self._adi_adapter.close()
        if self._llm_client is not None:
            await self._llm_client.close()

    async def run(self, request: ExtractionRequest) -> LanguageScoresV1:
        """Extract text from the uploaded file via ADI, then run language analysis.

        Args:
            request: Raw file wrapped in an extraction request.

        Returns:
            Merged language quality scores with reasoning evidence.
        """
        extraction = await self._adi_adapter.extract(request)
        return await self._analyze(extraction)

    async def _analyze(self, extraction: ExtractionResult) -> LanguageScoresV1:
        """Run spell-check and grammar analysis concurrently on extracted text.

        Args:
            extraction: Canonical extraction result containing document text.

        Returns:
            Merged language quality scores with reasoning evidence.
        """
        document_type = extraction.document_type
        start = time.monotonic()

        logger.info("Orchestration started for document_type=%s",
                    document_type)

        # Run spell-check and detailed grammar concurrently (single LLM call).
        spell_result, grammar_detail = await asyncio.gather(
            self._spell_analyzer.analyze(extraction),
            self._grammar_analyzer.analyze_detailed(extraction),
        )

        # Derive the grammar score from the detail to avoid a redundant LLM call.
        grammar_result = GrammarOutputV1(
            document_type=grammar_detail.document_type,
            grammar_score=round(grammar_detail.global_score, 4),
        )

        scores = _merge_scores(
            document_type=document_type,
            spell=spell_result,
            grammar=grammar_result,
            detail=grammar_detail,
        )

        elapsed = time.monotonic() - start
        logger.info(
            "Orchestration complete for document_type=%s — "
            "spell=%.2f, grammar=%.2f, final=%.2f, duration=%.3fs",
            document_type,
            scores.spell_score,
            scores.grammar_score,
            scores.final_language_quality_score,
            elapsed,
        )

        return scores


def _merge_scores(
    *,
    document_type: str,
    spell: SpellCheckerOutputV1,
    grammar: GrammarOutputV1,
    detail: GrammarCoherenceDetail,
) -> LanguageScoresV1:
    """Compose a ``LanguageScoresV1`` from individual analyzer outputs."""
    spell_score = spell.spell_score
    grammar_score = grammar.grammar_score
    final_score = round((spell_score + grammar_score) / 2, 4)

    reasoning: list[str] = [
        f"Spell score: {spell_score:.4f} — based on spell-check analysis",
    ]

    # Surface individual spell findings.
    if spell.spell_findings:
        reasoning.append(
            f"Spelling errors found ({len(spell.spell_findings)}):"
        )
        for finding in spell.spell_findings:
            reasoning.append(f"  - {finding}")
    else:
        reasoning.append("No spelling errors found.")

    reasoning.append(
        f"Grammar score: {grammar_score:.4f} — based on grammar/coherence analysis"
    )

    # Append reasoning from the detailed grammar result.
    reasoning.extend(detail.reasoning)

    # Determine risk level (0-1 scale).
    if final_score > 0.9:
        risk = "low"
        risk_reason = (
            f"Language quality score {final_score:.4f} indicates the document "
            "has minimal spelling and grammar issues."
        )
    elif final_score >= 0.7:
        risk = "medium"
        risk_reason = (
            f"Language quality score {final_score:.4f} indicates the document "
            "has some spelling or grammar issues that may warrant review."
        )
    else:
        risk = "high"
        risk_reason = (
            f"Language quality score {final_score:.4f} indicates the document "
            "has significant spelling or grammar issues raising authenticity concerns."
        )

    reasoning.append(
        f"Overall language quality: {final_score:.4f} — {risk} risk")

    return LanguageScoresV1(
        document_type=document_type,
        spell_score=spell_score,
        grammar_score=grammar_score,
        final_language_quality_score=final_score,
        reasoning=reasoning,
        risk=risk,
        risk_reason=risk_reason,
    )
