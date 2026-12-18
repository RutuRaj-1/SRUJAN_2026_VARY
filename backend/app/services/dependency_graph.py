"""Directed document dependency graph traversal, cycle detection, and shortest-path resolution."""

from datetime import date, datetime, timezone
from typing import Any

from app.config import Settings
from app.repositories.base import DocumentRepository, QueryFilter, QueryOptions
from app.schemas.catalogue import SourceVersionDoc
from app.schemas.dependency_graph import (
    AlternativePathOption,
    DependencyGraphEdgeView,
    DependencyGraphNode,
    DependencyResolutionResponse,
    GroupAlternativeRecommendation,
    NodeVisualStatus,
    ResolutionTaskItem,
)
from app.schemas.discovery import SchemeSourceReference
from app.schemas.documents import (
    ApplicationStepDoc,
    DependencyEdgeDoc,
    DocumentTypeDoc,
    PrerequisiteServiceDoc,
)
from app.schemas.enums import DependencyRelation, SupportedLocale
from app.schemas.session import SessionDoc
from app.security.boundary import AccessContext
from app.services.document_checks import DocumentReadinessService
from app.services.eligibility import _build_confirmed_snapshot, evaluate_expression

_RESOLUTION_DISCLAIMER = (
    "Resolution steps reflect only verified official prerequisite services linked to this scheme. "
    "Missing fees, timelines, or portals remain blank rather than estimated."
)


def _node_key(node_type: str, node_id: str) -> str:
    return f"{node_type}:{node_id}"


def _task_voice_text(
    *,
    locale: SupportedLocale,
    order: int,
    doc_label: str,
    relation: str,
    service_title: str | None,
    prereq_labels: list[str],
    generated_in_app: bool,
    service_available: bool,
    timeline: str | None,
) -> str:
    if generated_in_app:
        return {
            "mr-IN": f"पायरी {order}: '{doc_label}' हे दस्तऐवज अर्ज भरताना ऑनलाइन किंवा अर्जासोबत तयार होते.",
            "hi-IN": f"चरण {order}: '{doc_label}' आवेदन के दौरान ही तैयार होता है।",
            "en-IN": f"Step {order}: '{doc_label}' is generated during the scheme application process.",
            "bn-IN": f"ধাপ {order}: '{doc_label}' আবেদনের সময়ই তৈরি হয়।",
            "te-IN": f"దశ {order}: '{doc_label}' దరఖాస్తు ప్రక్రియలో భాగంగా రూపొందించబడుతుంది.",
            "ta-IN": f"படி {order}: '{doc_label}' விண்ணப்பச் செயல்முறையின் போது உருவாக்கப்படும்.",
            "gu-IN": f"પગલું {order}: '{doc_label}' અરજી પ્રક્રિયા દરમિયાન જ તૈયાર થાય છે.",
        }[locale]

    if not service_available:
        return {
            "mr-IN": f"पायरी {order}: '{doc_label}' आवश्यक आहे, परंतु स्वयंचलित पूर्व-अट सेवा डेटाबेसमध्ये नाही. कृपया संबंधित कार्यालयाशी संपर्क साधा.",
            "hi-IN": f"चरण {order}: '{doc_label}' आवश्यक है, पर इसकी सत्यापित पूर्व-सेवा उपलब्ध नहीं है। कृपया जारीकर्ता कार्यालय से जांचें।",
            "en-IN": f"Step {order}: '{doc_label}' is required, but no verified prerequisite portal is published. Check with the listed issuing authority.",
            "bn-IN": f"ধাপ {order}: '{doc_label}' প্রয়োজন, তবে যাচাইকৃত পূর্ব-সেবা উপলব্ধ নেই। সংশ্লিষ্ট অফিসে যোগাযোগ করুন।",
            "te-IN": f"దశ {order}: '{doc_label}' అవసరం, కానీ ధృవీకరించబడిన సేవా లింక్ లేదు. సంబంధిత కార్యాలయాన్ని సంప్రదించండి.",
            "ta-IN": f"படி {order}: '{doc_label}' தேவை, ஆனால் சரிபார்க்கப்பட்ட முன்கூட்டிய சேவை இல்லை. வழங்கும் அலுவலகத்தைத் தொடர்பு கொள்ளவும்.",
            "gu-IN": f"પગલું {order}: '{doc_label}' જરૂરી છે, પરંતુ ચકાસાયેલ પૂર્વ-સેવા ઉપલબ્ધ નથી. જારી કરનાર કચેરીનો સંપર્ક કરો.",
        }[locale]

    prereq_prefix = {
        "mr-IN": " आवश्यक पूर्व-कागदपत्रे: ",
        "hi-IN": " आवश्यक पूर्व दस्तावेज़: ",
        "en-IN": " Prereqs: ",
        "bn-IN": " পূর্ববর্তী নথি: ",
        "te-IN": " ముందస్తు పత్రాలు: ",
        "ta-IN": " முந்தைய ஆவணங்கள்: ",
        "gu-IN": " પૂર્વ-દસ્તાવેજો: ",
    }[locale]
    prereq_part = f"{prereq_prefix}{', '.join(prereq_labels)}." if prereq_labels else ""
    time_part = f" ({timeline})" if timeline else ""
    if locale == "mr-IN":
        verb = "नूतनीकरण करा" if relation == "RENEWED_BY" else ("दुरुस्त करा" if relation == "CORRECTED_BY" else "मिळवा")
        return f"पायरी {order}: '{service_title}' द्वारे '{doc_label}' {verb}.{prereq_part}{time_part}"
    if locale == "hi-IN":
        verb = "नवीनीकृत करें" if relation == "RENEWED_BY" else ("संशोधित करें" if relation == "CORRECTED_BY" else "प्राप्त करें")
        return f"चरण {order}: '{service_title}' से '{doc_label}' {verb}।{prereq_part}{time_part}"
    if locale == "bn-IN":
        return f"ধাপ {order}: '{service_title}'-এর মাধ্যমে '{doc_label}' সংগ্রহ/সংশোধন করুন।{prereq_part}{time_part}"
    if locale == "te-IN":
        return f"దశ {order}: '{service_title}' ద్వారా '{doc_label}' పొందండి లేదా నవీకరించండి.{prereq_part}{time_part}"
    if locale == "ta-IN":
        return f"படி {order}: '{service_title}' வழியாக '{doc_label}' பெறவும் அல்லது புதுப்பிக்கவும்.{prereq_part}{time_part}"
    if locale == "gu-IN":
        return f"પગલું {order}: '{service_title}' દ્વારા '{doc_label}' મેળવો અથવા સુધારો.{prereq_part}{time_part}"
    verb = "renew" if relation == "RENEWED_BY" else ("correct" if relation == "CORRECTED_BY" else "obtain")
    return f"Step {order}: {verb.capitalize()} '{doc_label}' via '{service_title}'.{prereq_part}{time_part}"


