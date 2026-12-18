"""Personalized application planner combining eligibility, document readiness, prerequisites, and verified steps."""

from datetime import date, datetime, timezone
import hashlib
import secrets
from typing import Any

from app.config import Settings
from app.exceptions import DocumentNotFoundError, RepositoryAccessError
from app.repositories.base import (
    DocumentRepository,
    QueryFilter,
    QueryOptions,
    TransactionSession,
)
from app.schemas.catalogue import SchemeLocalizationDoc
from app.schemas.dependency_graph import DependencyResolutionResponse, ResolutionTaskItem
from app.schemas.discovery import SchemeSourceReference
from app.schemas.documents import (
    ApplicationStepDoc,
    DocumentGroupDoc,
    DocumentTypeDoc,
    PrerequisiteServiceDoc,
)
from app.schemas.enums import ALL_LOCALES, PlanStatus, SupportedLocale, TaskStatus
from app.schemas.planner import (
    EligibilitySnapshotSummary,
    PlanResponse,
    PlanTaskStepDetail,
    PlanTaskView,
)
from app.schemas.session import EvaluationDoc, PlanDoc, PlanTaskDoc, SessionDoc, StatusEventDoc
from app.security.boundary import AccessContext
from app.services.dependency_graph import DependencyResolutionService
from app.services.document_checks import DocumentReadinessService
from app.services.eligibility import EligibilityEvaluationService, _build_confirmed_snapshot

_PLANNER_DISCLAIMER = (
    "JANSETU AI provides step-by-step preparation guidance using verified scheme records only. "
    "It never automatically submits forms, collects portal OTPs/PINs, monitors external browser tabs, "
    "or marks tasks complete without your explicit confirmation."
)


class PlanRevisionConflictError(Exception):
    """Raised when a task update targets a stale PlanDoc revision."""


def _deterministic_plan_id(session_id: str, scheme_id: str) -> str:
    digest = hashlib.sha256(f"{session_id}:{scheme_id}".encode("utf-8")).hexdigest()[:20]
    return f"plan_{digest}"


def _deterministic_task_id(plan_id: str, kind: str, ref_key: str) -> str:
    digest = hashlib.sha256(f"{plan_id}:{kind}:{ref_key}".encode("utf-8")).hexdigest()[:18]
    return f"pt_{digest}"


def _event_id() -> str:
    return f"evt_{secrets.token_hex(8)}"


def _ensure_all_locales(mapping: dict[SupportedLocale, str], fallback: str) -> dict[SupportedLocale, str]:
    base = fallback.strip() or "Task"
    return {
        loc: (mapping.get(loc) or mapping.get("en-IN") or base).strip()
        for loc in ALL_LOCALES
    }


def _localized_prereq_title_map(
    *,
    item: ResolutionTaskItem,
    service_doc: PrerequisiteServiceDoc | None,
    doc_type: DocumentTypeDoc | None,
) -> dict[SupportedLocale, str]:
    if doc_type is not None:
        doc_labels = doc_type.labels
    else:
        doc_labels = {loc: item.target_document_label for loc in ALL_LOCALES}

    svc_titles = service_doc.title if service_doc is not None else None
    prefixes: dict[SupportedLocale, tuple[str, str, str]] = {
        "mr-IN": ("नूतनीकरण", "दुरुस्ती", "पूर्व-अट"),
        "hi-IN": ("नवीनीकरण", "संशोधन", "पूर्व-आवश्यकता"),
        "en-IN": ("Renew", "Correct", "Obtain"),
        "bn-IN": ("নবায়ন", "সংশোধন", "পূর্ব-শর্ত"),
        "te-IN": ("నవీకరణ", "సవరణ", "ముందస్తు అవసరం"),
        "ta-IN": ("புதுப்பிப்பு", "திருத்தம்", "முன்னிபந்தனை"),
        "gu-IN": ("નવીનીકરણ", "સુધારો", "પૂર્વ-જરૂરિયાત"),
    }
    out: dict[SupportedLocale, str] = {}
    for loc in ALL_LOCALES:
        dl = doc_labels.get(loc) or item.target_document_label
        st = (svc_titles.get(loc) or svc_titles.get("en-IN")) if svc_titles else None
        p_renew, p_corr, p_obt = prefixes[loc]
        prefix = p_renew if item.action_relation == "RENEWED_BY" else (
            p_corr if item.action_relation == "CORRECTED_BY" else p_obt
        )
        out[loc] = f"{prefix}: {dl}" + (f" ({st})" if st else "")
    return out


def _toposort_application_steps(steps: list[ApplicationStepDoc]) -> list[ApplicationStepDoc]:
    """Order scheme ApplicationStepDoc rows deterministically respecting depends_on_step_ids & step_number."""
    by_id = {s.id: s for s in steps}
    remaining = sorted(steps, key=lambda s: (s.step_number, s.id))
    ordered: list[ApplicationStepDoc] = []
    placed: set[str] = set()

    while remaining:
        progressed = False
        for step in list(remaining):
            deps = [d for d in step.depends_on_step_ids if d in by_id]
            if all(d in placed for d in deps):
                ordered.append(step)
                placed.add(step.id)
                remaining.remove(step)
                progressed = True
                break
        if not progressed:
            # Cycle fallback: emit lowest step_number cleanly
            step = remaining.pop(0)
            ordered.append(step)
            placed.add(step.id)
    return ordered


def _localized_step_voice(
    *,
    locale: SupportedLocale,
    order: int,
    title: str,
    description: str | None,
    criteria: str | None,
    blocker_reason: str | None,
) -> str:
    if blocker_reason:
        return {
            "mr-IN": f"काम {order} ({title}) सध्या अवरोधित आहे: {blocker_reason}",
            "hi-IN": f"कार्य {order} ({title}) अभी अवरुद्ध है: {blocker_reason}",
            "en-IN": f"Task {order} ({title}) is currently blocked: {blocker_reason}",
            "bn-IN": f"কাজ {order} ({title}) বর্তমানে অবরুদ্ধ: {blocker_reason}",
            "te-IN": f"పని {order} ({title}) ప్రస్తుతం నిలిపివేయబడింది: {blocker_reason}",
            "ta-IN": f"பணி {order} ({title}) தற்போது தடுக்கப்பட்டுள்ளது: {blocker_reason}",
            "gu-IN": f"કાર્ય {order} ({title}) હાલમાં અવરોધિત છે: {blocker_reason}",
        }[locale]

    step_label = {
        "mr-IN": "पायरी",
        "hi-IN": "चरण",
        "en-IN": "Step",
        "bn-IN": "ধাপ",
        "te-IN": "దశ",
        "ta-IN": "படி",
        "gu-IN": "પગલું",
    }[locale]
    crit_label = {
        "mr-IN": "पूर्णता निकष",
        "hi-IN": "पूर्णता मानदंड",
        "en-IN": "Done when",
        "bn-IN": "সম্পূর্ণতার শর্ত",
        "te-IN": "పూర్తయ్యే ప్రమాణం",
        "ta-IN": "முடிவு அளவுகோல்",
        "gu-IN": "પૂર્ણતા માપદંડ",
    }[locale]
    parts: list[str] = [f"{step_label} {order}: {title}."]
    if description:
        parts.append(description)
    if criteria:
        parts.append(f"{crit_label}: {criteria}.")
    return " ".join(parts)


