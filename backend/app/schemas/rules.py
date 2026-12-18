"""Typed eligibility expression AST and rule document schemas."""

from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.enums import (
    ComparisonOperator,
    LogicalOperator,
    RuleCoverageLevel,
)
from app.security.boundary import validate_identifier

PrimitiveScalar = Union[str, int, float, bool]
RuleValue = Union[PrimitiveScalar, list[str], list[int], list[float]]


class ComparisonRuleNode(BaseModel):
    """Leaf comparison expression operating on a canonical fact key."""

    model_config = ConfigDict(extra="forbid")

    node_type: Literal["comparison"] = "comparison"
    rule_id: str = Field(min_length=1, max_length=128)
    field_key: str = Field(min_length=1, max_length=128)
    op: ComparisonOperator
    value: RuleValue
    max_value: int | float | str | None = None
    units: str | None = Field(default=None, max_length=32)
    source_version_id: str = Field(min_length=1, max_length=128)
    reason_code: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def _validate_operator_and_identifiers(self) -> "ComparisonRuleNode":
        validate_identifier(self.rule_id, "rule_id")
        validate_identifier(self.field_key, "field_key")
        validate_identifier(self.source_version_id, "source_version_id")
        validate_identifier(self.reason_code, "reason_code")

        if self.op == "BETWEEN":
            if self.max_value is None:
                raise ValueError("BETWEEN operator requires max_value.")
            if isinstance(self.value, (bool, list)) or isinstance(self.max_value, bool):
                raise ValueError("BETWEEN bounds must be scalar numbers or ISO date strings.")
            if isinstance(self.value, (int, float)) and isinstance(self.max_value, (int, float)):
                if self.value > self.max_value:
                    raise ValueError("BETWEEN min value cannot exceed max_value.")
        elif self.max_value is not None:
            raise ValueError("max_value is only allowed for BETWEEN operator.")

        if self.op in ("IN", "NOT_IN"):
            if not isinstance(self.value, list) or len(self.value) == 0:
                raise ValueError(f"{self.op} operator requires a non-empty list value.")
        elif self.op in ("LT", "LTE", "GT", "GTE"):
            if isinstance(self.value, (bool, list)):
                raise ValueError(f"{self.op} operator requires a numeric or date scalar.")
        elif isinstance(self.value, list):
            raise ValueError(f"{self.op} operator requires a scalar value.")

        return self


class LogicalRuleNode(BaseModel):
    """Composite logical node combining child rule expressions."""

    model_config = ConfigDict(extra="forbid")

    node_type: Literal["logical"] = "logical"
    op: LogicalOperator
    children: list["RuleExpression"] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_arity(self) -> "LogicalRuleNode":
        if self.op == "NOT" and len(self.children) != 1:
            raise ValueError("NOT operator must have exactly one child expression.")
        if self.op in ("AND", "OR") and len(self.children) < 1:
            raise ValueError(f"{self.op} operator must have at least one child expression.")
        return self


RuleExpression = Annotated[
    Union[LogicalRuleNode, ComparisonRuleNode],
    Field(discriminator="node_type"),
]
LogicalRuleNode.model_rebuild()


class EligibilityRuleDoc(BaseModel):
    """Firestore document in `eligibility_rules` bound to a scheme version and source."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    scheme_version_id: str = Field(min_length=1, max_length=128)
    expression: RuleExpression
    coverage_level: RuleCoverageLevel
    source_version_id: str = Field(min_length=1, max_length=128)
    reason_code: str = Field(min_length=1, max_length=128)
    is_synthetic: bool = False

    @model_validator(mode="after")
    def _validate_ids(self) -> "EligibilityRuleDoc":
        validate_identifier(self.id, "eligibility_rule.id")
        validate_identifier(self.scheme_version_id, "scheme_version_id")
        validate_identifier(self.source_version_id, "source_version_id")
        validate_identifier(self.reason_code, "reason_code")
        return self


def extract_rule_field_keys(expr: RuleExpression) -> set[str]:
    """Collect all canonical field keys referenced by a rule expression AST."""
    if isinstance(expr, ComparisonRuleNode):
        return {expr.field_key}
    keys: set[str] = set()
    for child in expr.children:
        keys.update(extract_rule_field_keys(child))
    return keys


def extract_rule_source_version_ids(expr: RuleExpression) -> set[str]:
    """Collect all source_version_ids referenced inside a rule expression AST."""
    if isinstance(expr, ComparisonRuleNode):
        return {expr.source_version_id}
    ids: set[str] = set()
    for child in expr.children:
        ids.update(extract_rule_source_version_ids(child))
    return ids
