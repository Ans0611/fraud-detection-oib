import { motion } from "motion/react";
import { Loader2, CheckCircle2, AlertCircle, Clock } from "lucide-react";
import type { ModuleStatus } from "@/types";

interface StatusBadgeProps {
  status: ModuleStatus;
  enabled: boolean;
}

export function StatusBadge({ status, enabled }: StatusBadgeProps) {
  if (!enabled) {
    return <Clock className="h-5 w-5 text-muted-foreground/50" />;
  }

  switch (status) {
    case "idle":
      return (
        <motion.div
          animate={{ opacity: [0.5, 0.7, 0.5] }}
          transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
        >
          <Clock className="h-5 w-5 text-muted-foreground" />
        </motion.div>
      );
    case "processing":
      return (
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
        >
          <Loader2 className="h-5 w-5 text-amber-400" />
        </motion.div>
      );
    case "completed":
      return (
        <motion.div
          initial={{ scale: 0, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: "spring", visualDuration: 0.4, bounce: 0.4 }}
        >
          <CheckCircle2 className="h-5 w-5 text-emerald-400" />
        </motion.div>
      );
    case "error":
      return (
        <motion.div
          initial={{ x: 0 }}
          animate={{ x: [0, -6, 6, -4, 4, -2, 2, 0] }}
          transition={{ duration: 0.5 }}
        >
          <AlertCircle className="h-5 w-5 text-destructive" />
        </motion.div>
      );
  }
}
