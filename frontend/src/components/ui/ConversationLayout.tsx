import { useId, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useSession } from "../../state/SessionContext";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { VoiceRecorder } from "../VoiceRecorder/VoiceRecorder";
import { Button } from "./Button";

export interface ConversationTurn {
  id: string;
  role: "citizen" | "assistant";
  text: string;
  autoPlayVoice?: boolean;
  badgeText?: string;
}

interface ConversationLayoutProps {
  contextTitle: string;
  contextSubtitle: string;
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
}

export function ConversationLayout({
  contextTitle,
  contextSubtitle,
  children,
  turns: controlledTurns,
  onSendMessage,
  composerText: controlledComposerText,
  onComposerTextChange,
  composerPlaceholder,
  submitLabel,
  isSubmitting = false,
  composerDisabled = false,
  initialPromptText,
  modeLabel,
  extraRailContent,
}: ConversationLayoutProps) {
  const { t } = useTranslation();
  const { session, guestToken, locale } = useSession();

  const composerInputId = useId();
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

  const handleConfirmTranscript = (editedTranscript: string) => {
    const cleaned = editedTranscript.trim();
    if (!cleaned) return;
    const next = activeComposerText.trim()
      ? `${activeComposerText.trim()} ${cleaned}`
      : cleaned;
    updateComposerText(next);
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

  const greetingText = initialPromptText ?? t("conversation.previewPrompt");
  const resolvedModeLabel = modeLabel ?? t("conversation.modeLabel");
  const resolvedPlaceholder =
    composerPlaceholder ?? t("locales.samplePhrase." + locale);
  const resolvedSubmitLabel = submitLabel ?? t("speech.textSubmit");

  return (
    <section
      aria-label={t("conversation.assistantHeader")}
      className="border border-[#CAD9E4] rounded-[16px] bg-white shadow-md flex flex-col md:flex-row overflow-hidden max-w-[1380px] mx-auto"
    >
      {/* Context & Active Session Rail */}
      <aside className="w-full md:w-76 bg-[#F5F9FC] border-b md:border-b-0 md:border-r border-[#CAD9E4] p-4 flex flex-col justify-between gap-4 shrink-0">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-2 pb-2 border-b border-[#CAD9E4]">
            <span className="font-sans text-sm font-bold text-[#1B365D]">
              {t("conversation.railTitle")}
            </span>
            <span className="w-2.5 h-2.5 rounded-full bg-[#0D6862]" aria-hidden="true" />
          </div>

          <div className="bg-white border border-[#CAD9E4] rounded-[12px] p-3.5 shadow-sm space-y-1.5">
            <p className="font-sans text-sm font-bold text-[#1B365D]">{contextTitle}</p>
            <p className="font-sans text-sm text-[#475569] leading-relaxed">{contextSubtitle}</p>
          </div>

          <div className="bg-[#FFF4B5] border border-[#785300]/30 rounded-[12px] p-3.5 shadow-sm space-y-1">
            <p className="font-sans text-xs font-bold uppercase tracking-wider text-[#785300]">
              ■ {t("conversation.reviewGateBadge")}
            </p>
            <p className="font-sans text-sm text-[#1B365D] leading-snug">
              {t("conversation.reviewGateText")}
            </p>
          </div>

          {extraRailContent}
        </div>

        <div className="pt-3 border-t border-[#CAD9E4] font-sans text-sm space-y-1">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[#475569]">{t("session.sessionIdLabel")}:</span>
            <span className="font-mono text-xs font-semibold text-[#1B365D] truncate">
              {session && guestToken ? session.id : t("session.badgeNone")}
            </span>
          </div>
          {session ? (
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#475569]">{t("common.confirmedFacts")}:</span>
              <span className="font-bold text-[#1B365D]">{session.confirmed_facts_count}</span>
            </div>
          ) : null}
        </div>
      </aside>

      {/* Main Conversational Stage Content, VoiceRecorder & Text Composer */}
      <div className="flex-1 flex flex-col min-w-0 min-h-0 bg-white">
        <div className="bg-[#F5F9FC] border-b border-[#CAD9E4] px-4 py-3 flex flex-wrap items-center justify-between gap-2">
          <span className="font-sans text-sm font-bold text-[#1B365D]">
            {t("conversation.assistantHeader")}
          </span>
          <span className="inline-flex items-center gap-1.5 font-sans text-xs font-semibold text-[#0D6862]">
            <span className="w-2 h-2 rounded-full bg-[#0D6862]" aria-hidden="true" />
            {resolvedModeLabel}
          </span>
        </div>

        <div className="flex-1 p-4 sm:p-6 space-y-5 min-w-0">
          {/* Initial Assistant Guidance Bubble with Sarvam AudioPlayer */}
          <div className="flex items-start gap-3 max-w-[96%] sm:max-w-[88%]">
            <div
              className="w-9 h-9 shrink-0 rounded-[10px] bg-[#E3F2FD] border border-[#CAD9E4] flex items-center justify-center font-mono text-xs font-bold text-[#075A92]"
              aria-hidden="true"
            >
              JS
            </div>
            <div className="bg-[#F5F9FC] text-[#1B365D] font-sans border border-[#CAD9E4] rounded-[12px] shadow-sm px-4 py-3.5 text-base leading-relaxed min-w-0 flex-1">
              <p className="font-sans text-xs font-bold uppercase tracking-wider text-[#475569] mb-1">
                {t("conversation.assistantLabel")}
              </p>
              <p>{greetingText}</p>
              <AudioPlayer
                text={greetingText}
                locale={locale}
                autoPlay={Boolean(session?.voice_output_enabled && activeTurns.length === 0)}
              />
            </div>
          </div>

          {/* Conversation Turns */}
          {activeTurns.map((turn, idx) =>
            turn.role === "citizen" ? (
              <div
                key={turn.id}
                className="flex items-start gap-3 max-w-[94%] sm:max-w-[88%] lg:max-w-[80%] ml-auto flex-row-reverse"
              >
                <div
                  className="w-9 h-9 shrink-0 rounded-[10px] bg-[#075A92] text-white flex items-center justify-center font-mono text-xs font-bold"
                  aria-hidden="true"
                >
                  U
                </div>
                <div className="bg-[#075A92] text-white font-sans font-medium rounded-[12px] shadow-sm px-4 py-3.5 text-base leading-relaxed">
                  <p className="font-sans text-xs font-semibold uppercase tracking-wider text-[#E3F2FD] mb-1">
                    {t("conversation.userLabel")}
                  </p>
                  <p>{turn.text}</p>
                </div>
              </div>
            ) : (
              <div
                key={turn.id}
                className="flex items-start gap-3 max-w-[96%] sm:max-w-[88%]"
              >
                <div
                  className="w-9 h-9 shrink-0 rounded-[10px] bg-[#E3F2FD] border border-[#CAD9E4] flex items-center justify-center font-mono text-xs font-bold text-[#075A92]"
                  aria-hidden="true"
                >
                  JS
                </div>
                <div className="bg-[#F5F9FC] text-[#1B365D] font-sans border border-[#CAD9E4] rounded-[12px] shadow-sm px-4 py-3.5 text-base leading-relaxed min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <p className="font-sans text-xs font-bold uppercase tracking-wider text-[#475569]">
                      {t("conversation.assistantLabel")}
                    </p>
                    {turn.badgeText ? (
                      <span className="font-mono text-xs font-semibold bg-[#E3F2FD] border border-[#CAD9E4] rounded-[6px] px-2 py-0.5 text-[#1B365D]">
                        {turn.badgeText}
                      </span>
                    ) : null}
                  </div>
                  <p>{turn.text}</p>
                  <AudioPlayer
                    text={turn.text}
                    locale={locale}
                    autoPlay={Boolean(
                      session?.voice_output_enabled &&
                        turn.autoPlayVoice &&
                        idx === activeTurns.length - 1
                    )}
                  />
                </div>
              </div>
            )
          )}

          {children}

          <VoiceRecorder
            locale={locale}
            onConfirmTranscript={handleConfirmTranscript}
            disabled={isSubmitting || composerDisabled}
          />
        </div>

        {/* Always-Available Text Fallback & Editable Transcript Composer */}
        <form
          onSubmit={handleSubmitTurn}
          className="border-t border-[#CAD9E4] p-4 bg-white flex flex-col sm:flex-row sm:items-end gap-3"
        >
          <div className="flex-1 min-w-0">
            <label
              htmlFor={composerInputId}
              className="block font-sans text-xs font-bold uppercase tracking-wider text-[#475569] mb-1.5"
            >
              {t("speech.textComposerLabel")}
            </label>
            <textarea
              id={composerInputId}
              rows={2}
              value={activeComposerText}
              onChange={(e) => updateComposerText(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isSubmitting || composerDisabled}
              placeholder={resolvedPlaceholder}
              className="w-full px-4 py-2.5 text-base border border-[#CAD9E4] rounded-[10px] bg-[#F5F9FC] text-[#1B365D] focus:bg-white focus:border-[#075A92] resize-none font-sans disabled:opacity-60"
            />
          </div>
          <Button
            type="submit"
            variant="primary"
            size="md"
            isLoading={isSubmitting}
            disabled={!activeComposerText.trim() || isSubmitting || composerDisabled}
            className="shrink-0 h-[48px]"
          >
            ↵ {resolvedSubmitLabel}
          </Button>
        </form>
      </div>
    </section>
  );
}
