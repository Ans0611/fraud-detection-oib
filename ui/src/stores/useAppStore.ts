import { create } from "zustand";
import type { ModuleId, ModuleStatus } from "@/types";
import type { AppState, ModuleResult, ModuleState, UploadState } from "@/types/store";

const initialUpload: UploadState = {
  file: null,
  fileName: null,
  fileSize: null,
  status: "idle",
};

const initialModuleState: ModuleState = {
  status: "idle",
  result: null,
  error: null,
  debugPdfUrl: null,
};

interface AppActions {
  // Upload actions
  setFile: (file: File) => void;
  resetUpload: () => void;
  setUploadStatus: (status: UploadState["status"]) => void;

  // Module actions
  setModuleStatus: (moduleId: ModuleId, status: ModuleStatus) => void;
  setModuleResult: (moduleId: ModuleId, result: ModuleResult) => void;
  setModuleError: (moduleId: ModuleId, error: string) => void;
  setModuleDebugPdfUrl: (moduleId: ModuleId, url: string | null) => void;
  resetModules: () => void;

  // UI actions
  selectModule: (moduleId: ModuleId | null) => void;
  setIsPipelineRunning: (running: boolean) => void;
}

export const useAppStore = create<AppState & AppActions>()((set) => ({
  // State
  upload: initialUpload,
  modules: {
    "metadata-analysis": { ...initialModuleState },
    "font-analysis": { ...initialModuleState },
    "spacing-detection": { ...initialModuleState },
    "reconciliation": { ...initialModuleState },
    "language": { ...initialModuleState },
  },
  selectedModuleId: null,
  isPipelineRunning: false,

  // Upload actions
  setFile: (file) =>
    set((state) => {
      for (const moduleState of Object.values(state.modules)) {
        if (moduleState.debugPdfUrl) {
          URL.revokeObjectURL(moduleState.debugPdfUrl);
        }
      }
      return {
        upload: { file, fileName: file.name, fileSize: file.size, status: "selected" },
        modules: {
          "metadata-analysis": { ...initialModuleState },
          "font-analysis": { ...initialModuleState },
          "spacing-detection": { ...initialModuleState },
          "reconciliation": { ...initialModuleState },
          "language": { ...initialModuleState },
        },
        selectedModuleId: null,
      };
    }),
  resetUpload: () => set({ upload: initialUpload }),
  setUploadStatus: (status) =>
    set((state) => ({ upload: { ...state.upload, status } })),

  // Module actions
  setModuleStatus: (moduleId, status) =>
    set((state) => ({
      modules: { ...state.modules, [moduleId]: { ...state.modules[moduleId], status } },
    })),
  setModuleResult: (moduleId, result) =>
    set((state) => ({
      modules: {
        ...state.modules,
        [moduleId]: { ...state.modules[moduleId], status: "completed", result, error: null },
      },
    })),
  setModuleError: (moduleId, error) =>
    set((state) => ({
      modules: {
        ...state.modules,
        [moduleId]: { ...state.modules[moduleId], status: "error", error },
      },
    })),
  setModuleDebugPdfUrl: (moduleId, url) =>
    set((state) => {
      const existing = state.modules[moduleId]?.debugPdfUrl;
      if (existing && existing !== url) {
        URL.revokeObjectURL(existing);
      }
      return {
        modules: {
          ...state.modules,
          [moduleId]: { ...state.modules[moduleId], debugPdfUrl: url },
        },
      };
    }),
  resetModules: () =>
    set((state) => {
      for (const moduleState of Object.values(state.modules)) {
        if (moduleState.debugPdfUrl) {
          URL.revokeObjectURL(moduleState.debugPdfUrl);
        }
      }
      return {
        modules: {
          "metadata-analysis": { ...initialModuleState },
          "font-analysis": { ...initialModuleState },
          "spacing-detection": { ...initialModuleState },
          "reconciliation": { ...initialModuleState },
          "language": { ...initialModuleState },
        },
        selectedModuleId: null,
      };
    }),

  // UI actions
  selectModule: (moduleId) => set({ selectedModuleId: moduleId }),
  setIsPipelineRunning: (running) => set({ isPipelineRunning: running }),
}));
