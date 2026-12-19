import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  MAX_AUDIO_UPLOAD_BYTES,
  MAX_RECORDING_SECONDS,
  SpeechApiError,
  transcribeAudioClip,
} from "../../api/speech";
import { useSession } from "../../state/SessionContext";
import type { SupportedLocale } from "../../types/enums";
import {
  notifyMicrophoneStarting,
  subscribeSpeechEvents,
} from "../../utils/speechCoordination";
import { Button } from "../ui/Button";

export type VoiceInteractionMode = "dictation" | "conversation";

type RecorderPhase =
  | "idle"
  | "requesting_mic"
  | "recording"
  | "transcribing"
  | "reviewing"
  | "error";

interface VoiceRecorderProps {
  locale: SupportedLocale;
  disabled?: boolean;
  voiceMode?: VoiceInteractionMode;
  onVoiceModeChange?: (mode: VoiceInteractionMode) => void;
  showModeSelector?: boolean;
  compactComposer?: boolean;
  onConfirmTranscript: (editedTranscript: string) => void;
  onConversationTranscript?: (transcript: string) => Promise<void> | void;
  onBeforeStartRecording?: () => Promise<{ sessionId: string; guestToken: string } | null>;
  allowWithoutSession?: boolean;
}

function chooseSupportedRecorderMime(): string | undefined {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return undefined;
  }
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4;codecs=mp4a.40.2",
    "audio/mp4",
    "audio/aac",
  ];
  return candidates.find((mime) => MediaRecorder.isTypeSupported(mime));
}

