import type { WorkflowStage } from "../types/enums";

export interface JourneyStageRoute {
  stage: WorkflowStage;
  path: string;
  index: number;
  i18nKey: string;
}

export const DEFAULT_LOCALE_STAGE: JourneyStageRoute = {
  stage: "locale",
  path: "/",
  index: 0,
  i18nKey: "locale",
};

export const JOURNEY_STAGES: readonly JourneyStageRoute[] = [
  DEFAULT_LOCALE_STAGE,
  { stage: "need_intake", path: "/need", index: 1, i18nKey: "need_intake" },
  { stage: "eligibility", path: "/eligibility", index: 2, i18nKey: "eligibility" },
  { stage: "scheme_detail", path: "/schemes", index: 3, i18nKey: "scheme_detail" },
  { stage: "application_guide", path: "/apply", index: 4, i18nKey: "application_guide" },
  {
    stage: "document_resolution",
    path: "/documents",
    index: 5,
    i18nKey: "document_resolution",
  },
  { stage: "readiness_review", path: "/review", index: 6, i18nKey: "readiness_review" },
  { stage: "follow_up", path: "/follow-up", index: 7, i18nKey: "follow_up" },
] as const;

export function getStageByPath(pathname: string): JourneyStageRoute {
  return (
    JOURNEY_STAGES.find((item) => item.path === pathname) ?? DEFAULT_LOCALE_STAGE
  );
}

export function getStageByKey(stage: WorkflowStage): JourneyStageRoute {
  return (
    JOURNEY_STAGES.find((item) => item.stage === stage) ?? DEFAULT_LOCALE_STAGE
  );
}
