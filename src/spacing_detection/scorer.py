"""Fraud score calculation from LLM-extracted spacing signals.

Scoring philosophy — aggressive toward anomalies:
  • severity 0 → 0 contribution  (no anomaly detected)
  • severity 1-3 (minor) → amplified to medium-high via power curve
  • severity 4-7 (moderate) → high contribution
  • severity 8-10 (severe) → near-maximum contribution

The amplification uses:  amplified = (severity / max) ^ exponent
With exponent < 1 (default 0.5 = square-root), even a severity of 1
gets mapped to √(0.1) ≈ 0.316 instead of a linear 0.1.
This ensures *any* spacing anomaly is treated as potentially fraudulent.
"""

import logging

from .config import load_config
from .models import AppConfig, ScoringResult, SpacingSignal


class SpacingFraudScorer:
    """Computes a weighted fraud score from spacing signals."""

    def __init__(self, config: AppConfig | None = None):
        self.cfg = config or load_config()

    def score(self, signals: dict[str, SpacingSignal]) -> ScoringResult:
        """Compute a fraud score from validated SpacingSignal objects.

        Uses non-linear (power-curve) amplification so that even small
        severity values produce meaningful fraud contributions.
        """
        try:
            weights = self.cfg.scoring.signal_weights
            severity_max = self.cfg.scoring.severity_max
            exponent = self.cfg.scoring.amplification_exponent

            contributions: dict[str, float] = {}
            total_score = 0.0

            for signal_name, weight in weights.items():
                sig = signals.get(signal_name)
                severity = sig.severity if sig else 0
                if severity == 0:
                    amplified = 0.0
                else:
                    amplified = (severity / severity_max) ** exponent
                contribution = weight * amplified
                contributions[signal_name] = round(contribution, 4)
                total_score += contribution

            fraud_score = round(min(max(total_score, 0.0), 1.0), 4)
            top_signals = sorted(contributions.items(), key=lambda x: x[1], reverse=True)

            return ScoringResult(
                fraud_score=fraud_score,
                signal_contributions=contributions,
                top_signals=top_signals,
            )
        except Exception:
            logging.getLogger(__name__).exception("Spacing score computation failed")
            raise