def _overall_voice_summary(
    *,
    locale: SupportedLocale,
    scheme_title: str,
    pending_count: int,
    blocked_count: int,
    unavailable_count: int,
) -> str:
    if pending_count == 0:
        return {
            "mr-IN": f"{scheme_title} साठी सर्व आवश्यक कागदपत्र गट पूर्ण आहेत. कोणतीही पूर्व-अट अडचण नाही.",
            "hi-IN": f"{scheme_title} के सभी आवश्यक दस्तावेज़ पूरे हैं। कोई बाधा शेष नहीं है।",
            "en-IN": f"All applicable document groups for {scheme_title} are satisfied with no pending obstacles.",
            "bn-IN": f"{scheme_title}-এর সব প্রযোজ্য নথিপত্র গ্রুপ সম্পূর্ণ হয়েছে এবং কোনো বাধা বাকি নেই।",
            "te-IN": f"{scheme_title} కోసం అన్ని డాక్యుమెంట్ గ్రూపులు పూర్తయ్యాయి; ఎటువంటి ఆటంకాలు లేవు.",
            "ta-IN": f"{scheme_title} திட்டத்திற்கான அனைத்து ஆவணக் குழுக்களும் பூர்த்தியாகிவிட்டன; தடைகள் இல்லை.",
            "gu-IN": f"{scheme_title} માટેના બધા જરૂરી દસ્તાવેજ જૂથો પૂર્ણ છે; કોઈ અવરોધ બાકી નથી.",
        }[locale]
    return {
        "mr-IN": f"{scheme_title}: कागदपत्र अडचणी सोडवण्यासाठी {pending_count} क्रमबद्ध कामे आहेत ({blocked_count} इतर कागदपत्रांवर अवलंबून, {unavailable_count} सत्यापित सेवेशिवाय).",
        "hi-IN": f"{scheme_title}: दस्तावेज़ तैयार करने के {pending_count} क्रमबद्ध चरण हैं ({blocked_count} अन्य दस्तावेज़ों पर निर्भर, {unavailable_count} बिना ऑनलाइन सेवा)।",
        "en-IN": f"{scheme_title}: {pending_count} ordered resolution step(s) identified ({blocked_count} awaiting prerequisite documents, {unavailable_count} without verified service records).",
        "bn-IN": f"{scheme_title}: নথির বাধা দূর করতে {pending_count}টি ক্রমবদ্ধ ধাপ রয়েছে ({blocked_count}টি পূর্ব-নথির ওপর নির্ভরশীল, {unavailable_count}টি যাচাইকৃত সেবা ছাড়া)।",
        "te-IN": f"{scheme_title}: పత్రాల అడ్డంకులను పరిష్కరించడానికి {pending_count} క్రమబద్ధ దశలు ఉన్నాయి ({blocked_count} ముందస్తు పత్రాలపై ఆధారపడి, {unavailable_count} ధృవీకరించబడిన సేవ లేనివి).",
        "ta-IN": f"{scheme_title}: ஆவணத் தடைகளைத் தீர்க்க {pending_count} வரிசைப்படுத்தப்பட்ட படிகள் உள்ளன ({blocked_count} முந்தைய ஆவணங்களுக்காகக் காத்திருக்கும், {unavailable_count} சரிபார்க்கப்பட்ட சேவை இல்லாதவை).",
        "gu-IN": f"{scheme_title}: દસ્તાવેજ અવરોધો દૂર કરવા માટે {pending_count} ક્રમબદ્ધ પગલાં છે ({blocked_count} પૂર્વ-દસ્તાવેજો પર આધારિત, {unavailable_count} ચકાસાયેલ સેવા વિના).",
    }[locale]


