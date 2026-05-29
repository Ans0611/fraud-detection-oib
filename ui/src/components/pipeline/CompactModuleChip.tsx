import { motion } from "motion/react";
import { FileSearch, Type, GitCompare, Languages, Ruler } from "lucide-react";
import { ScoreChip } from "./ScoreChip";
import { StatusBadge } from "./StatusBadge";
import { MODULE_COLORS } from "@/lib/module-colors";
import type { ModuleConfig, ModuleId } from "@/types";
import type { ModuleState } from "@/types/store";

const ICONS: Record<ModuleId, React.ElementType> = {
  "metadata-analysis": FileSearch,
  "font-analysis": Type,
  "spacing-detection": Ruler,
  "reconciliation": GitCompare,
  "language": Languages,
};

interface CompactModuleChipProps {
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

export function CompactModuleChip({ config, state, isSelected, onSelect }: CompactModuleChipProps) {
  const Icon = ICONS[config.id];
  const isClickable = config.enabled && state.status === "completed";
  const score = getModuleScore(state);
  const colors = MODULE_COLORS[config.id];

  return (
    <motion.button
      className={`relative flex w-full flex-col items-center gap-1.5 rounded-lg border px-4 py-3 text-center transition-colors ${
        !config.enabled
          ? "cursor-default border-border/50 opacity-40"
          : isSelected
            ? `${colors.border} ${colors.bg}`
            : `border-border hover:${colors.border} hover:bg-muted/50`
      } ${isClickable ? "cursor-pointer" : "cursor-default"}`}
      whileHover={isClickable ? { y: -1 } : undefined}
      whileTap={isClickable ? { scale: 0.97 } : undefined}
      onClick={isClickable ? onSelect : undefined}
    >
      <div className="flex items-center gap-2">
        <Icon className={`h-4 w-4 shrink-0 ${isSelected || state.status === "completed" ? colors.text : ""}`} />
        <span className="text-xs font-medium leading-tight whitespace-nowrap">{config.label}</span>
      </div>
      <div className="flex items-center gap-1.5">
        {score !== null && <ScoreChip score={score} />}
        <StatusBadge status={state.status} enabled={config.enabled} />
      </div>
    </motion.button>
  );
}