def _plan_voice_summary(
    *,
    locale: SupportedLocale,
    scheme_title: str,
    mandatory_completed: int,
    mandatory_total: int,
    unresolved_prereqs: int,
    eligibility_status: str | None,
    can_review: bool,
) -> str:
    if eligibility_status == "FAIL":
        return {
            "mr-IN": f"{scheme_title}: सध्याच्या माहितीनुसार अनिवार्य पात्रता अटी पूर्ण होत नाहीत. टप्पा २ मध्ये उत्तरे तपासा.",
            "hi-IN": f"{scheme_title}: वर्तमान जानकारी के अनुसार अनिवार्य पात्रता शर्तें पूरी नहीं हैं। चरण 2 में उत्तर जांचें।",
            "en-IN": f"{scheme_title}: Mandatory eligibility criteria are currently unmet. Review or correct your answers in Stage 2 (/eligibility).",
            "bn-IN": f"{scheme_title}: বর্তমান তথ্যে বাধ্যতামূলক যোগ্যতার শর্ত পূরণ হয়নি। ধাপ ২-এ উত্তর সংশোধন করুন।",
            "te-IN": f"{scheme_title}: ప్రస్తుత సమాచారంతో తప్పనిసరి అర్హత నిబంధనలు సరిపోలడం లేదు. దశ 2లో సవరించండి.",
            "ta-IN": f"{scheme_title}: தற்போதைய விவரங்களின்படி கட்டாயத் தகுதி விதிகள் பொருந்தவில்லை. படி 2-இல் திருத்தவும்.",
            "gu-IN": f"{scheme_title}: હાલની વિગતો મુજબ ફરજિયાત પાત્રતા શરતો પૂર્ણ થતી નથી. તબક્કો 2માં સુધારો.",
        }[locale]

    if unresolved_prereqs > 0:
        return {
            "mr-IN": f"{scheme_title}: अर्ज पूर्ण करण्यापूर्वी {unresolved_prereqs} कागदपत्र/पूर्व-अट कामे बाकी आहेत. टप्पा ५ (/documents) मध्ये ती पूर्ण करा.",
            "hi-IN": f"{scheme_title}: आवेदन से पहले {unresolved_prereqs} दस्तावेज़/पूर्व-आवश्यकता कार्य शेष हैं। चरण 5 (/documents) में इन्हें पूरा करें।",
            "en-IN": f"{scheme_title}: {unresolved_prereqs} prerequisite document task(s) must be resolved in /documents before continuing application submission. ({mandatory_completed}/{mandatory_total} mandatory tasks confirmed.)",
            "bn-IN": f"{scheme_title}: আবেদন করার আগে {unresolved_prereqs}টি নথি/পূর্ব-শর্ত কাজ বাকি আছে। ধাপ ৫ (/documents)-এ সম্পূর্ণ করুন।",
            "te-IN": f"{scheme_title}: దరఖాస్తు చేసే ముందు {unresolved_prereqs} డాక్యుమెంట్ పనులు పూర్తి చేయాలి. దశ 5 (/documents) లో పరిష్కరించండి.",
            "ta-IN": f"{scheme_title}: விண்ணப்பிப்பதற்கு முன் {unresolved_prereqs} ஆவணப் பணிகள் நிலுவையில் உள்ளன. படி 5 (/documents)-இல் முடிக்கவும்.",
            "gu-IN": f"{scheme_title}: અરજી કરતાં પહેલાં {unresolved_prereqs} દસ્તાવેજ/પૂર્વ-જરૂરિયાત કાર્યો બાકી છે. તબક્કો 5 (/documents) માં પૂર્ણ કરો.",
        }[locale]

    if can_review:
        return {
            "mr-IN": f"{scheme_title}: सर्व {mandatory_total} अनिवार्य पूर्वतयारी टप्पे पूर्ण झाले आहेत. तुम्ही अंतिम तपासणी (/review) कडे जाऊ शकता.",
            "hi-IN": f"{scheme_title}: सभी {mandatory_total} अनिवार्य तैयारी चरण पूरे हो गए हैं। आप समीक्षा (/review) के लिए आगे बढ़ सकते हैं।",
            "en-IN": f"{scheme_title}: All {mandatory_total} mandatory preparation tasks are confirmed. You may proceed to Readiness Review (/review).",
            "bn-IN": f"{scheme_title}: সব {mandatory_total}টি বাধ্যতামূলক প্রস্তুতি কাজ নিশ্চিত হয়েছে। আপনি চূড়ান্ত পর্যালোচনায় (/review) যেতে পারেন।",
            "te-IN": f"{scheme_title}: మొత్తం {mandatory_total} తప్పనిసరి పనులు పూర్తయ్యాయి. మీరు తుది సమీక్షకు (/review) వెళ్ళవచ్చు.",
            "ta-IN": f"{scheme_title}: அனைத்து {mandatory_total} கட்டாயப் பணிகளும் முடிந்தன. தயார்நிலை மதிப்பாய்வுக்கு (/review) செல்லலாம்.",
            "gu-IN": f"{scheme_title}: બધા {mandatory_total} ફરજિયાત પૂર્વ-કાર્યો પૂર્ણ થયા છે. તમે તૈયારી સમીક્ષા (/review) પર જઈ શકો છો.",
        }[locale]

    return {
        "mr-IN": f"{scheme_title}: {mandatory_total} पैकी {mandatory_completed} अनिवार्य कामे पूर्ण झाली आहेत.",
        "hi-IN": f"{scheme_title}: {mandatory_total} में से {mandatory_completed} अनिवार्य कार्य पूर्ण हुए हैं।",
        "en-IN": f"{scheme_title}: {mandatory_completed} of {mandatory_total} mandatory preparation tasks confirmed.",
        "bn-IN": f"{scheme_title}: {mandatory_total}টির মধ্যে {mandatory_completed}টি বাধ্যতামূলক কাজ নিশ্চিত হয়েছে।",
        "te-IN": f"{scheme_title}: {mandatory_total} లో {mandatory_completed} తప్పనిసరి పనులు పూర్తయ్యాయి.",
        "ta-IN": f"{scheme_title}: {mandatory_total} இல் {mandatory_completed} கட்டாயப் பணிகள் உறுதிசெய்யப்பட்டன.",
        "gu-IN": f"{scheme_title}: {mandatory_total} માંથી {mandatory_completed} ફરજિયાત કાર્યો પૂર્ણ થયા છે.",
    }[locale]


def _is_dependency_finished(dep_task: PlanTaskDoc) -> bool:
    if dep_task.status == "COMPLETED_BY_USER":
        return True
    if dep_task.status == "SKIPPED":
        return True
    return False


