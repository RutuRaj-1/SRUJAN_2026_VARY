import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import QRCode from "qrcode";

import { usePwa } from "../../state/PwaContext";
import type { PwaLifecycleState } from "../../state/usePwaLifecycle";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { StatusBadge } from "../ui/StatusBadge";

interface PwaInstallGuideProps {
  pwa?: PwaLifecycleState;
  appUrl?: string | null;
  compact?: boolean;
}

export function resolveVerifiedHttpsAppUrl(overrideUrl?: string | null): string | null {
  const configured =
    overrideUrl?.trim() ||
    (import.meta.env.VITE_PUBLIC_APP_URL as string | undefined)?.trim();
  if (configured) {
    try {
      const parsed = new URL(configured);
      if (parsed.protocol === "https:" && parsed.hostname !== "localhost" && parsed.hostname !== "127.0.0.1") {
        return parsed.origin;
      }
    } catch {
      // Ignore malformed env value
    }
  }
  if (typeof window !== "undefined") {
    try {
      const current = new URL(window.location.href);
      if (
        current.protocol === "https:" &&
        current.hostname !== "localhost" &&
        current.hostname !== "127.0.0.1"
      ) {
        return current.origin;
      }
    } catch {
      return null;
    }
  }
  return null;
}

export function PwaInstallGuide({ pwa: pwaProp, appUrl, compact = false }: PwaInstallGuideProps) {
  const { t } = useTranslation();
  const contextPwa = usePwa();
  const pwa = pwaProp ?? contextPwa;
  const [qrSvg, setQrSvg] = useState<string | null>(null);

  const verifiedHttpsUrl = resolveVerifiedHttpsAppUrl(appUrl);

  useEffect(() => {
    if (!verifiedHttpsUrl) {
      setQrSvg(null);
      return;
    }
    let cancelled = false;
    void QRCode.toString(verifiedHttpsUrl, {
      type: "svg",
      margin: 2,
      width: 176,
      color: {
        dark: "#1B365D",
        light: "#FFFFFF",
      },
    })
      .then((svgMarkup) => {
        if (!cancelled) {
          setQrSvg(svgMarkup);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setQrSvg(null);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [verifiedHttpsUrl]);

  return (
    <Card
      variant="surface"
      className={`${compact ? "p-4 space-y-3" : "p-4 sm:p-6 space-y-4"} bg-white border border-[#CAD9E4] shadow-md min-w-0 overflow-hidden`}
    >
      <div
        className={`flex flex-col ${compact ? "" : "sm:flex-row sm:items-center"} justify-between gap-3 border-b border-[#CAD9E4] pb-3 min-w-0`}
      >
        <div className="space-y-1 min-w-0">
          <h3 className={`font-sans ${compact ? "text-base" : "text-lg sm:text-xl"} font-bold text-[#1B365D] break-words`}>
            📱 {t("pwa.installSectionTitle")}
          </h3>
          <p className="font-sans text-xs sm:text-sm text-[#475569] leading-relaxed break-words">
            {t("pwa.installSectionSubtitle")}
          </p>
        </div>

        <div className={`flex flex-wrap items-center gap-2 ${compact ? "w-full" : "shrink-0"}`}>
          {pwa.isStandalone ? (
            <StatusBadge tone="active" size="md">
              ✓ {t("pwa.installedBadge")}
            </StatusBadge>
          ) : pwa.canInstall ? (
            <Button
              variant="primary"
              size="md"
              onClick={() => void pwa.promptInstall()}
              className={compact ? "w-full" : "w-full sm:w-auto"}
            >
              ⬇ {t("pwa.installButton")}
            </Button>
          ) : null}
        </div>
      </div>

      <div className={`grid grid-cols-1 ${compact ? "gap-3" : "lg:grid-cols-3 gap-4"} min-w-0`}>
        {/* Android Chrome / Edge Guide */}
        <div className="rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] p-3.5 sm:p-4 space-y-2 min-w-0">
          <p className="font-sans text-sm sm:text-base font-bold text-[#075A92] break-words">
            {t("pwa.androidTitle")}
          </p>
          <p className="font-sans text-xs sm:text-sm text-[#1B365D] leading-relaxed whitespace-pre-line break-words">
            {t("pwa.androidSteps")}
          </p>
        </div>

        {/* iOS Safari Guide */}
        <div className="rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] p-3.5 sm:p-4 space-y-2 min-w-0">
          <p className="font-sans text-sm sm:text-base font-bold text-[#0D6862] break-words">
            {t("pwa.iosTitle")}
          </p>
          <p className="font-sans text-xs sm:text-sm text-[#1B365D] leading-relaxed whitespace-pre-line break-words">
            {t("pwa.iosSteps")}
          </p>
        </div>

        {/* Verified HTTPS QR Code Panel */}
        <div className="rounded-[12px] border border-[#CAD9E4] bg-[#F5F9FC] p-3.5 sm:p-4 flex flex-col items-center justify-center text-center space-y-2.5 min-w-0">
          <p className="font-sans text-sm sm:text-base font-bold text-[#1B365D] break-words">
            {t("pwa.qrTitle")}
          </p>

          {verifiedHttpsUrl && qrSvg ? (
            <>
              <div
                className="bg-white p-2 rounded-[10px] border border-[#CAD9E4] shadow-sm inline-block max-w-full"
                aria-label={t("pwa.qrTitle")}
                dangerouslySetInnerHTML={{ __html: qrSvg }}
              />
              <p className="font-mono text-xs text-[#075A92] break-all">
                {verifiedHttpsUrl}
              </p>
              <p className="font-sans text-xs text-[#475569] break-words">
                {t("pwa.qrSubtitle")}
              </p>
            </>
          ) : (
            <div className="w-full rounded-[10px] border border-[#785300]/30 bg-[#FFF4B5] p-3 text-xs sm:text-sm font-sans text-[#1B365D] leading-relaxed break-words [overflow-wrap:anywhere]">
              {t("pwa.qrHttpsRequired")}
            </div>
          )}
        </div>
      </div>
    </Card>
  );
}
