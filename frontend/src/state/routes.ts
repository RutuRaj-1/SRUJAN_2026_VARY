import type { SessionPublicView } from "../api/sessions";
import type { WorkflowStage } from "../types/enums";

export interface JourneyStageRoute {
  stage: WorkflowStage;
  path: string;
  index: number;
  i18nKey: string;
}

export const DEFAULT_ROOT_STAGE: JourneyStageRoute = {
  stage: "need_intake",
  path: "/",
  index: 0,
  i18nKey: "need_intake",
};

export const DEFAULT_LOCALE_STAGE: JourneyStageRoute = DEFAULT_ROOT_STAGE;

export const JOURNEY_STAGES: readonly JourneyStageRoute[] = [
  DEFAULT_ROOT_STAGE,
  { stage: "eligibility", path: "/eligibility", index: 1, i18nKey: "eligibility" },
  { stage: "scheme_detail", path: "/schemes", index: 2, i18nKey: "scheme_detail" },
  { stage: "application_guide", path: "/apply", index: 3, i18nKey: "application_guide" },
  {
    stage: "document_resolution",
    path: "/documents",
    index: 4,
    i18nKey: "document_resolution",
  },
  { stage: "readiness_review", path: "/review", index: 5, i18nKey: "readiness_review" },
  { stage: "follow_up", path: "/follow-up", index: 6, i18nKey: "follow_up" },
] as const;

export function getStageByPath(pathname: string): JourneyStageRoute {
  if (pathname === "/" || pathname === "/need") {
    return DEFAULT_ROOT_STAGE;
  }
  return JOURNEY_STAGES.find((item) => item.path === pathname) ?? DEFAULT_ROOT_STAGE;
}

export function getStageByKey(stage: WorkflowStage): JourneyStageRoute {
  if (stage === "locale" || stage === "discovery" || stage === "need_intake") {
    return DEFAULT_ROOT_STAGE;
  }
  return JOURNEY_STAGES.find((item) => item.stage === stage) ?? DEFAULT_ROOT_STAGE;
}

export function isStageUnlocked(
  target: JourneyStageRoute,
  session: SessionPublicView | null,
  activePathname: string
): boolean {
  if (target.index === 0) return true;
  if (target.path === activePathname) return true;
  if (!session) return false;

  const reachedIndex = getStageByKey(session.active_stage).index;
  if (reachedIndex >= target.index) return true;

  const hasCandidates = (session.candidate_scheme_ids?.length ?? 0) > 0;
  const hasFacts = session.confirmed_facts_count > 0;
  const hasSelectedScheme = Boolean(session.selected_scheme_id);

  if (target.index === 1 || target.index === 2) {
    return hasCandidates || hasFacts;
  }
  return hasSelectedScheme;
}
