"""Main orchestrator for spacing-based fraud detection."""

from pathlib import Path

from .config import load_config
from .models import AnalysisResult, AppConfig
from .scorer import SpacingFraudScorer
from .signals import SpacingSignalExtractor


class SpacingFraudDetector:
    """End-to-end spacing fraud detector: image → LLM signals → fraud score."""

    def __init__(self, api_key: str | None = None, config: AppConfig | None = None):
        self.cfg = config or load_config()
        self.extractor = SpacingSignalExtractor(api_key=api_key, config=self.cfg)
        self.scorer = SpacingFraudScorer(config=self.cfg)

    def analyze(self, image_path: str | Path) -> AnalysisResult:
        """Run full spacing fraud analysis on a single document image."""
        image_path = Path(image_path)

        extraction = self.extractor.extract(image_path)
        scoring = self.scorer.score(extraction.signals)

        return AnalysisResult(
            image=str(image_path),
            signals=extraction.signals,
            summary=extraction.summary,
            scoring=scoring,
        )

    def analyze_batch(self, image_paths: list[str | Path]) -> list[AnalysisResult]:
        """Run analysis on multiple images."""
        return [self.analyze(p) for p in image_paths]
