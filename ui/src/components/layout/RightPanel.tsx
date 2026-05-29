import { ScrollArea } from "@/components/ui/scroll-area";

export function RightPanel({ children }: { children: React.ReactNode }) {
  return (
    <section className="flex-1 min-w-0">
      <ScrollArea className="h-full">
        <div className="p-6">
          {children}
        </div>
      </ScrollArea>
    </section>
  );
}
