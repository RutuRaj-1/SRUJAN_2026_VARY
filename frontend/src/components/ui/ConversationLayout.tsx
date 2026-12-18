import { useId, useState, type FormEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useSession } from "../../state/SessionContext";
import { AudioPlayer } from "../AudioPlayer/AudioPlayer";
import { VoiceRecorder } from "../VoiceRecorder/VoiceRecorder";
import { Button } from "./Button";

interface ConversationLayoutProps {
  contextTitle: string;
  contextSubtitle: string;
  children: ReactNode;
}

interface PreviewTurn {
  id: string;
  role: "citizen" | "assistant";
  text: string;
}

export function ConversationLayout({
  contextTitle,
  contextSubtitle,
  children,
}: ConversationLayoutProps) {
  const { t } = useTranslation();
  const { session, guestToken, locale } = useSession();

  const composerInputId = useId();
  const [composerText, setComposerText] = useState<string>("");
  const [turns, setTurns] = useState<PreviewTurn[]>([]);

  const handleConfirmTranscript = (editedTranscript: string) => {
    setComposerText((prev) =>
      prev.trim() ? `${prev.trim()} ${editedTranscript}` : editedTranscript
    );
  };

  const handleSubmitTurn = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const cleaned = composerText.trim();
    if (!cleaned) return;

    const stamp = String(Date.now());
    setTurns((prev) => [
      ...prev,
      { id: `u_${stamp}`, role: "citizen", text: cleaned },
      { id: `a_${stamp}`, role: "assistant", text: t("speech.turnRecordedNote") },
    ]);
    setComposerText("");
  };

  return (
    <section
      aria-label={t("conversation.assistantHeader")}
      className="border-3 border-black bg-white shadow-[4px_4px_0px_0px_#111111] flex flex-col md:flex-row overflow-hidden max-w-[1380px] mx-auto"
    >
      {/* Context & Active Session Rail */}
      <aside className="w-full md:w-72 bg-[#F4F3EE] border-b-2 md:border-b-0 md:border-r-2 border-black p-4 flex flex-col justify-between gap-4 shrink-0">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-2 pb-2 border-b-2 border-black">
            <span className="font-mono text-xs font-bold uppercase tracking-wider text-black">
              {t("conversation.railTitle")}
            </span>
            <span className="w-2.5 h-2.5 bg-[#0D6862] border border-black" aria-hidden="true" />
          </div>

          <div className="bg-white border-2 border-black p-3 shadow-[2px_2px_0px_0px_#111111] space-y-1.5">
            <p className="font-mono text-xs font-bold uppercase text-black">{contextTitle}</p>
            <p className="font-sans text-xs text-[#222222] leading-relaxed">{contextSubtitle}</p>
          </div>

          <div className="bg-[#FEF08A] border-2 border-black p-3 shadow-[2px_2px_0px_0px_#111111] space-y-1">
            <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-black">
              ■ {t("conversation.reviewGateBadge")}
            </p>
            <p className="font-sans text-xs text-[#111111] leading-snug">
              {t("conversation.reviewGateText")}
            </p>
          </div>
        </div>

        <div className="pt-3 border-t-2 border-black font-mono text-xs space-y-1">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[#555555] uppercase">{t("session.sessionIdLabel")}:</span>
            <span className="font-bold text-black truncate">
              {session && guestToken ? session.id : t("session.badgeNone")}
            </span>
          </div>
          {session ? (
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#555555] uppercase">{t("common.confirmedFacts")}:</span>
              <span className="font-bold text-black">{session.confirmed_facts_count}</span>
            </div>
          ) : null}
        </div>
      </aside>

      {/* Main Conversational Stage Content, VoiceRecorder & Text Composer */}
      <div className="flex-1 flex flex-col min-w-0 min-h-0 bg-white">
        <div className="bg-[#F4F3EE] border-b-2 border-black px-4 py-2.5 flex flex-wrap items-center justify-between gap-2">
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-black">
            {t("conversation.assistantHeader")}
          </span>
          <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-bold uppercase text-[#0D6862]">
            <span className="w-2 h-2 bg-[#0D6862] border border-black" aria-hidden="true" />
            {t("conversation.modeLabel")}
          </span>
        </div>

        <div className="flex-1 p-4 sm:p-6 space-y-5 min-w-0">
          {/* Initial Assistant Guidance Bubble with Sarvam AudioPlayer */}
          <div className="flex items-start gap-3 max-w-[96%] sm:max-w-[88%]">
            <div
              className="w-8 h-8 shrink-0 bg-white border-2 border-black shadow-[1px_1px_0px_0px_#111111] flex items-center justify-center font-mono text-xs font-black text-black"
              aria-hidden="true"
            >
              JS
            </div>
            <div className="bg-[#F4F3EE] text-black font-sans border-2 border-black shadow-[2px_2px_0px_0px_#111111] px-4 py-3 text-sm sm:text-base leading-relaxed min-w-0 flex-1">
              <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#555555] mb-1">
                {t("conversation.assistantLabel")}
              </p>
              <p>{t("conversation.previewPrompt")}</p>
              <AudioPlayer
                text={t("conversation.previewPrompt")}
                locale={locale}
                autoPlay={Boolean(session?.voice_output_enabled)}
              />
            </div>
          </div>

          {/* Local Text/Voice Turn Previews (no AI/eligibility logic yet) */}
          {turns.map((turn) =>
            turn.role === "citizen" ? (
              <div
                key={turn.id}
                className="flex items-start gap-3 max-w-[94%] sm:max-w-[88%] lg:max-w-[80%] ml-auto flex-row-reverse"
              >
                <div
                  className="w-8 h-8 shrink-0 bg-black text-white border-2 border-black shadow-[1px_1px_0px_0px_#111111] flex items-center justify-center font-mono text-xs font-black"
                  aria-hidden="true"
                >
                  U
                </div>
                <div className="bg-black text-white font-mono font-medium border-2 border-black shadow-[2px_2px_0px_0px_#111111] px-4 py-3 text-sm sm:text-base leading-relaxed">
                  <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#DCD8CD] mb-1">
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
                  className="w-8 h-8 shrink-0 bg-white border-2 border-black shadow-[1px_1px_0px_0px_#111111] flex items-center justify-center font-mono text-xs font-black text-black"
                  aria-hidden="true"
                >
                  JS
                </div>
                <div className="bg-[#F4F3EE] text-black font-sans border-2 border-black shadow-[2px_2px_0px_0px_#111111] px-4 py-3 text-sm sm:text-base leading-relaxed min-w-0 flex-1">
                  <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#555555] mb-1">
                    {t("conversation.assistantLabel")}
                  </p>
                  <p>{turn.text}</p>
                  <AudioPlayer text={turn.text} locale={locale} />
                </div>
              </div>
            )
          )}

          {children}

          <VoiceRecorder
            locale={locale}
            onConfirmTranscript={handleConfirmTranscript}
          />
        </div>

        {/* Always-Available Text Fallback & Editable Transcript Composer */}
        <form
          onSubmit={handleSubmitTurn}
          className="border-t-2 border-black p-3 bg-white flex flex-col sm:flex-row sm:items-end gap-2"
        >
          <div className="flex-1 min-w-0">
            <label
              htmlFor={composerInputId}
              className="block font-mono text-[11px] font-bold uppercase tracking-wider text-[#555555] mb-1"
            >
              {t("speech.textComposerLabel")}
            </label>
            <textarea
              id={composerInputId}
              rows={2}
              value={composerText}
              onChange={(e) => setComposerText(e.target.value)}
              placeholder={t("locales.samplePhrase." + locale)}
              className="w-full px-3.5 py-2 text-base border-2 border-black bg-[#F4F3EE] text-black focus:bg-white rounded-none resize-none font-sans"
            />
          </div>
          <Button
            type="submit"
            variant="primary"
            size="md"
            disabled={!composerText.trim()}
            className="shrink-0 h-[46px]"
          >
            ↵ {t("speech.textSubmit")}
          </Button>
        </form>
      </div>
    </section>
  );
}
