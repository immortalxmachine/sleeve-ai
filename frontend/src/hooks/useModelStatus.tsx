import { createContext, useContext, type ReactNode } from "react";
import { api } from "../services/api";
import type { HealthResponse, ModelStatus } from "../types/api";
import { useAsync } from "./useAsync";

interface ConnectionContextValue {
  status: ModelStatus | undefined;
  health: HealthResponse | undefined;
  backendError: Error | undefined;
  loading: boolean;
  refresh: () => void;
}

const ConnectionContext = createContext<ConnectionContextValue | null>(null);

export function ConnectionProvider({ children }: { children: ReactNode }) {
  const health = useAsync(() => api.health());
  const status = useAsync(() => api.modelStatus(), [health.data?.status]);
  const value: ConnectionContextValue = {
    status: status.data,
    health: health.data,
    backendError: health.error,
    loading: health.loading || (status.loading && !status.data),
    refresh: () => { health.reload(); status.reload(); },
  };
  return <ConnectionContext.Provider value={value}>{children}</ConnectionContext.Provider>;
}

export function useConnection(): ConnectionContextValue {
  const ctx = useContext(ConnectionContext);
  if (!ctx) throw new Error("useConnection must be used inside ConnectionProvider");
  return ctx;
}

export type ConnectionLevel = "checking" | "connected" | "degraded" | "offline";

export function connectionLevel(c: ConnectionContextValue): ConnectionLevel {
  if (c.loading) return "checking";
  if (c.backendError) return "offline";
  if (c.status?.authenticated && c.status.version_exists) return "connected";
  return "degraded";
}
