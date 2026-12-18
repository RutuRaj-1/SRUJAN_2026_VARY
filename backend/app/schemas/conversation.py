"""Strict Pydantic schemas for the stage-aware grounded conversational orchestrator."""

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.discovery import SchemeSourceReference
from app.schemas.enums import DomainSlug, SupportedLocale, WorkflowStage

ConversationActionType = Literal[
    "confirm_fact",
    "select_scheme",
    "confirm_document",
    "complete_task",
    "navigate",
]


class ConversationHistoryTurn(BaseModel):
    """Bounded sanitized recent conversation turn supplied by the active client session."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["citizen", "assistant"]
    text: str = Field(min_length=1, max_length=500)


class ConversationMessageRequest(BaseModel):
    """Request payload for POST /api/v1/conversation/message."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1500)
    stage: WorkflowStage = "need_intake"
    locale: SupportedLocale | None = None
    input_mode: Literal["text", "voice"] = "text"
    recent_turns: list[ConversationHistoryTurn] = Field(default_factory=list, max_length=6)


class ConversationSuggestedAction(BaseModel):
    """Proposed action requiring explicit citizen confirmation before mutating state."""

    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(min_length=1, max_length=64)
    action_type: ConversationActionType
    label: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=400)
    route: str | None = Field(default=None, max_length=64)
    requires_explicit_confirmation: Literal[True] = True
    payload: dict[str, Any] = Field(default_factory=dict)


class NavigationRecommendation(BaseModel):
    """Safe stage navigation recommendation derived from deterministic session state."""

    model_config = ConfigDict(extra="forbid")

    route: Literal[
        "/",
        "/need",
        "/eligibility",
        "/schemes",
        "/apply",
        "/documents",
        "/review",
        "/follow-up",
    ]
    stage: WorkflowStage
    label: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=320)


class GroundedSchemeSnapshot(BaseModel):
    """Verified reviewed scheme snapshot permitted in AI grounding context."""

    model_config = ConfigDict(extra="forbid")

    scheme_id: str
    scheme_version_id: str
    title: str
    summary: str
    coverage_status: Literal["REVIEWED_DISCOVERY", "WORKFLOW_READY"]
    issuing_authority: str
    official_url: str | None = None
    application_deadline: str | None = None
    processing_time: str | None = None
    domain: DomainSlug
    source_references: list[SchemeSourceReference] = Field(default_factory=list)


class GroundedContextPacket(BaseModel):
    """Strict read-only grounded context assembled solely from verified records."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    stage: WorkflowStage
    locale: SupportedLocale
    confirmed_facts: dict[str, Any] = Field(default_factory=dict)
    selected_scheme: GroundedSchemeSnapshot | None = None
    candidate_schemes: list[GroundedSchemeSnapshot] = Field(default_factory=list)
    eligibility_status: Literal["PASS", "FAIL", "UNKNOWN"] | None = None
    missing_eligibility_fields: list[str] = Field(default_factory=list)
    unmet_eligibility_codes: list[str] = Field(default_factory=list)
    readiness_percent: float | None = None
    missing_doc_group_titles: list[str] = Field(default_factory=list)
    missing_doc_types: list[dict[str, str]] = Field(default_factory=list)
    unresolved_prerequisites: list[dict[str, Any]] = Field(default_factory=list)
    active_plan_id: str | None = None
    plan_revision: int | None = None
    plan_status: str | None = None
    current_task: dict[str, Any] | None = None
    mandatory_tasks_completed: int = 0
    mandatory_tasks_total: int = 0
    allowed_urls: list[str] = Field(default_factory=list)
    allowed_source_references: list[SchemeSourceReference] = Field(default_factory=list)


class ConversationMessageResponse(BaseModel):
    """Response from POST /api/v1/conversation/message."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    stage: WorkflowStage
    locale: SupportedLocale
    reply_text: str
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    suggested_actions: list[ConversationSuggestedAction] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list)
    navigation_recommendation: NavigationRecommendation | None = None
    refusal_reason: str | None = None
    provider_used: Literal["sarvam", "gemini", "grounded_fallback"]
    model_used: str | None = None
    fallback_used: bool = False
    grounded: bool = True
    disclaimer: str
