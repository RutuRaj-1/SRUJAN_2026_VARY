"""Deterministic tri-state eligibility evaluator, freshness gates, and Firestore persistence."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import hashlib
import json
import math
import secrets
from typing import Any

from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.repositories.validated_store import ValidatedFirestoreStore
from app.schemas.catalogue import SchemeDoc, SchemeVersionDoc, SourceVersionDoc
from app.schemas.discovery import SchemeSourceReference
from app.schemas.eligibility import (
    ConditionEvaluationDetail,
    EligibilityEvaluateResponse,
    MissingFactDetail,
    SchemeEligibilityAssessment,
    SkippedCandidateReason,
)
from app.schemas.enums import TriStateResult
from app.schemas.rules import ComparisonRuleNode, EligibilityRuleDoc, LogicalRuleNode, RuleExpression
from app.schemas.session import EvaluationDoc, FactDoc, RuleEvaluationDetail, SessionDoc
from app.security.boundary import AccessContext

_PRELIMINARY_DISCLAIMER = (
    "Preliminary rule screening based strictly on explicitly confirmed facts and reviewed rules. "
    "Document readiness is evaluated separately and never guaranteed as official government approval."
)
_DOCUMENT_SEPARATE_NOTE = (
    "Eligibility rule evaluation is independent of document readiness checks (evaluated in Stage 5)."
)


@dataclass
class _NodeOutcome:
    """Internal tri-state outcome with condition attribution and missing-field provenance."""

    result: TriStateResult
    satisfied: list[ConditionEvaluationDetail] = field(default_factory=list)
    failed: list[ConditionEvaluationDetail] = field(default_factory=list)
    missing: list[MissingFactDetail] = field(default_factory=list)
    fact_ids_used: set[str] = field(default_factory=set)
    contradictory_fields: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class _ConfirmedFactSnapshot:
    """Validated map of confirmed facts plus explicit contradiction & unconfirmed tracking."""

    confirmed_by_key: dict[str, FactDoc]
    contradictory_keys: set[str]
    unconfirmed_keys: set[str]
    facts_fingerprint: str


def _same_scalar(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is bool and type(b) is bool and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isnan(float(a)) or math.isnan(float(b)):
            return False
        return float(a) == float(b)
    if isinstance(a, str) and isinstance(b, str):
        return a.strip() == b.strip()
    return False


def _coerce_ordered_value(val: Any) -> tuple[str, float | int] | None:
    """Coerce numeric (non-bool) values or strict ISO YYYY-MM-DD dates for range/order checks."""
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return None
        return ("num", fval)
    if isinstance(val, str):
        text = val.strip()
        if len(text) == 10:
            try:
                return ("date", date.fromisoformat(text).toordinal())
            except ValueError:
                return None
    return None


def _invert_condition(item: ConditionEvaluationDetail, target_result: TriStateResult) -> ConditionEvaluationDetail:
    return item.model_copy(update={"result": target_result})


def _build_confirmed_snapshot(raw_facts: list[dict[str, Any]]) -> _ConfirmedFactSnapshot:
    """Partition session facts into strictly confirmed non-contradictory values."""
    valid_facts: list[FactDoc] = []
    for raw in raw_facts:
        try:
            valid_facts.append(FactDoc.model_validate(raw))
        except Exception:
            continue

    unconfirmed_keys: set[str] = {f.fact_key for f in valid_facts if not f.confirmed}
    confirmed_grouped: dict[str, list[FactDoc]] = {}
    for fact in valid_facts:
        if fact.confirmed:
            confirmed_grouped.setdefault(fact.fact_key, []).append(fact)

    confirmed_by_key: dict[str, FactDoc] = {}
    contradictory_keys: set[str] = set()
    fingerprint_items: list[dict[str, Any]] = []

    for key in sorted(confirmed_grouped):
        group = sorted(
            confirmed_grouped[key],
            key=lambda f: (f.updated_at.isoformat(), f.id),
            reverse=True,
        )
        distinct_values: list[Any] = []
        for item in group:
            if not any(_same_scalar(item.value, prev) for prev in distinct_values):
                distinct_values.append(item.value)

        if len(distinct_values) > 1:
            contradictory_keys.add(key)
        else:
            confirmed_by_key[key] = group[0]

        for item in group:
            fingerprint_items.append(
                {
                    "id": item.id,
                    "fact_key": item.fact_key,
                    "value": item.value,
                    "value_type": item.value_type,
                    "updated_at": item.updated_at.isoformat(),
                }
            )

    fingerprint_raw = json.dumps(fingerprint_items, sort_keys=True, separators=(",", ":"))
    facts_fingerprint = hashlib.sha256(fingerprint_raw.encode("utf-8")).hexdigest()

    # Reuse semantically identical canonical facts (e.g. state_of_residence <-> residency_state)
    # without duplicating Firestore FactDocs or masking explicit contradictions.
    _ALIAS_PAIRS = (
        ("state_of_residence", "residency_state"),
        ("family_annual_income_inr", "family_income_inr"),
    )
    for key_a, key_b in _ALIAS_PAIRS:
        if key_a in confirmed_by_key and key_b not in confirmed_by_key and key_b not in contradictory_keys:
            confirmed_by_key[key_b] = confirmed_by_key[key_a]
        elif key_b in confirmed_by_key and key_a not in confirmed_by_key and key_a not in contradictory_keys:
            confirmed_by_key[key_a] = confirmed_by_key[key_b]

    return _ConfirmedFactSnapshot(
        confirmed_by_key=confirmed_by_key,
        contradictory_keys=contradictory_keys,
        unconfirmed_keys=unconfirmed_keys,
        facts_fingerprint=facts_fingerprint,
    )


def evaluate_expression(
    expr: RuleExpression,
    snapshot: _ConfirmedFactSnapshot,
    source_lookup: dict[str, SchemeSourceReference],
) -> _NodeOutcome:
    """Evaluate a typed RuleExpression AST deterministically using Kleene K3 tri-state logic."""
    if isinstance(expr, ComparisonRuleNode):
        src_ref = source_lookup.get(expr.source_version_id)
        src_url = src_ref.source_url if src_ref else None
        publisher = src_ref.publisher if src_ref else None

        if expr.field_key in snapshot.contradictory_keys:
            return _NodeOutcome(
                result="UNKNOWN",
                missing=[
                    MissingFactDetail(
                        field_key=expr.field_key,
                        reason_code=f"CONTRADICTORY_INPUT_{expr.reason_code}",
                        source_version_id=expr.source_version_id,
                        contradictory=True,
                    )
                ],
                contradictory_fields={expr.field_key},
            )

        fact = snapshot.confirmed_by_key.get(expr.field_key)
        if fact is None:
            return _NodeOutcome(
                result="UNKNOWN",
                missing=[
                    MissingFactDetail(
                        field_key=expr.field_key,
                        reason_code=expr.reason_code,
                        source_version_id=expr.source_version_id,
                        contradictory=False,
                    )
                ],
            )

        matched: bool | None = _evaluate_comparison(fact.value, expr)
        if matched is None:
            return _NodeOutcome(
                result="UNKNOWN",
                missing=[
                    MissingFactDetail(
                        field_key=expr.field_key,
                        reason_code=expr.reason_code,
                        source_version_id=expr.source_version_id,
                        contradictory=False,
                    )
                ],
                fact_ids_used={fact.id},
            )

        result: TriStateResult = "PASS" if matched else "FAIL"
        detail = ConditionEvaluationDetail(
            rule_id=expr.rule_id,
            field_key=expr.field_key,
            result=result,
            reason_code=expr.reason_code,
            source_version_id=expr.source_version_id,
            source_url=src_url,
            publisher=publisher,
        )
        if result == "PASS":
            return _NodeOutcome(result="PASS", satisfied=[detail], fact_ids_used={fact.id})
        return _NodeOutcome(result="FAIL", failed=[detail], fact_ids_used={fact.id})

    assert isinstance(expr, LogicalRuleNode)

    if expr.op == "NOT":
        child_out = evaluate_expression(expr.children[0], snapshot, source_lookup)
        if child_out.result == "UNKNOWN":
            return child_out
        if child_out.result == "PASS":
            # Exclusion triggered: inner condition matched so outer NOT failed
            flipped_failed = [
                _invert_condition(c, "FAIL")
                for c in (child_out.satisfied or child_out.failed)
            ]
            return _NodeOutcome(
                result="FAIL",
                failed=flipped_failed,
                fact_ids_used=set(child_out.fact_ids_used),
            )
        # child_out.result == "FAIL" -> NOT succeeds cleanly
        flipped_satisfied = [
            _invert_condition(c, "PASS")
            for c in (child_out.failed or child_out.satisfied)
        ]
        return _NodeOutcome(
            result="PASS",
            satisfied=flipped_satisfied,
            fact_ids_used=set(child_out.fact_ids_used),
        )

    child_outcomes = [
        evaluate_expression(child, snapshot, source_lookup) for child in expr.children
    ]

    if expr.op == "AND":
        satisfied: list[ConditionEvaluationDetail] = []
        failed: list[ConditionEvaluationDetail] = []
        missing: list[MissingFactDetail] = []
        facts_used: set[str] = set()
        contradictory: set[str] = set()

        has_fail = False
        has_unknown = False
        for co in child_outcomes:
            facts_used.update(co.fact_ids_used)
            contradictory.update(co.contradictory_fields)
            satisfied.extend(co.satisfied)
            if co.result == "FAIL":
                has_fail = True
                failed.extend(co.failed)
            elif co.result == "UNKNOWN":
                has_unknown = True
                missing.extend(co.missing)

        if has_fail:
            return _NodeOutcome(
                result="FAIL",
                satisfied=satisfied,
                failed=failed,
                missing=missing,
                fact_ids_used=facts_used,
                contradictory_fields=contradictory,
            )
        if has_unknown:
            return _NodeOutcome(
                result="UNKNOWN",
                satisfied=satisfied,
                failed=[],
                missing=missing,
                fact_ids_used=facts_used,
                contradictory_fields=contradictory,
            )
        return _NodeOutcome(
            result="PASS",
            satisfied=satisfied,
            fact_ids_used=facts_used,
            contradictory_fields=contradictory,
        )

    # expr.op == "OR"
    passing_children = [co for co in child_outcomes if co.result == "PASS"]
    if passing_children:
        # Alternative criteria satisfied: take only passing branches so sibling non-selected OR branches
        # never pollute missing_facts or failed_conditions
        satisfied_or: list[ConditionEvaluationDetail] = []
        facts_or: set[str] = set()
        for co in passing_children:
            satisfied_or.extend(co.satisfied)
            facts_or.update(co.fact_ids_used)
        return _NodeOutcome(
            result="PASS",
            satisfied=satisfied_or,
            fact_ids_used=facts_or,
        )

    unknown_children = [co for co in child_outcomes if co.result == "UNKNOWN"]
    if unknown_children:
        missing_or: list[MissingFactDetail] = []
        facts_or_u: set[str] = set()
        contradictory_or: set[str] = set()
        for co in unknown_children:
            missing_or.extend(co.missing)
            facts_or_u.update(co.fact_ids_used)
            contradictory_or.update(co.contradictory_fields)
        return _NodeOutcome(
            result="UNKNOWN",
            missing=missing_or,
            fact_ids_used=facts_or_u,
            contradictory_fields=contradictory_or,
        )

    # All alternatives failed
    failed_or: list[ConditionEvaluationDetail] = []
    facts_or_f: set[str] = set()
    for co in child_outcomes:
        failed_or.extend(co.failed)
        facts_or_f.update(co.fact_ids_used)
    return _NodeOutcome(
        result="FAIL",
        failed=failed_or,
        fact_ids_used=facts_or_f,
    )


def _evaluate_comparison(fact_value: Any, expr: ComparisonRuleNode) -> bool | None:
    """Evaluate a leaf comparison cleanly; returns None (UNKNOWN) on type mismatch."""
    op = expr.op
    target = expr.value

    if op in ("EQ", "NEQ"):
        if isinstance(fact_value, bool) != isinstance(target, bool):
            return None
        if isinstance(fact_value, (int, float)) != isinstance(target, (int, float)):
            if not (isinstance(fact_value, bool) or isinstance(target, bool)):
                return None
        if isinstance(fact_value, str) != isinstance(target, str):
            return None
        eq = _same_scalar(fact_value, target)
        return eq if op == "EQ" else not eq

    if op in ("IN", "NOT_IN"):
        if not isinstance(target, list) or not target:
            return None
        # Ensure fact_value is scalar of compatible primitive kind with at least one list member
        compatible = any(
            (isinstance(fact_value, bool) and isinstance(item, bool))
            or (
                not isinstance(fact_value, bool)
                and not isinstance(item, bool)
                and isinstance(fact_value, (int, float))
                and isinstance(item, (int, float))
            )
            or (isinstance(fact_value, str) and isinstance(item, str))
            for item in target
        )
        if not compatible:
            return None
        present = any(_same_scalar(fact_value, item) for item in target)
        return present if op == "IN" else not present

    lhs = _coerce_ordered_value(fact_value)
    rhs = _coerce_ordered_value(target)
    if lhs is None or rhs is None or lhs[0] != rhs[0]:
        return None

    lval, rval = lhs[1], rhs[1]
    if op == "LT":
        return lval < rval
    if op == "LTE":
        return lval <= rval
    if op == "GT":
        return lval > rval
    if op == "GTE":
        return lval >= rval
    if op == "BETWEEN":
        hi = _coerce_ordered_value(expr.max_value)
        if hi is None or hi[0] != lhs[0]:
            return None
        return rval <= lval <= hi[1]
    return None


def _dedup_conditions(items: list[ConditionEvaluationDetail]) -> list[ConditionEvaluationDetail]:
    seen: set[tuple[str, str, str]] = set()
    out: list[ConditionEvaluationDetail] = []
    for item in items:
        sig = (item.rule_id, item.field_key, item.result)
        if sig not in seen:
            seen.add(sig)
            out.append(item)
    return out


def _dedup_missing(items: list[MissingFactDetail]) -> list[MissingFactDetail]:
    seen: set[tuple[str, bool]] = set()
    out: list[MissingFactDetail] = []
    for item in items:
        sig = (item.field_key, item.contradictory)
        if sig not in seen:
            seen.add(sig)
            out.append(item)
    return out


class EligibilityEvaluationService:
    """Deterministic WORKFLOW_READY eligibility screening backed by Firestore."""

    def __init__(self, repository: DocumentRepository) -> None:
        self._repo = repository
        self._store = ValidatedFirestoreStore(repository)

    def invalidate_session_evaluations(
        self,
        session_id: str,
        context: AccessContext,
        *,
        reason: str = "facts_changed",
        scheme_id_filter: str | None = None,
    ) -> list[str]:
        """Mark previously valid session evaluations as invalidated in Firestore."""
        now = datetime.now(timezone.utc)
        existing_raw = self._repo.query(
            "evaluations",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_id)]),
        )
        invalidated_ids: list[str] = []
        for raw in existing_raw:
            try:
                ev = EvaluationDoc.model_validate(raw)
            except Exception:
                continue
            if not ev.is_valid:
                continue
            if scheme_id_filter is not None and ev.scheme_id != scheme_id_filter:
                continue
            self._repo.update(
                "evaluations",
                ev.id,
                {
                    "is_valid": False,
                    "invalidated_reason": reason,
                    "invalidated_at": now.isoformat(),
                },
                context,
            )
            invalidated_ids.append(ev.id)
        return invalidated_ids

    def evaluate_session(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_ids: list[str] | None = None,
        today: date | None = None,
    ) -> EligibilityEvaluateResponse:
        """Recheck publication/freshness gates, invalidate outdated rows, and evaluate rules."""
        now = datetime.now(timezone.utc)
        current_day = today or now.date()

        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

        # Load verified catalogue snapshots
        approved_sources: dict[str, SourceVersionDoc] = {}
        all_sources: dict[str, SourceVersionDoc] = {}
        for item in self._repo.query("source_versions", context):
            try:
                src = SourceVersionDoc.model_validate(item)
            except Exception:
                continue
            all_sources[src.id] = src
            if not src.is_synthetic and src.approval_state == "APPROVED":
                approved_sources[src.id] = src

        schemes_by_id: dict[str, SchemeDoc] = {}
        for item in self._repo.query("schemes", context):
            try:
                sch = SchemeDoc.model_validate(item)
            except Exception:
                continue
            schemes_by_id[sch.id] = sch

        versions_by_id: dict[str, SchemeVersionDoc] = {}
        for item in self._repo.query("scheme_versions", context):
            try:
                ver = SchemeVersionDoc.model_validate(item)
            except Exception:
                continue
            versions_by_id[ver.id] = ver

        rules_by_sv: dict[str, list[EligibilityRuleDoc]] = {}
        for item in self._repo.query("eligibility_rules", context):
            try:
                rule = EligibilityRuleDoc.model_validate(item)
            except Exception:
                continue
            if not rule.is_synthetic:
                rules_by_sv.setdefault(rule.scheme_version_id, []).append(rule)
        for sv_rules in rules_by_sv.values():
            sv_rules.sort(key=lambda r: r.id)

        # Resolve target candidate scheme IDs
        target_scheme_ids: list[str]
        if scheme_ids is not None:
            target_scheme_ids = scheme_ids
        elif session_doc.candidate_scheme_ids:
            target_scheme_ids = list(session_doc.candidate_scheme_ids)
        elif session_doc.selected_scheme_id:
            target_scheme_ids = [session_doc.selected_scheme_id]
        else:
            target_scheme_ids = []

        # Invalidate outdated evaluations cleanly BEFORE re-evaluation
        existing_evals_raw = self._repo.query(
            "evaluations",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        invalidated_ids: list[str] = []
        for raw_ev in existing_evals_raw:
            try:
                ev = EvaluationDoc.model_validate(raw_ev)
            except Exception:
                continue
            if not ev.is_valid:
                continue

            parent_scheme = schemes_by_id.get(ev.scheme_id)
            active_ver = (
                versions_by_id.get(parent_scheme.active_version_id)
                if parent_scheme and parent_scheme.active_version_id
                else None
            )

            reason: str | None = None
            if ev.facts_fingerprint != snapshot.facts_fingerprint:
                reason = "facts_changed"
            elif parent_scheme is None or parent_scheme.active_version_id != ev.scheme_version_id:
                reason = "scheme_version_changed"
            elif active_ver is None or active_ver.coverage_status != "WORKFLOW_READY" or (
                active_ver.effective_to is not None and active_ver.effective_to < current_day
            ):
                reason = "scheme_stale_or_unpublished"
            elif ev.scheme_id in target_scheme_ids:
                reason = "re_evaluated"

            if reason is not None:
                self._repo.update(
                    "evaluations",
                    ev.id,
                    {
                        "is_valid": False,
                        "invalidated_reason": reason,
                        "invalidated_at": now.isoformat(),
                    },
                    context,
                )
                invalidated_ids.append(ev.id)

        assessments: list[SchemeEligibilityAssessment] = []
        skipped: list[SkippedCandidateReason] = []

        for sid in target_scheme_ids:
            scheme = schemes_by_id.get(sid)
            if scheme is None:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        reason="not_found",
                        detail=f"Scheme '{sid}' was not found in catalogue.",
                    )
                )
                continue
            if scheme.is_synthetic:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        reason="synthetic_blocked",
                        detail="Synthetic fixtures cannot enter citizen eligibility evaluation.",
                    )
                )
                continue
            if not scheme.active_version_id or scheme.active_version_id not in versions_by_id:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        reason="stale_or_unpublished",
                        detail="Scheme has no active published version.",
                    )
                )
                continue

            ver = versions_by_id[scheme.active_version_id]
            if ver.is_synthetic:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="synthetic_blocked",
                        detail="Synthetic scheme versions are blocked from citizen screening.",
                    )
                )
                continue
            if ver.coverage_status in ("DRAFT", "STALE", "ARCHIVED") or not ver.is_immutable or ver.published_at is None:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="stale_or_unpublished",
                        detail=f"Scheme version '{ver.id}' has status '{ver.coverage_status}' and cannot be evaluated.",
                    )
                )
                continue
            if ver.coverage_status != "WORKFLOW_READY" or ver.coverage_level != "complete":
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="not_workflow_ready",
                        detail=f"Scheme version '{ver.id}' is '{ver.coverage_status}' rather than WORKFLOW_READY.",
                    )
                )
                continue
            if (ver.effective_to is not None and ver.effective_to < current_day) or (
                ver.effective_from is not None and ver.effective_from > current_day
            ):
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="expired",
                        detail=f"Scheme version '{ver.id}' is outside its verified effective date window.",
                    )
                )
                continue

            # Source provenance & freshness gate
            source_lookup: dict[str, SchemeSourceReference] = {}
            source_refs: list[SchemeSourceReference] = []
            source_valid = True
            for src_id in ver.source_version_ids:
                src_doc = approved_sources.get(src_id)
                if src_doc is None or (src_doc.effective_to is not None and src_doc.effective_to < current_day):
                    source_valid = False
                    break
                ref = SchemeSourceReference(
                    source_version_id=src_doc.id,
                    source_url=src_doc.url,
                    publisher=src_doc.publisher,
                    retrieved_at=src_doc.retrieved_at,
                )
                source_lookup[src_doc.id] = ref
                source_refs.append(ref)

            if not source_valid or not source_refs:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="unapproved_source",
                        detail="Linked official source is missing, unapproved, or expired.",
                    )
                )
                continue

            ver_rules = rules_by_sv.get(ver.id, [])
            if not ver_rules:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="no_complete_rules",
                        detail=f"Scheme version '{ver.id}' has no active typed eligibility rules.",
                    )
                )
                continue

            # Verify every rule's referenced sources are approved & non-expired too
            rule_sources_ok = True
            for rule in ver_rules:
                if rule.source_version_id not in approved_sources:
                    rule_sources_ok = False
                    break
                src_obj = approved_sources[rule.source_version_id]
                if src_obj.effective_to is not None and src_obj.effective_to < current_day:
                    rule_sources_ok = False
                    break
                source_lookup.setdefault(
                    src_obj.id,
                    SchemeSourceReference(
                        source_version_id=src_obj.id,
                        source_url=src_obj.url,
                        publisher=src_obj.publisher,
                        retrieved_at=src_obj.retrieved_at,
                    ),
                )
            if not rule_sources_ok:
                skipped.append(
                    SkippedCandidateReason(
                        scheme_id=sid,
                        scheme_version_id=ver.id,
                        reason="unapproved_source",
                        detail="Rule-level source reference is unapproved or expired.",
                    )
                )
                continue

            # Evaluate all rule documents for this scheme version (implicit top-level AND)
            all_satisfied: list[ConditionEvaluationDetail] = []
            all_failed: list[ConditionEvaluationDetail] = []
            all_missing: list[MissingFactDetail] = []
            all_facts_used: set[str] = set()
            all_contradictory: set[str] = set()
            rule_details: list[RuleEvaluationDetail] = []
            any_fail = False
            any_unknown = False

            for rule_doc in ver_rules:
                outcome = evaluate_expression(rule_doc.expression, snapshot, source_lookup)
                all_facts_used.update(outcome.fact_ids_used)
                all_contradictory.update(outcome.contradictory_fields)
                all_satisfied.extend(outcome.satisfied)
                if outcome.result == "FAIL":
                    any_fail = True
                    all_failed.extend(outcome.failed)
                elif outcome.result == "UNKNOWN":
                    any_unknown = True
                    all_missing.extend(outcome.missing)

                rule_details.append(
                    RuleEvaluationDetail(
                        rule_id=rule_doc.id,
                        result=outcome.result,
                        reason_code=rule_doc.reason_code,
                        source_version_id=rule_doc.source_version_id,
                        satisfied_fields=sorted({c.field_key for c in outcome.satisfied}),
                        unmet_fields=sorted({c.field_key for c in outcome.failed}),
                        unknown_fields=sorted({m.field_key for m in outcome.missing}),
                    )
                )

            overall_status: TriStateResult = (
                "FAIL" if any_fail else ("UNKNOWN" if any_unknown else "PASS")
            )
            dedup_satisfied = _dedup_conditions(all_satisfied)
            dedup_failed = _dedup_conditions(all_failed)
            dedup_missing = _dedup_missing(all_missing)

            reason_codes = list(
                dict.fromkeys(
                    [c.reason_code for c in dedup_failed]
                    + [m.reason_code for m in dedup_missing]
                    + [c.reason_code for c in dedup_satisfied]
                )
            )
            eval_id = f"eval_{secrets.token_hex(12)}"
            eval_doc = EvaluationDoc(
                id=eval_id,
                session_id=session_doc.id,
                owner_id=session_doc.owner_id,
                scheme_id=scheme.id,
                scheme_version_id=ver.id,
                overall_result=overall_status,
                coverage_level=ver.coverage_level,
                rule_details=rule_details,
                fact_ids_used=sorted(all_facts_used),
                missing_fields=sorted({m.field_key for m in dedup_missing}),
                contradictory_fields=sorted(all_contradictory),
                facts_fingerprint=snapshot.facts_fingerprint,
                is_valid=True,
                evaluated_at=now,
            )
            persisted = self._store.create_scoped_record("evaluations", eval_doc, context)

            assessments.append(
                SchemeEligibilityAssessment(
                    evaluation_id=persisted.id,
                    scheme_id=scheme.id,
                    scheme_version_id=ver.id,
                    revision=ver.revision,
                    official_name=ver.official_name,
                    overall_status=overall_status,
                    coverage_level=ver.coverage_level,
                    satisfied_conditions=dedup_satisfied,
                    failed_conditions=dedup_failed,
                    missing_facts=dedup_missing,
                    contradictory_fields=sorted(all_contradictory),
                    reason_codes=reason_codes,
                    rule_details=rule_details,
                    source_references=source_refs,
                    fact_ids_used=persisted.fact_ids_used,
                    unconfirmed_facts_ignored_count=len(snapshot.unconfirmed_keys),
                    evaluated_at=now,
                    document_readiness_separate_note=_DOCUMENT_SEPARATE_NOTE,
                )
            )

        return EligibilityEvaluateResponse(
            session_id=session_doc.id,
            evaluated_at=now,
            assessments=assessments,
            skipped_candidates=skipped,
            invalidated_evaluation_ids=invalidated_ids,
            facts_fingerprint=snapshot.facts_fingerprint,
            unconfirmed_facts_ignored=sorted(snapshot.unconfirmed_keys),
            contradictory_fact_keys=sorted(snapshot.contradictory_keys),
            disclaimer=_PRELIMINARY_DISCLAIMER,
        )
