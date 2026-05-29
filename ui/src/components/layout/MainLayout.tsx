export function MainLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="flex flex-1 overflow-hidden">
      {children}
    </main>
  );
}
