import { useEffect, useId, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import type { PrioritizedQuestionItem } from "../../types/eligibility";
import type { FactProvenance, SupportedLocale } from "../../types/enums";
import { parseVoiceTranscriptForQuestion } from "../../utils/voiceAnswerParser";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { ErrorBanner } from "../ui/ErrorBanner";
import { StatusBadge } from "../ui/StatusBadge";
import { VoiceRecorder } from "../VoiceRecorder/VoiceRecorder";

export type QuestionDraftValue = string | number | boolean;

interface QuestionCardProps {
  question: PrioritizedQuestionItem;
  locale: SupportedLocale;
  questionIndex: number;
  totalQuestions: number;
  isSubmitting?: boolean;
  autoPlayVoice?: boolean;
  isEditing?: boolean;
  initialValue?: QuestionDraftValue;
  onConfirm: (args: {
    factKey: string;
    value: QuestionDraftValue;
    provenance: FactProvenance;
  }) => Promise<void> | void;
  onSkip?: (factKey: string) => Promise<void> | void;
  onCancelEdit?: () => void;
  onPrev?: () => void;
  onNext?: () => void;
  hasPrev?: boolean;
  hasNext?: boolean;
}

export function QuestionCard({
  question,
  locale,
  questionIndex,
  totalQuestions,
  isSubmitting = false,
  autoPlayVoice = false,
  isEditing = false,
  initialValue,
  onConfirm,
  onSkip,
  onCancelEdit,
  onPrev,
  onNext,
  hasPrev = false,
  hasNext = false,
}: QuestionCardProps) {
  const { t } = useTranslation();
  const inputId = useId();

  const [selectedChoice, setSelectedChoice] = useState<string>("");
  const [selectedBool, setSelectedBool] = useState<boolean | null>(null);
  const [textOrNumeric, setTextOrNumeric] = useState<string>("");
  const [provenance, setProvenance] = useState<FactProvenance>(
    question.input_kind === "multiple_choice" || question.input_kind === "boolean"
      ? "user_mcq"
      : "user_text"
  );
  const [voiceDraftPending, setVoiceDraftPending] = useState<boolean>(false);
  const [voiceMissMessage, setVoiceMissMessage] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    setVoiceDraftPending(false);
    setVoiceMissMessage(null);
    setValidationError(null);
    setProvenance(
      question.input_kind === "multiple_choice" || question.input_kind === "boolean"
        ? "user_mcq"
        : "user_text"
    );

    if (initialValue !== undefined && initialValue !== null) {
      if (question.input_kind === "multiple_choice") {
        setSelectedChoice(String(initialValue));
        setSelectedBool(null);
        setTextOrNumeric("");
      } else if (question.input_kind === "boolean") {
        setSelectedBool(Boolean(initialValue));
        setSelectedChoice("");
        setTextOrNumeric("");
      } else {
        setTextOrNumeric(String(initialValue));
        setSelectedChoice("");
        setSelectedBool(null);
      }
    } else {
      setSelectedChoice("");
      setSelectedBool(null);
      setTextOrNumeric("");
    }
  }, [initialValue, question.fact_key, question.input_kind]);

  const handleVoiceTranscript = (transcript: string) => {
    setValidationError(null);
    const parsed = parseVoiceTranscriptForQuestion(transcript, question);
    if (!parsed) {
      setVoiceDraftPending(false);
      setVoiceMissMessage(t("questionCard.voiceParseMiss"));
      return;
    }

    setVoiceMissMessage(null);
    setVoiceDraftPending(true);
    setProvenance("user_voice_confirmed");

    if (question.input_kind === "multiple_choice") {
      setSelectedChoice(String(parsed.value));
    } else if (question.input_kind === "boolean") {
      setSelectedBool(Boolean(parsed.value));
    } else {
      setTextOrNumeric(String(parsed.value));
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setValidationError(null);

    if (question.input_kind === "multiple_choice") {
      if (!selectedChoice) {
        setValidationError(t("questionCard.validationEmpty"));
        return;
      }
      await onConfirm({
        factKey: question.fact_key,
        value: selectedChoice,
        provenance,
      });
      return;
    }

    if (question.input_kind === "boolean") {
      if (selectedBool === null) {
        setValidationError(t("questionCard.validationEmpty"));
        return;
      }
      await onConfirm({
        factKey: question.fact_key,
        value: selectedBool,
        provenance,
      });
      return;
    }

    const cleaned = textOrNumeric.trim();
    if (!cleaned) {
      setValidationError(t("questionCard.validationEmpty"));
      return;
    }

    if (question.input_kind === "numeric") {
      const parsedNum = Number(cleaned);
      if (!Number.isFinite(parsedNum)) {
        setValidationError(t("questionCard.validationNumber"));
        return;
      }
      if (question.value_type === "integer" && !Number.isInteger(parsedNum)) {
        setValidationError(t("questionCard.validationInteger"));
        return;
      }
      if (
        (question.min_value !== null &&
          question.min_value !== undefined &&
          parsedNum < question.min_value) ||
        (question.max_value !== null &&
          question.max_value !== undefined &&
          parsedNum > question.max_value)
      ) {
        setValidationError(t("questionCard.validationNumber"));
        return;
      }
      await onConfirm({
        factKey: question.fact_key,
        value: parsedNum,
        provenance,
      });
      return;
    }

    if (question.input_kind === "date") {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(cleaned)) {
        setValidationError(t("questionCard.validationDate"));
        return;
      }
    }

    await onConfirm({
      factKey: question.fact_key,
      value: cleaned,
      provenance,
    });
  };

  const spokenText = question.help_text
    ? `${question.prompt} ${question.help_text}`
    : question.prompt;

  return (
    <Card variant="surface" padding="md" className="rounded-[16px] border border-[#94CAF0] shadow-md space-y-5">
      {/* Header Metadata Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#CAD9E4]">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone="neutral" size="sm">
            {isEditing
              ? t("questionCard.editingPreviousBadge")
              : t("questionCard.categoryBadge", {
                  category: t(
                    `eligibilityScreen.categories.${question.category ?? "personal"}`
                  ),
                })}
          </StatusBadge>
          {!isEditing && totalQuestions > 1 ? (
            <StatusBadge tone="neutral" size="sm">
              {t("questionCard.questionIndex", {
                current: questionIndex + 1,
                total: Math.max(1, totalQuestions),
              })}
            </StatusBadge>
          ) : null}
          {question.is_conditional_followup ? (
            <StatusBadge tone="prototype" size="sm">
              {t("questionCard.conditionalFollowupBadge")}
            </StatusBadge>
          ) : null}
          <StatusBadge tone="active" size="sm">
            {t("questionCard.resolvesSchemes", {
              count: question.schemes_resolved_count,
            })}
          </StatusBadge>
          {question.is_contradictory ? (
            <StatusBadge tone="warning" size="sm">
              {t("questionCard.contradictionBadge")}
            </StatusBadge>
          ) : null}
        </div>
      </div>

      {/* Contradiction Alert */}
      {question.is_contradictory ? (
        <div
          role="note"
          className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] p-3 font-sans text-sm font-medium text-[#1B365D]"
        >
          <span className="font-semibold text-[#785300] mr-1.5" aria-hidden="true">!</span>
          {t("questionCard.contradictionHint")}
        </div>
      ) : null}

      {/* Question Prompt & Sarvam Audio Playback */}
      <div className="space-y-2">
        <h2 className="font-sans text-lg sm:text-2xl font-bold text-[#1B365D] leading-snug">
          {question.prompt}
        </h2>
        {question.help_text ? (
          <p className="font-sans text-sm text-[#475569] leading-relaxed">
            {question.help_text}
          </p>
        ) : null}
        <AudioPlayer
          text={spokenText}
          locale={locale}
          autoPlay={Boolean(autoPlayVoice && !isEditing)}
        />
      </div>

      {/* Voice Input (Sarvam STT + Explicit Confirmation Required Before Saving) */}
      <VoiceRecorder
        locale={locale}
        onConfirmTranscript={handleVoiceTranscript}
        disabled={isSubmitting}
      />

      {voiceDraftPending ? (
        <div
          role="status"
          className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] p-3.5 shadow-sm space-y-1"
        >
          <p className="font-sans text-sm font-bold text-[#785300]">
            {t("questionCard.voiceDraftTitle")}
          </p>
          <p className="font-sans text-sm text-[#1B365D]">
            {t("questionCard.voiceDraftHint")}
          </p>
        </div>
      ) : null}

      {voiceMissMessage ? (
        <div
          role="status"
          className="bg-[#E3F2FD] border border-[#CAD9E4] rounded-[10px] p-3 font-sans text-sm text-[#1B365D]"
        >
          ℹ {voiceMissMessage}
        </div>
      ) : null}

      {validationError ? <ErrorBanner message={validationError} /> : null}

      {/* Typed Answer Input Form */}
      <form onSubmit={handleSubmit} className="space-y-4">
        {question.input_kind === "multiple_choice" ? (
          question.ui_control === "select" || question.options.length >= 5 ? (
            <div className="space-y-2">
              <label
                htmlFor={inputId}
                className="block font-sans text-sm font-semibold text-[#1B365D]"
              >
                {t("questionCard.selectOptionPrompt")}
              </label>
              <select
                id={inputId}
                disabled={isSubmitting}
                value={selectedChoice}
                onChange={(e) => {
                  setSelectedChoice(e.target.value);
                  if (provenance !== "user_voice_confirmed") {
                    setProvenance("user_mcq");
                  }
                }}
                className="w-full min-h-[52px] px-3.5 py-2.5 text-base font-medium border border-[#CAD9E4] bg-[#F5F9FC] text-[#1B365D] focus:bg-white focus:border-[#075A92] focus:outline-none focus:ring-2 focus:ring-[#94CAF0]/50 rounded-[12px] font-sans"
              >
                <option value="">{t("questionCard.dropdownPlaceholder")}</option>
                {question.options.map((opt) => {
                  const optLabel =
                    opt.labels[locale] || opt.labels["en-IN"] || opt.value;
                  return (
                    <option key={opt.value} value={opt.value}>
                      {optLabel}
                    </option>
                  );
                })}
              </select>
            </div>
          ) : (
            <fieldset className="space-y-2.5" disabled={isSubmitting}>
              <legend className="font-sans text-sm font-semibold text-[#475569]">
                {t("questionCard.selectOptionPrompt")}
              </legend>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3" role="radiogroup">
                {question.options.map((opt) => {
                  const isSelected = selectedChoice === opt.value;
                  const optLabel =
                    opt.labels[locale] || opt.labels["en-IN"] || opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      role="radio"
                      aria-checked={isSelected}
                      onClick={() => {
                        setSelectedChoice(opt.value);
                        if (provenance !== "user_voice_confirmed") {
                          setProvenance("user_mcq");
                        }
                      }}
                      className={`text-left min-h-[56px] p-4 rounded-[12px] transition-all cursor-pointer flex items-center justify-between gap-3 ${
                        isSelected
                          ? "bg-[#E3F2FD] text-[#1B365D] border-2 border-[#075A92] shadow-sm ring-2 ring-[#94CAF0]/40"
                          : "bg-white text-[#1B365D] border border-[#CAD9E4] hover:border-[#94CAF0] hover:bg-[#F5F9FC] shadow-sm"
                      }`}
                    >
                      <span className="font-sans text-base font-semibold leading-snug">
                        {optLabel}
                      </span>
                      <span
                        className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                          isSelected
                            ? "bg-[#0D6862] text-white"
                            : "border border-[#CAD9E4] bg-[#F5F9FC] text-[#475569]"
                        }`}
                        aria-hidden="true"
                      >
                        {isSelected ? "✓" : ""}
                      </span>
                    </button>
                  );
                })}
              </div>
            </fieldset>
          )
        ) : question.input_kind === "boolean" ? (
          <div className="grid grid-cols-2 gap-3">
            {[
              { val: true, label: t("questionCard.booleanYes") },
              { val: false, label: t("questionCard.booleanNo") },
            ].map((choice) => {
              const isSelected = selectedBool === choice.val;
              return (
                <button
                  key={String(choice.val)}
                  type="button"
                  disabled={isSubmitting}
                  aria-pressed={isSelected}
                  onClick={() => {
                    setSelectedBool(choice.val);
                    if (provenance !== "user_voice_confirmed") {
                      setProvenance("user_mcq");
                    }
                  }}
                  className={`p-4 rounded-[12px] font-sans text-base font-semibold cursor-pointer transition-all flex items-center justify-center gap-2 ${
                    isSelected
                      ? "bg-[#E3F2FD] text-[#1B365D] border-2 border-[#075A92] shadow-sm ring-2 ring-[#94CAF0]/40"
                      : "bg-white text-[#1B365D] border border-[#CAD9E4] hover:border-[#94CAF0] hover:bg-[#F5F9FC] shadow-sm"
                  }`}
                >
                  <span aria-hidden="true">{isSelected ? "✓" : "○"}</span>
                  <span>{choice.label}</span>
                </button>
              );
            })}
          </div>
        ) : (
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-sans text-xs font-semibold text-[#475569]">
                  {t("nav.progressLabel")}
                </span>
              <div className="flex flex-wrap items-center gap-2 font-sans text-xs text-[#475569]">
                {question.units ? (
                  <span>{t("questionCard.unitsLabel", { units: question.units })}</span>
                ) : null}
                {question.min_value !== null &&
                question.min_value !== undefined &&
                question.max_value !== null &&
                question.max_value !== undefined ? (
                  <span>
                    {t("questionCard.rangeHint", {
                      min: question.min_value,
                      max: question.max_value,
                    })}
                  </span>
                ) : null}
                {question.input_kind === "date" ? (
                  <span>{t("questionCard.dateHint")}</span>
                ) : null}
              </div>
            </div>

            <label htmlFor={inputId} className="sr-only">
              {question.prompt}
            </label>
            <input
              id={inputId}
              type={
                question.input_kind === "numeric"
                  ? "number"
                  : question.input_kind === "date"
                  ? "date"
                  : "text"
              }
              inputMode={
                question.input_kind === "numeric"
                  ? question.value_type === "integer"
                    ? "numeric"
                    : "decimal"
                  : undefined
              }
              step={
                question.input_kind === "numeric"
                  ? question.value_type === "integer"
                    ? "1"
                    : "any"
                  : undefined
              }
              min={
                question.input_kind === "numeric" &&
                question.min_value !== null &&
                question.min_value !== undefined
                  ? question.min_value
                  : undefined
              }
              max={
                question.input_kind === "numeric" &&
                question.max_value !== null &&
                question.max_value !== undefined
                  ? question.max_value
                  : undefined
              }
              disabled={isSubmitting}
              value={textOrNumeric}
              onChange={(e) => {
                setTextOrNumeric(e.target.value);
                if (provenance !== "user_voice_confirmed") {
                  setProvenance("user_text");
                }
              }}
              placeholder={
                question.input_kind === "numeric"
                  ? t("questionCard.numericPlaceholder")
                  : t("questionCard.textPlaceholder")
              }
              className="w-full min-h-[52px] px-3.5 py-2.5 text-base border border-[#CAD9E4] bg-[#F5F9FC] text-[#1B365D] focus:bg-white focus:border-[#075A92] focus:outline-none focus:ring-2 focus:ring-[#94CAF0]/50 rounded-[12px] font-sans"
            />
            {question.input_kind === "numeric" &&
            question.units === "INR" &&
            textOrNumeric.trim() !== "" &&
            Number.isFinite(Number(textOrNumeric)) &&
            Number(textOrNumeric) >= 0 ? (
              <p className="font-sans text-xs font-medium text-[#0D6862]">
                {new Intl.NumberFormat("en-IN", {
                  style: "currency",
                  currency: "INR",
                  maximumFractionDigits: 0,
                }).format(Number(textOrNumeric))}
              </p>
            ) : null}
          </div>
        )}

        {/* Primary Action Row */}
        <div className="pt-3 border-t border-[#CAD9E4] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {onPrev ? (
              <Button
                variant="outline"
                size="sm"
                disabled={!hasPrev || isSubmitting}
                onClick={onPrev}
              >
                {t("questionCard.prevQuestion")}
              </Button>
            ) : null}
            {onNext ? (
              <Button
                variant="outline"
                size="sm"
                disabled={!hasNext || isSubmitting}
                onClick={onNext}
              >
                {t("questionCard.nextQuestion")}
              </Button>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {isEditing && onCancelEdit ? (
              <Button
                variant="outline"
                size="md"
                disabled={isSubmitting}
                onClick={onCancelEdit}
              >
                {t("questionCard.cancelEdit")}
              </Button>
            ) : onSkip ? (
              <Button
                variant="secondary"
                size="md"
                disabled={isSubmitting}
                onClick={() => void onSkip(question.fact_key)}
              >
                {t("questionCard.idkSkip")}
              </Button>
            ) : null}

            <Button type="submit" variant="primary" size="md" isLoading={isSubmitting}>
              ✓ {isEditing ? t("questionCard.updateAnswer") : t("questionCard.confirmContinue")}
            </Button>
          </div>
        </div>
      </form>
    </Card>
  );
}
