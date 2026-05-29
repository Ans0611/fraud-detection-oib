export type RiskLevel = "low" | "medium" | "high" | "unknown";

export interface Finding {
  code: string;
  message: string;
  severity: string;
  page_number: number | null;
  region_role: string | null;
}

export interface PageContribution {
  page_number: number;
  page_type: string | null;
  score: number;
  findings: Finding[];
}

export interface ExtractionMetadata {
  extractor_decision: string;
  native_text_extractor: string;
  raster_extractor: string;
  raster_failure_policy: string;
  threshold_profile_policy: string;
  azure_timeout_seconds: number;
  azure_max_retries: number;
  page_mode_hint: string;
}

export interface FontAnalysisResult {
  source_file: string;
  score: number;
  risk_level: RiskLevel;
  reasoning: string[];
  extraction: ExtractionMetadata;
  page_contributions: PageContribution[];
  findings: Finding[];
}
