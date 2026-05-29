import { ShieldCheck } from "lucide-react";

export function Header() {
  return (
    <header className="flex h-10 shrink-0 items-center gap-2 bg-blue-500 px-4">
      <ShieldCheck className="h-5 w-5 text-white" />
      <h1 className="text-base font-medium tracking-tight text-white">
        Document Fraud Detection
      </h1>
    </header>
  );
}
