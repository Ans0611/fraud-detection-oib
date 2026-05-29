export type LanguageRiskLevel = "low" | "medium" | "high";

export interface LanguageScoresV1 {
  schema_version: "1.0.0";
  document_type: string;
  spell_score: number;
  grammar_score: number;
  final_language_quality_score: number;
  reasoning: string[];
  risk: LanguageRiskLevel;
  risk_reason: string;
}

export interface LanguageToolResult {
  document_type: string;
  language: LanguageScoresV1 | null;
  tool_errors: Record<string, string>;
}
