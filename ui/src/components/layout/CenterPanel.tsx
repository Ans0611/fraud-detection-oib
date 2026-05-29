import { Eye } from "lucide-react";

export function CenterPanel({ children }: { children: React.ReactNode }) {
  return (
    <section className="flex min-w-0 flex-1 flex-col border-r border-border">
      <div className="flex h-10 shrink-0 items-center gap-2 border-b border-border px-4 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        <Eye className="h-3.5 w-3.5" />
        Document Preview
      </div>
      <div className="flex-1 overflow-hidden">
        {children}
      </div>
    </section>
  );
}
