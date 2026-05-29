import { useCallback } from "react";
import { useAppStore } from "@/stores/useAppStore";
import { analyzeModule } from "@/api/client";
import { PIPELINE_MODULES } from "@/types";

export function useAnalysisPipeline() {
  const {
    upload,
    setUploadStatus,
    setModuleStatus,
    setModuleResult,
    setModuleError,
    setModuleDebugPdfUrl,
    selectModule,
    setIsPipelineRunning,
    resetModules,
    isPipelineRunning,
  } = useAppStore();

  const runPipeline = useCallback(async () => {
    if (!upload.file || isPipelineRunning) return;

    resetModules();
    setUploadStatus("analyzing");
    setIsPipelineRunning(true);

    const enabledModules = PIPELINE_MODULES.filter((m) => m.enabled);
    const inFlight = new Map(
      enabledModules.map((module) => [module.id, analyzeModule(module.id, upload.file!)]),
    );
    let firstCompletedId: string | null = null;

    for (const module of enabledModules) {
      setModuleStatus(module.id, "processing");
      try {
        const response = await inFlight.get(module.id);
        if (response) {
          setModuleResult(module.id, response.result);
          setModuleDebugPdfUrl(module.id, response.debugPdfUrl ?? null);
          if (!firstCompletedId) {
            firstCompletedId = module.id;
            selectModule(module.id);
          }
        } else {
          setModuleError(module.id, "No response received");
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : "Unknown error";
        setModuleError(module.id, message);
      }
    }

    setUploadStatus("complete");
    setIsPipelineRunning(false);
  }, [upload.file, isPipelineRunning, resetModules, setUploadStatus, setIsPipelineRunning, setModuleStatus, setModuleResult, setModuleDebugPdfUrl, setModuleError, selectModule]);

  return { runPipeline, isPipelineRunning };
}
