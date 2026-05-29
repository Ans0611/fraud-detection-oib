import { MousePointerClick } from "lucide-react";

export function EmptyState() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
      <div className="relative">
        <div className="absolute inset-0 rounded-full bg-gradient-to-br from-cyan-500/20 via-violet-500/20 to-rose-500/20 blur-xl" />
        <MousePointerClick className="relative h-12 w-12 text-violet-400/60" />
      </div>
      <div className="text-center">
        <p className="text-lg font-medium bg-gradient-to-r from-cyan-400 via-violet-400 to-rose-400 bg-clip-text text-transparent">No module selected</p>
        <p className="text-sm">Upload a document and select an analysis module to view details</p>
      </div>
    </div>
  );
}
