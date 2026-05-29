export function LeftPanel({ children }: { children: React.ReactNode }) {
  return (
    <aside className="flex w-[60%] shrink-0 flex-col border-r border-border">
      {children}
    </aside>
  );
}
