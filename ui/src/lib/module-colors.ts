import type { ModuleId } from "@/types";

/** Tailwind class maps keyed by module. */
export const MODULE_COLORS: Record<ModuleId, {
  text: string;
  bg: string;
  border: string;
  gradient: string;
  ring: string;
}> = {
  "metadata-analysis": {
    text: "text-cyan-400",
    bg: "bg-cyan-400/10",
    border: "border-cyan-400/40",
    gradient: "from-cyan-500/20 to-transparent",
    ring: "ring-cyan-400/30",
  },
  "font-analysis": {
    text: "text-violet-400",
    bg: "bg-violet-400/10",
    border: "border-violet-400/40",
    gradient: "from-violet-500/20 to-transparent",
    ring: "ring-violet-400/30",
  },
  "spacing-detection": {
    text: "text-amber-400",
    bg: "bg-amber-400/10",
    border: "border-amber-400/40",
    gradient: "from-amber-500/20 to-transparent",
    ring: "ring-amber-400/30",
  },
  "reconciliation": {
    text: "text-indigo-400",
    bg: "bg-indigo-400/10",
    border: "border-indigo-400/40",
    gradient: "from-indigo-500/20 to-transparent",
    ring: "ring-indigo-400/30",
  },
  "language": {
    text: "text-rose-400",
    bg: "bg-rose-400/10",
    border: "border-rose-400/40",
    gradient: "from-rose-500/20 to-transparent",
    ring: "ring-rose-400/30",
  },
};
