"""Strict Pydantic schemas for the stage-aware grounded conversational orchestrator and persisted turns."""

from datetime import datetime
import re
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.discovery import (
    DiscoveryCandidateItem,
    InferredFactItem,
    SchemeSourceReference,
)
from app.schemas.enums import DomainSlug, SupportedLocale, WorkflowStage
from app.security.boundary import validate_identifier

_UNMASKED_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")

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
    client_message_id: str | None = Field(default=None, min_length=4, max_length=64)
    persist: bool = True
    include_discovery: bool = False
    domain_hint: DomainSlug | None = None
    state_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")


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
    client_message_id: str | None = None
    idempotent_replay: bool = False
    discovery_candidates: list[DiscoveryCandidateItem] = Field(default_factory=list)
    discovery_ambiguous: bool = False
    discovery_no_match: bool = False
    discovery_catalogue_empty: bool = False
    discovery_disclaimer: str | None = None
    inferred_facts: list[InferredFactItem] = Field(default_factory=list)


class ConversationTurnDoc(BaseModel):
    """Firestore `conversation_turns` document storing privacy-filtered bounded session chat history."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    owner_id: str | None = Field(default=None, max_length=128)
    client_message_id: str | None = Field(default=None, max_length=64)
    sequence: int = Field(ge=0)
    role: Literal["citizen", "assistant"]
    stage: WorkflowStage
    locale: SupportedLocale
    input_mode: Literal["text", "voice"] = "text"
    text: str = Field(min_length=1, max_length=1500)
    provider_used: Literal["sarvam", "gemini", "grounded_fallback"] | None = None
    model_used: str | None = Field(default=None, max_length=128)
    fallback_used: bool = False
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    suggested_actions: list[ConversationSuggestedAction] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list)
    navigation_recommendation: NavigationRecommendation | None = None
    refusal_reason: str | None = Field(default=None, max_length=128)
    candidate_scheme_ids: list[str] = Field(default_factory=list, max_length=10)
    discovery_ambiguous: bool = False
    discovery_no_match: bool = False
    discovery_catalogue_empty: bool = False
    discovery_disclaimer: str | None = Field(default=None, max_length=400)
    inferred_facts: list[InferredFactItem] = Field(default_factory=list, max_length=10)
    created_at: datetime

    @model_validator(mode="after")
    def _validate_turn(self) -> "ConversationTurnDoc":
        validate_identifier(self.id, "conversation_turn.id")
        validate_identifier(self.session_id, "session_id")
        if self.owner_id is not None:
            validate_identifier(self.owner_id, "owner_id")
        for sid in self.candidate_scheme_ids:
            validate_identifier(sid, "candidate_scheme_id")
        if _UNMASKED_AADHAAR_RE.search(self.text):
            raise ValueError("Unmasked 12-digit identifier numbers are forbidden in conversation_turns.")
        return self


class PersistedConversationTurn(BaseModel):
    """Citizen-facing persisted turn hydrated with active verified scheme snapshots."""

    model_config = ConfigDict(extra="forbid")

    id: str
    role: Literal["citizen", "assistant"]
    stage: WorkflowStage
    locale: SupportedLocale
    input_mode: Literal["text", "voice"]
    text: str
    client_message_id: str | None = None
    provider_used: Literal["sarvam", "gemini", "grounded_fallback"] | None = None
    fallback_used: bool = False
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    suggested_actions: list[ConversationSuggestedAction] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list)
    navigation_recommendation: NavigationRecommendation | None = None
    refusal_reason: str | None = None
    discovery_candidates: list[DiscoveryCandidateItem] = Field(default_factory=list)
    discovery_ambiguous: bool = False
    discovery_no_match: bool = False
    discovery_catalogue_empty: bool = False
    discovery_disclaimer: str | None = None
    inferred_facts: list[InferredFactItem] = Field(default_factory=list)
    created_at: datetime


class ConversationHistoryResponse(BaseModel):
    """Response payload for GET /api/v1/conversation/history."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    turns: list[PersistedConversationTurn] = Field(default_factory=list)
    total_count: int
    max_persisted_turns: int
