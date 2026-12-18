import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  base64ToAudioBlobUrl,
  SpeechApiError,
  synthesizeSpeechAudio,
} from "../../api/speech";
import { useSession } from "../../state/SessionContext";
import type { SupportedLocale } from "../../types/enums";
import {
  notifySpeechPlaybackStarting,
  notifySpeechPlaybackStopped,
  subscribeSpeechEvents,
} from "../../utils/speechCoordination";
import { Button } from "../ui/Button";

interface AudioPlayerProps {
  text: string;
  locale: SupportedLocale;
  autoPlay?: boolean;
}

type PlaybackState = "idle" | "loading" | "playing" | "paused" | "ended" | "error";

export function AudioPlayer({
  text,
  locale,
  autoPlay = false,
}: AudioPlayerProps) {
  const { t } = useTranslation();
  const { session, guestToken } = useSession();
  const playerId = useId();

  const [state, setState] = useState<PlaybackState>("idle");
  const [speed, setSpeed] = useState<1 | 1.25>(1);
  const [errorText, setErrorText] = useState<string | null>(null);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const objectUrlRef = useRef<string | null>(null);
  const cachedKeyRef = useRef<string | null>(null);
  const autoPlayedKeyRef = useRef<string | null>(null);

  const revokeUrl = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = null;
    }
    cachedKeyRef.current = null;
    notifySpeechPlaybackStopped(playerId);
  }, [playerId]);

  useEffect(() => {
    return subscribeSpeechEvents({
      onMicStart: () => {
        if (audioRef.current) {
          audioRef.current.pause();
          audioRef.current.currentTime = 0;
        }
        setState((prev) => (prev === "playing" || prev === "loading" ? "idle" : prev));
        notifySpeechPlaybackStopped(playerId);
      },
      onTtsStart: (sourceId) => {
        if (sourceId && sourceId !== playerId && audioRef.current) {
          audioRef.current.pause();
          audioRef.current.currentTime = 0;
          setState((prev) => (prev === "playing" || prev === "loading" ? "idle" : prev));
        }
      },
    });
  }, [playerId]);

  useEffect(() => {
    revokeUrl();
    setState("idle");
    setErrorText(null);
  }, [locale, revokeUrl, text]);

  useEffect(() => revokeUrl, [revokeUrl]);

  const playFromUrl = useCallback(
    async (url: string, playbackRate: number) => {
      if (audioRef.current) {
        audioRef.current.pause();
      }
      notifySpeechPlaybackStarting(playerId);
      const audio = new Audio(url);
      audio.playbackRate = playbackRate;
      audio.onended = () => {
        notifySpeechPlaybackStopped(playerId);
        setState("ended");
      };
      audio.onerror = () => {
        notifySpeechPlaybackStopped(playerId);
        setErrorText(t("speech.errors.networkOrTimeout"));
        setState("error");
      };
      audioRef.current = audio;
      try {
        await audio.play();
        setState("playing");
      } catch (playErr) {
        notifySpeechPlaybackStopped(playerId);
        if (playErr instanceof DOMException && playErr.name === "NotAllowedError") {
          setErrorText(t("pwa.tapPlayFallback"));
          setState("paused");
          return;
        }
        throw playErr;
      }
    },
    [playerId, t]
  );

  const synthesizeAndPlay = useCallback(async () => {
    if (!session || !guestToken) {
      setErrorText(t("speech.sessionRequiredHint"));
      setState("error");
      return;
    }

    const cacheKey = `${locale}::${text}`;
    if (cachedKeyRef.current === cacheKey && objectUrlRef.current) {
      try {
        await playFromUrl(objectUrlRef.current, speed);
        return;
      } catch {
        // Fall through to re-synthesize or show error cleanly.
      }
    }

    setState("loading");
    setErrorText(null);
    notifySpeechPlaybackStarting(playerId);
    try {
      const result = await synthesizeSpeechAudio({
        sessionId: session.id,
        guestToken,
        text,
        languageCode: locale,
      });
      revokeUrl();
      const url = base64ToAudioBlobUrl(result.audio_base64, result.mime_type);
      objectUrlRef.current = url;
      cachedKeyRef.current = cacheKey;
      await playFromUrl(url, speed);
    } catch (err) {
      notifySpeechPlaybackStopped(playerId);
      if (err instanceof SpeechApiError) {
        if (err.status === 429 || err.status === 402) {
          setErrorText(t("speech.errors.rateLimited"));
        } else if (err.status === 503) {
          setErrorText(t("speech.errors.notConfigured"));
        } else if (err.status === 401 || err.status === 403) {
          setErrorText(t("session.errors.unauthorized"));
        } else {
          setErrorText(t("speech.errors.networkOrTimeout"));
        }
      } else {
        setErrorText(t("speech.errors.networkOrTimeout"));
      }
      setState("error");
    }
  }, [guestToken, locale, playFromUrl, revokeUrl, session, speed, t, text]);

  useEffect(() => {
    const key = `${locale}::${text}`;
    if (autoPlay && session && guestToken && autoPlayedKeyRef.current !== key) {
      autoPlayedKeyRef.current = key;
      void synthesizeAndPlay();
    }
  }, [autoPlay, guestToken, locale, session, synthesizeAndPlay, text]);

  const handlePause = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      notifySpeechPlaybackStopped(playerId);
      setState("paused");
    }
  };

  const handleResume = () => {
    if (audioRef.current) {
      notifySpeechPlaybackStarting(playerId);
      setErrorText(null);
      void audioRef.current
        .play()
        .then(() => setState("playing"))
        .catch(() => {
          notifySpeechPlaybackStopped(playerId);
          setState("error");
        });
    }
  };

  const handleStop = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    notifySpeechPlaybackStopped(playerId);
    setState("idle");
  };

  const toggleSpeed = () => {
    const nextSpeed: 1 | 1.25 = speed === 1 ? 1.25 : 1;
    setSpeed(nextSpeed);
    if (audioRef.current) {
      audioRef.current.playbackRate = nextSpeed;
    }
  };

  const hasSession = Boolean(session && guestToken);

  return (
    <div
      className="pt-2.5 mt-2.5 border-t border-[#CAD9E4]/60 space-y-2"
      aria-label={t("speech.audioPlayerLabel")}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[12px] px-3 py-2">
        <div className="flex flex-wrap items-center gap-2">
          {(state === "idle" || state === "ended") && (
            <Button
              variant="secondary"
              size="sm"
              disabled={!hasSession}
              onClick={() => void synthesizeAndPlay()}
              className="!bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
            >
              ▶ {state === "ended" ? t("speech.replayAudio") : t("speech.playAudio")}
            </Button>
          )}

          {state === "loading" && (
            <Button variant="secondary" size="sm" isLoading disabled>
              {t("speech.synthesizing")}
            </Button>
          )}

          {state === "playing" && (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={handlePause}
                className="!border-[#0D6862]/40 !text-[#0D6862] hover:!bg-[#A8E6DB]/40"
              >
                ❚❚ {t("speech.pauseAudio")}
              </Button>
              <Button variant="secondary" size="sm" onClick={handleStop}>
                <span aria-hidden="true">■</span> {t("speech.stopAudio")}
              </Button>
            </>
          )}

          {state === "paused" && (
            <>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleResume}
                className="!bg-[#0D6862] !text-white !border-[#0D6862] hover:!bg-[#09534E]"
              >
                ▶ {t("speech.resumeAudio")}
              </Button>
              <Button variant="outline" size="sm" onClick={() => void synthesizeAndPlay()}>
                ↺ {t("speech.replayAudio")}
              </Button>
              <Button variant="secondary" size="sm" onClick={handleStop}>
                <span aria-hidden="true">■</span> {t("speech.stopAudio")}
              </Button>
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          <span
            role="status"
            className={`inline-flex items-center gap-1.5 text-xs font-sans font-semibold px-2.5 py-0.5 rounded-full ${
              state === "playing"
                ? "bg-[#A8E6DB]/70 text-[#0D6862]"
                : state === "paused"
                  ? "bg-[#FFF4B5] text-[#785300]"
                  : "bg-white text-[#475569] border border-[#CAD9E4]"
            }`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                state === "playing" ? "bg-[#0D6862] animate-pulse" : "bg-current"
              }`}
              aria-hidden="true"
            />
            {state === "playing"
              ? t("speech.pauseAudio")
              : state === "paused"
                ? t("speech.resumeAudio")
                : state === "ended"
                  ? t("speech.replayAudio")
                  : t("speech.playAudio")}
          </span>

          <Button
            variant="ghost"
            size="sm"
            onClick={toggleSpeed}
            aria-label={`${t("speech.speedLabel")}: ${speed}x`}
          >
            {speed}x
          </Button>
        </div>
      </div>

      {state === "paused" && errorText ? (
        <div
          role="status"
          className="bg-[#E3F2FD] border border-[#94CAF0] rounded-[10px] px-3 py-2 text-xs sm:text-sm font-sans text-[#075A92] font-semibold"
        >
          ℹ {errorText}
        </div>
      ) : null}

      {state === "error" && errorText ? (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 bg-[#FFF4B5] border border-[#785300]/30 rounded-[10px] px-3 py-2 text-xs sm:text-sm font-sans"
        >
          <span className="text-[#785300] font-semibold">! {errorText}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void synthesizeAndPlay()}
          >
            {t("speech.retryAudio")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
