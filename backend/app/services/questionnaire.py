"""Dynamic adaptive questionnaire prioritization, validation, and re-evaluation service."""

from datetime import date, datetime, timezone
import math
import re
from typing import Any, Literal

from app.exceptions import DocumentNotFoundError
from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.repositories.validated_store import ValidatedFirestoreStore
from app.schemas.catalogue import QuestionFieldDoc, SchemeDoc, SchemeVersionDoc, SourceVersionDoc
from app.schemas.discovery import SchemeSourceReference
from app.schemas.enums import SensitivityLevel, SupportedLocale
from app.schemas.questionnaire import (
    AnsweredFactItem,
    EligibilitySummaryCounts,
    FactScalar,
    PrioritizedQuestionItem,
    QuestionnaireStateResponse,
    SubmitAnswerRequest,
)
from app.schemas.rules import (
    ComparisonRuleNode,
    EligibilityRuleDoc,
    LogicalRuleNode,
    RuleExpression,
)
from app.schemas.session import FactDoc, SessionDoc
from app.security.boundary import AccessContext
from app.services.eligibility import (
    EligibilityEvaluationService,
    _build_confirmed_snapshot,
    evaluate_expression,
)
from app.services.question_bank import (
    PRIMARY_TO_CANONICAL_ALIASES,
    enrich_question_metadata,
    get_question_bank_entry,
    resolve_canonical_primary_key,
)

_UNMASKED_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_SENSITIVE_CREDENTIAL_RE = re.compile(
    r"\b(?:otp|pin|cvv|ifsc|upi|password)\s*[:=#]?\s*\d{4,}\b",
    re.IGNORECASE,
)
_SENSITIVITY_ORDER: dict[SensitivityLevel, int] = {"low": 0, "medium": 1, "high": 2}
_QUESTIONNAIRE_DISCLAIMER = (
    "Adaptive questions determine preliminary rule matching only and exclude unconfirmed AI guesses. "
    "Unanswered questions remain UNKNOWN and never count as rejection."
)


def _resolve_input_kind(
    field: QuestionFieldDoc,
) -> Literal["multiple_choice", "boolean", "numeric", "date", "text"]:
    if field.options or field.value_type == "enum":
        return "multiple_choice"
    if field.value_type == "boolean":
        return "boolean"
    if field.value_type in ("integer", "number"):
        return "numeric"
    if field.value_type == "date":
        return "date"
    return "text"


def _extract_active_unknown_keys(
    expr: RuleExpression,
    snapshot: Any,
    source_lookup: dict[str, SchemeSourceReference],
    in_conditional_branch: bool = False,
) -> dict[str, bool]:
    """Traverse RuleExpression AST and return {field_key: is_conditional_followup} for live branches.

    Dead OR branches (where another branch already PASSed) and dead AND branches
    (where a sibling requirement already FAILed) return empty dict so irrelevant questions
    are skipped automatically.
    """
    if isinstance(expr, ComparisonRuleNode):
        outcome = evaluate_expression(expr, snapshot, source_lookup)
        return {expr.field_key: in_conditional_branch} if outcome.result == "UNKNOWN" else {}

    assert isinstance(expr, LogicalRuleNode)

    if expr.op == "NOT":
        return _extract_active_unknown_keys(
            expr.children[0], snapshot, source_lookup, in_conditional_branch=in_conditional_branch
        )

    child_outcomes = [evaluate_expression(ch, snapshot, source_lookup) for ch in expr.children]

    if expr.op == "AND":
        # If any mandatory child already failed, no remaining questions inside this AND matter
        if any(co.result == "FAIL" for co in child_outcomes):
            return {}
        has_passed_gate = any(co.result == "PASS" for co in child_outcomes)
        needed: dict[str, bool] = {}
        for ch, co in zip(expr.children, child_outcomes):
            if co.result == "UNKNOWN":
                sub = _extract_active_unknown_keys(
                    ch,
                    snapshot,
                    source_lookup,
                    in_conditional_branch=in_conditional_branch or has_passed_gate,
                )
                for k, cond in sub.items():
                    needed[k] = needed.get(k, cond) and cond
        return needed

    # expr.op == "OR"
    # If any alternative already passed, sibling conditional branches are unnecessary
    if any(co.result == "PASS" for co in child_outcomes):
        return {}
    needed_or: dict[str, bool] = {}
    for ch, co in zip(expr.children, child_outcomes):
        if co.result == "UNKNOWN":
            sub = _extract_active_unknown_keys(
                ch, snapshot, source_lookup, in_conditional_branch=in_conditional_branch
            )
            for k, cond in sub.items():
                needed_or[k] = needed_or.get(k, cond) and cond
    return needed_or


