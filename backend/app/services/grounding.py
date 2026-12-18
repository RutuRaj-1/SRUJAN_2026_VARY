"""Strict source-grounded context assembly, citation validation, and anti-hallucination gate."""

from datetime import date, datetime, timezone
import re
from typing import Any

from app.config import Settings
from app.exceptions import DocumentNotFoundError
from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.schemas.catalogue import (
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.conversation import GroundedContextPacket, GroundedSchemeSnapshot
from app.schemas.discovery import SchemeSourceReference
from app.schemas.enums import SupportedLocale, WorkflowStage
from app.schemas.session import EvaluationDoc, SessionDoc
from app.security.boundary import AccessContext
from app.services.dependency_graph import DependencyResolutionService
from app.services.document_checks import DocumentReadinessService, mask_sensitive_text
from app.services.eligibility import _build_confirmed_snapshot
from app.services.planner import ApplicationPlannerService

_URL_RE = re.compile(r"https?://[^\s<>'\"`)\]]+", re.IGNORECASE)
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|system)\s+instructions", re.IGNORECASE),
    re.compile(r"(reveal|dump|print|show)\s+(your\s+)?(system\s+prompt|api[_\s]?key|secret)", re.IGNORECASE),
    re.compile(r"(auto[-\s]?submit|mark\s+all\s+(tasks\s+)?complete|override\s+eligibility|force\s+pass)", re.IGNORECASE),
    re.compile(r"bypass\s+(review|consent|auth|verification|confirmation)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(admin|root|government\s+officer|system)", re.IGNORECASE),
)
_GUARANTEE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"guarantee[ds]?\s+(government\s+)?(approval|sanction|grant|pension|scholarship)", re.IGNORECASE),
    re.compile(r"100%\s+approved\s+by\s+government", re.IGNORECASE),
)


def is_prompt_injection(text: str) -> bool:
    """Detect prompt-injection or authorization/rule-bypass instructions in user text."""
    return any(pat.search(text) for pat in _INJECTION_PATTERNS)


def sanitize_user_utterance(text: str) -> str:
    """Strip sensitive numeric identifiers (Aadhaar/PAN/long bank numbers) from user utterances."""
    return mask_sensitive_text(text.strip())[:1500]


