"""Unit tests for controlled review, publishing, transactions, freshness, and stats."""

from datetime import date, datetime, timezone
import json
from pathlib import Path
from typing import Any

from google.api_core.exceptions import Aborted
from pydantic import ValidationError
import pytest

from app.config import Settings
from app.ingestion.extractor import extract_html_scheme
from app.ingestion.fetcher import compute_sha256_hex
from app.ingestion.manifest import SourceManifest, SourceManifestEntry, save_manifest
from app.ingestion.normalizer import DraftCatalogueRecord, normalize_to_draft_record
from app.ingestion.publisher import (
    PublishingTransitionError,
    ReviewedCatalogueRecord,
    VersionConflictError,
    assert_valid_coverage_transition,
    compute_catalogue_stats,
    detect_catalogue_anomalies,
    flag_anomalies_as_stale,
    import_reviewed_catalogue,
    import_reviewed_records_transactional,
    promote_draft_to_reviewed,
    transition_published_status,
    write_reviewed_record,
)
from app.repositories.errors import RepositoryAccessError
from app.repositories.firebase_client import FirestoreClientManager
from app.repositories.firestore import FirestoreRepository
from app.schemas.catalogue import JurisdictionSpec, QuestionFieldDoc, QuestionOption
from app.schemas.documents import ApplicationStepDoc
from app.schemas.integrity import CatalogueIntegrityError
from app.schemas.rules import ComparisonRuleNode, EligibilityRuleDoc
from app.security.boundary import AccessContext
from tests.unit.test_firestore_repository import _FakeFirestoreClient


def _make_repo() -> tuple[FirestoreRepository, _FakeFirestoreClient]:
    settings = Settings(_env_file=None, firestore_emulator_host="127.0.0.1:8088")
    manager = FirestoreClientManager(settings)
    fake_client = _FakeFirestoreClient()
    manager._client = fake_client  # noqa: SLF001 - unit test injection
    return FirestoreRepository(manager), fake_client


def _make_draft(
    *,
    source_id: str = "mh_edu_01",
    url: str = "https://mahadbt.maharashtra.gov.in/scheme/postmatric",
    domain: str = "education",
    title: str = "Maharashtra Post-Matric Support",
    revision: int = 1,
) -> tuple[DraftCatalogueRecord, SourceManifest]:
    html = (
        f"<html><body><h1>{title}</h1>"
        "<h2>Overview</h2><p>Official state education assistance programme.</p>"
        "<h2>Benefits</h2><p>Tuition support up to Rs. 20000.</p></body></html>"
    ).encode("utf-8")
    checksum = compute_sha256_hex(html)
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
    entry = SourceManifestEntry(
        source_id=source_id,
        canonical_url=url,
        issuing_authority="Social Justice & Education Dept, MH",
        document_title=title,
        domain=domain,  # type: ignore[arg-type]
        jurisdiction=JurisdictionSpec(level="state", state_codes=["MH"]),
        beneficiary_type="student",
        application_channel="official_portal",
        content_checksum=checksum,
    )
    manifest = SourceManifest(sources=[entry])
    extracted = extract_html_scheme(
        html,
        source_id=source_id,
        source_version_id=f"{source_id}__v1",
        source_url=url,
        checksum=checksum,
        extracted_at=ts,
    )
    draft = normalize_to_draft_record(
        extracted,
        entry,
        content_checksum=checksum,
        retrieved_at=ts,
        scheme_revision=revision,
    )
    return draft, manifest


def _workflow_artifacts(
    reviewed_sv_id: str,
    source_version_id: str,
) -> tuple[list[QuestionFieldDoc], list[EligibilityRuleDoc], list[ApplicationStepDoc]]:
    field = QuestionFieldDoc(
        id="state_of_residence",
        fact_key="state_of_residence",
        value_type="enum",
        prompts={
            "mr-IN": "निवास राज्य कोणते?",
            "hi-IN": "निवास राज्य कौन सा है?",
            "en-IN": "State of residence?",
        },
        options=[
            QuestionOption(
                value="MH",
                labels={"mr-IN": "महाराष्ट्र", "hi-IN": "महाराष्ट्र", "en-IN": "Maharashtra"},
            )
        ],
        source_version_ids=[source_version_id],
    )
    rule = EligibilityRuleDoc(
        id=f"rule_{reviewed_sv_id}",
        scheme_version_id=reviewed_sv_id,
        coverage_level="complete",
        source_version_id=source_version_id,
        reason_code="STATE_MH_ONLY",
        expression=ComparisonRuleNode(
            rule_id="r_state",
            field_key="state_of_residence",
            op="EQ",
            value="MH",
            source_version_id=source_version_id,
            reason_code="STATE_MH_ONLY",
        ),
    )
    step = ApplicationStepDoc(
        id=f"step_{reviewed_sv_id}_1",
        parent_type="scheme_version",
        parent_id=reviewed_sv_id,
        step_number=1,
        title={"mr-IN": "नोंदणी", "hi-IN": "पंजीकरण", "en-IN": "Register"},
        description={
            "mr-IN": "अधिकृत पोर्टलवर नोंदणी करा.",
            "hi-IN": "आधिकारिक पोर्टल पर पंजीकरण करें।",
            "en-IN": "Register on official portal.",
        },
        completion_criteria={
            "mr-IN": "नोंदणी पूर्ण",
            "hi-IN": "पंजीकरण पूर्ण",
            "en-IN": "Registration completed",
        },
        source_version_id=source_version_id,
    )
    return [field], [rule], [step]


