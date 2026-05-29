import { motion } from "motion/react";
import { Card, CardContent } from "@/components/ui/card";
import { StatusBadge } from "./StatusBadge";
import { ScoreChip } from "./ScoreChip";
import { FileSearch, Type, GitCompare, Languages, Ruler } from "lucide-react";
import type { ModuleConfig, ModuleId } from "@/types";
import type { ModuleState } from "@/types/store";

const ICONS: Record<ModuleId, React.ElementType> = {
  "metadata-analysis": FileSearch,
  "font-analysis": Type,
  "spacing-detection": Ruler,
  "reconciliation": GitCompare,
  "language": Languages,
};

interface ModuleNodeProps {
  config: ModuleConfig;
  state: ModuleState;
  isSelected: boolean;
  onSelect: () => void;
}

function getModuleScore(state: ModuleState): number | null {
  const result = state.result;
  if (!result) return null;
  if ("score" in result && typeof result.score === "number") {
    return result.score;
  }
  if ("fraud_score" in result && typeof result.fraud_score === "number") {
    return result.fraud_score;
  }
  if ("language" in result && result.language) {
    return 1 - result.language.final_language_quality_score;
  }
  return null;
}

export function ModuleNode({ config, state, isSelected, onSelect }: ModuleNodeProps) {
  const Icon = ICONS[config.id];
  const isClickable = config.enabled && state.status === "completed";
  const score = getModuleScore(state);

  return (
    <motion.div
      className="relative w-full cursor-pointer"
      whileHover={isClickable ? { y: -2 } : undefined}
      transition={{ type: "spring", visualDuration: 0.2, bounce: 0.3 }}
      onClick={isClickable ? onSelect : undefined}
    >
      {isSelected && (
        <motion.div
          layoutId="module-indicator"
          className="absolute inset-0 rounded-xl border-2 border-primary"
          transition={{ type: "spring", bounce: 0.15, duration: 0.5 }}
        />
      )}
      <Card className={`transition-colors ${!config.enabled ? "opacity-50" : ""}`}>
        <CardContent className="flex items-center gap-4 p-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-muted">
            <Icon className="h-5 w-5" />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium">{config.label}</p>
            <p className="text-xs text-muted-foreground">{config.description}</p>
          </div>
          <div className="flex items-center gap-2">
            {score !== null && <ScoreChip score={score} />}
            <StatusBadge status={state.status} enabled={config.enabled} />
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
}
