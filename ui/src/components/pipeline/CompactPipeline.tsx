import { PIPELINE_MODULES } from "@/types";
import { useAppStore } from "@/stores/useAppStore";
import { CompactModuleChip } from "./CompactModuleChip";
import { HorizontalConnector } from "./HorizontalConnector";

export function CompactPipeline() {
  const modules = useAppStore((s) => s.modules);
  const selectedModuleId = useAppStore((s) => s.selectedModuleId);
  const selectModule = useAppStore((s) => s.selectModule);

  return (
    <div className="flex w-full items-stretch">
      {PIPELINE_MODULES.map((config, index) => (
        <div key={config.id} className="flex flex-1 items-stretch">
          {index > 0 && (
            <HorizontalConnector
              isActive={modules[PIPELINE_MODULES[index - 1].id].status === "completed"}
            />
          )}
          <CompactModuleChip
            config={config}
            state={modules[config.id]}
            isSelected={selectedModuleId === config.id}
            onSelect={() => selectModule(config.id)}
          />
        </div>
      ))}
    </div>
  );
}
