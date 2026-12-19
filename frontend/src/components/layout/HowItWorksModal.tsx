import { useEffect, useId, useRef } from "react";
import { useTranslation } from "react-i18next";

import { JOURNEY_STAGES } from "../../state/routes";
import type { DomainSlug } from "../../types/enums";

const DOMAIN_SLUGS: readonly DomainSlug[] = [
  "social_welfare",
  "energy_ev",
  "finance_banking",
  "education",
  "women_empowerment",
];
import { PwaInstallGuide } from "../pwa/PwaInstallGuide";
import { Button } from "../ui/Button";

interface HowItWorksModalProps {
  isOpen: boolean;
  onClose: () => void;
  onTryExample?: (domain: DomainSlug) => void;
}

export function HowItWorksModal({
  isOpen,
  onClose,
  onTryExample,
}: HowItWorksModalProps) {
  const { t } = useTranslation();
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!isOpen) {
      previousFocusRef.current?.focus();
      previousFocusRef.current = null;
      return;
    }
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const raf = window.requestAnimationFrame(() => {
      dialogRef.current?.querySelector<HTMLElement>("button")?.focus();
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#1B365D]/45 backdrop-blur-[2px] p-0 sm:p-4"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="w-full sm:max-w-2xl max-h-[90dvh] bg-white border border-[#CAD9E4] rounded-t-[20px] sm:rounded-[16px] shadow-[0_12px_36px_rgba(27,54,93,0.18)] flex flex-col overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-[#CAD9E4] flex items-center justify-between gap-3 shrink-0">
          <h2 id={titleId} className="font-sans text-lg sm:text-xl font-bold text-[#1B365D]">
            {t("civicUi.howItWorksTitle")}
          </h2>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label={t("common.close")}>
            ✕
          </Button>
        </div>

        <div className="flex-1 min-h-0 overflow-y-auto p-5 sm:p-6 space-y-6">
          <section className="space-y-2">
            <h3 className="font-sans text-base font-bold text-[#1B365D]">
              {t("unifiedHome.aboutHeading")}
            </h3>
            <p className="font-sans text-sm sm:text-base text-[#475569] leading-relaxed">
              {t("unifiedHome.aboutBody")}
            </p>
          </section>

          <section className="space-y-3">
            <div>
              <h3 className="font-sans text-base font-bold text-[#1B365D]">
                {t("civicUi.examplesHeading")}
              </h3>
              <p className="font-sans text-sm text-[#475569]">
                {t("needIntake.domainsSubheading")}
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {DOMAIN_SLUGS.map((slug) => (
                <div
                  key={slug}
                  className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3.5 flex flex-col justify-between gap-2.5"
                >
                  <div className="space-y-1">
                    <p className="font-sans text-sm font-bold text-[#1B365D]">
                      {t(`domains.${slug}.label`)}
                    </p>
                    <p className="font-sans text-xs text-[#475569] leading-relaxed">
                      {t(`domains.${slug}.description`)}
                    </p>
                  </div>
                  {onTryExample ? (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        onTryExample(slug);
                        onClose();
                      }}
                      className="w-full"
                    >
                      {t("needIntake.useExampleBtn")}
                    </Button>
                  ) : null}
                </div>
              ))}
            </div>
          </section>

          <section className="space-y-2.5">
            <h3 className="font-sans text-base font-bold text-[#1B365D]">
              {t("unifiedHome.processHeading")}
            </h3>
            <ol className="space-y-2">
              {JOURNEY_STAGES.map((stage, idx) => (
                <li
                  key={stage.stage}
                  className="flex items-start gap-3 bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-3"
                >
                  <span className="w-7 h-7 rounded-full bg-[#E3F2FD] text-[#075A92] font-sans text-xs font-bold flex items-center justify-center shrink-0">
                    {idx + 1}
                  </span>
                  <div className="min-w-0">
                    <p className="font-sans text-sm font-bold text-[#1B365D]">
                      {t(`nav.stages.${stage.i18nKey}.nav`)}
                    </p>
                    <p className="font-sans text-xs text-[#475569]">
                      {t(`nav.stages.${stage.i18nKey}.description`)}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="bg-[#F2FAF8] border border-[#0D6862]/25 rounded-[12px] p-4 space-y-1.5">
              <h3 className="font-sans text-sm font-bold text-[#0D6862]">
                {t("unifiedHome.voiceHeading")}
              </h3>
              <p className="font-sans text-xs sm:text-sm text-[#1B365D] leading-relaxed">
                {t("unifiedHome.voiceBody")}
              </p>
            </div>
            <div className="bg-[#F5F9FC] border border-[#CAD9E4] rounded-[12px] p-4 space-y-1.5">
              <h3 className="font-sans text-sm font-bold text-[#1B365D]">
                {t("unifiedHome.privacyHeading")}
              </h3>
              <p className="font-sans text-xs sm:text-sm text-[#475569] leading-relaxed">
                {t("unifiedHome.privacyBody")}
              </p>
            </div>
          </section>

          <section>
            <PwaInstallGuide compact />
          </section>
        </div>

        <div className="px-5 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] border-t border-[#CAD9E4] bg-[#F5F9FC] flex justify-end shrink-0">
          <Button variant="primary" size="md" onClick={onClose}>
            {t("common.close")}
          </Button>
        </div>
      </div>
    </div>
  );
}
