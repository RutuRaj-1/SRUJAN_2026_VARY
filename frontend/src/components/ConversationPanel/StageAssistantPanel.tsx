import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { ConversationApiError, sendConversationMessage } from "../../api/conversation";
import { submitDocumentCheck } from "../../api/documents";
import { submitEligibilityAnswer } from "../../api/eligibility";
import { updatePlanTaskProgress } from "../../api/plans";
import { selectShortlistedScheme } from "../../api/shortlist";
import { useSession } from "../../state/SessionContext";
import type {
  ConversationMessageResponse,
  ConversationSuggestedAction,
} from "../../types/conversation";
import type { WorkflowStage } from "../../types/enums";
import { EvidenceLink } from "../EvidenceLink/EvidenceLink";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { ConversationLayout, type ConversationTurn } from "../ui/ConversationLayout";
import { ErrorBanner } from "../ui/ErrorBanner";
import { StatusBadge } from "../ui/StatusBadge";

interface StageAssistantPanelProps {
  stage: WorkflowStage;
}

function quickPromptKeyForStage(stage: WorkflowStage): string {
  if (stage === "eligibility") return "copilot.quickPrompts.eligibility";
  if (stage === "scheme_detail") return "copilot.quickPrompts.scheme_detail";
  if (stage === "application_guide") return "copilot.quickPrompts.application_guide";
  if (stage === "document_resolution") return "copilot.quickPrompts.document_resolution";
  return "copilot.quickPrompts.need_intake";
}

