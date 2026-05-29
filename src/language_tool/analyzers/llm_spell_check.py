"""LLM-based spell-check analyzer using Azure Foundry / OpenAI endpoint."""

import json
import logging

from openai import AsyncOpenAI

from language_tool.analyzers.base import SpellCheckAnalyzer
from language_tool.contracts.extraction import ExtractionResult
from language_tool.contracts.language_scores import SpellCheckerOutputV1

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a spelling analysis engine for financial and official documents such as \
payslips, bank statements, pension slips, invoices, and similar structured documents.

These documents contain proper nouns (names of people, places, organisations), \
abbreviations, masked/redacted values, account numbers, reference codes, and other \
non-dictionary tokens that are EXPECTED and MUST NOT be flagged as misspelling errors.

DO NOT flag the following:
- Proper nouns: names of people, cities, organisations (e.g. "Ravi", "Anand", "PNBE")
- Standard financial abbreviations (e.g. "PPO", "PAN", "DR", "CR", "EMI", "HRA")
- Masked or redacted values (e.g. "XXXXXXX8439", "XXXXXXXXX9173")
- Numbers, dates, account numbers, or reference codes
- Do NOT flag for signatures and handwritten names in the documents, which may be illegible but are not spelling errors
- URLs, email addresses
- Words in ALL CAPS that are valid labels or headings
- Regional English spellings (e.g. "Centre" vs "Center") — both are correct

You MUST flag ONLY genuine spelling errors:
- Typographical errors (e.g. "Pensin" → "Pension")
- Transposed, missing, or extra letters in common English words
- Misspelled headings or labels that should be standard English words

SCORING RULES (score is 0 to 1 where 0 = terrible, 1 = perfect):
- Count only meaningful text tokens (words, headings, labels) as total_words
- Do NOT count numbers, codes, masked values, or reference IDs in total_words
- Count only genuine spelling errors as misspelled
- Spelling errors in headings or titles carry a penalty weight between 2.6x and 3.6x \
depending on severity (prominent headings closer to 3.6x, minor sub-headings closer to 2.6x)
- Spelling errors in the rest of the document (body text, labels, descriptions) carry a \
penalty weight between 2.4x and 2.6x depending on severity
- Compute: spell_score = (total_words - sum_of_weighted_penalties) / total_words \
where sum_of_weighted_penalties is the sum of each misspelled word's penalty weight
- Clamp the result to the 0-1 range (minimum 0.0)
- A document with no real spelling errors should score exactly 1.0
- Round to 4 decimal places

Return ONLY a JSON object with these fields:
- "total_words": integer, count of meaningful text tokens (excluding numbers/codes/masked data)
- "misspelled": list of {"word": "<misspelled_word>", "correction": "<suggested_correction>", \
"location": "header" or "body", "penalty": float} objects
- "spell_score": float 0-1, proportion of correctly spelled words (1 = perfect)

Do not include any explanation outside the JSON object.\
"""


class LlmSpellCheckAnalyzer(SpellCheckAnalyzer):
    """Spell-check analyzer that delegates to an LLM endpoint.

    Uses the OpenAI Python SDK pointed at a Foundry / Azure OpenAI deployment.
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

    async def analyze(self, extraction: ExtractionResult) -> SpellCheckerOutputV1:
        """Send extracted text to the LLM for spelling analysis.

        Args:
            extraction: Canonical extraction result containing document text.

        Returns:
            Spell-check output conforming to SpellCheckerOutputV1.
        """
        document_type = extraction.document_type
        text = extraction.full_text

        logger.info("LLM spell-check started for document_type=%s",
                    document_type)

        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0.0,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )

        raw_content = response.choices[0].message.content or ""
        logger.debug(
            "LLM spell-check raw response for document_type=%s: %s",
            document_type,
            raw_content,
        )

        spell_score, spell_findings = _parse_spell_score(
            raw_content, document_type, text)

        logger.info(
            "LLM spell-check completed for document_type=%s, spell_score=%.2f, findings=%d",
            document_type,
            spell_score,
            len(spell_findings),
        )

        return SpellCheckerOutputV1(
            document_type=document_type,
            spell_score=spell_score,
            spell_findings=spell_findings,
        )


def _parse_spell_score(raw: str, document_type: str, text: str) -> tuple[float, list[str]]:
    """Extract spell score and findings from the LLM response.

    Trusts the LLM to identify genuine spelling errors in financial documents
    while ignoring proper nouns, abbreviations, codes, and masked values.

    Args:
        raw: Raw JSON response from the LLM.
        document_type: Document type for error context.
        text: Original document text (unused, kept for interface compatibility).

    Returns:
        Tuple of (spell_score, list of finding strings).

    Raises:
        ValueError: If the LLM response cannot be parsed.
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

    # Extract total words and findings from LLM response.
    total_words = int(data.get("total_words", 0))

    findings: list[str] = []
    for entry in data.get("misspelled", []):
        word = entry.get("word", "")
        correction = entry.get("correction", "N/A")
        location = entry.get("location", "body")
        penalty = entry.get("penalty", 1.0)
        if word:
            findings.append(
                f"'{word}' -> '{correction}' ({location}, penalty={penalty})"
            )

    # Trust the LLM-computed spell_score when available; fall back to
    # a simple ratio when the model omits it.
    error_count = len(findings)
    llm_score = data.get("spell_score")

    if llm_score is not None:
        score = round(max(0.0, min(1.0, float(llm_score))), 4)
    elif total_words <= 0:
        score = 1.0
    else:
        score = round(
            max(0.0, (total_words - error_count) / total_words), 4
        )

    logger.info(
        "Spell score for document_type=%s: %d total words, %d errors, "
        "llm_score=%s -> %.4f",
        document_type,
        total_words,
        error_count,
        llm_score,
        score,
    )

    return score, findings
