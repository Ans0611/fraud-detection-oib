import { Suspense } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Skeleton } from "@/components/ui/skeleton";
import { detailRenderers } from "./registry";
import { PlaceholderDetail } from "./PlaceholderDetail";
import type { ModuleId } from "@/types";

interface ModuleDetailViewProps {
  moduleId: ModuleId;
  result: unknown;
}

export function ModuleDetailView({ moduleId, result }: ModuleDetailViewProps) {
  const Renderer = detailRenderers[moduleId] ?? PlaceholderDetail;

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={moduleId}
        initial={{ opacity: 0, y: 8, filter: "blur(4px)" }}
        animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
        exit={{ opacity: 0, y: -8, filter: "blur(4px)" }}
        transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
      >
        <Suspense fallback={<DetailSkeleton />}>
          <Renderer result={result} />
        </Suspense>
      </motion.div>
    </AnimatePresence>
  );
}

function DetailSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-8 w-48" />
      <Skeleton className="h-32 w-full" />
      <Skeleton className="h-24 w-full" />
    </div>
  );
}
