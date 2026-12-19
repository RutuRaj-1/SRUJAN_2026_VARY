import { useState } from "react";
import { useTranslation } from "react-i18next";

import { DocumentsApiError, extractDocumentOcrPreview } from "../../api/documents";
import type {
  DocumentCheckSubmitRequest,
  DocumentRequirementsResponse,
  OcrExtractionPreviewResponse,
} from "../../types/documentChecks";
import type { SupportedLocale } from "../../types/enums";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { ErrorBanner } from "../ui/ErrorBanner";
import { StatusBadge, type StatusTone } from "../ui/StatusBadge";

interface DocumentChecklistProps {
  requirements: DocumentRequirementsResponse;
  sessionId: string;
  guestToken: string;
  locale: SupportedLocale;
  submitting?: boolean;
  onSubmitCheck: (payload: DocumentCheckSubmitRequest) => Promise<void>;
}

function statusTone(status: string): StatusTone {
  if (status === "CONFIRMED_PRESENT") return "active";
  if (status === "POSSIBLY_EXPIRED" || status === "POSSIBLE_MISMATCH") return "error";
  if (status === "NOT_APPLICABLE") return "neutral";
  return "prototype";
}

export function DocumentChecklist({
  requirements,
  sessionId,
  guestToken,
  locale,
  submitting = false,
  onSubmitCheck,
}: DocumentChecklistProps) {
  const { t } = useTranslation();

  const [expiryByDoc, setExpiryByDoc] = useState<Record<string, string>>({});
  const [noteByDoc, setNoteByDoc] = useState<Record<string, string>>({});
  const [ocrBusyDoc, setOcrBusyDoc] = useState<string | null>(null);
  const [ocrError, setOcrError] = useState<string | null>(null);
  const [ocrPreview, setOcrPreview] = useState<OcrExtractionPreviewResponse | null>(null);

  const handleUploadOcr = async (documentTypeId: string, file: File | undefined) => {
    if (!file) return;
    setOcrError(null);
    setOcrBusyDoc(documentTypeId);
    try {
      const preview = await extractDocumentOcrPreview({
        sessionId,
        guestToken,
        documentTypeId,
        file,
      });
      setOcrPreview(preview);
      if (preview.detected_expiry_date) {
        setExpiryByDoc((prev) => ({
          ...prev,
          [documentTypeId]: preview.detected_expiry_date ?? "",
        }));
      }
    } catch (err) {
      if (err instanceof DocumentsApiError) {
        setOcrError(err.message);
      } else {
        setOcrError(t("session.errors.unavailable"));
      }
    } finally {
      setOcrBusyDoc(null);
    }
  };

  const handleConfirmOcrPreview = async () => {
    if (!ocrPreview) return;
    const expiry =
      expiryByDoc[ocrPreview.document_type_id] || ocrPreview.detected_expiry_date || null;
    await onSubmitCheck({
      scheme_id: requirements.scheme_id,
      document_type_id: ocrPreview.document_type_id,
      action: "confirm_ocr",
      reported_available: true,
      expiry_date: expiry || null,
      confirmed_fields: ocrPreview.extracted_fields,
      ocr_confidence: ocrPreview.confidence,
      explicit_confirmation: true,
      is_synthetic_sample: true,
      locale,
    });
    setOcrPreview(null);
  };

  return (
    <div className="space-y-5">
      {ocrError ? (
        <ErrorBanner
          message={ocrError}
          onDismiss={() => setOcrError(null)}
          dismissLabel={t("common.close")}
        />
      ) : null}

      {/* Unconfirmed Local OCR Extraction Preview Box */}
      {ocrPreview ? (
        <Card
          variant="cream"
          padding="md"
          className="rounded-[12px] border border-[#785300]/30 bg-[#FFF4B5] space-y-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-sans text-sm sm:text-base font-bold text-[#1B365D]">
              {t("docChecklist.ocrPreviewTitle")} — {ocrPreview.filename}
            </h3>
            <StatusBadge tone="prototype" size="sm">
              {t("docChecklist.ocrEngineLabel", {
                engine: ocrPreview.extraction_engine,
                pct: Math.round(ocrPreview.confidence * 100),
              })}
            </StatusBadge>
          </div>

          <p className="font-sans text-sm font-medium text-[#1B365D]">
            {ocrPreview.disclaimer}
          </p>

          {ocrPreview.warnings.length > 0 ? (
            <ul className="space-y-1 font-sans text-xs sm:text-sm text-[#B91C1C]">
              {ocrPreview.warnings.map((w) => (
                <li key={w}>! {w}</li>
              ))}
            </ul>
          ) : null}

          {Object.keys(ocrPreview.extracted_fields).length > 0 ? (
            <pre className="bg-white border border-[#CAD9E4] rounded-[10px] p-3 font-mono text-xs text-[#1B365D] overflow-x-auto">
              {JSON.stringify(ocrPreview.extracted_fields, null, 2)}
            </pre>
          ) : null}

          <div className="flex flex-wrap gap-2.5 pt-1">
            <Button
              variant="primary"
              size="sm"
              isLoading={submitting}
              onClick={() => void handleConfirmOcrPreview()}
            >
              ✓ {t("docChecklist.ocrConfirmBtn")}
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={submitting}
              onClick={() => setOcrPreview(null)}
            >
              {t("docChecklist.ocrDiscardBtn")}
            </Button>
          </div>
        </Card>
      ) : null}

      {/* Document Groups */}
      {requirements.groups.map((grp) => {
        const groupBadgeTone: StatusTone =
          grp.applicability === "not_applicable"
            ? "neutral"
            : grp.is_group_satisfied
            ? "active"
            : "prototype";

        return (
          <Card key={grp.group_id} variant="surface" padding="md" className="rounded-[12px] space-y-4">
            {/* Group Header */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-[#CAD9E4]">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={groupBadgeTone} size="sm">
                    {grp.applicability === "not_applicable"
                      ? t("docChecklist.groupNotApplicable")
                      : grp.is_group_satisfied
                      ? t("docChecklist.groupSatisfied")
                      : t("docChecklist.groupIncomplete")}
                  </StatusBadge>
                  <StatusBadge tone="neutral" size="sm">
                    {t(`schemeDetails.applicability.${grp.applicability}`)}
                  </StatusBadge>
                </div>
                <h3 className="font-sans text-base sm:text-lg font-bold text-[#1B365D]">
                  {grp.title}
                </h3>
                <p className="font-sans text-xs sm:text-sm text-[#475569]">
                  {t("docChecklist.groupMinRequired", { min: grp.min_required })} · (
                  {grp.satisfied_count}/{grp.min_required})
                </p>
                {grp.condition_description ? (
                  <p className="font-sans text-xs sm:text-sm text-[#475569]">
                    {grp.condition_description}
                  </p>
                ) : null}
              </div>
            </div>

            {/* Alternative / Required Member Rows */}
            <div className="space-y-3">
              {grp.members.map((mem) => {
                const docId = mem.document_type_id;
                const expiryVal = expiryByDoc[docId] ?? mem.expiry_date ?? "";
                const noteVal = noteByDoc[docId] ?? mem.mismatch_notes[0] ?? "";
                const isNotApplicable = grp.applicability === "not_applicable";

                    return (
                  <div
                    key={docId}
                    className={`border border-[#CAD9E4] rounded-[12px] p-3.5 space-y-3 ${
                      mem.group_satisfied_by_this ? "bg-[#F2FAF8]" : "bg-[#F5F9FC]"
                    }`}
                  >
                    <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                      <div className="space-y-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-sans text-sm sm:text-base font-bold text-[#1B365D] wrap-anywhere">
                            {mem.label}
                          </span>
                          {mem.is_preferred ? (
                            <StatusBadge tone="active" size="sm">
                              {t("docChecklist.preferredTag")}
                            </StatusBadge>
                          ) : null}
                          {mem.generated_during_application ? (
                            <StatusBadge tone="neutral" size="sm">
                              {t("docChecklist.generatedTag")}
                            </StatusBadge>
                          ) : null}
                          {mem.is_synthetic_sample ? (
                            <StatusBadge tone="prototype" size="sm">
                              {t("docChecklist.syntheticTag")}
                            </StatusBadge>
                          ) : null}
                        </div>
                        <p className="font-sans text-xs text-[#475569]">
                          {t("schemeDetails.issuerLabel")}: {mem.issuer}
                          {mem.validity_days
                            ? ` · ${t("schemeDetails.validityLabel", {
                                days: mem.validity_days,
                              })}`
                            : ""}
                        </p>
                        {mem.note ? (
                          <p className="font-sans text-xs text-[#1B365D]">{mem.note}</p>
                        ) : null}
                      </div>

                      <StatusBadge tone={statusTone(mem.status)} size="sm">
                        {t(`docChecklist.statuses.${mem.status}`)}
                      </StatusBadge>
                    </div>

                    {!isNotApplicable ? (
                      <div className="space-y-2.5 pt-2 border-t border-[#CAD9E4]">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                          <div>
                            <label
                              htmlFor={`exp_${docId}`}
                              className="block font-sans text-xs font-semibold text-[#475569] mb-1"
                            >
                              {t("docChecklist.expiryLabel")}
                            </label>
                            <input
                              id={`exp_${docId}`}
                              type="date"
                              value={expiryVal}
                              disabled={submitting}
                              onChange={(e) =>
                                setExpiryByDoc((prev) => ({
                                  ...prev,
                                  [docId]: e.target.value,
                                }))
                              }
                              className="w-full min-h-[44px] px-3 py-2 text-sm border border-[#CAD9E4] bg-white text-[#1B365D] rounded-[12px] font-sans"
                            />
                          </div>

                          <div>
                            <label
                              htmlFor={`note_${docId}`}
                              className="block font-sans text-xs font-semibold text-[#475569] mb-1"
                            >
                              {t("docChecklist.flagIncompleteBtn")}
                            </label>
                            <input
                              id={`note_${docId}`}
                              type="text"
                              value={noteVal}
                              disabled={submitting}
                              placeholder={t("docChecklist.mismatchPlaceholder")}
                              onChange={(e) =>
                                setNoteByDoc((prev) => ({
                                  ...prev,
                                  [docId]: e.target.value,
                                }))
                              }
                              className="w-full min-h-[44px] px-3 py-2 text-sm border border-[#CAD9E4] bg-white text-[#1B365D] rounded-[12px] font-sans"
                            />
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              variant={
                                mem.status === "CONFIRMED_PRESENT" ? "dark" : "primary"
                              }
                              disabled={submitting}
                              onClick={() =>
                                void onSubmitCheck({
                                  scheme_id: requirements.scheme_id,
                                  document_type_id: docId,
                                  action: "confirm_available",
                                  reported_available: true,
                                  expiry_date: expiryVal || null,
                                  mismatch_notes: [],
                                  explicit_confirmation: true,
                                  locale,
                                })
                              }
                            >
                              ✓ {t("docChecklist.confirmHaveBtn")}
                            </Button>

                            <Button
                              size="sm"
                              variant="outline"
                              disabled={submitting}
                              onClick={() =>
                                void onSubmitCheck({
                                  scheme_id: requirements.scheme_id,
                                  document_type_id: docId,
                                  action: "mark_missing",
                                  reported_available: false,
                                  explicit_confirmation: true,
                                  locale,
                                })
                              }
                            >
                              {t("docChecklist.markMissingBtn")}
                            </Button>

                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={submitting}
                              onClick={() =>
                                void onSubmitCheck({
                                  scheme_id: requirements.scheme_id,
                                  document_type_id: docId,
                                  action: "report_incomplete",
                                  reported_available: true,
                                  expiry_date: expiryVal || null,
                                  mismatch_notes: noteVal.trim() ? [noteVal.trim()] : ["Needs correction"],
                                  explicit_confirmation: true,
                                  locale,
                                })
                              }
                            >
                              {t("docChecklist.flagIncompleteBtn")}
                            </Button>

                            {mem.status !== "NOT_PROVIDED" ? (
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={submitting}
                                onClick={() =>
                                  void onSubmitCheck({
                                    scheme_id: requirements.scheme_id,
                                    document_type_id: docId,
                                    action: "reset",
                                    explicit_confirmation: false,
                                    locale,
                                  })
                                }
                              >
                                {t("docChecklist.resetBtn")}
                              </Button>
                            ) : null}
                          </div>

                          {/* Optional Local Upload & OCR Check */}
                          {requirements.ocr_enabled ? (
                            <label className="inline-flex min-h-[44px] items-center gap-2 font-mono text-xs font-bold uppercase px-3.5 py-2 bg-white border border-[#CAD9E4] rounded-[10px] shadow-sm cursor-pointer hover:bg-[#E3F2FD]">
                              <span>
                                {ocrBusyDoc === docId
                                  ? t("docChecklist.ocrBusy")
                                  : t("docChecklist.uploadOcrLabel")}
                              </span>
                              <input
                                type="file"
                                accept="application/pdf,image/png,image/jpeg,image/webp"
                                disabled={ocrBusyDoc === docId || submitting}
                                className="sr-only"
                                onChange={(e) => {
                                  const f = e.target.files?.[0];
                                  void handleUploadOcr(docId, f);
                                  e.target.value = "";
                                }}
                              />
                            </label>
                          ) : (
                            <span className="font-mono text-xs text-[#475569]">
                              {t("docChecklist.ocrDisabledNote")}
                            </span>
                          )}
                        </div>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </Card>
        );
      })}
    </div>
  );
}
