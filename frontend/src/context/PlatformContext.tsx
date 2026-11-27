import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '@/lib/api';
import type { ModuleInfo, ModuleKey } from '@/lib/types';

interface PlatformValue {
  modules: ModuleInfo[] | null;
  modulesError: string | null;
  module: (key: ModuleKey) => ModuleInfo | undefined;
  refreshModules: () => Promise<void>;
  assistantEnabled: boolean;
  assistantOpen: boolean;
  assistantAnalysisId: string | null;
  openAssistant: (analysisId?: string | null) => void;
  closeAssistant: () => void;
}

const PlatformContext = createContext<PlatformValue | null>(null);

export function PlatformProvider({ children }: { children: ReactNode }) {
  const [modules, setModules] = useState<ModuleInfo[] | null>(null);
  const [modulesError, setModulesError] = useState<string | null>(null);
  const [assistantEnabled, setAssistantEnabled] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantAnalysisId, setAssistantAnalysisId] = useState<string | null>(null);

  const refreshModules = useCallback(async () => {
    try { setModules(await api.modules()); setModulesError(null); }
    catch (e) { setModulesError(e instanceof Error ? e.message : 'Could not load modules.'); }
  }, []);

  useEffect(() => {
    void refreshModules();
    api.assistantStatus().then((s) => setAssistantEnabled(s.enabled)).catch(() => setAssistantEnabled(false));
  }, [refreshModules]);

  const value: PlatformValue = {
    modules, modulesError, refreshModules, assistantEnabled, assistantOpen, assistantAnalysisId,
    module: (key) => modules?.find((m) => m.key === key),
    openAssistant: (analysisId) => { setAssistantAnalysisId(analysisId ?? null); setAssistantOpen(true); },
    closeAssistant: () => setAssistantOpen(false),
  };
  return <PlatformContext.Provider value={value}>{children}</PlatformContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function usePlatform() {
  const value = useContext(PlatformContext);
  if (!value) throw new Error('usePlatform must be used inside PlatformProvider');
  return value;
}