export function VoiceRecorder({
  locale,
  disabled = false,
  voiceMode = "dictation",
  onVoiceModeChange,
  showModeSelector = false,
  compactComposer = false,
  onConfirmTranscript,
  onConversationTranscript,
  onBeforeStartRecording,
  allowWithoutSession = false,
}: VoiceRecorderProps) {
  const { t } = useTranslation();
  const { session, guestToken } = useSession();

  const transcriptBoxId = useId();
  const [phase, setPhase] = useState<RecorderPhase>("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [draftTranscript, setDraftTranscript] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [ttsSpeaking, setTtsSpeaking] = useState<boolean>(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<number | null>(null);
  const canceledRef = useRef<boolean>(false);
  const lastBlobRef = useRef<{ blob: Blob; filename: string } | null>(null);
  const activeAuthRef = useRef<{ sessionId: string; guestToken: string } | null>(null);
  const voiceModeRef = useRef<VoiceInteractionMode>(voiceMode);
  voiceModeRef.current = voiceMode;

  useEffect(() => {
    return subscribeSpeechEvents({
      onTtsStart: () => setTtsSpeaking(true),
      onTtsStop: () => setTtsSpeaking(false),
    });
  }, []);

  const cleanupMedia = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    mediaRecorderRef.current = null;
  }, []);

  useEffect(() => cleanupMedia, [cleanupMedia]);

  const mapSpeechError = useCallback(
    (err: unknown): string => {
      if (err instanceof SpeechApiError) {
        if (err.status === 413) return t("speech.errors.emptyOrTooLarge");
        if (err.status === 415) return t("speech.errors.unsupportedFormat");
        if (err.status === 429 || err.status === 402) return t("speech.errors.rateLimited");
        if (err.status === 503) return t("speech.errors.notConfigured");
        if (err.status === 401 || err.status === 403) return t("session.errors.unauthorized");
        return t("speech.errors.networkOrTimeout");
      }
      if (err instanceof DOMException) {
        if (
          err.name === "NotAllowedError" ||
          err.name === "PermissionDeniedError" ||
          err.name === "NotFoundError"
        ) {
          return t("speech.errors.permissionDenied");
        }
      }
      return t("speech.errors.networkOrTimeout");
    },
    [t]
  );

  const uploadBlobForTranscription = useCallback(
    async (blob: Blob, filename: string) => {
      const creds =
        session && guestToken
          ? { sessionId: session.id, guestToken }
          : activeAuthRef.current;

      if (!creds) {
        setErrorMessage(t("speech.sessionRequiredHint"));
        setPhase("error");
        return;
      }
      if (blob.size === 0 || blob.size > MAX_AUDIO_UPLOAD_BYTES) {
        setErrorMessage(t("speech.errors.emptyOrTooLarge"));
        setPhase("error");
        return;
      }

      lastBlobRef.current = { blob, filename };
      setPhase("transcribing");
      setErrorMessage(null);

      try {
        const result = await transcribeAudioClip({
          sessionId: creds.sessionId,
          guestToken: creds.guestToken,
          audioBlob: blob,
          filename,
          languageCode: locale,
        });
        const cleaned = result.transcript.trim();
        lastBlobRef.current = null;
        if (voiceModeRef.current === "conversation" && onConversationTranscript && cleaned) {
          setPhase("idle");
          await onConversationTranscript(cleaned);
          return;
        }
        setDraftTranscript(result.transcript);
        setPhase("reviewing");
      } catch (err) {
        setErrorMessage(mapSpeechError(err));
        setPhase("error");
      }
    },
    [guestToken, locale, mapSpeechError, onConversationTranscript, session, t]
  );

  const stopRecording = useCallback(() => {
    canceledRef.current = false;
    const rec = mediaRecorderRef.current;
    if (rec && rec.state !== "inactive") {
      rec.stop();
    }
  }, []);

  const cancelRecording = useCallback(() => {
    canceledRef.current = true;
    chunksRef.current = [];
    lastBlobRef.current = null;
    const rec = mediaRecorderRef.current;
    if (rec && rec.state !== "inactive") {
      rec.stop();
    } else {
      cleanupMedia();
    }
    setElapsedSeconds(0);
    setErrorMessage(null);
    setPhase("idle");
  }, [cleanupMedia]);

  const startRecording = useCallback(
    async (modeOverride?: VoiceInteractionMode) => {
      if (modeOverride) {
        voiceModeRef.current = modeOverride;
        onVoiceModeChange?.(modeOverride);
      }
      notifyMicrophoneStarting();

      if (!session || !guestToken) {
        if (onBeforeStartRecording) {
          const minted = await onBeforeStartRecording();
          if (!minted) {
            return;
          }
          activeAuthRef.current = minted;
        } else {
          setErrorMessage(t("speech.sessionRequiredHint"));
          setPhase("error");
          return;
        }
      } else {
        activeAuthRef.current = { sessionId: session.id, guestToken };
      }

      if (typeof window !== "undefined" && window.isSecureContext === false) {
        setErrorMessage(t("speech.errors.unsupportedBrowser"));
        setPhase("error");
        return;
      }

      if (
        typeof navigator === "undefined" ||
        !navigator.mediaDevices ||
        typeof navigator.mediaDevices.getUserMedia !== "function" ||
        typeof MediaRecorder === "undefined"
      ) {
        setErrorMessage(t("speech.errors.unsupportedBrowser"));
        setPhase("error");
        return;
      }

      setErrorMessage(null);
      setDraftTranscript("");
      lastBlobRef.current = null;
      canceledRef.current = false;
      setPhase("requesting_mic");

      try {
        let stream: MediaStream;
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            audio: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
        } catch (constraintErr) {
          if (
            constraintErr instanceof DOMException &&
            constraintErr.name === "OverconstrainedError"
          ) {
            stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          } else {
            throw constraintErr;
          }
        }
        streamRef.current = stream;

        const mimeType = chooseSupportedRecorderMime();
        const recorder = mimeType
          ? new MediaRecorder(stream, { mimeType })
          : new MediaRecorder(stream);

        chunksRef.current = [];
        recorder.ondataavailable = (ev: BlobEvent) => {
          if (ev.data && ev.data.size > 0) {
            chunksRef.current.push(ev.data);
          }
        };

        recorder.onstop = () => {
          const wasCanceled = canceledRef.current;
          const resolvedMime = recorder.mimeType || mimeType || "audio/webm";
          const recordedBlob = new Blob(chunksRef.current, { type: resolvedMime });
          chunksRef.current = [];
          cleanupMedia();

          if (wasCanceled) {
            return;
          }
          const ext = resolvedMime.includes("ogg")
            ? "ogg"
            : resolvedMime.includes("aac")
              ? "aac"
              : resolvedMime.includes("mp4")
                ? "m4a"
                : "webm";
          void uploadBlobForTranscription(recordedBlob, `voice-clip.${ext}`);
        };

        mediaRecorderRef.current = recorder;
        recorder.start();
        setElapsedSeconds(0);
        setPhase("recording");

        timerRef.current = window.setInterval(() => {
          setElapsedSeconds((prev) => {
            const next = prev + 1;
            if (next >= MAX_RECORDING_SECONDS) {
              stopRecording();
            }
            return next;
          });
        }, 1000);
      } catch (err) {
        cleanupMedia();
        setErrorMessage(mapSpeechError(err));
        setPhase("error");
      }
    },
    [
      cleanupMedia,
      guestToken,
      mapSpeechError,
      onBeforeStartRecording,
      onVoiceModeChange,
      session,
      stopRecording,
      t,
      uploadBlobForTranscription,
    ]
  );

  const handleRetry = useCallback(() => {
    const cached = lastBlobRef.current;
    if (cached) {
      void uploadBlobForTranscription(cached.blob, cached.filename);
    } else {
      setErrorMessage(null);
      setPhase("idle");
    }
  }, [uploadBlobForTranscription]);

  const handleConfirm = () => {
    const cleaned = draftTranscript.trim();
    if (!cleaned) return;
    onConfirmTranscript(cleaned);
    setDraftTranscript("");
    setPhase("idle");
  };

  const handleDiscard = () => {
    setDraftTranscript("");
    setErrorMessage(null);
    setPhase("idle");
  };

  const noSession = (!session || !guestToken) && !allowWithoutSession;
  const blocked = disabled || noSession;

  const statusOverlay = (
    <>
      {ttsSpeaking && phase === "idle" ? (
        <div
          role="status"
          aria-live="polite"
          className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#E3F2FD] border border-[#94CAF0] text-xs font-sans font-semibold text-[#075A92]"
        >
          <span className="w-2 h-2 rounded-full bg-[#075A92] animate-pulse" aria-hidden="true" />
          <span>{t("speech.speakingStatus")}</span>
        </div>
      ) : null}

      {phase === "recording" ? (
        <div
          role="status"
          aria-live="polite"
          className="bg-[#F2FAF8] border border-[#0D6862]/35 rounded-[12px] p-3 flex flex-wrap items-center justify-between gap-2"
        >
          <span className="inline-flex items-center gap-2 font-sans text-xs sm:text-sm font-semibold text-[#0D6862]">
            <span className="w-2.5 h-2.5 rounded-full bg-[#B91C1C] animate-pulse" aria-hidden="true" />
            {t("civicUi.composerListening", {
              seconds: elapsedSeconds,
              max: MAX_RECORDING_SECONDS,
            })}
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={stopRecording}
              className="!min-h-[48px] !bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
            >
              ■ {t("speech.stopAndTranscribe")}
            </Button>
            <Button variant="danger" size="sm" onClick={cancelRecording} className="!min-h-[48px]">
              ✕ {t("speech.cancelRecording")}
            </Button>
          </div>
        </div>
      ) : null}

      {phase === "transcribing" ? (
        <div
          role="status"
          aria-live="polite"
          className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3 flex items-center gap-2.5 font-sans text-sm font-medium text-[#1B365D]"
        >
          <span className="w-2.5 h-2.5 rounded-full bg-[#075A92] animate-pulse" aria-hidden="true" />
          <span>{t("speech.transcribing")}</span>
        </div>
      ) : null}

      {phase === "error" && errorMessage ? (
        <div
          role="alert"
          className="bg-[#FEE2E2] border border-[#B91C1C]/35 rounded-[12px] p-3 space-y-2"
        >
          <p className="font-sans text-sm font-semibold text-[#B91C1C] wrap-anywhere">
            ! {errorMessage}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="danger" size="sm" onClick={handleRetry} className="!min-h-[48px]">
              {t("speech.retryTranscribe")}
            </Button>
            <Button variant="outline" size="sm" onClick={handleDiscard} className="!min-h-[48px]">
              {t("common.close")}
            </Button>
          </div>
        </div>
      ) : null}

      {phase === "reviewing" ? (
        <div
          role="region"
          aria-label={t("speech.editTranscriptLabel")}
          className="bg-[#F5F9FC] border border-[#075A92]/40 rounded-[12px] p-3 space-y-2.5"
        >
          <label
            htmlFor={transcriptBoxId}
            className="block font-sans text-xs sm:text-sm font-semibold text-[#1B365D]"
          >
            {t("speech.editTranscriptLabel")}
          </label>
          <textarea
            id={transcriptBoxId}
            rows={2}
            value={draftTranscript}
            onChange={(e) => setDraftTranscript(e.target.value)}
            className="w-full px-3.5 py-2.5 text-base border border-[#CAD9E4] bg-white focus:border-[#0D6862] text-[#1B365D] rounded-[12px] font-sans"
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={!draftTranscript.trim()}
              onClick={handleConfirm}
              className="!min-h-[48px] !bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
            >
              {t("speech.useTranscript")}
            </Button>
            <Button variant="outline" size="sm" onClick={handleDiscard} className="!min-h-[48px]">
              {t("speech.discardTranscript")}
            </Button>
          </div>
        </div>
      ) : null}
    </>
  );

  // Unified composer inline controls: Dictation mic button + Voice Conversation button
  if (compactComposer) {
    return (
      <div className="space-y-2 min-w-0">
        {statusOverlay}
        {phase === "idle" || phase === "requesting_mic" ? (
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              disabled={blocked}
              onClick={() => void startRecording("dictation")}
              aria-label={t("speech.modes.dictationLabel")}
              title={t("speech.modes.dictationHint")}
              className="min-h-[44px] sm:min-h-[48px] px-2.5 sm:px-3.5 py-2 rounded-[12px] border border-[#CAD9E4] bg-white hover:bg-[#E3F2FD] text-[#1B365D] font-sans text-xs sm:text-sm font-semibold inline-flex items-center gap-1.5 whitespace-nowrap transition-colors disabled:opacity-45 disabled:cursor-not-allowed"
            >
              <svg className="w-4 h-4 text-[#075A92] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <rect x="9" y="2" width="6" height="12" rx="3" />
                <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8" strokeLinecap="round" />
              </svg>
              <span>{t("civicUi.composerDictateBtn")}</span>
            </button>

            {showModeSelector && onConversationTranscript ? (
              <button
                type="button"
                disabled={blocked}
                onClick={() => void startRecording("conversation")}
                aria-label={t("speech.modes.conversationLabel")}
                title={t("speech.modes.conversationHint")}
                className="min-h-[44px] sm:min-h-[48px] px-3 sm:px-4 py-2 rounded-[12px] border border-[#0D6862] bg-[#0D6862] hover:bg-[#09534E] text-white font-sans text-xs sm:text-sm font-semibold inline-flex items-center gap-1.5 whitespace-nowrap transition-colors disabled:opacity-45 disabled:cursor-not-allowed shadow-sm"
              >
                <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d="M12 4v16M7 8v8M17 8v8M3 11v2M21 11v2" strokeLinecap="round" />
                </svg>
                <span>{t("civicUi.composerConvoBtn")}</span>
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
    );
  }

  // Standalone voice panel (used gracefully if rendered independently outside unified composer)
  return (
    <div className="bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[14px] p-3.5 space-y-2.5">
      {statusOverlay}
      {phase === "idle" || phase === "requesting_mic" ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            variant="secondary"
            size="md"
            disabled={blocked}
            isLoading={phase === "requesting_mic"}
            onClick={() => void startRecording("dictation")}
            className="min-h-[48px] !bg-[#0D6862] !text-white !border-[#0D6862]"
          >
            {t("speech.startRecording")}
          </Button>
          <span className="font-sans text-xs text-[#475569]">
            {t("speech.ephemeralNotice")}
          </span>
        </div>
      ) : null}
    </div>
  );
}
