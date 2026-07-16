"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { validateDashboardData } from "../lib/dataContract";
import type { DashboardData } from "../lib/types";

type DashboardContextValue = {
  data: DashboardData | null;
  loading: boolean;
  error: string | null;
};

const DashboardContext = createContext<DashboardContextValue | null>(null);
let cachedData: DashboardData | null = null;

export function DashboardProvider({ children }: { children: React.ReactNode }) {
  const [data, setData] = useState<DashboardData | null>(cachedData);
  const [loading, setLoading] = useState(!cachedData);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cachedData) return;
    let active = true;
    fetch("/data/churnguard-dashboard.json")
      .then((response) => {
        if (!response.ok) throw new Error(`Falha ao carregar dados (${response.status})`);
        return response.json() as Promise<unknown>;
      })
      .then((payload) => {
        const validated = validateDashboardData(payload);
        cachedData = validated;
        if (active) setData(validated);
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Falha desconhecida");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const value = useMemo(() => ({ data, loading, error }), [data, loading, error]);
  return <DashboardContext.Provider value={value}>{children}</DashboardContext.Provider>;
}

export function useDashboardData() {
  const context = useContext(DashboardContext);
  if (!context) throw new Error("useDashboardData deve estar dentro de DashboardProvider");
  return context;
}
