"""Strict Pydantic schemas for the adaptive eligibility questionnaire & fact confirmation."""

from datetime import datetime
from typing import Literal, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.catalogue import QuestionOption
from app.schemas.eligibility import EligibilityEvaluateResponse
from app.schemas.enums import FactProvenance, FactValueType, SensitivityLevel, SupportedLocale
from app.security.boundary import validate_identifier

FactScalar = Union[str, int, float, bool]
QuestionCategory = Literal[
    "personal",
    "residence",
    "income",
    "social_family",
    "education",
    "employment_domain",
]
QuestionUiControl = Literal[
    "cards",
    "radio",
    "select",
    "boolean",
    "numeric",
    "date",
    "text",
]


class EligibilitySummaryCounts(BaseModel):
    """Tri-state preliminary assessment counters across session candidates."""

    model_config = ConfigDict(extra="forbid")

    eligible: int = Field(default=0, ge=0)
    potentially_eligible: int = Field(default=0, ge=0)
    unmet: int = Field(default=0, ge=0)
    skipped_gate: int = Field(default=0, ge=0)


class PrioritizedQuestionItem(BaseModel):
    """Deduplicated, prioritized unresolved question bound to a verified QuestionFieldDoc."""

    model_config = ConfigDict(extra="forbid")

    fact_key: str
    value_type: FactValueType
    input_kind: Literal["multiple_choice", "boolean", "numeric", "date", "text"]
    category: QuestionCategory = "personal"
    ui_control: QuestionUiControl = "text"
    units: str | None = None
    sensitivity: SensitivityLevel
    prompt: str
    help_text: str | None = None
    prompts: dict[SupportedLocale, str]
    help_texts: dict[SupportedLocale, str] = Field(default_factory=dict)
    options: list[QuestionOption] = Field(default_factory=list)
    min_value: float | None = None
    max_value: float | None = None
    schemes_resolved_count: int = Field(ge=1)
    scheme_ids: list[str] = Field(default_factory=list)
    is_contradictory: bool = False
    is_skipped: bool = False
    is_conditional_followup: bool = False
    source_version_ids: list[str] = Field(default_factory=list)


class AnsweredFactItem(BaseModel):
    """Confirmed citizen fact persisted in Firestore with metadata for editing/correction."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str
    fact_key: str
    value: FactScalar
    value_type: FactValueType
    units: str | None = None
    provenance: FactProvenance
    confirmed: bool = True
    confirmed_at: datetime | None = None
    updated_at: datetime
    prompt: str | None = None
    category: QuestionCategory = "personal"
    input_kind: Literal["multiple_choice", "boolean", "numeric", "date", "text"] = "text"
    options: list[QuestionOption] = Field(default_factory=list)
    min_value: float | None = None
    max_value: float | None = None


class SubmitAnswerRequest(BaseModel):
    """Payload for POST /api/v1/eligibility/answers."""

    model_config = ConfigDict(extra="forbid")

    fact_key: str = Field(min_length=1, max_length=128)
    action: Literal["confirm", "skip"] = "confirm"
    value: FactScalar | None = None
    provenance: FactProvenance = "user_mcq"
    explicit_confirmation: bool = False
    locale: SupportedLocale | None = None

    @field_validator("fact_key")
    @classmethod
    def _validate_fact_key(cls, value: str) -> str:
        return validate_identifier(value, "fact_key")

    @model_validator(mode="after")
    def _validate_confirmation_rules(self) -> "SubmitAnswerRequest":
        if self.action == "confirm":
            if not self.explicit_confirmation:
                raise ValueError(
                    "Confirmed answers require explicit_confirmation=true before persistence."
                )
            if self.provenance == "system_inferred":
                raise ValueError(
                    "system_inferred provenance cannot be saved directly as a confirmed citizen fact."
                )
            if self.value is None:
                raise ValueError("value is required when action='confirm'.")
        return self


class QuestionnaireStateResponse(BaseModel):
    """Complete dynamic questionnaire + live deterministic eligibility state."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    locale: SupportedLocale
    questions: list[PrioritizedQuestionItem] = Field(default_factory=list)
    answered_facts: list[AnsweredFactItem] = Field(default_factory=list)
    skipped_fact_keys: list[str] = Field(default_factory=list)
    total_active_questions: int = Field(ge=0)
    remaining_questions: int = Field(ge=0)
    assessment_complete: bool = False
    can_proceed_to_schemes: bool = False
    summary_counts: EligibilitySummaryCounts
    evaluation: EligibilityEvaluateResponse
    disclaimer: str
