export interface SpacingSignalPositionDetail {
  where: string;
  expected: string;
  observed: string;
}

export interface SpacingSignal {
  severity: number;
  evidence: string;
  locations: string[];
  position_details: SpacingSignalPositionDetail[];
  reasoning: string;
  score_contribution: number;
}

export interface SpacingDetectionResult {
  image: string;
  fraud_score: number;
  summary: string;
  signals: Record<string, SpacingSignal>;
}
