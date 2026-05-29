import type { ModuleId, ModuleStatus } from "./modules";
import type { MetadataAnalysisResult } from "./metadata";
import type { FontAnalysisResult } from "./font";
import type { ReconciliationResult } from "./reconciliation";
import type { LanguageToolResult } from "./language";
import type { SpacingDetectionResult } from "./spacing";

export type ModuleResult = MetadataAnalysisResult | FontAnalysisResult | SpacingDetectionResult | ReconciliationResult | LanguageToolResult;

export interface UploadState {
  file: File | null;
  fileName: string | null;
  fileSize: number | null;
  status: "idle" | "selected" | "analyzing" | "complete" | "error";
}

export interface ModuleState {
  status: ModuleStatus;
  result: ModuleResult | null;
  error: string | null;
  debugPdfUrl: string | null;
}

export interface AppState {
  upload: UploadState;
  modules: Record<ModuleId, ModuleState>;
  selectedModuleId: ModuleId | null;
  isPipelineRunning: boolean;
}
