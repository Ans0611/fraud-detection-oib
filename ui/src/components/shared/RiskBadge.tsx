import { Badge } from "@/components/ui/badge";
import type { RiskLevel } from "@/types/font";

const RISK_STYLES: Record<RiskLevel, string> = {
  low: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
  medium: "bg-amber-500/10 text-amber-400 border-amber-500/20",
  high: "bg-orange-500/10 text-orange-400 border-orange-500/20",
  unknown: "bg-muted text-muted-foreground border-border",
};

interface RiskBadgeProps {
  level: RiskLevel;
}

export function RiskBadge({ level }: RiskBadgeProps) {
  return (
    <Badge variant="outline" className={RISK_STYLES[level]}>
      {level.charAt(0).toUpperCase() + level.slice(1)} Risk
    </Badge>
  );
}
