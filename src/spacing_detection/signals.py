"""LLM-based spacing signal extraction from document images."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from .config import load_config
from .models import AppConfig, LLMExtractionResult
from .prompts import SPACING_ANALYSIS_SYSTEM, SPACING_ANALYSIS_USER
from .utils import encode_image_to_base64, get_image_media_type, parse_llm_json

# Load .env from project root (walks up from this file)
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class SpacingSignalExtractor:
    """Extracts structured spacing-anomaly signals from a document image using Azure OpenAI."""

    def __init__(self, api_key: str | None = None, config: AppConfig | None = None):
        self.cfg = config or load_config()
        llm = self.cfg.llm
        self.client = OpenAI(
            api_key=api_key or os.environ.get("LLM_API_KEY") or llm.api_key,
            base_url=os.environ.get("LLM_BASE_URL") or llm.base_url or None,
        )
        self._deployment = os.environ.get("LLM_MODEL") or llm.model

    def extract(self, image_path: str | Path) -> LLMExtractionResult:
        """Send the image to Azure OpenAI and return validated LLMExtractionResult."""
        image_path = Path(image_path)
        try:
            b64 = encode_image_to_base64(image_path)
            media_type = get_image_media_type(image_path)
            llm = self.cfg.llm

            response = self.client.chat.completions.create(
                model=self._deployment,
                temperature=llm.temperature,
                max_tokens=llm.max_tokens,
                messages=[
                    {"role": "system", "content": SPACING_ANALYSIS_SYSTEM},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": SPACING_ANALYSIS_USER},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:{media_type};base64,{b64}"},
                            },
                        ],
                    },
                ],
            )

            raw = response.choices[0].message.content
            if not raw:
                raise ValueError("LLM returned an empty response.")
            parsed = parse_llm_json(raw)
            return LLMExtractionResult(raw_response=raw, **parsed)
        except Exception:
            logging.getLogger(__name__).exception(
                "LLM spacing signal extraction failed for %s",
                image_path,
            )
            raise