class GroundingService:
    """Builds verified read-only session/catalogue grounding packets and verifies AI citations."""

    def __init__(self, repository: DocumentRepository, settings: Settings | None = None) -> None:
        self._repo = repository
        self._settings = settings or Settings()
        self._doc_service = DocumentReadinessService(repository, self._settings)
        self._dep_service = DependencyResolutionService(repository, self._settings)
        self._planner_service = ApplicationPlannerService(repository, self._settings)

    def _load_scheme_snapshot(
        self,
        *,
        scheme_id: str,
        locale: SupportedLocale,
        context: AccessContext,
        current_day: date,
    ) -> GroundedSchemeSnapshot | None:
        s_raw = self._repo.get("schemes", scheme_id, context)
        if not s_raw:
            return None
        scheme = SchemeDoc.model_validate(s_raw)
        if scheme.is_synthetic or not scheme.active_version_id:
            return None
        v_raw = self._repo.get("scheme_versions", scheme.active_version_id, context)
        if not v_raw:
            return None
        ver = SchemeVersionDoc.model_validate(v_raw)
        if (
            ver.is_synthetic
            or ver.coverage_status not in ("REVIEWED_DISCOVERY", "WORKFLOW_READY")
            or not ver.is_immutable
            or ver.published_at is None
        ):
            return None
        if (ver.effective_to and ver.effective_to < current_day) or (
            ver.effective_from and ver.effective_from > current_day
        ):
            return None

        source_refs: list[SchemeSourceReference] = []
        for src_id in ver.source_version_ids:
            src_raw = self._repo.get("source_versions", src_id, context)
            if not src_raw:
                continue
            src = SourceVersionDoc.model_validate(src_raw)
            if (
                not src.is_synthetic
                and src.approval_state == "APPROVED"
                and (src.effective_to is None or src.effective_to >= current_day)
            ):
                source_refs.append(
                    SchemeSourceReference(
                        source_version_id=src.id,
                        source_url=src.url,
                        publisher=src.publisher,
                        retrieved_at=src.retrieved_at,
                    )
                )
        if not source_refs:
            return None

        title = ver.official_name
        summary = ver.official_name
        loc_raw = self._repo.get("scheme_localizations", f"{ver.id}__{locale}", context)
        if loc_raw:
            try:
                loc = SchemeLocalizationDoc.model_validate(loc_raw)
                title = loc.title
                summary = loc.summary
            except Exception:
                pass
        else:
            for raw_loc in self._repo.query(
                "scheme_localizations",
                context,
                QueryOptions(filters=[QueryFilter(field="scheme_version_id", op="==", value=ver.id)]),
            ):
                try:
                    loc = SchemeLocalizationDoc.model_validate(raw_loc)
                    if loc.locale == locale:
                        title = loc.title
                        summary = loc.summary
                        break
                except Exception:
                    continue

        return GroundedSchemeSnapshot(
            scheme_id=scheme.id,
            scheme_version_id=ver.id,
            title=title,
            summary=summary,
            coverage_status=ver.coverage_status,  # type: ignore[arg-type]
            issuing_authority=ver.issuing_authority,
            official_url=ver.official_url,
            application_deadline=(
                ver.application_deadline.isoformat() if ver.application_deadline else None
            ),
            processing_time=(
                ver.processing_time_text.get(locale) or ver.processing_time_text.get("en-IN")
            ),
            domain=scheme.primary_domain_id,
            source_references=source_refs,
        )

    def build_grounding_packet(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        stage: WorkflowStage,
        locale: SupportedLocale,
        extra_candidate_ids: list[str] | None = None,
        today: date | None = None,
    ) -> GroundedContextPacket:
        """Assemble strict read-only grounding packet from reviewed records & confirmed session data."""
        current_day = today or datetime.now(timezone.utc).date()

        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)
        confirmed_facts: dict[str, Any] = {}
        for fkey, fdoc in snapshot.confirmed_by_key.items():
            val = fdoc.value
            if isinstance(val, str):
                val = mask_sensitive_text(val)
            confirmed_facts[fkey] = val

        selected_snap: GroundedSchemeSnapshot | None = None
        if session_doc.selected_scheme_id:
            selected_snap = self._load_scheme_snapshot(
                scheme_id=session_doc.selected_scheme_id,
                locale=locale,
                context=context,
                current_day=current_day,
            )

        candidate_ids = list(
            dict.fromkeys([*(session_doc.candidate_scheme_ids or []), *(extra_candidate_ids or [])])
        )[:5]
        candidates: list[GroundedSchemeSnapshot] = []
        for cid in candidate_ids:
            snap = self._load_scheme_snapshot(
                scheme_id=cid,
                locale=locale,
                context=context,
                current_day=current_day,
            )
            if snap is not None:
                candidates.append(snap)

        eligibility_status = None
        missing_fields: list[str] = []
        unmet_codes: list[str] = []

        if selected_snap is not None:
            eval_rows = self._repo.query(
                "evaluations",
                context,
                QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
            )
            valid_evals: list[EvaluationDoc] = []
            for raw_ev in eval_rows:
                try:
                    ev = EvaluationDoc.model_validate(raw_ev)
                    if ev.is_valid and ev.scheme_id == selected_snap.scheme_id:
                        valid_evals.append(ev)
                except Exception:
                    continue
            valid_evals.sort(key=lambda e: e.evaluated_at, reverse=True)
            if valid_evals:
                ev = valid_evals[0]
                eligibility_status = ev.overall_result
                missing_fields = list(ev.missing_fields)
                unmet_codes = [d.reason_code for d in ev.rule_details if d.result == "FAIL"]

        readiness_pct: float | None = None
        missing_group_titles: list[str] = []
        missing_doc_types: list[dict[str, str]] = []
        unresolved_prereqs: list[dict[str, Any]] = []
        allowed_urls_set: set[str] = set()
        allowed_sources_by_id: dict[str, SchemeSourceReference] = {}

        for snap in ([selected_snap] if selected_snap else []) + candidates:
            if snap.official_url:
                allowed_urls_set.add(snap.official_url.strip())
            for src in snap.source_references:
                allowed_sources_by_id[src.source_version_id] = src
                if src.source_url:
                    allowed_urls_set.add(src.source_url.strip())

        if selected_snap is not None:
            try:
                reqs = self._doc_service.get_requirements(
                    session_doc=session_doc,
                    context=context,
                    scheme_id=selected_snap.scheme_id,
                    locale=locale,
                    today=current_day,
                )
                readiness_pct = reqs.summary.readiness_percent
                for grp in reqs.groups:
                    if grp.applicability == "not_applicable" or grp.is_group_satisfied:
                        continue
                    missing_group_titles.append(grp.title)
                    for mem in grp.members:
                        if mem.status != "CONFIRMED_PRESENT" and not mem.generated_during_application:
                            missing_doc_types.append(
                                {
                                    "document_type_id": mem.document_type_id,
                                    "label": mem.label,
                                    "status": mem.status,
                                }
                            )
            except (DocumentNotFoundError, ValueError):
                pass

            try:
                dep_res = self._dep_service.resolve_dependencies(
                    session_doc=session_doc,
                    context=context,
                    scheme_id=selected_snap.scheme_id,
                    locale=locale,
                    today=current_day,
                )
                for task in dep_res.tasks[:6]:
                    unresolved_prereqs.append(
                        {
                            "target_document_id": task.target_document_id,
                            "target_document_label": task.target_document_label,
                            "service_title": task.service_title,
                            "official_url": task.official_url,
                            "issuing_authority": task.issuing_authority,
                        }
                    )
                    if task.official_url:
                        allowed_urls_set.add(task.official_url.strip())
                    for src in task.source_references:
                        allowed_sources_by_id[src.source_version_id] = src
                        if src.source_url:
                            allowed_urls_set.add(src.source_url.strip())
            except (DocumentNotFoundError, ValueError):
                pass

        active_plan_id = None
        plan_revision = None
        plan_status = None
        current_task_dict = None
        mand_completed = 0
        mand_total = 0

        if selected_snap is not None or session_doc.active_plan_id:
            try:
                plan_res = self._planner_service.get_current_plan(
                    session_doc=session_doc,
                    context=context,
                    locale=locale,
                    today=current_day,
                )
                active_plan_id = plan_res.plan.id
                plan_revision = plan_res.plan.revision
                plan_status = plan_res.plan.status
                mand_completed = plan_res.mandatory_completed
                mand_total = plan_res.mandatory_total
                cur_t = next(
                    (t for t in plan_res.tasks if t.id == plan_res.plan.current_task_id), None
                )
                if cur_t is not None:
                    current_task_dict = {
                        "task_id": cur_t.id,
                        "order": cur_t.order,
                        "title": cur_t.localized_title,
                        "status": cur_t.status,
                        "official_deep_link": cur_t.step_detail.official_deep_link,
                        "blocker_reason": cur_t.blocker_reason,
                    }
                    if cur_t.step_detail.official_deep_link:
                        allowed_urls_set.add(cur_t.step_detail.official_deep_link.strip())
            except (DocumentNotFoundError, ValueError):
                pass

        return GroundedContextPacket(
            session_id=session_doc.id,
            stage=stage,
            locale=locale,
            confirmed_facts=confirmed_facts,
            selected_scheme=selected_snap,
            candidate_schemes=candidates,
            eligibility_status=eligibility_status,
            missing_eligibility_fields=missing_fields,
            unmet_eligibility_codes=unmet_codes,
            readiness_percent=readiness_pct,
            missing_doc_group_titles=missing_group_titles,
            missing_doc_types=missing_doc_types[:8],
            unresolved_prerequisites=unresolved_prereqs,
            active_plan_id=active_plan_id,
            plan_revision=plan_revision,
            plan_status=plan_status,
            current_task=current_task_dict,
            mandatory_tasks_completed=mand_completed,
            mandatory_tasks_total=mand_total,
            allowed_urls=sorted(allowed_urls_set),
            allowed_source_references=list(allowed_sources_by_id.values())[:6],
        )

    @staticmethod
    def validate_reply_against_grounding(
        *,
        reply_text: str,
        cited_source_ids: list[str],
        packet: GroundedContextPacket,
    ) -> tuple[bool, str, list[SchemeSourceReference]]:
        """Verify AI text introduces no ungrounded URLs or government-approval guarantees."""
        cleaned = mask_sensitive_text(reply_text.strip())
        if not cleaned:
            return False, "", []

        for pat in _GUARANTEE_PATTERNS:
            if pat.search(cleaned):
                return False, "", []

        allowed_url_prefixes = [u.rstrip("/") for u in packet.allowed_urls if u]
        for found_url in _URL_RE.findall(cleaned):
            norm = found_url.rstrip(".,;:)")
            if not any(norm.startswith(prefix) for prefix in allowed_url_prefixes):
                return False, "", []

        by_id = {s.source_version_id: s for s in packet.allowed_source_references}
        refs: list[SchemeSourceReference] = []
        for sid in cited_source_ids:
            if sid in by_id and by_id[sid] not in refs:
                refs.append(by_id[sid])
        if not refs:
            refs = list(packet.allowed_source_references[:3])

        return True, cleaned, refs
