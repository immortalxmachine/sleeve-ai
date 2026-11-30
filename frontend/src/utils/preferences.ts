import { useCallback, useState } from "react";

/** Local, non-sensitive UI preferences (stored in localStorage). */
export interface Preferences {
  autoOpenResult: boolean;
  historyPageSize: number;
  showClassIds: boolean;
}

export const DEFAULT_PREFS: Preferences = { autoOpenResult: true, historyPageSize: 20, showClassIds: false };
const KEY = "sleeve-ai:prefs";

export function loadPrefs(): Preferences {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULT_PREFS, ...JSON.parse(raw) } : DEFAULT_PREFS;
  } catch {
    return DEFAULT_PREFS;
  }
}

export function usePreferences() {
  const [prefs, setPrefs] = useState<Preferences>(loadPrefs);
  const update = useCallback((patch: Partial<Preferences>) => {
    setPrefs((prev) => {
      const next = { ...prev, ...patch };
      localStorage.setItem(KEY, JSON.stringify(next));
      return next;
    });
  }, []);
  const reset = useCallback(() => {
    localStorage.removeItem(KEY);
    setPrefs(DEFAULT_PREFS);
  }, []);
  return { prefs, update, reset };
}
