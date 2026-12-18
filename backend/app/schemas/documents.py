"""Firestore schemas for documents, prerequisite services, dependency edges, and steps."""

import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.catalogue import JurisdictionSpec
from app.schemas.enums import DependencyRelation, SupportedLocale
from app.schemas.rules import RuleExpression
from app.security.boundary import validate_identifier

_HTTP_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)


def _validate_optional_url(value: str | None, name: str) -> str | None:
    if value is None:
        return None
    if not _HTTP_URL_RE.fullmatch(value.strip()):
        raise ValueError(f"{name} must be a valid http(s) URL.")
    return value.strip()


class DocumentTypeDoc(BaseModel):
    """Firestore `document_types` collection document."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=128)
    labels: dict[SupportedLocale, str]
    issuer: str = Field(min_length=1, max_length=256)
    validity_days: int | None = Field(default=None, ge=1)
    metadata_fields: list[str] = Field(default_factory=list)
    source_version_ids: list[str] = Field(default_factory=list)
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_doc_type(self) -> "DocumentTypeDoc":
        validate_identifier(self.id, "document_type.id")
        validate_identifier(self.code, "document_type.code")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.labels.get(locale, "").strip():
                raise ValueError(f"DocumentType label missing for locale {locale}.")
        for sid in self.source_version_ids:
            validate_identifier(sid, "source_version_id")
        return self


class DocumentGroupDoc(BaseModel):
    """Firestore `document_groups` document representing conditional ANY/ALL requirements."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str = Field(min_length=1, max_length=128)
    title: dict[SupportedLocale, str]
    min_required: int = Field(ge=1)
    condition_expression: RuleExpression | None = None
    source_version_id: str = Field(min_length=1, max_length=128)
    is_mandatory: bool = True
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_group(self) -> "DocumentGroupDoc":
        validate_identifier(self.id, "document_group.id")
        validate_identifier(self.scheme_version_id, "scheme_version_id")
        validate_identifier(self.source_version_id, "source_version_id")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.title.get(locale, "").strip():
                raise ValueError(f"DocumentGroup title missing for locale {locale}.")
        return self


class DocumentGroupMemberDoc(BaseModel):
    """Firestore `document_group_members` linking acceptable alternative documents to a group."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    group_id: str = Field(min_length=1, max_length=128)
    document_type_id: str = Field(min_length=1, max_length=128)
    is_preferred: bool = False
    notes: dict[SupportedLocale, str] = Field(default_factory=dict)
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_member(self) -> "DocumentGroupMemberDoc":
        validate_identifier(self.id, "document_group_member.id")
        validate_identifier(self.group_id, "group_id")
        validate_identifier(self.document_type_id, "document_type_id")
        return self


class PrerequisiteServiceDoc(BaseModel):
    """Firestore `prerequisite_services` document for certificate issuance/renewal/correction."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    title: dict[SupportedLocale, str]
    jurisdiction: JurisdictionSpec
    issuer: str = Field(min_length=1, max_length=256)
    official_url: str | None = Field(default=None, max_length=2048)
    offline_channel: dict[SupportedLocale, str] = Field(default_factory=dict)
    known_fee_inr: float | None = Field(default=None, ge=0)
    known_timeline_text: dict[SupportedLocale, str] = Field(default_factory=dict)
    active_version: int = Field(default=1, ge=1)
    source_version_ids: list[str] = Field(default_factory=list)
    is_synthetic: bool = False

    @field_validator("official_url")
    @classmethod
    def _check_url(cls, value: str | None) -> str | None:
        return _validate_optional_url(value, "official_url")

    @model_validator(mode="after")
    def _validate_service(self) -> "PrerequisiteServiceDoc":
        validate_identifier(self.id, "prerequisite_service.id")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.title.get(locale, "").strip():
                raise ValueError(f"PrerequisiteService title missing for locale {locale}.")
        for sid in self.source_version_ids:
            validate_identifier(sid, "source_version_id")
        return self


class DependencyEdgeDoc(BaseModel):
    """Firestore `dependency_edges` graph edge linking missing docs to prerequisite services."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    from_node_type: Literal[
        "document_type",
        "document_group",
        "prerequisite_service",
        "scheme_version",
    ]
    from_node_id: str = Field(min_length=1, max_length=128)
    to_node_type: Literal[
        "prerequisite_service",
        "document_type",
        "application_step",
    ]
    to_node_id: str = Field(min_length=1, max_length=128)
    relation: DependencyRelation
    condition_expression: RuleExpression | None = None
    source_version_id: str = Field(min_length=1, max_length=128)
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_edge(self) -> "DependencyEdgeDoc":
        validate_identifier(self.id, "dependency_edge.id")
        validate_identifier(self.from_node_id, "from_node_id")
        validate_identifier(self.to_node_id, "to_node_id")
        validate_identifier(self.source_version_id, "source_version_id")
        if self.from_node_type == self.to_node_type and self.from_node_id == self.to_node_id:
            raise ValueError("DependencyEdge cannot form a self-loop.")
        return self


class ApplicationStepDoc(BaseModel):
    """Firestore `application_steps` document for portal/assisted step-by-step guidance."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    parent_type: Literal["scheme_version", "prerequisite_service"]
    parent_id: str = Field(min_length=1, max_length=128)
    step_number: int = Field(ge=1)
    title: dict[SupportedLocale, str]
    description: dict[SupportedLocale, str]
    completion_criteria: dict[SupportedLocale, str]
    depends_on_step_ids: list[str] = Field(default_factory=list)
    expected_input_type: Literal[
        "info_read",
        "portal_action",
        "document_check",
        "self_confirm",
    ] = "self_confirm"
    official_deep_link: str | None = Field(default=None, max_length=2048)
    illustration_ref: str | None = Field(default=None, max_length=256)
    source_version_id: str = Field(min_length=1, max_length=128)
    is_synthetic: bool = False

    @field_validator("official_deep_link")
    @classmethod
    def _check_deep_link(cls, value: str | None) -> str | None:
        return _validate_optional_url(value, "official_deep_link")

    @model_validator(mode="after")
    def _validate_step(self) -> "ApplicationStepDoc":
        validate_identifier(self.id, "application_step.id")
        validate_identifier(self.parent_id, "parent_id")
        validate_identifier(self.source_version_id, "source_version_id")
        for dep in self.depends_on_step_ids:
            validate_identifier(dep, "depends_on_step_id")
            if dep == self.id:
                raise ValueError("ApplicationStep cannot depend on itself.")
        for locale in ("mr-IN", "hi-IN", "en-IN"):
            if not self.title.get(locale, "").strip():
                raise ValueError(f"ApplicationStep title missing for locale {locale}.")
            if not self.description.get(locale, "").strip():
                raise ValueError(f"ApplicationStep description missing for locale {locale}.")
            if not self.completion_criteria.get(locale, "").strip():
                raise ValueError(
                    f"ApplicationStep completion_criteria missing for locale {locale}."
                )
        return self
