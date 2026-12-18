export type SpeechEventType = "jansetu:mic-start" | "jansetu:tts-start" | "jansetu:tts-stop";

interface SpeechEventDetail {
  sourceId?: string;
}

export function notifyMicrophoneStarting(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent<SpeechEventDetail>("jansetu:mic-start"));
}

export function notifySpeechPlaybackStarting(sourceId: string): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(
    new CustomEvent<SpeechEventDetail>("jansetu:tts-start", { detail: { sourceId } })
  );
}

export function notifySpeechPlaybackStopped(sourceId: string): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(
    new CustomEvent<SpeechEventDetail>("jansetu:tts-stop", { detail: { sourceId } })
  );
}

export function subscribeSpeechEvents(callbacks: {
  onMicStart?: () => void;
  onTtsStart?: (sourceId?: string) => void;
  onTtsStop?: (sourceId?: string) => void;
}): () => void {
  if (typeof window === "undefined") {
    return () => {};
  }

  const handleMic = () => callbacks.onMicStart?.();
  const handleTtsStart = (ev: Event) => {
    const detail = (ev as CustomEvent<SpeechEventDetail>).detail;
    callbacks.onTtsStart?.(detail?.sourceId);
  };
  const handleTtsStop = (ev: Event) => {
    const detail = (ev as CustomEvent<SpeechEventDetail>).detail;
    callbacks.onTtsStop?.(detail?.sourceId);
  };

  window.addEventListener("jansetu:mic-start", handleMic);
  window.addEventListener("jansetu:tts-start", handleTtsStart);
  window.addEventListener("jansetu:tts-stop", handleTtsStop);

  return () => {
    window.removeEventListener("jansetu:mic-start", handleMic);
    window.removeEventListener("jansetu:tts-start", handleTtsStart);
    window.removeEventListener("jansetu:tts-stop", handleTtsStop);
  };
}
