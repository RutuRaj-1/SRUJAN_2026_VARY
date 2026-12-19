import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useSession } from "../../state/SessionContext";
import type {
  ConversationSuggestedAction,
  NavigationRecommendation,
} from "../../types/conversation";
import type {
  DiscoveryCandidateItem,
  InferredFactItem,
  SchemeSourceReference,
} from "../../types/discovery";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { EvidenceLink } from "../EvidenceLink/EvidenceLink";
import { SchemeCard } from "../SchemeCard/SchemeCard";
import { VoiceRecorder, type VoiceInteractionMode } from "../VoiceRecorder/VoiceRecorder";
import { Button } from "./Button";

export interface ConversationTurn {
  id: string;
  role: "citizen" | "assistant";
  text: string;
  autoPlayVoice?: boolean;
  badgeText?: string;
  inputMode?: "text" | "voice";
  schemeCards?: DiscoveryCandidateItem[];
  clarifyingQuestions?: string[];
  suggestedActions?: ConversationSuggestedAction[];
  navigationRecommendation?: NavigationRecommendation | null;
  sourceReferences?: SchemeSourceReference[];
  inferredFacts?: InferredFactItem[];
}

interface ConversationLayoutProps {
  contextTitle?: string;
  contextSubtitle?: string;
  children?: ReactNode;
  turns?: ConversationTurn[];
  onSendMessage?: (message: string) => Promise<void> | void;
  composerText?: string;
  onComposerTextChange?: (nextText: string) => void;
  composerPlaceholder?: string;
  submitLabel?: string;
  isSubmitting?: boolean;
  composerDisabled?: boolean;
  initialPromptText?: string;
  modeLabel?: string;
  extraRailContent?: ReactNode;
  hideRail?: boolean;
  voiceMode?: VoiceInteractionMode;
  onVoiceModeChange?: (mode: VoiceInteractionMode) => void;
  showVoiceModeSelector?: boolean;
  onVoiceConversationSubmit?: (transcript: string) => Promise<void> | void;
  onBeforeStartRecording?: () => Promise<{ sessionId: string; guestToken: string } | null>;
  allowRecorderWithoutSession?: boolean;
  allowSubmitWithoutSession?: boolean;
  composerFooterPre?: ReactNode;
  selectedSchemeId?: string | null;
  onSelectCandidate?: (candidate: DiscoveryCandidateItem) => void;
  onClarificationPick?: (question: string) => void;
  onSuggestedActionClick?: (action: ConversationSuggestedAction) => void;
  onNavigateRecommendation?: (route: string) => void;
}

