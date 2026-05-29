import { PIPELINE_MODULES } from "@/types";
import { useAppStore } from "@/stores/useAppStore";
import { ModuleNode } from "./ModuleNode";
import { PipelineConnector } from "./PipelineConnector";

export function PipelineFlowchart() {
  const modules = useAppStore((s) => s.modules);
  const selectedModuleId = useAppStore((s) => s.selectedModuleId);
  const selectModule = useAppStore((s) => s.selectModule);

  return (
    <div className="flex flex-col items-center">
      {PIPELINE_MODULES.map((config, index) => (
        <div key={config.id} className="flex w-full flex-col items-center">
          {index > 0 && (
            <PipelineConnector
              isActive={modules[PIPELINE_MODULES[index - 1].id].status === "completed"}
            />
          )}
          <ModuleNode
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
