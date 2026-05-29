import { motion } from "motion/react";
import { ChevronDown } from "lucide-react";

interface PipelineConnectorProps {
  isActive: boolean;
}

export function PipelineConnector({ isActive }: PipelineConnectorProps) {
  return (
    <div className="relative flex h-10 w-full justify-center">
      {/* Background track */}
      <div className="absolute inset-x-1/2 h-full w-px bg-border" />

      {/* Animated flowing chevrons */}
      {isActive && (
        <div className="relative flex h-full flex-col items-center justify-center overflow-hidden">
          {[0, 1, 2].map((i) => (
            <motion.div
              key={i}
              className="absolute"
              initial={{ y: -12, opacity: 0 }}
              animate={{ y: [- 12, 28], opacity: [0, 1, 1, 0] }}
              transition={{
                duration: 1.2,
                repeat: Infinity,
                delay: i * 0.4,
                ease: "easeInOut",
              }}
            >
              <ChevronDown className="h-4 w-4 text-primary" strokeWidth={2.5} />
            </motion.div>
          ))}
        </div>
      )}

      {/* Static faded chevron when inactive */}
      {!isActive && (
        <div className="flex h-full items-center justify-center">
          <ChevronDown className="h-3.5 w-3.5 text-muted-foreground/30" />
        </div>
      )}
    </div>
  );
}
