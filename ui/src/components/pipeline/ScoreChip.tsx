import { useEffect } from "react";
import { motion, useMotionValue, useTransform, animate } from "motion/react";

interface ScoreChipProps {
  score: number;
}

function getScoreColor(score: number): string {
  if (score < 0.3) return "text-emerald-400";
  if (score < 0.6) return "text-amber-400";
  if (score < 0.8) return "text-orange-400";
  return "text-red-400";
}

export function ScoreChip({ score }: ScoreChipProps) {
  const motionValue = useMotionValue(0);
  const display = useTransform(motionValue, (v) => v.toFixed(2));

  useEffect(() => {
    const controls = animate(motionValue, score, {
      duration: 1.2,
      ease: [0.22, 1, 0.36, 1],
    });
    return () => controls.stop();
  }, [score, motionValue]);

  return (
    <motion.span
      className={`rounded-full bg-muted px-2.5 py-0.5 font-mono text-xs font-semibold tabular-nums ${getScoreColor(score)}`}
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ type: "spring", visualDuration: 0.3, bounce: 0.3 }}
    >
      {display}
    </motion.span>
  );
}
