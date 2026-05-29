import { motion } from "motion/react";

interface ScoreGaugeProps {
  score: number;
  size?: number;
}

function getScoreStrokeColor(score: number): string {
  if (score < 0.3) return "hsl(142, 71%, 45%)";
  if (score < 0.6) return "hsl(48, 96%, 53%)";
  if (score < 0.8) return "hsl(25, 95%, 53%)";
  return "hsl(0, 84%, 60%)";
}

export function ScoreGauge({ score, size = 64 }: ScoreGaugeProps) {
  const radius = (size - 6) / 2;
  const color = getScoreStrokeColor(score);

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="hsl(var(--muted))"
          strokeWidth={4}
          fill="none"
        />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={color}
          strokeWidth={4}
          fill="none"
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: score }}
          transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
        />
      </svg>
      <span className="absolute font-mono text-xs font-semibold">{score.toFixed(2)}</span>
    </div>
  );
}