class DependencyResolutionService:
    """Builds DAGs, detects cycles, picks shortest alternative paths, and orders tasks."""

    def __init__(self, repository: DocumentRepository, settings: Settings) -> None:
        self._repo = repository
        self._settings = settings
        self._doc_service = DocumentReadinessService(repository, settings)

    def resolve_dependencies(
        self,
        *,
        session_doc: SessionDoc,
        context: AccessContext,
        scheme_id: str | None = None,
        locale: SupportedLocale | None = None,
        today: date | None = None,
    ) -> DependencyResolutionResponse:
        """Traverse reviewed dependency graph for missing/expired/mismatched scheme documents."""
        current_day = today or datetime.now(timezone.utc).date()
        active_locale: SupportedLocale = locale or session_doc.locale

        reqs = self._doc_service.get_requirements(
            session_doc=session_doc,
            context=context,
            scheme_id=scheme_id,
            locale=active_locale,
            today=current_day,
        )

        # Load verified sources, document types, prerequisite services, edges, and service steps
        approved_sources: dict[str, SourceVersionDoc] = {}
        source_refs_lookup: dict[str, SchemeSourceReference] = {}
        for item in self._repo.query("source_versions", context):
            try:
                src = SourceVersionDoc.model_validate(item)
            except Exception:
                continue
            if (
                not src.is_synthetic
                and src.approval_state == "APPROVED"
                and (src.effective_to is None or src.effective_to >= current_day)
            ):
                approved_sources[src.id] = src
                source_refs_lookup[src.id] = SchemeSourceReference(
                    source_version_id=src.id,
                    source_url=src.url,
                    publisher=src.publisher,
                    retrieved_at=src.retrieved_at,
                )

        doc_types: dict[str, DocumentTypeDoc] = {}
        for item in self._repo.query("document_types", context):
            try:
                dt = DocumentTypeDoc.model_validate(item)
                if not dt.is_synthetic:
                    doc_types[dt.id] = dt
            except Exception:
                continue

        prereq_services: dict[str, PrerequisiteServiceDoc] = {}
        for item in self._repo.query("prerequisite_services", context):
            try:
                svc = PrerequisiteServiceDoc.model_validate(item)
            except Exception:
                continue
            if svc.is_synthetic:
                continue
            if any(sid in approved_sources for sid in svc.source_version_ids):
                prereq_services[svc.id] = svc

        steps_by_service: dict[str, list[ApplicationStepDoc]] = {}
        for item in self._repo.query("application_steps", context):
            try:
                st = ApplicationStepDoc.model_validate(item)
            except Exception:
                continue
            if (
                not st.is_synthetic
                and st.parent_type == "prerequisite_service"
                and st.source_version_id in approved_sources
            ):
                steps_by_service.setdefault(st.parent_id, []).append(st)
        for st_list in steps_by_service.values():
            st_list.sort(key=lambda s: s.step_number)

        raw_facts = self._repo.query(
            "facts",
            context,
            QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
        )
        snapshot = _build_confirmed_snapshot(raw_facts)

        # Load verified non-synthetic, condition-active edges
        edges: list[DependencyEdgeDoc] = []
        for item in self._repo.query("dependency_edges", context):
            try:
                ed = DependencyEdgeDoc.model_validate(item)
            except Exception:
                continue
            if ed.is_synthetic or ed.source_version_id not in approved_sources:
                continue
            if ed.condition_expression is not None:
                cond_res = evaluate_expression(ed.condition_expression, snapshot, source_refs_lookup)
                if cond_res.result == "FAIL":
                    continue
            edges.append(ed)

        edges_from: dict[str, list[DependencyEdgeDoc]] = {}
        for ed in edges:
            edges_from.setdefault(_node_key(ed.from_node_type, ed.from_node_id), []).append(ed)

        # Build quick member status lookup across scheme's document groups
        member_by_doc: dict[str, Any] = {}
        before_submission_docs: list[str] = []
        generated_in_app_docs: list[str] = []
        completed_count = 0

        for grp in reqs.groups:
            for mem in grp.members:
                member_by_doc[mem.document_type_id] = mem
                if grp.applicability != "not_applicable":
                    if mem.generated_during_application:
                        if mem.document_type_id not in generated_in_app_docs:
                            generated_in_app_docs.append(mem.document_type_id)
                    else:
                        if mem.document_type_id not in before_submission_docs:
                            before_submission_docs.append(mem.document_type_id)
                    if mem.status == "CONFIRMED_PRESENT":
                        completed_count += 1

        def is_doc_confirmed(doc_id: str) -> bool:
            mem = member_by_doc.get(doc_id)
            if mem is not None:
                return mem.status == "CONFIRMED_PRESENT"
            # Check session's persisted checks for upstream supporting docs outside main group
            checks = self._repo.query(
                "document_checks",
                context,
                QueryOptions(filters=[QueryFilter(field="session_id", op="==", value=session_doc.id)]),
            )
            return any(
                c.get("document_type_id") == doc_id and c.get("status") == "CONFIRMED_PRESENT"
                for c in checks
            )

        def pick_service_edge_for_doc(doc_id: str) -> tuple[DependencyEdgeDoc | None, DependencyRelation | None]:
            mem = member_by_doc.get(doc_id)
            mem_status = mem.status if mem is not None else "NOT_PROVIDED"
            out_edges = edges_from.get(_node_key("document_type", doc_id), [])
            svc_edges = [
                e for e in out_edges
                if e.to_node_type == "prerequisite_service" and e.to_node_id in prereq_services
            ]
            if not svc_edges:
                return None, None

            preferred_order: list[DependencyRelation]
            if mem_status == "POSSIBLY_EXPIRED":
                preferred_order = ["RENEWED_BY", "ISSUED_BY", "CORRECTED_BY"]
            elif mem_status in ("POSSIBLE_MISMATCH", "HUMAN_REVIEW_NEEDED"):
                preferred_order = ["CORRECTED_BY", "ISSUED_BY", "RENEWED_BY"]
            else:
                preferred_order = ["ISSUED_BY", "RENEWED_BY", "CORRECTED_BY"]

            for rel in preferred_order:
                for e in svc_edges:
                    if e.relation == rel:
                        return e, rel
            return svc_edges[0], svc_edges[0].relation

        cycles_detected: list[list[str]] = []
        cycle_edge_ids: set[str] = set()

        def trace_doc_requirements(
            doc_id: str,
            path_stack: list[str],
            memo_cost: dict[str, int],
        ) -> tuple[list[str], set[str], list[tuple[str, str]], bool]:
            """DFS collecting ordered unmet prerequisite doc IDs (leaves first), cycle edges & service availability."""
            nkey = _node_key("document_type", doc_id)
            if doc_id in is_done_cache and is_done_cache[doc_id]:
                return [], set(), [], True

            mem = member_by_doc.get(doc_id)
            if mem is not None and mem.generated_during_application:
                return [doc_id], set(), [], True

            svc_edge, _ = pick_service_edge_for_doc(doc_id)
            prereq_docs_direct: list[str] = []
            # Supporting docs from document_type REQUIRES edges AND from service REQUIRES edges
            for e in edges_from.get(nkey, []):
                if e.relation == "REQUIRES" and e.to_node_type == "document_type" and e.to_node_id in doc_types:
                    prereq_docs_direct.append(e.to_node_id)
            if svc_edge is not None:
                skey = _node_key("prerequisite_service", svc_edge.to_node_id)
                for e in edges_from.get(skey, []):
                    if e.relation == "REQUIRES" and e.to_node_type == "document_type" and e.to_node_id in doc_types:
                        prereq_docs_direct.append(e.to_node_id)

            ordered_prereqs: list[str] = []
            all_cycles_hit: list[tuple[str, str]] = []
            unblocked_deps: set[str] = set()
            all_services_ok = svc_edge is not None

            for pdoc in prereq_docs_direct:
                if pdoc in path_stack:
                    cycle = [*path_stack, pdoc]
                    if cycle not in cycles_detected:
                        cycles_detected.append(cycle)
                    all_cycles_hit.append((doc_id, pdoc))
                    continue
                if is_done_cache.get(pdoc, False):
                    continue
                sub_order, sub_deps, sub_cyc, sub_ok = trace_doc_requirements(
                    pdoc, [*path_stack, pdoc], memo_cost
                )
                for sdoc in sub_order:
                    if sdoc not in ordered_prereqs:
                        ordered_prereqs.append(sdoc)
                unblocked_deps.update(sub_deps)
                all_cycles_hit.extend(sub_cyc)
                if not sub_ok:
                    all_services_ok = False

            ordered_prereqs.append(doc_id)
            memo_cost[doc_id] = len(ordered_prereqs) + (0 if all_services_ok else 100)
            return ordered_prereqs, unblocked_deps, all_cycles_hit, all_services_ok

        # Precompute confirmation cache across all known document types
        all_known_doc_ids = set(doc_types.keys()) | set(member_by_doc.keys())
        is_done_cache: dict[str, bool] = {did: is_doc_confirmed(did) for did in all_known_doc_ids}

        # Evaluate alternatives per unsatisfied applicable group -> shortest path selection
        alt_recommendations: list[GroupAlternativeRecommendation] = []
        selected_target_docs: list[tuple[str, str]] = []  # (doc_id, group_id)

        for grp in reqs.groups:
            if not grp.counts_toward_readiness:
                continue
            if grp.is_group_satisfied:
                continue

            alt_options: list[tuple[tuple[int, int, int, str], AlternativePathOption, list[str]]] = []
            for mem in grp.members:
                did = mem.document_type_id
                if is_done_cache.get(did, False):
                    # Already satisfied (e.g., inside a min_required > 1 group)
                    continue
                memo: dict[str, int] = {}
                chain, _, cyc, svc_ok = trace_doc_requirements(did, [did], memo)
                steps_needed = len(chain)
                if cyc:
                    svc_ok = False

                reason_parts: list[str] = []
                if mem.generated_during_application:
                    reason_parts.append("Generated during application")
                elif svc_ok:
                    if steps_needed == 1:
                        reason_parts.append("Direct verified service (no missing prerequisites)")
                    else:
                        reason_parts.append(f"{steps_needed}-step dependency chain")
                else:
                    reason_parts.append("Missing verified prerequisite service record or blocked cycle")

                sort_key = (
                    0 if mem.generated_during_application else (1 if svc_ok else 2),
                    steps_needed,
                    0 if mem.is_preferred else 1,
                    did,
                )
                alt_options.append(
                    (
                        sort_key,
                        AlternativePathOption(
                            document_type_id=did,
                            label=mem.label,
                            current_doc_status=mem.status,
                            steps_required=steps_needed,
                            is_recommended=False,
                            service_available=svc_ok or mem.generated_during_application,
                            generated_during_application=mem.generated_during_application,
                            summary_reason="; ".join(reason_parts),
                        ),
                        chain,
                    )
                )

            alt_options.sort(key=lambda x: x[0])
            needed_slots = max(1, grp.min_required - grp.satisfied_count)
            rec_doc_id: str | None = None
            rec_doc_label: str | None = None

            final_alts: list[AlternativePathOption] = []
            for idx, (_, opt, _) in enumerate(alt_options):
                is_rec = idx < needed_slots
                if idx == 0:
                    rec_doc_id = opt.document_type_id
                    rec_doc_label = opt.label
                if is_rec:
                    selected_target_docs.append((opt.document_type_id, grp.group_id))
                final_alts.append(opt.model_copy(update={"is_recommended": is_rec}))

            alt_recommendations.append(
                GroupAlternativeRecommendation(
                    group_id=grp.group_id,
                    group_title=grp.title,
                    recommended_document_id=rec_doc_id,
                    recommended_document_label=rec_doc_label,
                    alternatives=final_alts,
                )
            )

        # Deduplicate & topologically order all unmet tasks across selected target paths
        ordered_doc_ids: list[str] = []
        doc_to_groups: dict[str, set[str]] = {}
        doc_to_unblocked: dict[str, set[str]] = {}

        for target_did, gid in selected_target_docs:
            memo: dict[str, int] = {}
            chain, _, _, _ = trace_doc_requirements(target_did, [target_did], memo)
            for idx, step_did in enumerate(chain):
                if step_did not in ordered_doc_ids:
                    ordered_doc_ids.append(step_did)
                doc_to_groups.setdefault(step_did, set()).add(gid)
                if idx + 1 < len(chain):
                    doc_to_unblocked.setdefault(step_did, set()).add(chain[idx + 1])

        tasks_out: list[ResolutionTaskItem] = []
        unavailable_service_docs: list[str] = []
        blocked_count = 0

        for order_idx, did in enumerate(ordered_doc_ids, start=1):
            dtype = doc_types.get(did)
            mem = member_by_doc.get(did)
            doc_label = (
                mem.label
                if mem is not None
                else (
                    (dtype.labels.get(active_locale) or dtype.labels["en-IN"])
                    if dtype is not None
                    else did
                )
            )
            generated_flag = mem.generated_during_application if mem is not None else False
            svc_edge, rel_used = pick_service_edge_for_doc(did)
            svc_doc = prereq_services.get(svc_edge.to_node_id) if svc_edge else None

            # Gather supporting REQUIRES documents for this task
            direct_prereqs: list[str] = []
            for e in edges_from.get(_node_key("document_type", did), []):
                if e.relation == "REQUIRES" and e.to_node_type == "document_type":
                    direct_prereqs.append(e.to_node_id)
            if svc_doc is not None:
                for e in edges_from.get(_node_key("prerequisite_service", svc_doc.id), []):
                    if e.relation == "REQUIRES" and e.to_node_type == "document_type":
                        if e.to_node_id not in direct_prereqs:
                            direct_prereqs.append(e.to_node_id)

            prereq_labels: list[str] = []
            unmet_prereqs = False
            for p_id in direct_prereqs:
                if not is_done_cache.get(p_id, False):
                    unmet_prereqs = True
                if p_id in doc_types:
                    p_dt = doc_types[p_id]
                    prereq_labels.append(p_dt.labels.get(active_locale) or p_dt.labels["en-IN"])
                else:
                    prereq_labels.append(p_id)

            has_cycle_on_doc = any(did in cyc for cyc in cycles_detected)
            if generated_flag:
                action_rel: DependencyRelation | Any = "GENERATED_IN_APP"
                svc_avail = True
            elif svc_doc is not None:
                action_rel = rel_used or "ISSUED_BY"
                svc_avail = True
            else:
                action_rel = "NO_VERIFIED_SERVICE"
                svc_avail = False
                if did not in unavailable_service_docs:
                    unavailable_service_docs.append(did)

            task_status: Any = (
                "blocked"
                if (unmet_prereqs or has_cycle_on_doc or (not svc_avail and not generated_flag))
                else "available"
            )
            if task_status == "blocked":
                blocked_count += 1

            svc_title = (
                (svc_doc.title.get(active_locale) or svc_doc.title.get("en-IN"))
                if svc_doc is not None
                else None
            )
            timeline_txt = (
                (
                    svc_doc.known_timeline_text.get(active_locale)
                    or svc_doc.known_timeline_text.get("en-IN")
                )
                if svc_doc is not None
                else None
            )
            offline_txt = (
                (svc_doc.offline_channel.get(active_locale) or svc_doc.offline_channel.get("en-IN"))
                if svc_doc is not None
                else None
            )

            proc_steps: list[str] = []
            if svc_doc is not None:
                for st in steps_by_service.get(svc_doc.id, []):
                    st_title = st.title.get(active_locale) or st.title.get("en-IN")
                    st_desc = st.description.get(active_locale) or st.description.get("en-IN")
                    proc_steps.append(f"{st_title}: {st_desc}")

            src_refs: list[SchemeSourceReference] = []
            if svc_doc is not None:
                for s_id in svc_doc.source_version_ids:
                    if s_id in source_refs_lookup:
                        src_refs.append(source_refs_lookup[s_id])
            if not src_refs and dtype is not None:
                for s_id in dtype.source_version_ids:
                    if s_id in source_refs_lookup:
                        src_refs.append(source_refs_lookup[s_id])

            tasks_out.append(
                ResolutionTaskItem(
                    task_id=f"task_res_{did}",
                    order=order_idx,
                    target_document_id=did,
                    target_document_label=doc_label,
                    task_status=task_status,
                    action_relation=action_rel,
                    required_before_submission=not generated_flag,
                    generated_during_application=generated_flag,
                    service_available=svc_avail,
                    service_id=svc_doc.id if svc_doc else None,
                    service_title=svc_title,
                    jurisdiction=svc_doc.jurisdiction if svc_doc else None,
                    issuing_authority=(
                        svc_doc.issuer
                        if svc_doc is not None
                        else (dtype.issuer if dtype is not None else "Official Issuing Authority")
                    ),
                    official_url=svc_doc.official_url if svc_doc else None,
                    offline_channel=offline_txt,
                    known_fee_inr=svc_doc.known_fee_inr if svc_doc else None,
                    known_timeline_text=timeline_txt,
                    application_procedure=proc_steps,
                    prerequisite_document_ids=direct_prereqs,
                    prerequisite_document_labels=prereq_labels,
                    unblocked_target_ids=sorted(doc_to_unblocked.get(did, set())),
                    group_ids=sorted(doc_to_groups.get(did, set())),
                    source_references=src_refs,
                    voice_explanation=_task_voice_text(
                        locale=active_locale,
                        order=order_idx,
                        doc_label=doc_label,
                        relation=action_rel,
                        service_title=svc_title,
                        prereq_labels=prereq_labels,
                        generated_in_app=generated_flag,
                        service_available=svc_avail,
                        timeline=timeline_txt,
                    ),
                )
            )

        # Build visual DAG nodes & edges (including satisfied/resolved nodes + edges)
        rec_doc_set = {did for did, _ in selected_target_docs} | set(ordered_doc_ids)
        nodes_map: dict[str, DependencyGraphNode] = {}
        edges_view: list[DependencyGraphEdgeView] = []

        for grp in reqs.groups:
            if grp.applicability == "not_applicable":
                continue
            gnode_id = _node_key("document_group", grp.group_id)
            g_status: NodeVisualStatus = "resolved" if grp.is_group_satisfied else "missing"
            nodes_map[gnode_id] = DependencyGraphNode(
                node_id=gnode_id,
                node_type="document_group",
                ref_id=grp.group_id,
                label=grp.title,
                status=g_status,
                required_before_submission=True,
                generated_during_application=False,
                is_recommended_path=not grp.is_group_satisfied,
            )
            for mem in grp.members:
                dnode_id = _node_key("document_type", mem.document_type_id)
                t_match = next(
                    (t for t in tasks_out if t.target_document_id == mem.document_type_id), None
                )
                d_status: NodeVisualStatus = (
                    "resolved"
                    if mem.status == "CONFIRMED_PRESENT"
                    else (
                        "blocked"
                        if t_match and t_match.task_status == "blocked"
                        else ("available" if t_match else "missing")
                    )
                )
                nodes_map[dnode_id] = DependencyGraphNode(
                    node_id=dnode_id,
                    node_type="document_type",
                    ref_id=mem.document_type_id,
                    label=mem.label,
                    status=d_status,
                    required_before_submission=not mem.generated_during_application,
                    generated_during_application=mem.generated_during_application,
                    is_recommended_path=mem.document_type_id in rec_doc_set,
                )
                edges_view.append(
                    DependencyGraphEdgeView(
                        edge_id=f"grp_{grp.group_id}__{mem.document_type_id}",
                        from_node_id=gnode_id,
                        to_node_id=dnode_id,
                        relation="REQUIRES",
                        in_recommended_path=mem.document_type_id in rec_doc_set,
                        is_cycle_edge=False,
                    )
                )

        # Ensure prerequisite docs + services referenced by edges are represented as nodes
        for did in ordered_doc_ids:
            dnode_id = _node_key("document_type", did)
            if dnode_id not in nodes_map and did in doc_types:
                dt = doc_types[did]
                t_match = next((t for t in tasks_out if t.target_document_id == did), None)
                nodes_map[dnode_id] = DependencyGraphNode(
                    node_id=dnode_id,
                    node_type="document_type",
                    ref_id=did,
                    label=dt.labels.get(active_locale) or dt.labels["en-IN"],
                    status=(
                        "resolved"
                        if is_done_cache.get(did, False)
                        else ("blocked" if t_match and t_match.task_status == "blocked" else "available")
                    ),
                    required_before_submission=True,
                    generated_during_application=False,
                    is_recommended_path=True,
                )

        for ed in edges:
            fk = _node_key(ed.from_node_type, ed.from_node_id)
            tk = _node_key(ed.to_node_type, ed.to_node_id)
            if fk not in nodes_map:
                continue
            if ed.to_node_type == "prerequisite_service" and ed.to_node_id in prereq_services:
                svc = prereq_services[ed.to_node_id]
                if tk not in nodes_map:
                    nodes_map[tk] = DependencyGraphNode(
                        node_id=tk,
                        node_type="prerequisite_service",
                        ref_id=svc.id,
                        label=svc.title.get(active_locale) or svc.title.get("en-IN") or svc.id,
                        status="available",
                        required_before_submission=True,
                        generated_during_application=False,
                        is_recommended_path=ed.from_node_id in rec_doc_set,
                        official_url=svc.official_url,
                    )
            elif ed.to_node_type == "document_type" and ed.to_node_id in doc_types:
                dt = doc_types[ed.to_node_id]
                if tk not in nodes_map:
                    nodes_map[tk] = DependencyGraphNode(
                        node_id=tk,
                        node_type="document_type",
                        ref_id=dt.id,
                        label=dt.labels.get(active_locale) or dt.labels["en-IN"],
                        status="resolved" if is_done_cache.get(dt.id, False) else "missing",
                        required_before_submission=True,
                        generated_during_application=False,
                        is_recommended_path=ed.from_node_id in rec_doc_set,
                    )

            if tk in nodes_map:
                is_cyc = any(
                    ed.from_node_id in cyc and ed.to_node_id in cyc for cyc in cycles_detected
                )
                edges_view.append(
                    DependencyGraphEdgeView(
                        edge_id=ed.id,
                        from_node_id=fk,
                        to_node_id=tk,
                        relation=ed.relation,
                        in_recommended_path=(
                            ed.from_node_id in rec_doc_set or ed.to_node_id in rec_doc_set
                        ),
                        is_cycle_edge=is_cyc or (ed.id in cycle_edge_ids),
                    )
                )

        return DependencyResolutionResponse(
            session_id=session_doc.id,
            locale=active_locale,
            scheme_id=reqs.scheme_id,
            scheme_version_id=reqs.scheme_version_id,
            scheme_title=reqs.scheme_title,
            readiness_summary=reqs.summary,
            tasks=tasks_out,
            completed_tasks_skipped_count=completed_count,
            before_submission_doc_ids=before_submission_docs,
            generated_in_app_doc_ids=generated_in_app_docs,
            alternative_recommendations=alt_recommendations,
            graph_nodes=list(nodes_map.values()),
            graph_edges=edges_view,
            cycles_detected=cycles_detected,
            unavailable_service_doc_ids=unavailable_service_docs,
            voice_summary_text=_overall_voice_summary(
                locale=active_locale,
                scheme_title=reqs.scheme_title,
                pending_count=len(tasks_out),
                blocked_count=blocked_count,
                unavailable_count=len(unavailable_service_docs),
            ),
            disclaimer=_RESOLUTION_DISCLAIMER,
        )
