export type ModuleId = "metadata-analysis" | "font-analysis" | "spacing-detection" | "reconciliation" | "language";
export type ModuleStatus = "idle" | "processing" | "completed" | "error";

export interface ModuleConfig {
  id: ModuleId;
  label: string;
  description: string;
  icon: string;
  enabled: boolean;
  order: number;
}

export const PIPELINE_MODULES: ModuleConfig[] = [
  { id: "metadata-analysis", label: "Metadata Analysis", description: "Document metadata and revision history", icon: "FileSearch", enabled: true, order: 1 },
  { id: "font-analysis", label: "Font Analysis", description: "Font style, size, color, and kerning consistency", icon: "Type", enabled: true, order: 2 },
  { id: "spacing-detection", label: "Spacing Detection", description: "Spacing, alignment, and layout irregularities", icon: "Ruler", enabled: true, order: 3 },
  { id: "reconciliation", label: "Reconcilliation", description: "Reconcile earnings and deductions across the document", icon: "GitCompare", enabled: true, order: 4 },
  { id: "language", label: "Language Analysis", description: "Spelling, grammar, and content coherence", icon: "Languages", enabled: true, order: 5 },
];
