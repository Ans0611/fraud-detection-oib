import { useAppStore } from "@/stores/useAppStore";
import { useAnalysisPipeline } from "@/hooks/useAnalysisPipeline";
import { DropZone } from "./DropZone";
import { FilePreview } from "./FilePreview";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { RotateCcw } from "lucide-react";

export function FileUpload() {
  const { upload, setFile, resetUpload, resetModules, selectModule, setIsPipelineRunning } = useAppStore();
  const { runPipeline, isPipelineRunning } = useAnalysisPipeline();

  const handleFileDrop = (files: File[]) => {
    if (files.length > 0) setFile(files[0]);
  };

  const handleAnalyze = () => {
    if (upload.file) runPipeline();
  };

  const handleReset = () => {
    resetModules();
    resetUpload();
    selectModule(null);
    setIsPipelineRunning(false);
  };

  return (
    <Card className="border-cyan-400/20 bg-gradient-to-b from-cyan-500/[0.04] to-transparent">
      <CardContent className="p-3">
        {upload.status === "idle" || upload.status === "selected" ? (
          <>
            <DropZone onDrop={handleFileDrop} />
            {upload.file && (
              <div className="mt-2 flex items-center gap-2">
                <FilePreview fileName={upload.fileName!} fileSize={upload.fileSize!} className="flex-1" />
                <Button
                  size="sm"
                  onClick={handleAnalyze}
                  disabled={isPipelineRunning}
                  className="bg-gradient-to-r from-cyan-500 to-violet-500 text-white hover:from-cyan-600 hover:to-violet-600"
                >
                  Analyze
                </Button>
              </div>
            )}
          </>
        ) : (
          <div className="flex items-center gap-2">
            <FilePreview
              fileName={upload.fileName!}
              fileSize={upload.fileSize!}
              status={upload.status}
              className="flex-1"
            />
            <Button
              variant="outline"
              size="sm"
              className="gap-1.5 shrink-0"
              onClick={handleReset}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              New
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
