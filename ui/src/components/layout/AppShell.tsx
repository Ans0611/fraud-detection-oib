import { Header } from "./Header";
import { MainLayout } from "./MainLayout";

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background">
      <Header />
      <MainLayout>{children}</MainLayout>
    </div>
  );
}
