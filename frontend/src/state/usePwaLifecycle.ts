import { useCallback, useEffect, useRef, useState } from "react";

interface BeforeInstallPromptEvent extends Event {
  readonly platforms: string[];
  readonly userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
  prompt: () => Promise<void>;
}

function detectStandalone(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  const mqStandalone =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(display-mode: standalone)").matches;
  const nav = window.navigator as Navigator & { standalone?: boolean };
  return Boolean(mqStandalone || nav.standalone === true);
}

function detectIos(): boolean {
  if (typeof window === "undefined" || typeof window.navigator === "undefined") {
    return false;
  }
  const ua = window.navigator.userAgent || "";
  return /iphone|ipad|ipod/i.test(ua);
}

export interface PwaLifecycleState {
  isOnline: boolean;
  isStandalone: boolean;
  isIos: boolean;
  canInstall: boolean;
  needRefresh: boolean;
  applyingUpdate: boolean;
  promptInstall: () => Promise<"accepted" | "dismissed" | "unavailable">;
  applyAppUpdate: () => Promise<void>;
  dismissUpdate: () => void;
}

export function usePwaLifecycle(): PwaLifecycleState {
  const [isOnline, setIsOnline] = useState<boolean>(() =>
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const [isStandalone, setIsStandalone] = useState<boolean>(detectStandalone);
  const [isIos] = useState<boolean>(detectIos);
  const [canInstall, setCanInstall] = useState<boolean>(false);
  const [needRefresh, setNeedRefresh] = useState<boolean>(false);
  const [applyingUpdate, setApplyingUpdate] = useState<boolean>(false);

  const deferredPromptRef = useRef<BeforeInstallPromptEvent | null>(null);
  const updateSwRef = useRef<((reloadPage?: boolean) => Promise<void>) | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }

    const handleOnline = () => setIsOnline(true);
    const handleOffline = () => setIsOnline(false);

    const handleBeforeInstallPrompt = (event: Event) => {
      event.preventDefault();
      deferredPromptRef.current = event as BeforeInstallPromptEvent;
      setCanInstall(true);
    };

    const handleAppInstalled = () => {
      deferredPromptRef.current = null;
      setCanInstall(false);
      setIsStandalone(true);
    };

    const mq =
      typeof window.matchMedia === "function"
        ? window.matchMedia("(display-mode: standalone)")
        : null;
    const handleDisplayModeChange = () => setIsStandalone(detectStandalone());

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    window.addEventListener("beforeinstallprompt", handleBeforeInstallPrompt);
    window.addEventListener("appinstalled", handleAppInstalled);
    mq?.addEventListener?.("change", handleDisplayModeChange);

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("beforeinstallprompt", handleBeforeInstallPrompt);
      window.removeEventListener("appinstalled", handleAppInstalled);
      mq?.removeEventListener?.("change", handleDisplayModeChange);
    };
  }, []);

  useEffect(() => {
    if (
      typeof window === "undefined" ||
      typeof navigator === "undefined" ||
      !("serviceWorker" in navigator) ||
      import.meta.env.MODE === "test"
    ) {
      return;
    }

    let cancelled = false;
    void import("virtual:pwa-register")
      .then(({ registerSW }) => {
        if (cancelled) return;
        const updateFn = registerSW({
          immediate: true,
          onNeedRefresh() {
            if (!cancelled) {
              setNeedRefresh(true);
            }
          },
          onOfflineReady() {
            // Static shell ready cleanly without interrupting session flow.
          },
        });
        updateSwRef.current = updateFn;
      })
      .catch(() => {
        // Non-fatal in preview/unsupported browsers without active SW.
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const promptInstall = useCallback(async () => {
    const promptEvent = deferredPromptRef.current;
    if (!promptEvent) {
      return "unavailable" as const;
    }
    try {
      await promptEvent.prompt();
      const choice = await promptEvent.userChoice;
      deferredPromptRef.current = null;
      setCanInstall(false);
      if (choice.outcome === "accepted") {
        setIsStandalone(true);
      }
      return choice.outcome;
    } catch {
      return "unavailable" as const;
    }
  }, []);

  const applyAppUpdate = useCallback(async () => {
    if (!updateSwRef.current) {
      setNeedRefresh(false);
      return;
    }
    setApplyingUpdate(true);
    try {
      await updateSwRef.current(true);
    } finally {
      setApplyingUpdate(false);
    }
  }, []);

  const dismissUpdate = useCallback(() => {
    setNeedRefresh(false);
  }, []);

  return {
    isOnline,
    isStandalone,
    isIos,
    canInstall,
    needRefresh,
    applyingUpdate,
    promptInstall,
    applyAppUpdate,
    dismissUpdate,
  };
}