def test_state_transitions_and_unauthorized_publishing_blocked() -> None:
    assert_valid_coverage_transition("DRAFT", "REVIEWED_DISCOVERY")
    assert_valid_coverage_transition("REVIEWED_DISCOVERY", "WORKFLOW_READY")
    assert_valid_coverage_transition("WORKFLOW_READY", "STALE")
    assert_valid_coverage_transition("STALE", "ARCHIVED")

    with pytest.raises(PublishingTransitionError):
        assert_valid_coverage_transition("ARCHIVED", "WORKFLOW_READY")
    with pytest.raises(PublishingTransitionError):
        assert_valid_coverage_transition("DRAFT", "STALE")

    draft, manifest = _make_draft()
    reviewed_at = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)

    # Editors and citizens cannot publish
    for role in ("editor", "citizen"):
        ctx = AccessContext(
            actor_role=role,  # type: ignore[arg-type]
            session_id="sess-1" if role == "citizen" else None,
        )
        with pytest.raises(RepositoryAccessError):
            promote_draft_to_reviewed(
                draft,
                ctx,
                reviewer_id="rev_01",
                reviewed_at=reviewed_at,
                target_status="REVIEWED_DISCOVERY",
                manifest=manifest,
            )


def test_incomplete_records_and_synthetic_records_cannot_publish(tmp_path: Path) -> None:
    draft, manifest = _make_draft()
    reviewer_ctx = AccessContext(actor_role="reviewer", owner_id="rev_01")
    reviewed_at = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)

    # WORKFLOW_READY without eligibility_rules or application_steps fails validation
    with pytest.raises(ValidationError, match="eligibility_rule"):
        promote_draft_to_reviewed(
            draft,
            reviewer_ctx,
            reviewer_id="rev_01",
            reviewed_at=reviewed_at,
            target_status="WORKFLOW_READY",
            manifest=manifest,
        )

    # Missing evidence fails publishing
    no_evidence_draft = draft.model_copy(update={"field_evidence": {}})
    with pytest.raises(PublishingTransitionError, match="field_evidence"):
        promote_draft_to_reviewed(
            no_evidence_draft,
            reviewer_ctx,
            reviewer_id="rev_01",
            reviewed_at=reviewed_at,
            target_status="REVIEWED_DISCOVERY",
            manifest=manifest,
        )

    # Synthetic record inside data/reviewed/ is rejected on import
    repo, _ = _make_repo()
    reviewed_dir = tmp_path / "reviewed" / "education"
    reviewed_dir.mkdir(parents=True)
    syn_file = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "synthetic" / "synthetic_catalogue_bundle.json"
    syn_payload = json.loads(syn_file.read_text(encoding="utf-8"))
    (reviewed_dir / "synthetic.json").write_text(json.dumps(syn_payload), encoding="utf-8")

    with pytest.raises(CatalogueIntegrityError, match="Synthetic"):
        import_reviewed_catalogue(tmp_path, repo, reviewer_ctx)


