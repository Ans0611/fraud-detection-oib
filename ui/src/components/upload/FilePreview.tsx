import { FileText, Loader2, CheckCircle2 } from "lucide-react";

interface FilePreviewProps {
  fileName: string;
  fileSize: number;
  status?: string;
  className?: string;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function FilePreview({ fileName, fileSize, status, className }: FilePreviewProps) {
  return (
    <div className={`flex items-center gap-2 rounded-md bg-muted/50 px-2.5 py-2 ${className ?? ""}`}>
      <FileText className="h-5 w-5 shrink-0 text-muted-foreground" />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium">{fileName}</p>
        <p className="text-xs text-muted-foreground">{formatFileSize(fileSize)}</p>
      </div>
      {status === "analyzing" && <Loader2 className="h-4 w-4 animate-spin text-primary" />}
      {status === "complete" && <CheckCircle2 className="h-4 w-4 text-chart-1" />}
    </div>
  );
}
