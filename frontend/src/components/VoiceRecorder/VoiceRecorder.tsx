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
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";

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
  onConfirmTranscript: (editedTranscript: string) => void;
}

function chooseSupportedRecorderMime(): string | undefined {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return undefined;
  }
  const candidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
  return candidates.find((mime) => MediaRecorder.isTypeSupported(mime));
}

export function VoiceRecorder({
  locale,
  disabled = false,
  onConfirmTranscript,
}: VoiceRecorderProps) {
  const { t } = useTranslation();
  const { session, guestToken } = useSession();

  const transcriptBoxId = useId();
  const [phase, setPhase] = useState<RecorderPhase>("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [draftTranscript, setDraftTranscript] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<number | null>(null);
  const canceledRef = useRef<boolean>(false);
  const lastBlobRef = useRef<{ blob: Blob; filename: string } | null>(null);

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
      if (!session || !guestToken) {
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
          sessionId: session.id,
          guestToken,
          audioBlob: blob,
          filename,
          languageCode: locale,
        });
        setDraftTranscript(result.transcript);
        setPhase("reviewing");
        lastBlobRef.current = null;
      } catch (err) {
        setErrorMessage(mapSpeechError(err));
        setPhase("error");
      }
    },
    [guestToken, locale, mapSpeechError, session, t]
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
    if (!session || !guestToken) {
      setErrorMessage(t("speech.sessionRequiredHint"));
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
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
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

  const noSession = !session || !guestToken || disabled;

  return (
    <Card variant="cream" padding="sm" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`w-3 h-3 border border-black ${
              phase === "recording" ? "bg-[#B91C1C] animate-pulse" : "bg-[#0D6862]"
            }`}
            aria-hidden="true"
          />
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-black">
            {t("speech.voiceInputHeading")} ({locale})
          </span>
        </div>

        <span className="font-mono text-[11px] text-[#555555]">
          {t("speech.ephemeralNotice")}
        </span>
      </div>

      {noSession ? (
        <p className="font-sans text-xs sm:text-sm text-[#222222] bg-white border border-black p-2.5">
          {t("speech.sessionRequiredHint")}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {phase === "idle" || phase === "requesting_mic" ? (
          <Button
            variant="dark"
            size="sm"
            disabled={noSession}
            isLoading={phase === "requesting_mic"}
            onClick={() => void startRecording()}
          >
            ● {t("speech.startRecording")}
          </Button>
        ) : null}

        {phase === "recording" ? (
          <>
            <span
              role="status"
              aria-live="polite"
              className="px-2.5 py-1 border-2 border-black bg-[#FEF08A] font-mono text-xs font-bold text-black"
            >
              {t("speech.recordingLive", {
                seconds: elapsedSeconds,
                max: MAX_RECORDING_SECONDS,
              })}
            </span>
            <Button variant="primary" size="sm" onClick={stopRecording}>
              ■ {t("speech.stopAndTranscribe")}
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
          className="bg-red-100 border-2 border-black p-3 space-y-2 shadow-[2px_2px_0px_0px_#111111]"
        >
          <p className="font-mono text-xs font-bold text-[#991B1B]">
            ■ {errorMessage}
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
          className="bg-white border-2 border-black p-3 space-y-2.5 shadow-[2px_2px_0px_0px_#111111]"
        >
          <label
            htmlFor={transcriptBoxId}
            className="block font-mono text-xs font-bold uppercase tracking-wider text-black"
          >
            {t("speech.editTranscriptLabel")}
          </label>
          <p className="font-sans text-xs text-[#555555]">
            {t("speech.editTranscriptHint")}
          </p>
          <textarea
            id={transcriptBoxId}
            rows={2}
            value={draftTranscript}
            onChange={(e) => setDraftTranscript(e.target.value)}
            className="w-full px-3 py-2 text-sm border-2 border-black bg-[#F4F3EE] focus:bg-white text-black rounded-none font-sans"
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="primary"
              size="sm"
              disabled={!draftTranscript.trim()}
              onClick={handleConfirm}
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
