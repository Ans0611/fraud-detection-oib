import { motion } from "motion/react";
import { ChevronRight } from "lucide-react";

interface HorizontalConnectorProps {
  isActive: boolean;
}

export function HorizontalConnector({ isActive }: HorizontalConnectorProps) {
  return (
    <div className="relative flex h-full w-6 shrink-0 items-center justify-center overflow-hidden">
      {/* Background track */}
      <div className="absolute h-px w-full bg-gradient-to-r from-border via-primary/30 to-border" />

      {/* Animated flowing chevrons */}
      {isActive && (
        <div className="relative flex h-full items-center">
          {[0, 1].map((i) => (
            <motion.div
              key={i}
              className="absolute"
              initial={{ x: -8, opacity: 0 }}
              animate={{ x: [-8, 16], opacity: [0, 1, 1, 0] }}
              transition={{
                duration: 1,
                repeat: Infinity,
                delay: i * 0.5,
                ease: "easeInOut",
              }}
            >
              <ChevronRight className="h-3 w-3 text-primary" strokeWidth={2.5} />
            </motion.div>
          ))}
        </div>
      )}

      {/* Static faded chevron when inactive */}
      {!isActive && (
        <ChevronRight className="h-3 w-3 text-muted-foreground/30" />
      )}
    </div>
  );
}
