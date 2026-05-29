import { AppShell } from "@/components/layout/AppShell";
import { LeftPanel } from "@/components/layout/LeftPanel";
import { RightPanel } from "@/components/layout/RightPanel";
import { FileUpload } from "@/components/upload/FileUpload";
import { CompactPipeline } from "@/components/pipeline/CompactPipeline";
import { PdfPreview } from "@/components/preview/PdfPreview";
import { ModuleDetailView } from "@/components/details/ModuleDetailView";
import { EmptyState } from "@/components/details/EmptyState";
import { useAppStore } from "@/stores/useAppStore";

export default function App() {
  const selectedModuleId = useAppStore((s) => s.selectedModuleId);
  const modules = useAppStore((s) => s.modules);
  const selectedResult = selectedModuleId ? modules[selectedModuleId]?.result : null;

  return (
    <AppShell>
      <LeftPanel>
        {/* Upload */}
        <div className="shrink-0 border-b border-border p-4">
          <FileUpload />
        </div>

        {/* Compact horizontal pipeline */}
        <div className="shrink-0 overflow-x-auto border-b border-border px-4 py-3">
          <CompactPipeline />
        </div>

        {/* PDF Preview */}
        <div className="min-h-0 flex-1">
          <PdfPreview />
        </div>
      </LeftPanel>
      <RightPanel>
        {selectedModuleId && selectedResult ? (
          <ModuleDetailView moduleId={selectedModuleId} result={selectedResult} />
        ) : (
          <EmptyState />
        )}
      </RightPanel>
    </AppShell>
  );
}