class ApplicationPlannerService:
    """Builds, persists, updates, and dynamically recomputes citizen application roadmaps."""

    def __init__(self, repository: DocumentRepository, settings: Settings | None = None) -> None:
        self._repo = repository
        self._settings = settings or Settings()
        self._doc_service = DocumentReadinessService(repository, self._settings)
        self._dep_service = DependencyResolutionService(repository, self._settings)
        self._elig_service = EligibilityEvaluationService(repository)
        self._idempotency_cache: dict[tuple[str, str, str], str] = {}

    def _get_scheme_title(
        self,
        *,
        scheme_id: str,
        scheme_version_id: str,
        fallback_name: str,
        locale: SupportedLocale,
        context: AccessContext,
    ) -> str:
        loc_raw = self._repo.get("scheme_localizations", f"{scheme_version_id}__{locale}", context)
        if loc_raw is not None:
            try:
                loc_doc = SchemeLocalizationDoc.model_validate(loc_raw)
                return loc_doc.title
            except Exception:
                pass
        for raw in self._repo.query(
            "scheme_localizations",
            context,
            QueryOptions(
                filters=[QueryFilter(field="scheme_version_id", op="==", value=scheme_version_id)]
            ),
        ):
            try:
                loc_doc = SchemeLocalizationDoc.model_validate(raw)
                if loc_doc.locale == locale:
                    return loc_doc.title
            except Exception:
                continue
        return fallback_name

    def _resolve_latest_evaluation(
        self,
        *,
        session_doc: SessionDoc,
        scheme_id: str,
        scheme_version_id: str,
        coverage_status: str,
        context: AccessContext,
        current_day: date,
    ) -> tuple[EvaluationDoc | None, bool]:
        """Return latest valid EvaluationDoc for (session, scheme), evaluating if needed/outdated."""
        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

        eval_rows = self._repo.query(
            "evaluations",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        matching = []
        for raw in eval_rows:
            try:
                ev = EvaluationDoc.model_validate(raw)
            except Exception:
                continue
            if ev.scheme_id == scheme_id:
                matching.append(ev)

        matching.sort(key=lambda e: e.evaluated_at, reverse=True)
        latest_valid = next(
            (
                ev
                for ev in matching
                if ev.is_valid
                and ev.scheme_version_id == scheme_version_id
                and ev.facts_fingerprint == snapshot.facts_fingerprint
            ),
            None,
        )
        if latest_valid is not None:
            return latest_valid, False

        had_previous_stale = bool(matching)
        if coverage_status == "WORKFLOW_READY":
            eval_session = session_doc
            if scheme_id not in session_doc.candidate_scheme_ids:
                eval_session = session_doc.model_copy(
                    update={
                        "candidate_scheme_ids": [*session_doc.candidate_scheme_ids, scheme_id]
                    }
                )
            self._elig_service.evaluate_session(
                session_doc=eval_session,
                context=context,
                today=current_day,
            )
            refreshed_rows = self._repo.query(
                "evaluations",
                context,
                QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
            )
            fresh_matches: list[EvaluationDoc] = []
            for raw in refreshed_rows:
                try:
                    ev = EvaluationDoc.model_validate(raw)
                except Exception:
                    continue
                if ev.scheme_id == scheme_id and ev.is_valid:
                    fresh_matches.append(ev)
            fresh_matches.sort(key=lambda e: e.evaluated_at, reverse=True)
            return (fresh_matches[0] if fresh_matches else None), had_previous_stale

        return None, had_previous_stale

    def _find_existing_plan(
        self,
        *,
        session_doc: SessionDoc,
        scheme_id: str,
        context: AccessContext,
    ) -> tuple[PlanDoc | None, list[PlanTaskDoc]]:
        candidate_id = _deterministic_plan_id(session_doc.id, scheme_id)
        plan_raw = self._repo.get("plans", candidate_id, context)
        if plan_raw is None and session_doc.active_plan_id:
            active_raw = self._repo.get("plans", session_doc.active_plan_id, context)
            if active_raw is not None and active_raw.get("scheme_id") == scheme_id:
                plan_raw = active_raw

        if plan_raw is None:
            return None, []

        plan_doc = PlanDoc.model_validate(plan_raw)
        if plan_doc.session_id != session_doc.id:
            raise RepositoryAccessError("Cross-session plan access is forbidden.")

        task_rows = self._repo.query(
            "plan_tasks",
            context,
            QueryOptions(filters=[QueryFilter(field="plan_id", op="==", value=plan_doc.id)]),
        )
        tasks = [PlanTaskDoc.model_validate(r) for r in task_rows]
        tasks.sort(key=lambda t: (t.order, t.id))
        return plan_doc, tasks

    def _load_plan_context_data(
        self,
        *,
        scheme_version_id: str,
        dep_res: DependencyResolutionResponse,
        context: AccessContext,
    ) -> tuple[
        list[ApplicationStepDoc],
        dict[str, PrerequisiteServiceDoc],
        dict[str, DocumentTypeDoc],
        dict[str, DocumentGroupDoc],
    ]:
        step_rows = self._repo.query(
            "application_steps",
            context,
            QueryOptions(
                filters=[
                    QueryFilter(field="parent_type", op="==", value="scheme_version"),
                    QueryFilter(field="parent_id", op="==", value=scheme_version_id),
                ]
            ),
        )
        steps: list[ApplicationStepDoc] = []
        for raw in step_rows:
            step = ApplicationStepDoc.model_validate(raw)
            if not step.is_synthetic:
                steps.append(step)

        prereq_services: dict[str, PrerequisiteServiceDoc] = {}
        for t in dep_res.tasks:
            if t.service_id and t.service_id not in prereq_services:
                svc_raw = self._repo.get("prerequisite_services", t.service_id, context)
                if svc_raw is not None:
                    svc = PrerequisiteServiceDoc.model_validate(svc_raw)
                    if not svc.is_synthetic:
                        prereq_services[svc.id] = svc

        doc_types: dict[str, DocumentTypeDoc] = {}
        for t in dep_res.tasks:
            for did in [t.target_document_id, *t.prerequisite_document_ids]:
                if did not in doc_types:
                    dt_raw = self._repo.get("document_types", did, context)
                    if dt_raw is not None:
                        dt = DocumentTypeDoc.model_validate(dt_raw)
                        if not dt.is_synthetic:
                            doc_types[dt.id] = dt

        groups: dict[str, DocumentGroupDoc] = {}
        for g_raw in self._repo.query(
            "document_groups",
            context,
            QueryOptions(
                filters=[QueryFilter(field="scheme_version_id", op="==", value=scheme_version_id)]
            ),
        ):
            grp = DocumentGroupDoc.model_validate(g_raw)
            if not grp.is_synthetic:
                groups[grp.id] = grp

        return _toposort_application_steps(steps), prereq_services, doc_types, groups

    @staticmethod
    def _derive_task_statuses_and_plan_meta(
        *,
        tasks: list[PlanTaskDoc],
        mandatory_by_id: dict[str, bool],
        input_type_by_id: dict[str, str | None],
        eligibility_status: str | None,
        unresolved_prereq_ids: set[str],
        locale: SupportedLocale,
        existing_statuses_before: dict[str, PlanTaskDoc],
        version_changed: bool,
    ) -> tuple[list[PlanTaskDoc], list[str], str | None, int]:
        """Compute deterministic PENDING/BLOCKED/COMPLETED status preserving valid confirmations."""
        by_id: dict[str, PlanTaskDoc] = {}
        rebuilt: list[PlanTaskDoc] = []
        preserved_count = 0

        for task in tasks:
            prev = existing_statuses_before.get(task.id)
            deps_satisfied = all(
                d in by_id and _is_dependency_finished(by_id[d])
                for d in task.depends_on_task_ids
            )
            elig_blocked = eligibility_status == "FAIL" and task.task_type == "application_step"

            blocker_reason: str | None = None
            next_status: TaskStatus = "PENDING"
            next_provenance = None
            next_completed_at = None

            if elig_blocked:
                next_status = "BLOCKED"
                blocker_reason = {
                    "mr-IN": "पात्रता अटी अपूर्ण आहेत — टप्पा २ (/eligibility) मध्ये माहिती सुधारा.",
                    "hi-IN": "पात्रता शर्तें अपूर्ण हैं — चरण 2 (/eligibility) में उत्तर जांचें।",
                    "en-IN": "Blocked by unmet eligibility rules — review/correct facts in Stage 2 (/eligibility).",
                    "bn-IN": "যোগ্যতার শর্ত অপূর্ণ — ধাপ ২ (/eligibility)-এ তথ্য সংশোধন করুন।",
                    "te-IN": "అర్హత నిబంధనలు సరిపోలలేదు — దశ 2 (/eligibility) లో సమాచారం సవరించండి.",
                    "ta-IN": "தகுதி நிபந்தனைகள் பொருந்தவில்லை — படி 2 (/eligibility)-இல் தகவலைத் திருத்தவும்.",
                    "gu-IN": "પાત્રતા શરતો પૂર્ણ નથી — તબક્કો 2 (/eligibility) માં વિગતો સુધારો.",
                }[locale]
            elif not deps_satisfied:
                next_status = "BLOCKED"
                unmet_dep_titles = [
                    (by_id[d].title.get(locale) or by_id[d].title["en-IN"])
                    for d in task.depends_on_task_ids
                    if d in by_id and not _is_dependency_finished(by_id[d])
                ]
                dep_text = "; ".join(unmet_dep_titles[:2])
                if task.task_type == "application_step" and any(
                    d in unresolved_prereq_ids for d in task.depends_on_task_ids
                ):
                    blocker_reason = {
                        "mr-IN": f"प्रथम कागदपत्र पूर्व-अटी पूर्ण करा (/documents): {dep_text}",
                        "hi-IN": f"पहले आवश्यक दस्तावेज़ पूरे करें (/documents): {dep_text}",
                        "en-IN": f"Resolve prerequisite document obstacles in /documents first: {dep_text}",
                        "bn-IN": f"প্রথমে নথির পূর্ব-শর্ত পূরণ করুন (/documents): {dep_text}",
                        "te-IN": f"ముందుగా పత్రాల అడ్డంకులను (/documents) పరిష్కరించండి: {dep_text}",
                        "ta-IN": f"முதலில் ஆவணத் தடைகளை (/documents) தீர்க்கவும்: {dep_text}",
                        "gu-IN": f"પહેલાં દસ્તાવેજ અવરોધો પૂર્ણ કરો (/documents): {dep_text}",
                    }[locale]
                else:
                    blocker_reason = {
                        "mr-IN": f"अगोदर पूर्ण करा: {dep_text}",
                        "hi-IN": f"पहले पूर्ण करें: {dep_text}",
                        "en-IN": f"Complete prerequisite step(s) first: {dep_text}",
                        "bn-IN": f"আগে সম্পূর্ণ করুন: {dep_text}",
                        "te-IN": f"ముందుగా పూర్తి చేయండి: {dep_text}",
                        "ta-IN": f"முதலில் முடிக்கவும்: {dep_text}",
                        "gu-IN": f"પહેલાં પૂર્ણ કરો: {dep_text}",
                    }[locale]
            elif prev is not None:
                # Reconcile previously persisted citizen progress
                is_doc_check_invalidated = (
                    task.task_type == "application_step"
                    and input_type_by_id.get(task.id) == "document_check"
                    and len(unresolved_prereq_ids) > 0
                )
                same_source_ver = prev.source_version_id == task.source_version_id
                if (
                    prev.status == "COMPLETED_BY_USER"
                    and prev.completion_provenance == "user_reported"
                    and same_source_ver
                    and not (version_changed and task.task_type == "application_step" and not same_source_ver)
                    and not is_doc_check_invalidated
                ):
                    next_status = "COMPLETED_BY_USER"
                    next_provenance = "user_reported"
                    next_completed_at = prev.completed_at
                    preserved_count += 1
                elif prev.status == "SKIPPED" and not mandatory_by_id.get(task.id, True) and same_source_ver:
                    next_status = "SKIPPED"
                    next_provenance = prev.completion_provenance or "user_reported"
                    next_completed_at = prev.completed_at
                elif prev.status == "IN_PROGRESS" and not is_doc_check_invalidated:
                    next_status = "IN_PROGRESS"

            updated_task = task.model_copy(
                update={
                    "status": next_status,
                    "blocker_reason": blocker_reason,
                    "completion_provenance": next_provenance,
                    "completed_at": next_completed_at,
                }
            )
            by_id[updated_task.id] = updated_task
            rebuilt.append(updated_task)

        blocked_by: list[str] = []
        for task in rebuilt:
            if task.status == "BLOCKED":
                for dep_id in task.depends_on_task_ids:
                    dep_t = by_id.get(dep_id)
                    if dep_t is not None and not _is_dependency_finished(dep_t) and dep_id not in blocked_by:
                        blocked_by.append(dep_id)

        current_task_id: str | None = (
            next((t.id for t in rebuilt if t.status == "IN_PROGRESS"), None)
            or next((t.id for t in rebuilt if t.status == "PENDING"), None)
            or next((t.id for t in rebuilt if t.status == "BLOCKED"), None)
        )
        return rebuilt, blocked_by, current_task_id, preserved_count

    def _build_plan_bundle(
        self,
        *,
        session_doc: SessionDoc,
        scheme_id: str,
        locale: SupportedLocale,
        existing_plan: PlanDoc | None,
        existing_tasks: list[PlanTaskDoc],
        context: AccessContext,
        current_day: date,
    ) -> tuple[
        PlanDoc,
        list[PlanTaskDoc],
        list[PlanTaskView],
        DependencyResolutionResponse,
        EvaluationDoc | None,
        str,
        str | None,
        Any,
        bool,
        list[str],
        int,
    ]:
        scheme, scheme_ver, source_lookup = self._doc_service._resolve_verified_scheme(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme_id,
            today=current_day,
        )
        scheme_title = self._get_scheme_title(
            scheme_id=scheme.id,
            scheme_version_id=scheme_ver.id,
            fallback_name=scheme_ver.official_name,
            locale=locale,
            context=context,
        )

        latest_eval, eval_refreshed = self._resolve_latest_evaluation(
            session_doc=session_doc,
            scheme_id=scheme.id,
            scheme_version_id=scheme_ver.id,
            coverage_status=scheme_ver.coverage_status,
            context=context,
            current_day=current_day,
        )
        dep_res = self._dep_service.resolve_dependencies(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=locale,
            today=current_day,
        )
        steps, prereq_services, doc_types, groups = self._load_plan_context_data(
            scheme_version_id=scheme_ver.id,
            dep_res=dep_res,
            context=context,
        )

        plan_id = (
            existing_plan.id
            if existing_plan is not None
            else _deterministic_plan_id(session_doc.id, scheme.id)
        )
        default_source_ver_id = scheme_ver.source_version_ids[0]
        existing_map = {t.id: t for t in existing_tasks}

        recompute_reasons: list[str] = []
        version_changed = False
        if existing_plan is not None:
            if existing_plan.scheme_version_id != scheme_ver.id:
                recompute_reasons.append("scheme_version_changed")
                version_changed = True
            eval_id_now = latest_eval.id if latest_eval else None
            if existing_plan.evaluation_id != eval_id_now or eval_refreshed:
                recompute_reasons.append("eligibility_facts_changed")
            if existing_plan.readiness_percent != dep_res.readiness_summary.readiness_percent:
                recompute_reasons.append("document_readiness_changed")

        # Build Task Phase A: Unresolved pre-submission prerequisite obstacles
        raw_tasks: list[PlanTaskDoc] = []
        mandatory_by_id: dict[str, bool] = {}
        input_type_by_id: dict[str, str | None] = {}
        detail_by_id: dict[str, PlanTaskStepDetail] = {}
        sources_by_id: dict[str, list[SchemeSourceReference]] = {}
        voice_by_id: dict[str, str] = {}

        prereq_task_id_by_doc: dict[str, str] = {}
        pre_submission_prereqs = [
            item for item in dep_res.tasks if not item.generated_during_application
        ]

        order_idx = 1
        unresolved_prereq_ids: set[str] = set()
        for item in pre_submission_prereqs:
            is_svc = bool(item.service_id)
            kind: str = "prerequisite_service" if is_svc else "document_group"
            ref_id = (
                item.service_id
                if item.service_id
                else (item.group_ids[0] if item.group_ids else item.target_document_id)
            )
            task_id = _deterministic_task_id(plan_id, kind, f"{ref_id}:{item.target_document_id}")
            prereq_task_id_by_doc[item.target_document_id] = task_id
            unresolved_prereq_ids.add(task_id)

        for item in pre_submission_prereqs:
            is_svc = bool(item.service_id)
            kind = "prerequisite_service" if is_svc else "document_group"
            ref_id = (
                item.service_id
                if item.service_id
                else (item.group_ids[0] if item.group_ids else item.target_document_id)
            )
            task_id = prereq_task_id_by_doc[item.target_document_id]
            svc_doc = prereq_services.get(item.service_id) if item.service_id else None
            dt_doc = doc_types.get(item.target_document_id)
            src_ver_id = (
                item.source_references[0].source_version_id
                if item.source_references
                else default_source_ver_id
            )
            is_mandatory = any(
                groups[gid].is_mandatory for gid in item.group_ids if gid in groups
            ) or not any(gid in groups for gid in item.group_ids)

            deps = [
                prereq_task_id_by_doc[pd]
                for pd in item.prerequisite_document_ids
                if pd in prereq_task_id_by_doc and prereq_task_id_by_doc[pd] != task_id
            ]
            title_map = _localized_prereq_title_map(item=item, service_doc=svc_doc, doc_type=dt_doc)

            doc_task = PlanTaskDoc(
                id=task_id,
                plan_id=plan_id,
                session_id=session_doc.id,
                owner_id=session_doc.owner_id,
                order=order_idx,
                task_type="prerequisite_service" if is_svc else "document_group",
                source_ref_id=ref_id,
                source_version_id=src_ver_id,
                title=title_map,
                status="PENDING",
                depends_on_task_ids=deps,
                blocker_reason=None,
                completion_provenance=None,
                completed_at=None,
            )
            raw_tasks.append(doc_task)
            mandatory_by_id[task_id] = is_mandatory
            input_type_by_id[task_id] = "document_check"
            detail_by_id[task_id] = PlanTaskStepDetail(
                step_number=None,
                description=(
                    " | ".join(item.application_procedure)
                    if item.application_procedure
                    else item.voice_explanation
                ),
                completion_criteria=(
                    f"Confirm '{item.target_document_label}' available in /documents"
                ),
                expected_input_type="document_check",
                official_deep_link=item.official_url,
                illustration_ref=None,
                issuing_authority=item.issuing_authority,
                offline_channel=item.offline_channel,
                known_fee_inr=item.known_fee_inr,
                known_timeline_text=item.known_timeline_text,
                required_document_ids=list(item.prerequisite_document_ids),
                required_document_labels=list(item.prerequisite_document_labels),
            )
            sources_by_id[task_id] = item.source_references
            voice_by_id[task_id] = item.voice_explanation
            order_idx += 1

        # Build Task Phase B: Scheme ApplicationStepDoc roadmap
        step_task_id_by_step_id = {
            s.id: _deterministic_task_id(plan_id, "application_step", s.id)
            for s in steps
        }
        # Gather concise applicable doc group labels from DocumentReadinessService requirements
        req_details = self._doc_service.get_requirements(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=locale,
            today=current_day,
        )
        all_applicable_doc_ids: list[str] = []
        all_applicable_doc_labels: list[str] = []
        for grp in req_details.groups:
            if grp.applicability == "not_applicable":
                continue
            for mem in grp.members:
                if mem.document_type_id not in all_applicable_doc_ids:
                    all_applicable_doc_ids.append(mem.document_type_id)
                    all_applicable_doc_labels.append(mem.label)

        mandatory_prereq_ids = [
            pid for pid in unresolved_prereq_ids if mandatory_by_id.get(pid, True)
        ]

        for step in steps:
            task_id = step_task_id_by_step_id[step.id]
            step_deps = [
                step_task_id_by_step_id[dep_sid]
                for dep_sid in step.depends_on_step_ids
                if dep_sid in step_task_id_by_step_id and step_task_id_by_step_id[dep_sid] != task_id
            ]
            # Bind mandatory unresolved pre-submission prerequisites onto root steps / document_check steps
            if mandatory_prereq_ids and (
                step.expected_input_type == "document_check" or len(step_deps) == 0
            ):
                for pid in mandatory_prereq_ids:
                    if pid not in step_deps:
                        step_deps.append(pid)

            title_map = _ensure_all_locales(step.title, step.id)
            src_ref = source_lookup.get(step.source_version_id) or next(
                iter(source_lookup.values()), None
            )
            step_sources = [src_ref] if src_ref is not None else []
            is_mandatory = step.expected_input_type != "info_read"

            step_task = PlanTaskDoc(
                id=task_id,
                plan_id=plan_id,
                session_id=session_doc.id,
                owner_id=session_doc.owner_id,
                order=order_idx,
                task_type="application_step",
                source_ref_id=step.id,
                source_version_id=step.source_version_id,
                title=title_map,
                status="PENDING",
                depends_on_task_ids=step_deps,
                blocker_reason=None,
                completion_provenance=None,
                completed_at=None,
            )
            raw_tasks.append(step_task)
            mandatory_by_id[task_id] = is_mandatory
            input_type_by_id[task_id] = step.expected_input_type
            desc = step.description.get(locale) or step.description.get("en-IN")
            crit = step.completion_criteria.get(locale) or step.completion_criteria.get("en-IN")
            detail_by_id[task_id] = PlanTaskStepDetail(
                step_number=step.step_number,
                description=desc,
                completion_criteria=crit,
                expected_input_type=step.expected_input_type,
                official_deep_link=step.official_deep_link,
                illustration_ref=step.illustration_ref,
                issuing_authority=scheme_ver.issuing_authority,
                offline_channel=None,
                known_fee_inr=None,
                known_timeline_text=scheme_ver.processing_time_text.get(locale)
                or scheme_ver.processing_time_text.get("en-IN"),
                required_document_ids=all_applicable_doc_ids if step.expected_input_type == "document_check" else [],
                required_document_labels=all_applicable_doc_labels if step.expected_input_type == "document_check" else [],
            )
            sources_by_id[task_id] = step_sources
            voice_by_id[task_id] = _localized_step_voice(
                locale=locale,
                order=order_idx,
                title=title_map[locale],
                description=desc,
                criteria=crit,
                blocker_reason=None,
            )
            order_idx += 1

        elig_status = latest_eval.overall_result if latest_eval is not None else None
        reconciled_tasks, blocked_by_ids, current_task_id, preserved_count = (
            self._derive_task_statuses_and_plan_meta(
                tasks=raw_tasks,
                mandatory_by_id=mandatory_by_id,
                input_type_by_id=input_type_by_id,
                eligibility_status=elig_status,
                unresolved_prereq_ids=unresolved_prereq_ids,
                locale=locale,
                existing_statuses_before=existing_map,
                version_changed=version_changed,
            )
        )

        # Refresh voice explanations to reflect any blocker reasons accurately
        task_views: list[PlanTaskView] = []
        mandatory_total = 0
        mandatory_completed = 0
        optional_total = 0
        optional_completed = 0

        for task in rebuilt_tasks_iter(reconciled_tasks):
            is_mand = mandatory_by_id.get(task.id, True)
            if is_mand:
                mandatory_total += 1
                if task.status == "COMPLETED_BY_USER":
                    mandatory_completed += 1
            else:
                optional_total += 1
                if task.status in ("COMPLETED_BY_USER", "SKIPPED"):
                    optional_completed += 1

            loc_title = task.title.get(locale) or task.title["en-IN"]
            step_det = detail_by_id[task.id]
            voice_txt = voice_by_id[task.id]
            if task.task_type == "application_step" or task.blocker_reason:
                voice_txt = _localized_step_voice(
                    locale=locale,
                    order=task.order,
                    title=loc_title,
                    description=step_det.description,
                    criteria=step_det.completion_criteria,
                    blocker_reason=task.blocker_reason,
                )

            task_views.append(
                PlanTaskView(
                    id=task.id,
                    plan_id=task.plan_id,
                    session_id=task.session_id,
                    owner_id=task.owner_id,
                    order=task.order,
                    task_type=task.task_type,
                    source_ref_id=task.source_ref_id,
                    source_version_id=task.source_version_id,
                    title=task.title,
                    localized_title=loc_title,
                    status=task.status,
                    is_mandatory=is_mand,
                    depends_on_task_ids=task.depends_on_task_ids,
                    blocker_reason=task.blocker_reason,
                    completion_provenance=task.completion_provenance,
                    completed_at=task.completed_at,
                    step_detail=step_det,
                    voice_explanation=voice_txt,
                    source_references=sources_by_id.get(task.id, []),
                )
            )

        unresolved_prereqs_count = len(pre_submission_prereqs)
        can_proceed_to_review = (
            elig_status != "FAIL"
            and unresolved_prereqs_count == 0
            and mandatory_completed >= mandatory_total
            and (mandatory_total > 0 or req_details.summary.overall_ready)
        )
        plan_status = self._compute_plan_status(
            elig_status=elig_status,
            unresolved_prereqs=unresolved_prereqs_count,
            can_proceed=can_proceed_to_review,
            tasks=reconciled_tasks,
        )

        now = datetime.now(timezone.utc)
        next_revision = 1
        if existing_plan is not None:
            needs_write = self._has_plan_diff(
                existing_plan=existing_plan,
                existing_tasks=existing_tasks,
                next_scheme_version_id=scheme_ver.id,
                next_evaluation_id=latest_eval.id if latest_eval else None,
                next_readiness=dep_res.readiness_summary.readiness_percent,
                next_status=plan_status,
                next_blocked=blocked_by_ids,
                next_current=current_task_id,
                next_tasks=reconciled_tasks,
            )
            next_revision = existing_plan.revision + 1 if needs_write else existing_plan.revision

        next_plan = PlanDoc(
            id=plan_id,
            session_id=session_doc.id,
            owner_id=session_doc.owner_id,
            scheme_id=scheme.id,
            scheme_version_id=scheme_ver.id,
            evaluation_id=latest_eval.id if latest_eval else None,
            revision=next_revision,
            stage="application_guide",
            status=plan_status,
            blocked_by_task_ids=blocked_by_ids,
            current_task_id=current_task_id,
            readiness_percent=dep_res.readiness_summary.readiness_percent,
            created_at=existing_plan.created_at if existing_plan is not None else now,
            updated_at=now if (existing_plan is None or next_revision != existing_plan.revision) else existing_plan.updated_at,
        )

        return (
            next_plan,
            reconciled_tasks,
            task_views,
            dep_res,
            latest_eval,
            scheme_title,
            scheme_ver.official_url,
            scheme_ver.application_channel,
            len(steps) > 0,
            recompute_reasons,
            preserved_count,
        )

    @staticmethod
    def _compute_plan_status(
        *,
        elig_status: str | None,
        unresolved_prereqs: int,
        can_proceed: bool,
        tasks: list[PlanTaskDoc],
    ) -> PlanStatus:
        if elig_status == "FAIL":
            return "BLOCKED"
        if can_proceed:
            return "READY_FOR_REVIEW"
        if unresolved_prereqs > 0 and not any(
            t.status in ("PENDING", "IN_PROGRESS", "COMPLETED_BY_USER") for t in tasks
        ):
            return "BLOCKED"
        if any(t.status in ("IN_PROGRESS", "COMPLETED_BY_USER", "SKIPPED") for t in tasks):
            return "SCREENING"
        if unresolved_prereqs > 0:
            return "BLOCKED"
        return "DRAFT"

    @staticmethod
    def _has_plan_diff(
        *,
        existing_plan: PlanDoc,
        existing_tasks: list[PlanTaskDoc],
        next_scheme_version_id: str,
        next_evaluation_id: str | None,
        next_readiness: float,
        next_status: PlanStatus,
        next_blocked: list[str],
        next_current: str | None,
        next_tasks: list[PlanTaskDoc],
    ) -> bool:
        if (
            existing_plan.scheme_version_id != next_scheme_version_id
            or existing_plan.evaluation_id != next_evaluation_id
            or existing_plan.readiness_percent != next_readiness
            or existing_plan.status != next_status
            or existing_plan.blocked_by_task_ids != next_blocked
            or existing_plan.current_task_id != next_current
        ):
            return True
        if [t.id for t in existing_tasks] != [t.id for t in next_tasks]:
            return True
        for a, b in zip(existing_tasks, next_tasks):
            if (
                a.order != b.order
                or a.status != b.status
                or a.depends_on_task_ids != b.depends_on_task_ids
                or a.blocker_reason != b.blocker_reason
                or a.source_version_id != b.source_version_id
            ):
                return True
        return False

    def _persist_plan_and_tasks(
        self,
        *,
        session_doc: SessionDoc,
        existing_plan: PlanDoc | None,
        existing_tasks: list[PlanTaskDoc],
        next_plan: PlanDoc,
        next_tasks: list[PlanTaskDoc],
        context: AccessContext,
        record_event: bool,
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        existing_ids = {t.id for t in existing_tasks}
        next_ids = {t.id for t in next_tasks}
        stale_ids = sorted(existing_ids - next_ids)

        def _txn(tx: TransactionSession) -> None:
            current_raw = tx.get("plans", next_plan.id)
            if current_raw is not None:
                cur = PlanDoc.model_validate(current_raw)
                if cur.session_id != session_doc.id:
                    raise RepositoryAccessError("Cross-session plan write is forbidden.")
                if existing_plan is not None and cur.revision != existing_plan.revision:
                    raise PlanRevisionConflictError(
                        f"Plan revision conflict: expected {existing_plan.revision}, found {cur.revision}."
                    )
            needs_session_update = (
                session_doc.active_plan_id != next_plan.id
                or session_doc.selected_scheme_id != next_plan.scheme_id
            )
            if needs_session_update:
                tx.get("sessions", session_doc.id)
            for sid in stale_ids:
                tx.get("plan_tasks", sid)

            tx.set("plans", next_plan.id, next_plan.model_dump(mode="json"), merge=False)
            for t in next_tasks:
                tx.set("plan_tasks", t.id, t.model_dump(mode="json"), merge=False)
            for sid in stale_ids:
                tx.delete("plan_tasks", sid)
            if needs_session_update:
                tx.set(
                    "sessions",
                    session_doc.id,
                    {
                        "active_plan_id": next_plan.id,
                        "selected_scheme_id": next_plan.scheme_id,
                        "selected_scheme_version_id": next_plan.scheme_version_id,
                        "updated_at": now_iso,
                    },
                    merge=True,
                )
            if record_event:
                evt = StatusEventDoc(
                    id=_event_id(),
                    plan_id=next_plan.id,
                    session_id=session_doc.id,
                    owner_id=session_doc.owner_id,
                    event_type="PLAN_STATUS_CHANGED",
                    status=next_plan.status,
                    provenance="system_derived",
                    recorded_at=datetime.now(timezone.utc),
                )
                tx.create("status_events", evt.id, evt.model_dump(mode="json"))

        self._repo.run_transaction(_txn, context)

    def _assemble_response(
        self,
        *,
        plan: PlanDoc,
        task_views: list[PlanTaskView],
        dep_res: DependencyResolutionResponse,
        latest_eval: EvaluationDoc | None,
        scheme_id: str,
        scheme_version_id: str,
        scheme_title: str,
        portal_url: str | None,
        channel: Any,
        steps_published: bool,
        locale: SupportedLocale,
        recomputed: bool,
        recompute_reasons: list[str],
        preserved_count: int,
    ) -> PlanResponse:
        mandatory_total = sum(1 for t in task_views if t.is_mandatory)
        mandatory_completed = sum(
            1 for t in task_views if t.is_mandatory and t.status == "COMPLETED_BY_USER"
        )
        optional_total = sum(1 for t in task_views if not t.is_mandatory)
        optional_completed = sum(
            1
            for t in task_views
            if not t.is_mandatory and t.status in ("COMPLETED_BY_USER", "SKIPPED")
        )
        unresolved_prereqs = sum(
            1
            for t in task_views
            if t.task_type in ("prerequisite_service", "document_group")
            and t.status not in ("COMPLETED_BY_USER", "SKIPPED")
        )
        elig_status = latest_eval.overall_result if latest_eval else None
        unmet_codes = (
            [d.reason_code for d in latest_eval.rule_details if d.result == "FAIL"]
            if latest_eval
            else []
        )
        can_proceed = (
            elig_status != "FAIL"
            and unresolved_prereqs == 0
            and mandatory_completed >= mandatory_total
            and (mandatory_total > 0 or dep_res.readiness_summary.overall_ready)
        )
        voice_summary = _plan_voice_summary(
            locale=locale,
            scheme_title=scheme_title,
            mandatory_completed=mandatory_completed,
            mandatory_total=mandatory_total,
            unresolved_prereqs=unresolved_prereqs,
            eligibility_status=elig_status,
            can_review=can_proceed,
        )
        return PlanResponse(
            plan=plan,
            locale=locale,
            scheme_id=scheme_id,
            scheme_version_id=scheme_version_id,
            scheme_title=scheme_title,
            application_portal_url=portal_url,
            application_channel=channel,
            eligibility_summary=EligibilitySnapshotSummary(
                evaluation_id=latest_eval.id if latest_eval else None,
                overall_result=elig_status,
                missing_fields=list(latest_eval.missing_fields) if latest_eval else [],
                unmet_reason_codes=unmet_codes,
            ),
            readiness_summary=dep_res.readiness_summary,
            tasks=task_views,
            mandatory_total=mandatory_total,
            mandatory_completed=mandatory_completed,
            optional_total=optional_total,
            optional_completed=optional_completed,
            unresolved_prerequisite_count=unresolved_prereqs,
            can_proceed_to_review=can_proceed,
            recomputed=recomputed,
            recompute_reasons=recompute_reasons,
            preserved_completed_count=preserved_count,
            steps_published=steps_published,
            voice_summary_text=voice_summary,
            disclaimer=_PLANNER_DISCLAIMER,
        )

    def generate_plan(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str | None = None,
        locale: SupportedLocale | None = None,
        force_regenerate: bool = False,
        idempotency_key: str | None = None,
        today: date | None = None,
    ) -> PlanResponse:
        """Idempotently generate or recompute the citizen's personalized application roadmap."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale

        target_scheme_id = scheme_id or session_doc.selected_scheme_id
        if not target_scheme_id and session_doc.active_plan_id:
            active_raw = self._repo.get("plans", session_doc.active_plan_id, context)
            if active_raw:
                target_scheme_id = PlanDoc.model_validate(active_raw).scheme_id
        if not target_scheme_id:
            raise DocumentNotFoundError(
                "No scheme selected yet. Shortlist and select a scheme on Stage 3 (/schemes) first."
            )

        existing_plan, existing_tasks = self._find_existing_plan(
            session_doc=session_doc,
            scheme_id=target_scheme_id,
            context=context,
        )

        # Strict idempotency guard when caller repeats exact Idempotency-Key with unchanged state
        idem_cache_key = (
            (session_doc.id, target_scheme_id, idempotency_key.strip())
            if idempotency_key and idempotency_key.strip()
            else None
        )

        (
            next_plan,
            reconciled_tasks,
            task_views,
            dep_res,
            latest_eval,
            scheme_title,
            portal_url,
            channel,
            steps_published,
            recompute_reasons,
            preserved_count,
        ) = self._build_plan_bundle(
            session_doc=session_doc,
            scheme_id=target_scheme_id,
            locale=active_locale,
            existing_plan=existing_plan,
            existing_tasks=existing_tasks,
            context=context,
            current_day=current_day,
        )

        recomputed = existing_plan is not None and (
            next_plan.revision != existing_plan.revision or bool(recompute_reasons)
        )
        should_write = (
            existing_plan is None
            or next_plan.revision != existing_plan.revision
            or session_doc.active_plan_id != next_plan.id
        )

        if force_regenerate and existing_plan is not None and not should_write and not (
            idem_cache_key and idem_cache_key in self._idempotency_cache
        ):
            next_plan = next_plan.model_copy(
                update={
                    "revision": existing_plan.revision + 1,
                    "updated_at": datetime.now(timezone.utc),
                }
            )
            should_write = True
            recomputed = True
            if "forced_regeneration" not in recompute_reasons:
                recompute_reasons.append("forced_regeneration")

        if should_write:
            self._persist_plan_and_tasks(
                session_doc=session_doc,
                existing_plan=existing_plan,
                existing_tasks=existing_tasks,
                next_plan=next_plan,
                next_tasks=reconciled_tasks,
                context=context,
                record_event=(existing_plan is None or recomputed),
            )
        if idem_cache_key is not None:
            self._idempotency_cache[idem_cache_key] = next_plan.id

        return self._assemble_response(
            plan=next_plan,
            task_views=task_views,
            dep_res=dep_res,
            latest_eval=latest_eval,
            scheme_id=target_scheme_id,
            scheme_version_id=next_plan.scheme_version_id,
            scheme_title=scheme_title,
            portal_url=portal_url,
            channel=channel,
            steps_published=steps_published,
            locale=active_locale,
            recomputed=recomputed,
            recompute_reasons=recompute_reasons,
            preserved_count=preserved_count,
        )

    def get_current_plan(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> PlanResponse:
        """Retrieve current session plan, reconciling automatically if facts/docs/version changed."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale

        target_scheme_id = session_doc.selected_scheme_id
        if session_doc.active_plan_id:
            active_raw = self._repo.get("plans", session_doc.active_plan_id, context)
            if active_raw is not None:
                active_plan = PlanDoc.model_validate(active_raw)
                if active_plan.session_id != session_doc.id:
                    raise RepositoryAccessError("Cross-session plan access is forbidden.")
                if not target_scheme_id:
                    target_scheme_id = active_plan.scheme_id

        if not target_scheme_id:
            raise DocumentNotFoundError(
                "No active application plan exists yet. Select a scheme on Stage 3 (/schemes) first."
            )

        existing_plan, existing_tasks = self._find_existing_plan(
            session_doc=session_doc,
            scheme_id=target_scheme_id,
            context=context,
        )
        if existing_plan is None:
            raise DocumentNotFoundError(
                "No generated application plan found yet for this scheme. Call POST /api/v1/plans/generate."
            )

        (
            next_plan,
            reconciled_tasks,
            task_views,
            dep_res,
            latest_eval,
            scheme_title,
            portal_url,
            channel,
            steps_published,
            recompute_reasons,
            preserved_count,
        ) = self._build_plan_bundle(
            session_doc=session_doc,
            scheme_id=target_scheme_id,
            locale=active_locale,
            existing_plan=existing_plan,
            existing_tasks=existing_tasks,
            context=context,
            current_day=current_day,
        )

        recomputed = next_plan.revision != existing_plan.revision
        if recomputed or session_doc.active_plan_id != next_plan.id:
            self._persist_plan_and_tasks(
                session_doc=session_doc,
                existing_plan=existing_plan,
                existing_tasks=existing_tasks,
                next_plan=next_plan,
                next_tasks=reconciled_tasks,
                context=context,
                record_event=recomputed,
            )

        return self._assemble_response(
            plan=next_plan,
            task_views=task_views,
            dep_res=dep_res,
            latest_eval=latest_eval,
            scheme_id=target_scheme_id,
            scheme_version_id=next_plan.scheme_version_id,
            scheme_title=scheme_title,
            portal_url=portal_url,
            channel=channel,
            steps_published=steps_published,
            locale=active_locale,
            recomputed=recomputed,
            recompute_reasons=recompute_reasons,
            preserved_count=preserved_count,
        )

    def update_task(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        plan_id: str,
        task_id: str,
        expected_revision: int,
        next_status: TaskStatus,
        explicit_confirmation: bool,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> PlanResponse:
        """Update one task under optimistic revision concurrency & prerequisite enforcement."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale

        if next_status == "COMPLETED_BY_USER" and not explicit_confirmation:
            raise ValueError(
                "explicit_confirmation=true is required to confirm task completion."
            )

        plan_raw = self._repo.get("plans", plan_id, context)
        if plan_raw is None:
            raise DocumentNotFoundError(f"Application plan '{plan_id}' was not found.")
        plan_doc = PlanDoc.model_validate(plan_raw)
        if plan_doc.session_id != session_doc.id:
            raise RepositoryAccessError("Unauthorized: cross-session plan update is forbidden.")

        if plan_doc.revision != expected_revision:
            raise PlanRevisionConflictError(
                f"Plan revision conflict: expected revision {expected_revision}, active revision is {plan_doc.revision}."
            )

        # Validate target scheme freshness + fetch metadata
        scheme, scheme_ver, source_lookup = self._doc_service._resolve_verified_scheme(
            session_doc=session_doc,
            context=context,
            scheme_id=plan_doc.scheme_id,
            today=current_day,
        )
        dep_res = self._dep_service.resolve_dependencies(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme.id,
            locale=active_locale,
            today=current_day,
        )
        steps, prereq_services, doc_types, groups = self._load_plan_context_data(
            scheme_version_id=scheme_ver.id,
            dep_res=dep_res,
            context=context,
        )
        latest_eval, _ = self._resolve_latest_evaluation(
            session_doc=session_doc,
            scheme_id=scheme.id,
            scheme_version_id=scheme_ver.id,
            coverage_status=scheme_ver.coverage_status,
            context=context,
            current_day=current_day,
        )
        elig_status = latest_eval.overall_result if latest_eval else None

        # Precompute mandatory flag map across current tasks
        step_by_id = {s.id: s for s in steps}

        def _is_task_mandatory(t: PlanTaskDoc) -> bool:
            if t.task_type == "application_step":
                st = step_by_id.get(t.source_ref_id)
                return st.expected_input_type != "info_read" if st else True
            item = next(
                (i for i in dep_res.tasks if i.service_id == t.source_ref_id or i.target_document_id == t.source_ref_id or t.source_ref_id in i.group_ids),
                None,
            )
            if item:
                return any(groups[g].is_mandatory for g in item.group_ids if g in groups) or True
            return True

        now = datetime.now(timezone.utc)

        def _txn(tx: TransactionSession) -> PlanDoc:
            cur_raw = tx.get("plans", plan_id)
            if cur_raw is None:
                raise DocumentNotFoundError(f"Application plan '{plan_id}' was not found.")
            cur_plan = PlanDoc.model_validate(cur_raw)
            if cur_plan.session_id != session_doc.id:
                raise RepositoryAccessError("Unauthorized: cross-session plan update is forbidden.")
            if cur_plan.revision != expected_revision:
                raise PlanRevisionConflictError(
                    f"Plan revision conflict: expected revision {expected_revision}, active revision is {cur_plan.revision}."
                )

            task_rows = self._repo.query(
                "plan_tasks",
                context,
                QueryOptions(filters=[QueryFilter(field="plan_id", op="==", value=plan_id)]),
            )
            tx_tasks = [PlanTaskDoc.model_validate(r) for r in task_rows]
            tx_tasks.sort(key=lambda t: (t.order, t.id))
            tx_map = {t.id: t for t in tx_tasks}
            target = tx_map.get(task_id)
            if target is None or target.session_id != session_doc.id or target.plan_id != plan_id:
                raise DocumentNotFoundError(f"Task '{task_id}' was not found in plan '{plan_id}'.")

            if next_status == "BLOCKED":
                raise ValueError("Task status 'BLOCKED' is system-derived from dependencies and cannot be set manually.")

            is_mand = _is_task_mandatory(target)
            if next_status == "SKIPPED" and is_mand:
                raise ValueError(
                    "Mandatory preparation tasks cannot be skipped; resolve prerequisites or confirm completion."
                )

            if elig_status == "FAIL" and target.task_type == "application_step" and next_status in (
                "IN_PROGRESS",
                "COMPLETED_BY_USER",
            ):
                raise ValueError(
                    "Cannot start or complete application steps while mandatory eligibility rules are unmet."
                )

            if next_status in ("IN_PROGRESS", "COMPLETED_BY_USER", "SKIPPED"):
                unmet_deps = [
                    dep_id
                    for dep_id in target.depends_on_task_ids
                    if dep_id in tx_map and not _is_dependency_finished(tx_map[dep_id])
                ]
                if unmet_deps:
                    raise ValueError(
                        "Cannot update task before prerequisite task(s) are completed: "
                        + ", ".join(unmet_deps)
                    )

            updated_target = target.model_copy(
                update={
                    "status": next_status,
                    "blocker_reason": None,
                    "completion_provenance": (
                        "user_reported"
                        if next_status in ("COMPLETED_BY_USER", "SKIPPED")
                        else None
                    ),
                    "completed_at": (
                        now if next_status in ("COMPLETED_BY_USER", "SKIPPED") else None
                    ),
                }
            )
            tx_map[target.id] = updated_target

            # Recompute downstream dependency UNBLOCK / BLOCK states cleanly
            rebuilt_tx: list[PlanTaskDoc] = []
            for t in tx_tasks:
                cur_t = tx_map[t.id]
                deps_ok = all(
                    did in tx_map and _is_dependency_finished(tx_map[did])
                    for did in cur_t.depends_on_task_ids
                )
                elig_blk = elig_status == "FAIL" and cur_t.task_type == "application_step"
                if elig_blk:
                    cur_t = cur_t.model_copy(
                        update={
                            "status": "BLOCKED",
                            "blocker_reason": "Blocked by unmet eligibility rules — check /eligibility.",
                            "completion_provenance": None,
                            "completed_at": None,
                        }
                    )
                elif not deps_ok:
                    dep_titles = [
                        (tx_map[d].title.get(active_locale) or tx_map[d].title["en-IN"])
                        for d in cur_t.depends_on_task_ids
                        if d in tx_map and not _is_dependency_finished(tx_map[d])
                    ]
                    cur_t = cur_t.model_copy(
                        update={
                            "status": "BLOCKED",
                            "blocker_reason": f"Complete prerequisite step(s) first: {'; '.join(dep_titles[:2])}",
                            "completion_provenance": None,
                            "completed_at": None,
                        }
                    )
                elif cur_t.status == "BLOCKED":
                    # Dependencies now satisfied -> unblock to PENDING
                    cur_t = cur_t.model_copy(update={"status": "PENDING", "blocker_reason": None})

                tx_map[cur_t.id] = cur_t
                rebuilt_tx.append(cur_t)

            blocked_by: list[str] = []
            for t in rebuilt_tx:
                if t.status == "BLOCKED":
                    for did in t.depends_on_task_ids:
                        if did in tx_map and not _is_dependency_finished(tx_map[did]) and did not in blocked_by:
                            blocked_by.append(did)

            next_curr_id = (
                next((t.id for t in rebuilt_tx if t.status == "IN_PROGRESS"), None)
                or next((t.id for t in rebuilt_tx if t.status == "PENDING"), None)
                or next((t.id for t in rebuilt_tx if t.status == "BLOCKED"), None)
            )
            mand_tot = sum(1 for t in rebuilt_tx if _is_task_mandatory(t))
            mand_done = sum(
                1 for t in rebuilt_tx if _is_task_mandatory(t) and t.status == "COMPLETED_BY_USER"
            )
            unres_prereqs = sum(
                1
                for t in rebuilt_tx
                if t.task_type in ("prerequisite_service", "document_group")
                and t.status not in ("COMPLETED_BY_USER", "SKIPPED")
            )
            can_rev = (
                elig_status != "FAIL"
                and unres_prereqs == 0
                and mand_done >= mand_tot
                and (mand_tot > 0 or dep_res.readiness_summary.overall_ready)
            )
            next_p_status = self._compute_plan_status(
                elig_status=elig_status,
                unresolved_prereqs=unres_prereqs,
                can_proceed=can_rev,
                tasks=rebuilt_tx,
            )

            next_p = cur_plan.model_copy(
                update={
                    "revision": cur_plan.revision + 1,
                    "status": next_p_status,
                    "blocked_by_task_ids": blocked_by,
                    "current_task_id": next_curr_id,
                    "updated_at": now,
                }
            )
            tx.set("plans", next_p.id, next_p.model_dump(mode="json"), merge=False)
            for t in rebuilt_tx:
                tx.set("plan_tasks", t.id, t.model_dump(mode="json"), merge=False)

            if next_status in ("COMPLETED_BY_USER", "SKIPPED"):
                evt = StatusEventDoc(
                    id=_event_id(),
                    plan_id=next_p.id,
                    session_id=session_doc.id,
                    owner_id=session_doc.owner_id,
                    event_type="TASK_CONFIRMED",
                    status=next_p.status,
                    provenance="user_reported",
                    recorded_at=now,
                )
                tx.create("status_events", evt.id, evt.model_dump(mode="json"))

            return next_p

        updated_plan = self._repo.run_transaction(_txn, context)

        # Build hydrated response using latest persisted plan & tasks
        _, refreshed_tasks = self._find_existing_plan(
            session_doc=session_doc,
            scheme_id=updated_plan.scheme_id,
            context=context,
        )
        # Re-hydrate step details via _build_plan_bundle without altering DB
        (
            _,
            _,
            task_views,
            _,
            _,
            scheme_title,
            portal_url,
            channel,
            steps_published,
            _,
            _,
        ) = self._build_plan_bundle(
            session_doc=session_doc,
            scheme_id=updated_plan.scheme_id,
            locale=active_locale,
            existing_plan=updated_plan,
            existing_tasks=refreshed_tasks,
            context=context,
            current_day=current_day,
        )
        return self._assemble_response(
            plan=updated_plan,
            task_views=task_views,
            dep_res=dep_res,
            latest_eval=latest_eval,
            scheme_id=updated_plan.scheme_id,
            scheme_version_id=updated_plan.scheme_version_id,
            scheme_title=scheme_title,
            portal_url=portal_url,
            channel=channel,
            steps_published=steps_published,
            locale=active_locale,
            recomputed=False,
            recompute_reasons=[],
            preserved_count=0,
        )


def rebuilt_tasks_iter(tasks: list[PlanTaskDoc]) -> list[PlanTaskDoc]:
    return tasks
