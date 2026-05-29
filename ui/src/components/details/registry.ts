import { lazy } from "react";
import type { ModuleId } from "@/types";

const MetadataDetail = lazy(() => import("./MetadataDetail"));
const FontDetail = lazy(() => import("./FontDetail"));
const SpacingDetail = lazy(() => import("./SpacingDetail"));
const ReconciliationDetail = lazy(() => import("./ReconciliationDetail"));
const LanguageDetail = lazy(() => import("./LanguageDetail"));

export const detailRenderers: Record<ModuleId, React.ComponentType<{ result: unknown }>> = {
  "metadata-analysis": MetadataDetail as React.ComponentType<{ result: unknown }>,
  "font-analysis": FontDetail as React.ComponentType<{ result: unknown }>,
  "spacing-detection": SpacingDetail as React.ComponentType<{ result: unknown }>,
  "reconciliation": ReconciliationDetail as React.ComponentType<{ result: unknown }>,
  "language": LanguageDetail as React.ComponentType<{ result: unknown }>,
};
