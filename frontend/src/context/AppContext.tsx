import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import { DatasetSummary, Workspace } from '../types';

interface ToastMessage {
  id: number;
  type: 'success' | 'error' | 'info';
  text: string;
}

interface AppContextValue {
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  setActiveWorkspaceId: (id: number) => void;
  datasets: DatasetSummary[];
  activeDataset: DatasetSummary | null;
  setActiveDatasetId: (id: number | null) => void;
  refreshWorkspaces: () => Promise<Workspace[]>;
  refreshDatasets: (wsId?: number) => Promise<DatasetSummary[]>;
  activateDemoMode: () => Promise<void>;
  loading: boolean;
  notify: (type: ToastMessage['type'], text: string) => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWsState] = useState<number | null>(() => {
    const saved = localStorage.getItem('mf_active_ws');
    return saved ? Number(saved) : null;
  });
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [activeDatasetId, setActiveDsState] = useState<number | null>(() => {
    const saved = localStorage.getItem('mf_active_ds');
    return saved ? Number(saved) : null;
  });
  const [loading, setLoading] = useState(true);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const notify = useCallback((type: ToastMessage['type'], text: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, type, text }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const setActiveWorkspaceId = useCallback((id: number) => {
    setActiveWsState(id);
    localStorage.setItem('mf_active_ws', String(id));
  }, []);

  const setActiveDatasetId = useCallback((id: number | null) => {
    setActiveDsState(id);
    if (id !== null) localStorage.setItem('mf_active_ds', String(id));
    else localStorage.removeItem('mf_active_ds');
  }, []);

  const refreshDatasets = useCallback(async (wsId?: number) => {
    const targetWs = wsId ?? activeWorkspaceId;
    if (!targetWs) {
      setDatasets([]);
      return [];
    }
    const list = await api.listDatasets(targetWs);
    setDatasets(list);
    setActiveDsState((curr) => {
      if (curr && list.some((d) => d.id === curr)) return curr;
      const next = list[0]?.id ?? null;
      if (next !== null) localStorage.setItem('mf_active_ds', String(next));
      else localStorage.removeItem('mf_active_ds');
      return next;
    });
    return list;
  }, [activeWorkspaceId]);

  const refreshWorkspaces = useCallback(async () => {
    const list = await api.listWorkspaces();
    setWorkspaces(list);
    setActiveWsState((curr) => {
      if (curr && list.some((w) => w.id === curr)) return curr;
      const next = list[0]?.id ?? null;
      if (next !== null) localStorage.setItem('mf_active_ws', String(next));
      return next;
    });
    return list;
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const wsList = await refreshWorkspaces();
        const chosen = wsList.find((w) => w.id === activeWorkspaceId) || wsList[0];
        if (chosen) {
          await refreshDatasets(chosen.id);
        }
      } catch (err) {
        notify('error', err instanceof Error ? err.message : 'Failed to connect to MarketingFlow API.');
      } finally {
        setLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (activeWorkspaceId) {
      refreshDatasets(activeWorkspaceId).catch(() => {});
    }
  }, [activeWorkspaceId, refreshDatasets]);

  const activateDemoMode = useCallback(async () => {
    try {
      const res = await api.bootstrapDemo();
      await refreshWorkspaces();
      setActiveWorkspaceId(res.workspace_id);
      await refreshDatasets(res.workspace_id);
      notify('success', 'Demo workspace loaded with synthetic marketing datasets.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to initialize Demo Mode.');
    }
  }, [notify, refreshDatasets, refreshWorkspaces, setActiveWorkspaceId]);

  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId) || null;
  const activeDataset = datasets.find((d) => d.id === activeDatasetId) || null;

  return (
    <AppContext.Provider
      value={{
        workspaces,
        activeWorkspace,
        setActiveWorkspaceId,
        datasets,
        activeDataset,
        setActiveDatasetId,
        refreshWorkspaces,
        refreshDatasets,
        activateDemoMode,
        loading,
        notify,
      }}
    >
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`px-4 py-3 rounded-lg shadow-lg text-sm font-medium border flex items-center justify-between gap-3 ${
              t.type === 'success'
                ? 'bg-emerald-950 text-emerald-50 border-emerald-700'
                : t.type === 'error'
                ? 'bg-rose-950 text-rose-50 border-rose-700'
                : 'bg-slate-900 text-slate-50 border-slate-700'
            }`}
          >
            <span>{t.text}</span>
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