export function ConversationLayout({
  children,
  turns: controlledTurns,
  onSendMessage,
  composerText: controlledComposerText,
  onComposerTextChange,
  composerPlaceholder,
  submitLabel,
  isSubmitting = false,
  composerDisabled = false,
  voiceMode = "dictation",
  onVoiceModeChange,
  showVoiceModeSelector = false,
  onVoiceConversationSubmit,
  onBeforeStartRecording,
  allowRecorderWithoutSession = false,
  allowSubmitWithoutSession = false,
  composerFooterPre,
  selectedSchemeId = null,
  onSelectCandidate,
  onClarificationPick,
  onSuggestedActionClick,
  onNavigateRecommendation,
}: ConversationLayoutProps) {
  const { t } = useTranslation();
  const { session, guestToken, locale } = useSession();

  const composerInputId = useId();
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [localComposerText, setLocalComposerText] = useState<string>("");
  const [localTurns, setLocalTurns] = useState<ConversationTurn[]>([]);

  const isControlledComposer =
    controlledComposerText !== undefined && onComposerTextChange !== undefined;
  const activeComposerText = isControlledComposer
    ? controlledComposerText
    : localComposerText;
  const activeTurns = controlledTurns ?? localTurns;

  const updateComposerText = (next: string) => {
    if (isControlledComposer) {
      onComposerTextChange(next);
    } else {
      setLocalComposerText(next);
    }
  };

  // Auto-expand textarea height calmly as user writes, dictates, or resizes viewport
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    const syncHeight = () => {
      el.style.height = "auto";
      el.style.height = `${Math.min(Math.max(el.scrollHeight, 48), 160)}px`;
    };
    syncHeight();
    const raf = window.requestAnimationFrame(syncHeight);
    window.addEventListener("resize", syncHeight);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener("resize", syncHeight);
    };
  }, [activeComposerText]);

  const handleConfirmTranscript = (editedTranscript: string) => {
    const cleaned = editedTranscript.trim();
    if (!cleaned) return;
    const next = activeComposerText.trim()
      ? `${activeComposerText.trim()} ${cleaned}`
      : cleaned;
    updateComposerText(next);
    textareaRef.current?.focus();
  };

  const submitCurrentText = async () => {
    const cleaned = activeComposerText.trim();
    if (!cleaned || isSubmitting || composerDisabled) return;

    if (onSendMessage) {
      await onSendMessage(cleaned);
      if (!isControlledComposer) {
        setLocalComposerText("");
      }
      return;
    }

    const stamp = String(Date.now());
    setLocalTurns((prev) => [
      ...prev,
      { id: `u_${stamp}`, role: "citizen", text: cleaned },
      { id: `a_${stamp}`, role: "assistant", text: t("speech.turnRecordedNote") },
    ]);
    setLocalComposerText("");
  };

  const handleSubmitTurn = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitCurrentText();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitCurrentText();
    }
  };

  const resolvedPlaceholder =
    composerPlaceholder ?? t("civicUi.composerPlaceholderClean");
  const resolvedSubmitLabel = submitLabel ?? t("civicUi.composerSendBtn");
  const submitBlockedByMissingSession =
    !allowSubmitWithoutSession && (!session || !guestToken);
  const canShowSend = activeComposerText.trim().length > 0 || isSubmitting;

  return (
    <section
      aria-label={t("conversation.assistantHeader")}
      className="flex flex-col min-w-0 w-full space-y-5"
    >
      {/* Conversation Feed + Child Slots (Single Primary Scroll Flow) */}
      <div className="space-y-4 min-w-0">
        {children}

        {activeTurns.map((turn, idx) =>
          turn.role === "citizen" ? (
            <div key={turn.id} className="flex justify-end min-w-0">
              <div className="bg-[#E3F2FD] text-[#1B365D] font-sans rounded-[16px] rounded-br-[4px] px-4 py-3 max-w-[90%] sm:max-w-[78%] text-base leading-relaxed wrap-anywhere shadow-[0_1px_2px_rgba(27,54,93,0.05)]">
                <p>{turn.text}</p>
              </div>
            </div>
          ) : (
            <div key={turn.id} className="flex justify-start min-w-0">
              <div className="bg-[#F5F9FC] text-[#1B365D] font-sans border border-[#CAD9E4] rounded-[16px] rounded-bl-[4px] px-4 py-3.5 w-full space-y-3 min-w-0">
                <p className="text-base text-[#1B365D] leading-relaxed whitespace-pre-line wrap-anywhere">
                  {turn.text}
                </p>

                <AudioPlayer
                  text={turn.text}
                  locale={locale}
                  autoPlay={Boolean(
                    turn.autoPlayVoice && idx === activeTurns.length - 1
                  )}
                />

                {turn.inferredFacts && turn.inferredFacts.length > 0 ? (
                  <div className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[12px] px-3 py-2 text-xs sm:text-sm font-sans text-[#1B365D]">
                    <span className="font-semibold text-[#785300]">
                      {t("needIntake.inferredHeading")}:{" "}
                    </span>
                    {turn.inferredFacts.map((inf, i) => (
                      <span key={`${inf.fact_key}_${i}`}>
                        {i > 0 ? ", " : ""}
                        {inf.fact_key}: <strong>{String(inf.value)}</strong>
                      </span>
                    ))}
                  </div>
                ) : null}

                {turn.clarifyingQuestions && turn.clarifyingQuestions.length > 0 ? (
                  <div className="space-y-2 pt-1">
                    <p className="font-sans text-xs font-semibold text-[#475569]">
                      {t("needIntake.ambiguousHeading")}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {turn.clarifyingQuestions.map((q) => (
                        <button
                          key={q}
                          type="button"
                          onClick={() =>
                            onClarificationPick ? onClarificationPick(q) : updateComposerText(q)
                          }
                          className="min-h-[44px] text-left px-3.5 py-2 rounded-[12px] border border-[#CAD9E4] bg-white hover:bg-[#E3F2FD] hover:border-[#075A92] font-sans text-xs sm:text-sm text-[#1B365D] transition-colors wrap-anywhere"
                        >
                          {q}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}

                {turn.schemeCards && turn.schemeCards.length > 0 ? (
                  <div className="grid grid-cols-1 gap-3 pt-1">
                    {turn.schemeCards
                      .filter(
                        (c) =>
                          c.coverage_status === "WORKFLOW_READY" ||
                          c.coverage_status === "REVIEWED_DISCOVERY"
                      )
                      .map((candidate) => (
                        <SchemeCard
                          key={`${turn.id}_${candidate.scheme_version_id}`}
                          candidate={candidate}
                          locale={locale}
                          selected={selectedSchemeId === candidate.scheme_id}
                          onSelectCandidate={onSelectCandidate}
                        />
                      ))}
                  </div>
                ) : null}

                {(turn.suggestedActions && turn.suggestedActions.length > 0) ||
                turn.navigationRecommendation ? (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    {turn.suggestedActions?.map((action) => (
                      <Button
                        key={action.action_id}
                        variant="outline"
                        size="sm"
                        onClick={() => onSuggestedActionClick?.(action)}
                      >
                        {action.label}
                      </Button>
                    ))}
                    {turn.navigationRecommendation ? (
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() =>
                          onNavigateRecommendation?.(turn.navigationRecommendation!.route)
                        }
                      >
                        {turn.navigationRecommendation.label} →
                      </Button>
                    ) : null}
                  </div>
                ) : null}

                {turn.sourceReferences && turn.sourceReferences.length > 0 ? (
                  <div className="space-y-1.5 pt-1">
                    {turn.sourceReferences.slice(0, 2).map((src) => (
                      <EvidenceLink
                        key={src.source_version_id}
                        publisher={src.publisher}
                        sourceVersionId={src.source_version_id}
                        url={src.source_url}
                        retrievedAt={src.retrieved_at ?? undefined}
                      />
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
          )
        )}
      </div>

      {/* Scrollable consent / pre-composer notices stay in normal flow so sticky bar remains slim on mobile */}
      {composerFooterPre ? (
        <div className="pt-1">
          {composerFooterPre}
        </div>
      ) : null}

      {/* Unified Slim Sticky Bottom Composer Bar on mobile; seamless 800px reading-lane card on desktop */}
      <div className="sticky bottom-0 z-30 -mx-3 sm:mx-0 px-3 sm:px-0 pt-2 sm:pt-3 pb-[max(0.625rem,env(safe-area-inset-bottom))] sm:pb-1 bg-white sm:bg-transparent border-t sm:border-t-0 border-[#CAD9E4] shadow-[0_-2px_10px_rgba(27,54,93,0.05)] sm:shadow-none">
        <form
          onSubmit={handleSubmitTurn}
          className="bg-[#F5F9FC] border border-[#CAD9E4] focus-within:border-[#075A92] focus-within:bg-white rounded-[16px] p-2 sm:p-3 space-y-2 transition-colors shadow-[0_2px_10px_rgba(27,54,93,0.06)]"
        >
          <div className="min-w-0">
            <label htmlFor={composerInputId} className="sr-only">
              {t("speech.textComposerLabel")}
            </label>
            <textarea
              ref={textareaRef}
              id={composerInputId}
              rows={1}
              value={activeComposerText}
              onChange={(e) => updateComposerText(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isSubmitting || composerDisabled}
              placeholder={resolvedPlaceholder}
              className="w-full px-2 py-1.5 text-sm sm:text-base bg-transparent text-[#1B365D] placeholder:text-[#475569]/80 focus:outline-none resize-none font-sans leading-relaxed min-h-[48px] max-h-[160px] overflow-y-auto disabled:opacity-60"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-1.5 sm:gap-2 pt-1.5 border-t border-[#CAD9E4]/60">
            <VoiceRecorder
              compactComposer
              locale={locale}
              voiceMode={voiceMode}
              onVoiceModeChange={onVoiceModeChange}
              showModeSelector={showVoiceModeSelector}
              onConfirmTranscript={handleConfirmTranscript}
              onConversationTranscript={onVoiceConversationSubmit}
              onBeforeStartRecording={onBeforeStartRecording}
              allowWithoutSession={allowRecorderWithoutSession}
              disabled={isSubmitting || composerDisabled}
            />

            {canShowSend ? (
              <Button
                type="submit"
                variant="primary"
                size="sm"
                isLoading={isSubmitting}
                disabled={
                  !activeComposerText.trim() ||
                  isSubmitting ||
                  composerDisabled ||
                  submitBlockedByMissingSession
                }
                className="shrink-0 !min-h-[44px] sm:!min-h-[48px] !px-3.5 sm:!px-4 !text-xs sm:!text-sm ml-auto whitespace-nowrap"
              >
                {resolvedSubmitLabel} ↑
              </Button>
            ) : null}
          </div>
        </form>
      </div>
    </section>
  );
}