def _coerce_and_validate_answer(field: QuestionFieldDoc, raw_value: FactScalar) -> FactScalar:
    """Strictly validate citizen-submitted answer against canonical QuestionFieldDoc constraints."""
    if isinstance(raw_value, str):
        if _UNMASKED_AADHAAR_RE.search(raw_value):
            raise ValueError("Do not submit 12-digit unmasked Aadhaar numbers.")
        if _SENSITIVE_CREDENTIAL_RE.search(raw_value):
            raise ValueError("Do not submit banking PINs, OTPs, or financial credentials.")

    if field.options:
        if isinstance(raw_value, bool):
            raise ValueError(f"Expected one of the selectable options for '{field.fact_key}'.")
        text_val = str(raw_value).strip()
        valid_options = {opt.value for opt in field.options}
        if text_val not in valid_options:
            raise ValueError(
                f"Invalid option '{text_val}' for '{field.fact_key}'. Allowed: {sorted(valid_options)}."
            )
        return text_val

    if field.value_type == "boolean":
        if not isinstance(raw_value, bool):
            raise ValueError(f"Field '{field.fact_key}' requires a boolean true/false value.")
        return raw_value

    if field.value_type == "integer":
        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            raise ValueError(f"Field '{field.fact_key}' requires a whole integer value.")
        if isinstance(raw_value, float) and not raw_value.is_integer():
            raise ValueError(f"Field '{field.fact_key}' requires a whole integer value.")
        int_val = int(raw_value)
        if field.min_value is not None and int_val < field.min_value:
            raise ValueError(f"Value for '{field.fact_key}' cannot be less than {field.min_value}.")
        if field.max_value is not None and int_val > field.max_value:
            raise ValueError(f"Value for '{field.fact_key}' cannot exceed {field.max_value}.")
        return int_val

    if field.value_type == "number":
        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            raise ValueError(f"Field '{field.fact_key}' requires a numeric value.")
        num_val = float(raw_value)
        if math.isnan(num_val) or math.isinf(num_val):
            raise ValueError(f"Field '{field.fact_key}' must be a finite number.")
        if field.min_value is not None and num_val < field.min_value:
            raise ValueError(f"Value for '{field.fact_key}' cannot be less than {field.min_value}.")
        if field.max_value is not None and num_val > field.max_value:
            raise ValueError(f"Value for '{field.fact_key}' cannot exceed {field.max_value}.")
        return num_val

    if field.value_type == "date":
        if not isinstance(raw_value, str):
            raise ValueError(f"Field '{field.fact_key}' requires an ISO YYYY-MM-DD date string.")
        cleaned_date = raw_value.strip()
        try:
            date.fromisoformat(cleaned_date)
        except ValueError as exc:
            raise ValueError(
                f"Field '{field.fact_key}' must be a valid ISO YYYY-MM-DD date."
            ) from exc
        return cleaned_date

    # string fallback
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise ValueError(f"Field '{field.fact_key}' requires a non-empty text response.")
    cleaned = raw_value.strip()
    if len(cleaned) > 500:
        raise ValueError(f"Field '{field.fact_key}' cannot exceed 500 characters.")
    return cleaned


