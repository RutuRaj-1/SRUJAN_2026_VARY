import { createContext, useContext, type ReactNode } from "react";

import { usePwaLifecycle, type PwaLifecycleState } from "./usePwaLifecycle";

const PwaContext = createContext<PwaLifecycleState | null>(null);

export function PwaProvider({ children }: { children: ReactNode }) {
  const value = usePwaLifecycle();
  return <PwaContext.Provider value={value}>{children}</PwaContext.Provider>;
}

export function usePwa(): PwaLifecycleState {
  const ctx = useContext(PwaContext);
  if (!ctx) {
    return {
      isOnline: typeof navigator !== "undefined" ? navigator.onLine : true,
      isStandalone: false,
      isIos: false,
      canInstall: false,
      needRefresh: false,
      applyingUpdate: false,
      promptInstall: async () => "unavailable",
      applyAppUpdate: async () => {},
      dismissUpdate: () => {},
    };
  }
  return ctx;
}
