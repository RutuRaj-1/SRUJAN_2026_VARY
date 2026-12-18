"""Cross-collection integrity, canonical ID, version, and synthetic isolation validators."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalogue import (
    DomainDoc,
    QuestionFieldDoc,
    SchemeDoc,
    SchemeLocalizationDoc,
    SchemeVersionDoc,
    SourceVersionDoc,
)
from app.schemas.documents import (
    ApplicationStepDoc,
    DependencyEdgeDoc,
    DocumentGroupDoc,
    DocumentGroupMemberDoc,
    DocumentTypeDoc,
    PrerequisiteServiceDoc,
)
from app.schemas.enums import SupportedLocale
from app.schemas.rules import (
    EligibilityRuleDoc,
    extract_rule_field_keys,
    extract_rule_source_version_ids,
)


class CatalogueIntegrityError(ValueError):
    """Raised when a catalogue bundle violates uniqueness, reference, or version rules."""


def build_scheme_version_id(scheme_id: str, revision: int) -> str:
    """Build deterministic canonical ID for a scheme version."""
    return f"{scheme_id}__v{revision}"


def build_source_version_id(source_id: str, version: int) -> str:
    """Build deterministic canonical ID for a source version."""
    return f"{source_id}__v{version}"


def build_localization_id(scheme_version_id: str, locale: SupportedLocale) -> str:
    """Build deterministic canonical ID for a localized scheme copy."""
    return f"{scheme_version_id}__{locale.replace('-', '_')}"


def build_group_member_id(group_id: str, document_type_id: str) -> str:
    """Build deterministic canonical ID for a document group membership."""
    return f"{group_id}__{document_type_id}"


def build_session_fact_id(session_id: str, fact_key: str) -> str:
    """Build deterministic canonical ID for a session fact."""
    return f"{session_id}__{fact_key}"


def build_document_check_id(session_id: str, document_type_id: str) -> str:
    """Build deterministic canonical ID for a session document check."""
    return f"{session_id}__{document_type_id}"


def _index_unique(items: list, collection_name: str) -> dict[str, object]:
    index: dict[str, object] = {}
    for item in items:
        if item.id in index:
            raise CatalogueIntegrityError(
                f"Duplicate canonical ID '{item.id}' in '{collection_name}'."
            )
        index[item.id] = item
    return index


class CatalogueBundle(BaseModel):
    """Validated snapshot of interrelated catalogue collections."""

    model_config = ConfigDict(extra="forbid")

    domains: list[DomainDoc] = Field(default_factory=list)
    source_versions: list[SourceVersionDoc] = Field(default_factory=list)
    schemes: list[SchemeDoc] = Field(default_factory=list)
    scheme_versions: list[SchemeVersionDoc] = Field(default_factory=list)
    scheme_localizations: list[SchemeLocalizationDoc] = Field(default_factory=list)
    fields: list[QuestionFieldDoc] = Field(default_factory=list)
    eligibility_rules: list[EligibilityRuleDoc] = Field(default_factory=list)
    document_types: list[DocumentTypeDoc] = Field(default_factory=list)
    document_groups: list[DocumentGroupDoc] = Field(default_factory=list)
    document_group_members: list[DocumentGroupMemberDoc] = Field(default_factory=list)
    prerequisite_services: list[PrerequisiteServiceDoc] = Field(default_factory=list)
    dependency_edges: list[DependencyEdgeDoc] = Field(default_factory=list)
    application_steps: list[ApplicationStepDoc] = Field(default_factory=list)

    def validate_integrity(self, *, allow_synthetic: bool = False) -> None:
        """Verify canonical IDs, references, version constraints, and synthetic isolation."""
        domain_ids = _index_unique(self.domains, "domains")
        source_map = _index_unique(self.source_versions, "source_versions")
        scheme_map = _index_unique(self.schemes, "schemes")
        version_map = _index_unique(self.scheme_versions, "scheme_versions")
        _index_unique(self.scheme_localizations, "scheme_localizations")
        field_map = _index_unique(self.fields, "fields")
        _index_unique(self.eligibility_rules, "eligibility_rules")
        doc_type_map = _index_unique(self.document_types, "document_types")
        doc_group_map = _index_unique(self.document_groups, "document_groups")
        _index_unique(self.document_group_members, "document_group_members")
        prereq_map = _index_unique(self.prerequisite_services, "prerequisite_services")
        _index_unique(self.dependency_edges, "dependency_edges")
        step_map = _index_unique(self.application_steps, "application_steps")

        if not allow_synthetic:
            for collection_name, items in (
                ("source_versions", self.source_versions),
                ("schemes", self.schemes),
                ("scheme_versions", self.scheme_versions),
                ("scheme_localizations", self.scheme_localizations),
                ("fields", self.fields),
                ("eligibility_rules", self.eligibility_rules),
                ("document_types", self.document_types),
                ("document_groups", self.document_groups),
                ("document_group_members", self.document_group_members),
                ("prerequisite_services", self.prerequisite_services),
                ("dependency_edges", self.dependency_edges),
                ("application_steps", self.application_steps),
            ):
                for item in items:
                    if getattr(item, "is_synthetic", False):
                        raise CatalogueIntegrityError(
                            f"Synthetic record '{item.id}' in '{collection_name}' cannot enter published catalogue."
                        )

        # Source version uniqueness and supersedes chain
        seen_source_versions: set[tuple[str, int]] = set()
        for sv in self.source_versions:
            pair = (sv.source_id, sv.version)
            if pair in seen_source_versions:
                raise CatalogueIntegrityError(
                    f"Duplicate source version ({sv.source_id}, v{sv.version})."
                )
            seen_source_versions.add(pair)
            if sv.supersedes_id:
                prev = source_map.get(sv.supersedes_id)
                if not isinstance(prev, SourceVersionDoc):
                    raise CatalogueIntegrityError(
                        f"SourceVersion '{sv.id}' supersedes missing '{sv.supersedes_id}'."
                    )
                if prev.source_id != sv.source_id or prev.version >= sv.version:
                    raise CatalogueIntegrityError(
                        f"SourceVersion '{sv.id}' must supersede an older version of '{sv.source_id}'."
                    )

        # Schemes -> Domains & active_version_id
        seen_slugs: set[str] = set()
        for scheme in self.schemes:
            if scheme.canonical_slug in seen_slugs:
                raise CatalogueIntegrityError(
                    f"Duplicate scheme canonical_slug '{scheme.canonical_slug}'."
                )
            seen_slugs.add(scheme.canonical_slug)
            if domain_ids and scheme.primary_domain_id not in domain_ids:
                raise CatalogueIntegrityError(
                    f"Scheme '{scheme.id}' references missing domain '{scheme.primary_domain_id}'."
                )
            if scheme.active_version_id:
                active_ver = version_map.get(scheme.active_version_id)
                if not isinstance(active_ver, SchemeVersionDoc):
                    raise CatalogueIntegrityError(
                        f"Scheme '{scheme.id}' active_version_id '{scheme.active_version_id}' not found."
                    )
                if active_ver.scheme_id != scheme.id:
                    raise CatalogueIntegrityError(
                        f"Scheme '{scheme.id}' active_version_id '{active_ver.id}' belongs to '{active_ver.scheme_id}'."
                    )

        # Scheme versions -> Schemes, Sources, revision uniqueness
        seen_scheme_revisions: set[tuple[str, int]] = set()
        for sv_doc in self.scheme_versions:
            if sv_doc.scheme_id not in scheme_map:
                raise CatalogueIntegrityError(
                    f"SchemeVersion '{sv_doc.id}' references missing scheme '{sv_doc.scheme_id}'."
                )
            rev_pair = (sv_doc.scheme_id, sv_doc.revision)
            if rev_pair in seen_scheme_revisions:
                raise CatalogueIntegrityError(
                    f"Duplicate scheme revision ({sv_doc.scheme_id}, r{sv_doc.revision})."
                )
            seen_scheme_revisions.add(rev_pair)
            for sid in sv_doc.source_version_ids:
                src = source_map.get(sid)
                if not isinstance(src, SourceVersionDoc):
                    raise CatalogueIntegrityError(
                        f"SchemeVersion '{sv_doc.id}' references missing source '{sid}'."
                    )
                if sv_doc.coverage_status in ("REVIEWED_DISCOVERY", "WORKFLOW_READY"):
                    if src.approval_state != "APPROVED":
                        raise CatalogueIntegrityError(
                            f"Published SchemeVersion '{sv_doc.id}' cannot cite unapproved source '{sid}'."
                        )

        # Scheme localizations
        for loc in self.scheme_localizations:
            if loc.scheme_version_id not in version_map:
                raise CatalogueIntegrityError(
                    f"SchemeLocalization '{loc.id}' references missing scheme_version '{loc.scheme_version_id}'."
                )
            for sid in loc.source_version_ids:
                if sid not in source_map:
                    raise CatalogueIntegrityError(
                        f"SchemeLocalization '{loc.id}' references missing source '{sid}'."
                    )

        # Question fields -> Sources
        for qf in self.fields:
            for sid in qf.source_version_ids:
                if sid not in source_map:
                    raise CatalogueIntegrityError(
                        f"QuestionField '{qf.id}' references missing source '{sid}'."
                    )

        # Eligibility rules -> SchemeVersion, Sources, Fields in AST
        for rule in self.eligibility_rules:
            if rule.scheme_version_id not in version_map:
                raise CatalogueIntegrityError(
                    f"EligibilityRule '{rule.id}' references missing scheme_version '{rule.scheme_version_id}'."
                )
            if rule.source_version_id not in source_map:
                raise CatalogueIntegrityError(
                    f"EligibilityRule '{rule.id}' references missing source '{rule.source_version_id}'."
                )
            for fk in extract_rule_field_keys(rule.expression):
                if fk not in field_map:
                    raise CatalogueIntegrityError(
                        f"EligibilityRule '{rule.id}' references unknown field_key '{fk}'."
                    )
            for ast_sid in extract_rule_source_version_ids(rule.expression):
                if ast_sid not in source_map:
                    raise CatalogueIntegrityError(
                        f"EligibilityRule '{rule.id}' AST references missing source '{ast_sid}'."
                    )

        # Document types, groups, members
        for dt in self.document_types:
            for sid in dt.source_version_ids:
                if sid not in source_map:
                    raise CatalogueIntegrityError(
                        f"DocumentType '{dt.id}' references missing source '{sid}'."
                    )

        for dg in self.document_groups:
            if dg.scheme_version_id not in version_map:
                raise CatalogueIntegrityError(
                    f"DocumentGroup '{dg.id}' references missing scheme_version '{dg.scheme_version_id}'."
                )
            if dg.source_version_id not in source_map:
                raise CatalogueIntegrityError(
                    f"DocumentGroup '{dg.id}' references missing source '{dg.source_version_id}'."
                )
            if dg.condition_expression is not None:
                for fk in extract_rule_field_keys(dg.condition_expression):
                    if fk not in field_map:
                        raise CatalogueIntegrityError(
                            f"DocumentGroup '{dg.id}' condition references unknown field '{fk}'."
                        )

        for member in self.document_group_members:
            if member.group_id not in doc_group_map:
                raise CatalogueIntegrityError(
                    f"DocumentGroupMember '{member.id}' references missing group '{member.group_id}'."
                )
            if member.document_type_id not in doc_type_map:
                raise CatalogueIntegrityError(
                    f"DocumentGroupMember '{member.id}' references missing document_type '{member.document_type_id}'."
                )

        # Prerequisite services & dependency edges
        for ps in self.prerequisite_services:
            for sid in ps.source_version_ids:
                if sid not in source_map:
                    raise CatalogueIntegrityError(
                        f"PrerequisiteService '{ps.id}' references missing source '{sid}'."
                    )

        node_registries = {
            "document_type": doc_type_map,
            "document_group": doc_group_map,
            "prerequisite_service": prereq_map,
            "scheme_version": version_map,
            "application_step": step_map,
        }
        for edge in self.dependency_edges:
            if edge.source_version_id not in source_map:
                raise CatalogueIntegrityError(
                    f"DependencyEdge '{edge.id}' references missing source '{edge.source_version_id}'."
                )
            if edge.from_node_id not in node_registries[edge.from_node_type]:
                raise CatalogueIntegrityError(
                    f"DependencyEdge '{edge.id}' missing from_node '{edge.from_node_type}:{edge.from_node_id}'."
                )
            if edge.to_node_id not in node_registries[edge.to_node_type]:
                raise CatalogueIntegrityError(
                    f"DependencyEdge '{edge.id}' missing to_node '{edge.to_node_type}:{edge.to_node_id}'."
                )

        # Application steps
        for step in self.application_steps:
            if step.source_version_id not in source_map:
                raise CatalogueIntegrityError(
                    f"ApplicationStep '{step.id}' references missing source '{step.source_version_id}'."
                )
            parent_registry = (
                version_map if step.parent_type == "scheme_version" else prereq_map
            )
            if step.parent_id not in parent_registry:
                raise CatalogueIntegrityError(
                    f"ApplicationStep '{step.id}' references missing parent '{step.parent_type}:{step.parent_id}'."
                )
            for dep_id in step.depends_on_step_ids:
                if dep_id not in step_map:
                    raise CatalogueIntegrityError(
                        f"ApplicationStep '{step.id}' depends on missing step '{dep_id}'."
                    )