def test_transactional_idempotent_import_version_conflict_and_rollback(tmp_path: Path) -> None:
    draft, manifest = _make_draft()
    reviewer_ctx = AccessContext(actor_role="reviewer", owner_id="rev_01")
    reviewed_at = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
    fields, rules, steps = _workflow_artifacts(
        draft.scheme_version.id, draft.source_version.id
    )

    reviewed = promote_draft_to_reviewed(
        draft,
        reviewer_ctx,
        reviewer_id="rev_01",
        reviewed_at=reviewed_at,
        target_status="WORKFLOW_READY",
        manifest=manifest,
        fields=fields,
        eligibility_rules=rules,
        application_steps=steps,
    )

    (tmp_path / "sources").mkdir(parents=True)
    save_manifest(manifest, tmp_path / "sources" / "manifest.json")
    write_reviewed_record(reviewed, tmp_path)

    repo, fake_client = _make_repo()
    first = import_reviewed_catalogue(tmp_path, repo, reviewer_ctx)
    assert first.published_count == 1
    assert first.skipped_idempotent_count == 0
    assert len(first.audit_event_ids) == 1
    assert fake_client.collections["schemes"][reviewed.scheme.id]["active_version_id"] == reviewed.scheme_version.id

    # Re-importing identical reviewed record is idempotent (0 new writes, 0 duplicate errors)
    second = import_reviewed_catalogue(tmp_path, repo, reviewer_ctx)
    assert second.published_count == 0
    assert second.skipped_idempotent_count == 1
    assert len(fake_client.collections["audit"]) == 1

    # Conflicting immutable version payload raises VersionConflictError with no overwrite
    tampered_sv = reviewed.scheme_version.model_copy(
        update={"official_name": "Tampered Official Name"}
    )
    tampered_reviewed = reviewed.model_copy(update={"scheme_version": tampered_sv})
    with pytest.raises(VersionConflictError, match="Immutable SchemeVersion"):
        import_reviewed_records_transactional([tampered_reviewed], repo, reviewer_ctx)
    assert (
        fake_client.collections["scheme_versions"][reviewed.scheme_version.id]["official_name"]
        == reviewed.scheme_version.official_name
    )

    # New revision (v2) updates active_version_id while keeping v1 immutable
    draft_v2, manifest_v2 = _make_draft(revision=2)
    fields_v2, rules_v2, steps_v2 = _workflow_artifacts(
        draft_v2.scheme_version.id, draft_v2.source_version.id
    )
    reviewed_v2 = promote_draft_to_reviewed(
        draft_v2,
        reviewer_ctx,
        reviewer_id="rev_01",
        reviewed_at=datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc),
        target_status="WORKFLOW_READY",
        manifest=manifest_v2,
        fields=fields_v2,
        eligibility_rules=rules_v2,
        application_steps=steps_v2,
    )
    res_v2 = import_reviewed_records_transactional([reviewed_v2], repo, reviewer_ctx)
    assert res_v2.published_count == 1
    assert (
        fake_client.collections["schemes"][reviewed.scheme.id]["active_version_id"]
        == reviewed_v2.scheme_version.id
    )
    assert reviewed.scheme_version.id in fake_client.collections["scheme_versions"]
    assert reviewed_v2.scheme_version.id in fake_client.collections["scheme_versions"]


def test_failed_transaction_rolls_back_atomically() -> None:
    draft, manifest = _make_draft(
        source_id="energy_01",
        url="https://pmsuryaghar.gov.in/scheme",
        domain="energy_ev",
        title="Rooftop Solar Subsidy",
    )
    reviewer_ctx = AccessContext(actor_role="reviewer", owner_id="rev_01")
    reviewed = promote_draft_to_reviewed(
        draft,
        reviewer_ctx,
        reviewer_id="rev_01",
        reviewed_at=datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc),
        target_status="REVIEWED_DISCOVERY",
        manifest=manifest,
    )

    repo, fake_client = _make_repo()
    original_txn_fn = fake_client.transaction

    class _FailingCommitTxn:
        def __init__(self, inner: Any) -> None:
            self._inner = inner

        def __getattr__(self, name: str) -> Any:
            return getattr(self._inner, name)

        def _commit(self) -> None:
            raise Aborted("Simulated Firestore transaction commit failure")

    def _failing_transaction() -> Any:
        return _FailingCommitTxn(original_txn_fn())

    fake_client.transaction = _failing_transaction  # type: ignore[method-assign]

    with pytest.raises(Exception):
        import_reviewed_records_transactional([reviewed], repo, reviewer_ctx)

    # Zero partial writes left behind
    assert fake_client.collections.get("schemes", {}) == {}
    assert fake_client.collections.get("scheme_versions", {}) == {}
    assert fake_client.collections.get("audit", {}) == {}


