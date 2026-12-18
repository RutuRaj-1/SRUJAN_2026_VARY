"""Strict Pydantic schemas for prerequisite document dependency resolution & graph visualization."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalogue import JurisdictionSpec
from app.schemas.discovery import SchemeSourceReference
from app.schemas.document_checks import DocumentReadinessSummary
from app.schemas.enums import DependencyRelation, SupportedLocale

NodeVisualStatus = Literal["resolved", "available", "missing", "blocked"]


class DependencyGraphNode(BaseModel):
    """Node in the directed document -> prerequisite service -> supporting document graph."""

    model_config = ConfigDict(extra="forbid")

    node_id: str
    node_type: Literal["document_group", "document_type", "prerequisite_service"]
    ref_id: str
    label: str
    status: NodeVisualStatus
    required_before_submission: bool = True
    generated_during_application: bool = False
    is_recommended_path: bool = False
    official_url: str | None = None


class DependencyGraphEdgeView(BaseModel):
    """Directed edge in the document dependency graph."""

    model_config = ConfigDict(extra="forbid")

    edge_id: str
    from_node_id: str
    to_node_id: str
    relation: DependencyRelation
    in_recommended_path: bool = False
    is_cycle_edge: bool = False


class ResolutionTaskItem(BaseModel):
    """Topologically ordered, deduplicated prerequisite acquisition/correction instruction."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    order: int = Field(ge=1)
    target_document_id: str
    target_document_label: str
    task_status: Literal["resolved", "available", "blocked"]
    action_relation: DependencyRelation | Literal["GENERATED_IN_APP", "NO_VERIFIED_SERVICE"]
    required_before_submission: bool
    generated_during_application: bool
    service_available: bool
    service_id: str | None = None
    service_title: str | None = None
    jurisdiction: JurisdictionSpec | None = None
    issuing_authority: str
    official_url: str | None = None
    offline_channel: str | None = None
    known_fee_inr: float | None = None
    known_timeline_text: str | None = None
    application_procedure: list[str] = Field(default_factory=list)
    prerequisite_document_ids: list[str] = Field(default_factory=list)
    prerequisite_document_labels: list[str] = Field(default_factory=list)
    unblocked_target_ids: list[str] = Field(default_factory=list)
    group_ids: list[str] = Field(default_factory=list)
    source_references: list[SchemeSourceReference] = Field(default_factory=list)
    voice_explanation: str


class AlternativePathOption(BaseModel):
    """Evaluated alternative inside an unsatisfied document group."""

    model_config = ConfigDict(extra="forbid")

    document_type_id: str
    label: str
    current_doc_status: str
    steps_required: int = Field(ge=0)
    is_recommended: bool = False
    service_available: bool = True
    generated_during_application: bool = False
    summary_reason: str


class GroupAlternativeRecommendation(BaseModel):
    """Shortest-path alternative recommendation for an incomplete document group."""

    model_config = ConfigDict(extra="forbid")

    group_id: str
    group_title: str
    recommended_document_id: str | None = None
    recommended_document_label: str | None = None
    alternatives: list[AlternativePathOption] = Field(default_factory=list)


class DependencyResolutionResponse(BaseModel):
    """Complete response from GET /api/v1/documents/resolution."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    scheme_id: str
    scheme_version_id: str
    scheme_title: str
    readiness_summary: DocumentReadinessSummary
    tasks: list[ResolutionTaskItem] = Field(default_factory=list)
    completed_tasks_skipped_count: int = Field(default=0, ge=0)
    before_submission_doc_ids: list[str] = Field(default_factory=list)
    generated_in_app_doc_ids: list[str] = Field(default_factory=list)
    alternative_recommendations: list[GroupAlternativeRecommendation] = Field(default_factory=list)
    graph_nodes: list[DependencyGraphNode] = Field(default_factory=list)
    graph_edges: list[DependencyGraphEdgeView] = Field(default_factory=list)
    cycles_detected: list[list[str]] = Field(default_factory=list)
    unavailable_service_doc_ids: list[str] = Field(default_factory=list)
    voice_summary_text: str
    disclaimer: str
