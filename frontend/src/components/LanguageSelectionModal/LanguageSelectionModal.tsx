import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { SupportedLocale } from "../../i18n";
import { Button } from "../ui/Button";
import { StatusBadge } from "../ui/StatusBadge";

const MODAL_LOCALES: readonly SupportedLocale[] = [
  "en-IN",
  "hi-IN",
  "mr-IN",
  "bn-IN",
  "te-IN",
  "ta-IN",
  "gu-IN",
];

const SHORT_CODES: Record<SupportedLocale, string> = {
  "en-IN": "EN",
  "hi-IN": "HI",
  "mr-IN": "MR",
  "bn-IN": "BN",
  "te-IN": "TE",
  "ta-IN": "TA",
  "gu-IN": "GU",
};

const ROTATION_INTERVAL_MS = 3000;

export interface LanguageSelectionModalProps {
  isOpen: boolean;
  currentLocale: SupportedLocale;
  onSelectLocale: (locale: SupportedLocale) => void | Promise<void>;
  onClose: () => void;
}

function getPrefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function LanguageSelectionModal({
  isOpen,
  currentLocale,
  onSelectLocale,
  onClose,
}: LanguageSelectionModalProps) {
  const { t, i18n } = useTranslation();
  const titleId = useId();
  const descId = useId();

  const dialogRef = useRef<HTMLDivElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(
    getPrefersReducedMotion
  );
  const [userPaused, setUserPaused] = useState<boolean>(false);
  const [hasSelected, setHasSelected] = useState<boolean>(false);
  const [headingIndex, setHeadingIndex] = useState<number>(() => {
    const idx = MODAL_LOCALES.indexOf(currentLocale);
    return idx >= 0 ? idx : 0;
  });

  // Track prefers-reduced-motion dynamically
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => setPrefersReducedMotion(mq.matches);
    setPrefersReducedMotion(mq.matches);
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, []);

  // Reset modal transient states & manage initial focus cleanly on open/close
  useEffect(() => {
    if (!isOpen) {
      if (previousFocusRef.current && typeof previousFocusRef.current.focus === "function") {
        previousFocusRef.current.focus();
        previousFocusRef.current = null;
      }
      return;
    }

    previousFocusRef.current = document.activeElement as HTMLElement | null;
    setHasSelected(false);
    setUserPaused(false);
    const startIdx = MODAL_LOCALES.indexOf(currentLocale);
    setHeadingIndex(startIdx >= 0 ? startIdx : 0);

    const frame = window.requestAnimationFrame(() => {
      const activeBtn = dialogRef.current?.querySelector<HTMLElement>('[aria-pressed="true"]');
      const target = activeBtn ?? dialogRef.current?.querySelector<HTMLElement>("button");
      target?.focus();
    });
    return () => window.cancelAnimationFrame(frame);
  }, [isOpen]); // intentionally only when open transitions

  // Rotate localized "Choose your language" heading every 3s unless paused, reduced-motion, or selected
  const isRotationActive = isOpen && !prefersReducedMotion && !userPaused && !hasSelected;

  useEffect(() => {
    if (!isRotationActive) return;
    const timer = window.setInterval(() => {
      setHeadingIndex((prev) => (prev + 1) % MODAL_LOCALES.length);
    }, ROTATION_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [isRotationActive]);

  // Escape key & focus trap inside modal
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== "Tab" || !dialogRef.current) return;

      const focusable = Array.from(
        dialogRef.current.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      ).filter((el) => el.offsetParent !== null || el.getClientRects().length > 0);

      if (focusable.length === 0) return;
      const first = focusable[0]!;
      const last = focusable[focusable.length - 1]!;

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  const activeHeadingLocale: SupportedLocale = hasSelected
    ? currentLocale
    : (MODAL_LOCALES[headingIndex] ?? currentLocale);
  const rotatingT = i18n.getFixedT(activeHeadingLocale);
  const rotatingHeadingText = rotatingT("languageModal.chooseHeading");

  const handlePickLocale = (nextLocale: SupportedLocale) => {
    setHasSelected(true);
    const idx = MODAL_LOCALES.indexOf(nextLocale);
    if (idx >= 0) {
      setHeadingIndex(idx);
    }
    void onSelectLocale(nextLocale);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-3 sm:p-6 bg-[#1B365D]/45 backdrop-blur-xs animate-fadeIn overflow-y-auto"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        aria-label={t("languageModal.dialogAriaLabel")}
        className="w-full max-w-3xl max-h-[92vh] overflow-y-auto rounded-[16px] bg-white border border-[#CAD9E4] shadow-xl p-4 sm:p-7 space-y-4 sm:space-y-5 text-[#1B365D]"
      >
        {/* Top Welcome Badge & Controls */}
        <div className="space-y-3 border-b border-[#CAD9E4] pb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 min-w-0 flex-1">
              <StatusBadge tone="active" size="sm" className="!whitespace-normal text-left max-w-full">
                {t("languageModal.badge")}
              </StatusBadge>
            </div>

            <div className="flex items-center gap-2 shrink-0 ml-auto">
              {!hasSelected && !prefersReducedMotion ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-pressed={userPaused}
                  onClick={() => setUserPaused((prev) => !prev)}
                  className="!border-[#0D6862]/35 !text-[#0D6862] hover:!bg-[#A8E6DB]/35 !min-h-[44px]"
                >
                  {userPaused
                    ? `▶ ${t("languageModal.resumeRotation")}`
                    : `❚❚ ${t("languageModal.pauseRotation")}`}
                </Button>
              ) : null}

              <button
                type="button"
                onClick={onClose}
                aria-label={t("languageModal.closeAriaLabel")}
                className="w-11 h-11 min-w-[44px] min-h-[44px] rounded-[10px] border border-[#CAD9E4] bg-[#F5F9FC] text-[#1B365D] hover:bg-[#E3F2FD] hover:border-[#075A92] flex items-center justify-center font-sans font-bold text-base shrink-0"
              >
                ✕
              </button>
            </div>
          </div>

          <div className="space-y-1.5 min-w-0">
            <span className="inline-flex items-center gap-1.5 text-xs font-sans font-medium text-[#475569] bg-[#F5F9FC] border border-[#CAD9E4] rounded-full px-3 py-1 max-w-full">
              <span
                className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                  isRotationActive ? "bg-[#0D6862] animate-pulse" : "bg-[#475569]"
                }`}
                aria-hidden="true"
              />
              <span className="break-words">{hasSelected
                ? t("languageModal.rotationStopped")
                : prefersReducedMotion || userPaused
                  ? t("languageModal.rotationPaused")
                  : t("languageModal.rotatingNote")}</span>
            </span>

            <h2
              id={titleId}
              lang={activeHeadingLocale}
              className="font-sans text-2xl sm:text-3xl font-extrabold tracking-tight text-[#1B365D] leading-tight min-h-[2.4rem] transition-opacity duration-200 break-words"
            >
              {rotatingHeadingText}
            </h2>

            <p id={descId} className="font-sans text-sm sm:text-base text-[#475569] leading-relaxed">
              {t("languageModal.subtitle")}
            </p>
          </div>
        </div>

        {/* Fixed 7 Native-Script Language Options Grid */}
        <div
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3"
          role="group"
          aria-label={t("languageScreen.selectCardsLabel")}
        >
          {MODAL_LOCALES.map((loc) => {
            const selected = currentLocale === loc;
            return (
              <button
                key={loc}
                type="button"
                lang={loc}
                aria-pressed={selected}
                onClick={() => handlePickLocale(loc)}
                className={`min-h-[68px] text-left rounded-[12px] p-3.5 sm:p-4 flex items-center justify-between gap-3 transition-all cursor-pointer ${
                  selected
                    ? "bg-[#E3F2FD] border-2 border-[#075A92] text-[#1B365D] shadow-sm ring-2 ring-[#94CAF0]/50"
                    : "bg-white border border-[#CAD9E4] text-[#1B365D] hover:bg-[#F5F9FC] hover:border-[#94CAF0]"
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span
                    className={`w-10 h-10 rounded-[10px] flex items-center justify-center font-mono font-bold text-xs shrink-0 ${
                      selected
                        ? "bg-[#075A92] text-white"
                        : "bg-[#F5F9FC] text-[#1B365D] border border-[#CAD9E4]"
                    }`}
                  >
                    {SHORT_CODES[loc]}
                  </span>
                  <div className="min-w-0">
                    <span className="block font-sans text-lg sm:text-xl font-bold text-[#1B365D] leading-snug truncate">
                      {t(`locales.native.${loc}`)}
                    </span>
                    <span className="block font-sans text-xs text-[#475569] truncate">
                      {t(`locales.englishHint.${loc}`)}
                    </span>
                  </div>
                </div>

                <span
                  className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                    selected
                      ? "bg-[#0D6862] text-white"
                      : "border border-[#CAD9E4] bg-[#F5F9FC] text-transparent"
                  }`}
                  aria-hidden="true"
                >
                  ✓
                </span>
              </button>
            );
          })}
        </div>

        {/* Immediate Feedback + Machine Translation Disclosure if applicable + Footer Action */}
        <div className="space-y-3 pt-2 border-t border-[#CAD9E4]">
          {hasSelected ? (
            <p
              role="status"
              aria-live="polite"
              className="rounded-[10px] bg-[#A8E6DB]/40 border border-[#0D6862]/30 px-3.5 py-2 font-sans text-sm font-semibold text-[#0D6862]"
            >
              ✓ {t("languageModal.selectedHint")}
            </p>
          ) : null}

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <p className="font-sans text-xs sm:text-sm text-[#475569]">
              {t("locales.label")}:{" "}
              <span className="font-semibold text-[#1B365D]">
                {t(`locales.native.${currentLocale}`)}
              </span>
            </p>

            <Button
              type="button"
              variant="primary"
              size="lg"
              onClick={onClose}
              className="w-full sm:w-auto"
            >
              {t("languageModal.continueButton", {
                language: t(`locales.native.${currentLocale}`),
              })}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
