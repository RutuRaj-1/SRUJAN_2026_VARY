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
import { Card } from "../ui/Card";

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

  const startRecording = useCallback(async () => {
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

    if (
      typeof window !== "undefined" &&
      window.isSecureContext === false
    ) {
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
  }, [cleanupMedia, guestToken, mapSpeechError, session, stopRecording, t, uploadBlobForTranscription]);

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

  return (
    <Card
      variant="flat"
      padding="sm"
      className="rounded-[16px] border border-[#0D6862]/30 bg-[#F2FAF8] shadow-sm space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            className={`w-3 h-3 rounded-full ${
              phase === "recording"
                ? "bg-[#B91C1C] animate-pulse"
                : ttsSpeaking || phase === "transcribing"
                  ? "bg-[#075A92] animate-pulse"
                  : "bg-[#0D6862]"
            }`}
            aria-hidden="true"
          />
          <span className="font-sans text-sm font-semibold text-[#1B365D]">
            {t("speech.voiceInputHeading")} ({t(`locales.native.${locale}`)})
          </span>
          {ttsSpeaking ? (
            <span
              role="status"
              className="px-2.5 py-0.5 rounded-full bg-[#E3F2FD] border border-[#94CAF0] font-sans text-xs font-semibold text-[#075A92]"
            >
              {t("speech.speakingStatus")}
            </span>
          ) : null}
        </div>

        <span className="font-sans text-xs text-[#475569]">
          {t("speech.ephemeralNotice")}
        </span>
      </div>

      {showModeSelector && onVoiceModeChange ? (
        <div
          className="grid grid-cols-1 sm:grid-cols-2 gap-2 bg-white border border-[#CAD9E4] rounded-[12px] p-2"
          role="radiogroup"
          aria-label={t("speech.modes.groupLabel")}
        >
          <button
            type="button"
            role="radio"
            aria-checked={voiceMode === "dictation"}
            onClick={() => onVoiceModeChange("dictation")}
            className={`min-h-[52px] text-left px-3 py-2 rounded-[10px] border transition-colors ${
              voiceMode === "dictation"
                ? "bg-[#E3F2FD] border-[#075A92] text-[#1B365D] shadow-sm"
                : "bg-white border-transparent text-[#475569] hover:bg-[#F5F9FC]"
            }`}
          >
            <span className="block font-sans text-xs sm:text-sm font-bold text-[#1B365D]">
              ✎ {t("speech.modes.dictationLabel")}
            </span>
            <span className="block font-sans text-xs text-[#475569]">
              {t("speech.modes.dictationHint")}
            </span>
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={voiceMode === "conversation"}
            onClick={() => onVoiceModeChange("conversation")}
            className={`min-h-[52px] text-left px-3 py-2 rounded-[10px] border transition-colors ${
              voiceMode === "conversation"
                ? "bg-[#A8E6DB]/45 border-[#0D6862] text-[#1B365D] shadow-sm"
                : "bg-white border-transparent text-[#475569] hover:bg-[#F5F9FC]"
            }`}
          >
            <span className="block font-sans text-xs sm:text-sm font-bold text-[#0D6862]">
              🎙 {t("speech.modes.conversationLabel")}
            </span>
            <span className="block font-sans text-xs text-[#475569]">
              {t("speech.modes.conversationHint")}
            </span>
          </button>
        </div>
      ) : null}

      {noSession ? (
        <p className="font-sans text-sm text-[#1B365D] bg-white border border-[#CAD9E4] rounded-[10px] p-3">
          {t("speech.sessionRequiredHint")}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center gap-2.5">
        {phase === "idle" || phase === "requesting_mic" ? (
          <Button
            variant="secondary"
            size="md"
            disabled={blocked}
            isLoading={phase === "requesting_mic"}
            onClick={() => void startRecording()}
            className="w-full sm:w-auto min-h-[48px] !bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
          >
            ● {t("speech.startRecording")}
          </Button>
        ) : null}

        {phase === "recording" ? (
          <>
            <span
              role="status"
              aria-live="polite"
              className="px-3 py-1.5 rounded-full border border-[#785300]/30 bg-[#FFF4B5] font-sans text-xs sm:text-sm font-semibold text-[#785300]"
            >
              {t("speech.recordingLive", {
                seconds: elapsedSeconds,
                max: MAX_RECORDING_SECONDS,
              })}
            </span>
            <Button
              variant="secondary"
              size="sm"
              onClick={stopRecording}
              className="!bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
            >
              <span aria-hidden="true">■</span> {t("speech.stopAndTranscribe")}
            </Button>
            <Button variant="danger" size="sm" onClick={cancelRecording}>
              ✕ {t("speech.cancelRecording")}
            </Button>
          </>
        ) : null}

        {phase === "transcribing" ? (
          <div className="flex items-center gap-2" role="status" aria-live="polite">
            <Button variant="secondary" size="sm" isLoading disabled>
              {t("speech.transcribing")}
            </Button>
          </div>
        ) : null}
      </div>

      {phase === "error" && errorMessage ? (
        <div
          role="alert"
          className="bg-[#FEE2E2] border border-[#B91C1C]/35 rounded-[12px] p-3 space-y-2 shadow-sm"
        >
          <p className="font-sans text-sm font-semibold text-[#B91C1C]">
            ! {errorMessage}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="danger" size="sm" onClick={handleRetry}>
              {t("speech.retryTranscribe")}
            </Button>
            <Button variant="outline" size="sm" onClick={handleDiscard}>
              {t("common.close")}
            </Button>
          </div>
        </div>
      ) : null}

      {phase === "reviewing" ? (
        <div
          role="region"
          aria-label={t("speech.editTranscriptLabel")}
          className="bg-white border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-2.5 shadow-sm"
        >
          <label
            htmlFor={transcriptBoxId}
            className="block font-sans text-sm font-semibold text-[#1B365D]"
          >
            {t("speech.editTranscriptLabel")}
          </label>
          <p className="font-sans text-xs sm:text-sm text-[#475569]">
            {t("speech.editTranscriptHint")}
          </p>
          <textarea
            id={transcriptBoxId}
            rows={2}
            value={draftTranscript}
            onChange={(e) => setDraftTranscript(e.target.value)}
            className="w-full px-3.5 py-2.5 text-base border border-[#CAD9E4] bg-[#F5F9FC] focus:bg-white focus:border-[#0D6862] text-[#1B365D] rounded-[10px] font-sans"
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={!draftTranscript.trim()}
              onClick={handleConfirm}
              className="!bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
            >
              {t("speech.useTranscript")}
            </Button>
            <Button variant="outline" size="sm" onClick={handleDiscard}>
              {t("speech.discardTranscript")}
            </Button>
          </div>
        </div>
      ) : null}
    </Card>
  );
}