export function StageAssistantPanel({ stage }: StageAssistantPanelProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { session, guestToken, locale, refreshSession } = useSession();

  const [open, setOpen] = useState<boolean>(false);
  const [composerText, setComposerText] = useState<string>("");
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [latestResponse, setLatestResponse] = useState<ConversationMessageResponse | null>(null);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [confirmedNote, setConfirmedNote] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!session || !guestToken) {
    return null;
  }

  const handleSend = async (rawText: string) => {
    const cleaned = rawText.trim();
    if (!cleaned || submitting) return;

    setSubmitting(true);
    setErrorMsg(null);
    setConfirmedNote(null);

    const recentTurns = turns.slice(-6).map((item) => ({
      role: item.role,
      text: item.text.slice(0, 500),
    }));

    try {
      const res = await sendConversationMessage({
        sessionId: session.id,
        guestToken,
        payload: {
          message: cleaned,
          stage,
          locale,
          input_mode: "text",
          recent_turns: recentTurns,
        },
      });

      const stamp = String(Date.now());
      setTurns((prev) => [
        ...prev.slice(-10),
        { id: `cu_${stamp}`, role: "citizen", text: cleaned },
        {
          id: `ca_${stamp}`,
          role: "assistant",
          text: res.reply_text,
          autoPlayVoice: Boolean(session.voice_output_enabled),
          badgeText: res.provider_used.toUpperCase(),
        },
      ]);
      setLatestResponse(res);
      setComposerText("");
    } catch (err) {
      if (err instanceof ConversationApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(t("session.errors.unavailable"));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmProposedAction = async (action: ConversationSuggestedAction) => {
    if (actionBusyId) return;
    setActionBusyId(action.action_id);
    setErrorMsg(null);
    try {
      if (action.action_type === "confirm_fact") {
        await submitEligibilityAnswer({
          sessionId: session.id,
          guestToken,
          payload: {
            fact_key: String(action.payload.field_key),
            action: "confirm",
            value: action.payload.value as string | number | boolean,
            provenance: "user_text",
            explicit_confirmation: true,
            locale,
          },
        });
        await refreshSession();
      } else if (action.action_type === "select_scheme") {
        await selectShortlistedScheme({
          sessionId: session.id,
          guestToken,
          schemeId: String(action.payload.scheme_id),
          schemeVersionId: action.payload.scheme_version_id
            ? String(action.payload.scheme_version_id)
            : null,
        });
        await refreshSession();
      } else if (action.action_type === "confirm_document") {
        await submitDocumentCheck({
          sessionId: session.id,
          guestToken,
          payload: {
            document_type_id: String(action.payload.document_type_id),
            action: "confirm_available",
            explicit_confirmation: true,
          },
        });
        await refreshSession();
      } else if (action.action_type === "complete_task") {
        await updatePlanTaskProgress({
          sessionId: session.id,
          guestToken,
          planId: String(action.payload.plan_id),
          taskId: String(action.payload.task_id),
          payload: {
            expected_revision: Number(action.payload.expected_revision),
            status: "COMPLETED_BY_USER",
            explicit_confirmation: true,
            locale,
          },
        });
        await refreshSession();
      } else if (action.action_type === "navigate" && action.route) {
        navigate(action.route);
      }

      setConfirmedNote(`${t("copilot.actionConfirmedNote")} ${action.label}`);
      if (action.route && action.action_type === "navigate") {
        navigate(action.route);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : t("session.errors.unavailable"));
    } finally {
      setActionBusyId(null);
    }
  };

  const quickPrompt = t(quickPromptKeyForStage(stage));

  return (
    <section
      aria-label={t("copilot.badge")}
      className="border-t-3 border-[#CAD9E4] pt-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#E3F2FD] border border-[#CAD9E4] p-3 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone="active" size="sm">
            {t("copilot.badge")}
          </StatusBadge>
          <span className="font-mono text-xs font-bold text-[#1B365D]">
            {t("copilot.modeIndicator", { stage })}
          </span>
        </div>
        <Button
          variant={open ? "outline" : "secondary"}
          size="sm"
          aria-expanded={open}
          onClick={() => setOpen((prev) => !prev)}
        >
          {open ? t("copilot.toggleClose") : t("copilot.toggleOpen")}
        </Button>
      </div>

      {open ? (
        <div className="space-y-4">
          {errorMsg ? (
            <ErrorBanner
              message={errorMsg}
              onDismiss={() => setErrorMsg(null)}
              dismissLabel={t("common.close")}
            />
          ) : null}

          {confirmedNote ? (
            <div
              role="status"
              className="bg-[#A8E6DB]/45 border border-[#0D6862]/30 rounded-[10px] p-3 font-sans text-sm font-semibold text-[#0D6862]"
            >
              ✓ {confirmedNote}
            </div>
          ) : null}

          <ConversationLayout
            contextTitle={t("copilot.title")}
            contextSubtitle={t("copilot.subtitle")}
            initialPromptText={t("copilot.greeting")}
            modeLabel={t("copilot.modeIndicator", { stage })}
            composerPlaceholder={t("copilot.composerPlaceholder")}
            composerText={composerText}
            onComposerTextChange={setComposerText}
            turns={turns}
            isSubmitting={submitting}
            onSendMessage={handleSend}
            extraRailContent={
              <div className="space-y-1.5">
                <p className="font-sans text-xs font-semibold text-[#475569]">
                  {t("copilot.quickPromptsLabel")}
                </p>
                <button
                  type="button"
                  onClick={() => setComposerText(quickPrompt)}
                  className="w-full text-left p-2.5 bg-white border border-[#CAD9E4] rounded-[10px] font-sans text-xs sm:text-sm text-[#1B365D] hover:bg-[#E3F2FD] hover:border-[#94CAF0] transition-colors"
                >
                  “{quickPrompt}”
                </button>
              </div>
            }
          >
            {latestResponse ? (
              <div className="space-y-3">
                {latestResponse.clarifying_questions.length > 0 ? (
                  <Card variant="cream" padding="sm" className="rounded-[12px] space-y-1.5">
                    <p className="font-sans text-xs sm:text-sm font-bold text-[#1B365D]">
                      {t("copilot.clarificationsHeading")}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {latestResponse.clarifying_questions.map((cq) => (
                        <button
                          key={cq}
                          type="button"
                          onClick={() => setComposerText(cq)}
                          className="px-3 py-1.5 bg-white border border-[#CAD9E4] rounded-[10px] font-sans text-xs sm:text-sm text-[#1B365D] hover:bg-[#E3F2FD] hover:border-[#94CAF0] transition-colors"
                        >
                          {cq}
                        </button>
                      ))}
                    </div>
                  </Card>
                ) : null}

                {latestResponse.suggested_actions.length > 0 ? (
                  <Card variant="surface" padding="sm" className="rounded-[12px] space-y-2 border-[#CAD9E4]">
                    <p className="font-sans text-xs sm:text-sm font-bold text-[#1B365D]">
                      {t("copilot.proposedActionsHeading")}
                    </p>
                    <div className="space-y-2">
                      {latestResponse.suggested_actions.map((act) => (
                        <div
                          key={act.action_id}
                          className="bg-[#FFF4B5] border border-[#785300]/25 rounded-[10px] p-3 flex flex-wrap items-center justify-between gap-2"
                        >
                          <div className="min-w-0">
                            <p className="font-sans text-xs sm:text-sm font-bold text-[#1B365D]">{act.label}</p>
                            <p className="font-sans text-xs sm:text-sm text-[#475569]">{act.description}</p>
                          </div>
                          <Button
                            variant="primary"
                            size="sm"
                            isLoading={actionBusyId === act.action_id}
                            disabled={Boolean(actionBusyId)}
                            onClick={() => void handleConfirmProposedAction(act)}
                          >
                            {t("copilot.confirmActionBtn")}
                          </Button>
                        </div>
                      ))}
                    </div>
                  </Card>
                ) : null}

                {latestResponse.navigation_recommendation ? (
                  <div className="bg-[#E3F2FD] border border-[#94CAF0] rounded-[12px] p-3.5 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-sans text-xs sm:text-sm font-bold text-[#1B365D]">
                        {t("copilot.navSuggestionHeading")}
                      </p>
                      <p className="font-sans text-xs sm:text-sm text-[#1B365D]">
                        {latestResponse.navigation_recommendation.reason}
                      </p>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        navigate(latestResponse.navigation_recommendation!.route)
                      }
                    >
                      {t("copilot.goStageBtn", {
                        label: latestResponse.navigation_recommendation.label,
                      })}
                    </Button>
                  </div>
                ) : null}

                {latestResponse.source_references.length > 0 ? (
                  <div className="space-y-1.5">
                    {latestResponse.source_references.map((src) => (
                      <EvidenceLink
                        key={src.source_version_id}
                        sourceVersionId={src.source_version_id}
                        publisher={src.publisher}
                        url={src.source_url}
                        retrievedAt={src.retrieved_at ?? undefined}
                      />
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}
          </ConversationLayout>
        </div>
      ) : null}
    </section>
  );
}