def test_freshness_anomaly_detection_stale_flagging_and_catalogue_stats() -> None:
    draft, manifest = _make_draft(
        source_id="welfare_01",
        url="https://socialjustice.maharashtra.gov.in/senior",
        domain="social_welfare",
        title="Senior Citizen Support",
    )
    reviewer_ctx = AccessContext(actor_role="reviewer", owner_id="rev_01")
    reviewed = promote_draft_to_reviewed(
        draft,
        reviewer_ctx,
        reviewer_id="rev_01",
        reviewed_at=datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc),
        target_status="REVIEWED_DISCOVERY",
        manifest=manifest,
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 6, 30),
    )

    repo, _ = _make_repo()
    import_reviewed_records_transactional([reviewed], repo, reviewer_ctx)

    # Simulate upstream manifest checksum change
    manifest.sources[0].content_checksum = "new_upstream_checksum_999999999999"

    anomalies = detect_catalogue_anomalies(
        repo,
        reviewer_ctx,
        manifest=manifest,
        reviewed_records=[reviewed],
        as_of=date(2026, 12, 18),
    )
    reasons = {flag.reason for flag in anomalies.flags}
    assert "CHECKSUM_CHANGED" in reasons
    assert "SOURCE_EXPIRED" in reasons

    # Flag anomalies as STALE without overwriting original source checksum or title
    transitioned = flag_anomalies_as_stale(anomalies, repo, reviewer_ctx, operator_id="rev_01")
    assert len(transitioned) == 1
    assert transitioned[0].coverage_status == "STALE"

    stats = compute_catalogue_stats(repo, reviewer_ctx, freshness_report=anomalies)
    assert stats.unique_schemes_total == 1
    assert stats.unique_schemes_by_domain["social_welfare"] == 1
    assert stats.stale_count == 1
    assert stats.flagged_for_review_count == 1

    archived = transition_published_status(
        reviewed.scheme_version.id,
        "ARCHIVED",
        repo,
        reviewer_ctx,
        reason="Superseded scheme closed.",
    )
    assert archived.coverage_status == "ARCHIVED"


def test_workflow_extra_source_versions_promote_and_import_transactionally(tmp_path: Path) -> None:
    draft, manifest = _make_draft(source_id="mh_edu_primary", domain="education")
    reviewer_ctx = AccessContext(actor_role="reviewer", owner_id="rev_multi")
    reviewed_sv_id = draft.scheme_version.id
    fields, rules, steps = _workflow_artifacts(reviewed_sv_id, draft.source_version.id)

    extra_source = draft.source_version.model_copy(
        update={
            "id": "mh_aaple_cert__v1",
            "source_id": "mh_aaple_cert",
            "url": "https://aaplesarkar.mahaonline.gov.in/",
            "document_title": "Aaple Sarkar Certificate Issuance",
            "checksum": "b" * 64,
            "approval_state": "DRAFT",
            "reviewer_id": None,
            "reviewed_at": None,
        }
    )
    extra_step = ApplicationStepDoc(
        id="step_extra_aaple_1",
        parent_type="scheme_version",
        parent_id=reviewed_sv_id,
        step_number=2,
        title={
            "mr-IN": "आवश्यक प्रमाणपत्र मिळवा",
            "hi-IN": "आवश्यक प्रमाणपत्र प्राप्त करें",
            "en-IN": "Obtain prerequisite certificate",
        },
        description={
            "mr-IN": "आपले सरकार पोर्टलवरून आवश्यक प्रमाणपत्र तपासा किंवा मिळवा.",
            "hi-IN": "आपले सरकार पोर्टल से आवश्यक प्रमाणपत्र जांचें या प्राप्त करें।",
            "en-IN": "Verify or obtain certificate on Aaple Sarkar.",
        },
        completion_criteria={
            "mr-IN": "प्रमाणपत्र प्राप्त",
            "hi-IN": "प्रमाणपत्र प्राप्त",
            "en-IN": "Certificate issued",
        },
        depends_on_step_ids=[steps[0].id],
        expected_input_type="portal_action",
        official_deep_link="https://aaplesarkar.mahaonline.gov.in/",
        source_version_id=extra_source.id,
    )

    reviewed = promote_draft_to_reviewed(
        draft,
        reviewer_ctx,
        reviewer_id="rev_multi",
        reviewed_at=datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc),
        target_status="WORKFLOW_READY",
        manifest=manifest,
        extra_source_versions=[extra_source],
        fields=fields,
        eligibility_rules=rules,
        application_steps=[steps[0], extra_step],
    )
    assert len(reviewed.extra_source_versions) == 1
    assert reviewed.extra_source_versions[0].approval_state == "APPROVED"

    write_reviewed_record(reviewed, tmp_path)
    repo, fake_client = _make_repo()
    result = import_reviewed_catalogue(tmp_path, repo, reviewer_ctx, operator_id="rev_multi")
    assert result.published_count == 1
    assert extra_source.id in fake_client.collections["source_versions"]
    assert fake_client.collections["source_versions"][extra_source.id]["approval_state"] == "APPROVED"