class AdaptiveQuestionnaireService:
    """Dynamically prioritizes unresolved rule fields and persists verified answers."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository
        self._store = ValidatedFirestoreStore(repository)
        self._evaluator = EligibilityEvaluationService(repository)

    def get_questionnaire_state(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        locale: SupportedLocale | None = None,
        scheme_ids: list[str] | None = None,
        today: date | None = None,
    ) -> QuestionnaireStateResponse:
        """Evaluate current candidates and return prioritized, deduplicated unresolved questions."""
        active_locale: SupportedLocale = locale or session_doc.locale

        evaluation = self._evaluator.evaluate_session(
            session_doc=session_doc,
            context=context,
            scheme_ids=scheme_ids,
            today=today,
        )

        # Load verified QuestionFieldDocs (excluding synthetic test fixtures)
        fields_by_key: dict[str, QuestionFieldDoc] = {}
        for item in self._repo.query("fields", context):
            try:
                fdoc = QuestionFieldDoc.model_validate(item)
            except Exception:
                continue
            if not fdoc.is_synthetic:
                fields_by_key[fdoc.fact_key] = fdoc

        # Load current rules & source lookup so we can prune irrelevant conditional branches
        rules_by_sv: dict[str, list[EligibilityRuleDoc]] = {}
        for item in self._repo.query("eligibility_rules", context):
            try:
                rdoc = EligibilityRuleDoc.model_validate(item)
            except Exception:
                continue
            if not rdoc.is_synthetic:
                rules_by_sv.setdefault(rdoc.scheme_version_id, []).append(rdoc)

        approved_sources: dict[str, SchemeSourceReference] = {}
        for item in self._repo.query("source_versions", context):
            try:
                sdoc = SourceVersionDoc.model_validate(item)
            except Exception:
                continue
            if not sdoc.is_synthetic and sdoc.approval_state == "APPROVED":
                approved_sources[sdoc.id] = SchemeSourceReference(
                    source_version_id=sdoc.id,
                    source_url=sdoc.url,
                    publisher=sdoc.publisher,
                    retrieved_at=sdoc.retrieved_at,
                )

        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

        # Count how many active UNKNOWN assessments each unresolved canonical fact_key can help resolve
        field_to_schemes: dict[str, set[str]] = {}
        conditional_flags: dict[str, bool] = {}
        for assessment in evaluation.assessments:
            if assessment.overall_status != "UNKNOWN":
                continue
            for rule_doc in rules_by_sv.get(assessment.scheme_version_id, []):
                needed_map = _extract_active_unknown_keys(
                    rule_doc.expression,
                    snapshot,
                    approved_sources,
                )
                for fkey, is_cond in needed_map.items():
                    canonical_key = resolve_canonical_primary_key(fkey)
                    target_key = canonical_key if canonical_key in fields_by_key else fkey
                    field_to_schemes.setdefault(target_key, set()).add(assessment.scheme_id)
                    if target_key not in conditional_flags:
                        conditional_flags[target_key] = is_cond
                    else:
                        conditional_flags[target_key] = conditional_flags[target_key] and is_cond

        skipped_set = set(session_doc.skipped_fact_keys)
        # Treat alias skip symmetrically so skipping state_of_residence also skips residency_state
        for primary_key, aliases in PRIMARY_TO_CANONICAL_ALIASES.items():
            if any(a in skipped_set for a in aliases):
                skipped_set.update(aliases)
                skipped_set.add(primary_key)

        contradictory_set = set(evaluation.contradictory_fact_keys)

        prioritized: list[PrioritizedQuestionItem] = []
        total_active_non_contradictory = 0

        for fkey, scheme_id_set in field_to_schemes.items():
            fdoc = fields_by_key.get(fkey)
            if fdoc is None:
                continue
            total_active_non_contradictory += 1
            is_contradictory = fkey in contradictory_set
            is_skipped = (fkey in skipped_set) and not is_contradictory
            if is_skipped:
                continue

            category, ui_control, merged_prompts, merged_help, merged_options = enrich_question_metadata(
                fdoc, active_locale
            )
            prioritized.append(
                PrioritizedQuestionItem(
                    fact_key=fdoc.fact_key,
                    value_type=fdoc.value_type,
                    input_kind=_resolve_input_kind(fdoc),
                    category=category,
                    ui_control=ui_control,
                    units=fdoc.units,
                    sensitivity=fdoc.sensitivity,
                    prompt=merged_prompts.get(active_locale) or merged_prompts["en-IN"],
                    help_text=(
                        merged_help.get(active_locale)
                        or merged_help.get("en-IN")
                        or None
                    ),
                    prompts=merged_prompts,
                    help_texts=merged_help,
                    options=merged_options,
                    min_value=fdoc.min_value,
                    max_value=fdoc.max_value,
                    schemes_resolved_count=len(scheme_id_set),
                    scheme_ids=sorted(scheme_id_set),
                    is_contradictory=is_contradictory,
                    is_skipped=False,
                    is_conditional_followup=conditional_flags.get(fkey, False),
                    source_version_ids=fdoc.source_version_ids,
                )
            )

        # Prioritize contradictions first, then primary shared coverage count descending
        prioritized.sort(
            key=lambda q: (
                0 if q.is_contradictory else 1,
                -q.schemes_resolved_count,
                _SENSITIVITY_ORDER.get(q.sensitivity, 1),
                1 if q.is_conditional_followup else 0,
                q.fact_key,
            )
        )

        # Build confirmed answered facts list (only real persisted FactDocs, avoiding alias duplicates)
        answered_items: list[AnsweredFactItem] = []
        for fkey in sorted(snapshot.confirmed_by_key):
            fobj = snapshot.confirmed_by_key[fkey]
            if fobj.fact_key != fkey:
                continue
            fdoc = fields_by_key.get(fkey)
            entry = get_question_bank_entry(fkey)
            if fdoc:
                category, _, merged_prompts, _, merged_options = enrich_question_metadata(
                    fdoc, active_locale
                )
                prompt_text: str | None = merged_prompts.get(active_locale) or merged_prompts.get("en-IN")
                opts = merged_options
            else:
                category = entry.category if entry else "personal"
                prompt_text = (
                    (entry.prompts.get(active_locale) or entry.prompts.get("en-IN"))
                    if entry
                    else None
                )
                opts = []
            answered_items.append(
                AnsweredFactItem(
                    fact_id=fobj.id,
                    fact_key=fobj.fact_key,
                    value=fobj.value,
                    value_type=fobj.value_type,
                    units=fobj.units,
                    provenance=fobj.provenance,
                    confirmed=True,
                    confirmed_at=fobj.confirmed_at,
                    updated_at=fobj.updated_at,
                    prompt=prompt_text,
                    category=category,
                    input_kind=_resolve_input_kind(fdoc) if fdoc else "text",
                    options=opts,
                    min_value=fdoc.min_value if fdoc else None,
                    max_value=fdoc.max_value if fdoc else None,
                )
            )

        eligible_count = sum(1 for a in evaluation.assessments if a.overall_status == "PASS")
        potential_count = sum(1 for a in evaluation.assessments if a.overall_status == "UNKNOWN")
        unmet_count = sum(1 for a in evaluation.assessments if a.overall_status == "FAIL")

        return QuestionnaireStateResponse(
            session_id=session_doc.id,
            locale=active_locale,
            questions=prioritized,
            answered_facts=answered_items,
            skipped_fact_keys=list(session_doc.skipped_fact_keys),
            total_active_questions=max(total_active_non_contradictory, len(prioritized)),
            remaining_questions=len(prioritized),
            assessment_complete=len(prioritized) == 0,
            can_proceed_to_schemes=len(evaluation.assessments) > 0,
            summary_counts=EligibilitySummaryCounts(
                eligible=eligible_count,
                potentially_eligible=potential_count,
                unmet=unmet_count,
                skipped_gate=len(evaluation.skipped_candidates),
            ),
            evaluation=evaluation,
            disclaimer=_QUESTIONNAIRE_DISCLAIMER,
        )

    def submit_answer(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        payload: SubmitAnswerRequest,
        today: date | None = None,
    ) -> QuestionnaireStateResponse:
        """Persist explicit confirmed answer or skip marker, invalidate evaluations, and recompute."""
        now = datetime.now(timezone.utc)

        field_raw = self._repo.get("fields", payload.fact_key, context)
        if field_raw is None:
            raise DocumentNotFoundError(f"Question field '{payload.fact_key}' was not found.")
        field_doc = QuestionFieldDoc.model_validate(field_raw)
        if field_doc.is_synthetic:
            raise DocumentNotFoundError(f"Question field '{payload.fact_key}' is synthetic and blocked.")

        existing_session_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        matching_fact_ids = [
            item["id"] for item in existing_session_facts if item.get("fact_key") == payload.fact_key
        ]

        updated_session = session_doc
        skipped_keys = list(session_doc.skipped_fact_keys)

        if payload.action == "skip":
            # Clear any conflicting/stale FactDocs for this key so rule stays cleanly UNKNOWN
            for fid in matching_fact_ids:
                self._repo.delete("facts", fid, context)
            if payload.fact_key not in skipped_keys:
                skipped_keys.append(payload.fact_key)
                updated_raw = self._repo.update(
                    "sessions",
                    session_doc.id,
                    {"skipped_fact_keys": skipped_keys, "updated_at": now.isoformat()},
                    context,
                )
                updated_session = SessionDoc.model_validate(updated_raw)
            self._evaluator.invalidate_session_evaluations(
                session_doc.id, context, reason="facts_changed"
            )
            return self.get_questionnaire_state(
                session_doc=updated_session,
                context=context,
                locale=payload.locale or updated_session.locale,
                today=today,
            )

        # payload.action == "confirm"
        assert payload.value is not None
        validated_value = _coerce_and_validate_answer(field_doc, payload.value)

        canonical_id = f"fact_{session_doc.id}__{payload.fact_key}"
        for fid in matching_fact_ids:
            if fid != canonical_id:
                self._repo.delete("facts", fid, context)

        fact_model = FactDoc(
            id=canonical_id,
            session_id=session_doc.id,
            owner_id=session_doc.owner_id,
            fact_key=payload.fact_key,
            value=validated_value,
            value_type=field_doc.value_type,
            units=field_doc.units,
            provenance=payload.provenance,
            confirmed=True,
            confirmed_at=now,
            updated_at=now,
        )

        if canonical_id in matching_fact_ids or self._repo.get("facts", canonical_id, context) is not None:
            self._repo.update(
                "facts",
                canonical_id,
                {
                    "value": fact_model.value,
                    "value_type": fact_model.value_type,
                    "units": fact_model.units,
                    "provenance": fact_model.provenance,
                    "confirmed": True,
                    "confirmed_at": now.isoformat(),
                    "updated_at": now.isoformat(),
                },
                context,
            )
        else:
            self._store.create_scoped_record("facts", fact_model, context)

        if payload.fact_key in skipped_keys:
            skipped_keys = [k for k in skipped_keys if k != payload.fact_key]
            updated_raw = self._repo.update(
                "sessions",
                session_doc.id,
                {"skipped_fact_keys": skipped_keys, "updated_at": now.isoformat()},
                context,
            )
            updated_session = SessionDoc.model_validate(updated_raw)

        self._evaluator.invalidate_session_evaluations(
            session_doc.id, context, reason="facts_changed"
        )

        return self.get_questionnaire_state(
            session_doc=updated_session,
            context=context,
            locale=payload.locale or updated_session.locale,
            today=today,
        )
