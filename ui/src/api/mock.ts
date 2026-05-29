import type { ModuleId } from "@/types";
import type { ModuleResult } from "@/types/store";
import metadataFixture from "./fixtures/metadata-result.json";
import fontFixture from "./fixtures/font-result.json";
import reconciliationFixture from "./fixtures/reconciliation-result.json";
import languageFixture from "./fixtures/language-result.json";

const MODULE_DELAYS: Record<ModuleId, number> = {
  "metadata-analysis": 2000,
  "font-analysis": 3500,
  "reconciliation": 2500,
  "language": 3000,
};

const JITTER = 0.3;

function delay(ms: number): Promise<void> {
  const jittered = ms * (1 + (Math.random() * 2 - 1) * JITTER);
  return new Promise((resolve) => setTimeout(resolve, jittered));
}

const FIXTURES: Record<string, ModuleResult> = {
  "metadata-analysis": metadataFixture as unknown as ModuleResult,
  "font-analysis": fontFixture as unknown as ModuleResult,
  "reconciliation": reconciliationFixture as unknown as ModuleResult,
  "language": languageFixture as unknown as ModuleResult,
};

export async function mockAnalyzeModule(moduleId: ModuleId): Promise<{ result: ModuleResult; debugPdfUrl: string | null }> {
  await delay(MODULE_DELAYS[moduleId] ?? 2000);

  const fixture = FIXTURES[moduleId];
  if (fixture) return { result: fixture, debugPdfUrl: null };

  return { result: { score: 0, reasoning: "Module not yet implemented" } as unknown as ModuleResult, debugPdfUrl: null };
}
