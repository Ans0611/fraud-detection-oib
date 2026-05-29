import { useAppStore } from "@/stores/useAppStore";
import { FileText } from "lucide-react";
import { useEffect, useState } from "react";

export function PdfPreview() {
  const file = useAppStore((s) => s.upload.file);
  const selectedModuleId = useAppStore((s) => s.selectedModuleId);
  const fontDebugUrl = useAppStore((s) => s.modules["font-analysis"].debugPdfUrl);
  const [objectUrl, setObjectUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!file) {
      setObjectUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setObjectUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const previewUrl =
    selectedModuleId === "font-analysis" && fontDebugUrl
      ? fontDebugUrl
      : objectUrl;

  if (!previewUrl) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
        <FileText className="h-12 w-12 opacity-30" />
        <div className="text-center">
          <p className="text-sm font-medium">No document loaded</p>
          <p className="text-xs text-muted-foreground/70">Upload a PDF to preview it here</p>
        </div>
      </div>
    );
  }

  return (
    <object
      data={previewUrl}
      type="application/pdf"
      className="h-full w-full"
    >
      <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
        PDF preview is not supported in this browser.
      </div>
    </object>
  );
}
