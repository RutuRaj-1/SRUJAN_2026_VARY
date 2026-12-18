import { describe, expect, it } from "vitest";

import catalogueFixture from "../../data/fixtures/synthetic/synthetic_catalogue_bundle.json";
import sessionFixture from "../../data/fixtures/synthetic/synthetic_session_journey.json";
import type {
  DomainDoc,
  EligibilityRuleDoc,
  PlanDoc,
  SchemeVersionDoc,
  SessionDoc,
  StatusEventDoc,
} from "../src/types";

describe("TypeScript data model contracts", () => {
  it("aligns with synthetic catalogue and session fixtures", () => {
    const domains: DomainDoc[] = catalogueFixture.bundle.domains as DomainDoc[];
    const schemeVersions: SchemeVersionDoc[] = catalogueFixture.bundle
      .scheme_versions as unknown as SchemeVersionDoc[];
    const rules: EligibilityRuleDoc[] = catalogueFixture.bundle
      .eligibility_rules as unknown as EligibilityRuleDoc[];

    expect(catalogueFixture.is_synthetic).toBe(true);
    expect(domains).toHaveLength(5);
    expect(schemeVersions[0]?.coverage_status).toBe("DRAFT");
    expect(schemeVersions[0]?.is_synthetic).toBe(true);
    expect(rules[0]?.expression.node_type).toBe("logical");

    const session = sessionFixture.session as unknown as SessionDoc;
    const plan = sessionFixture.plan as unknown as PlanDoc;
    const events = sessionFixture.status_events as unknown as StatusEventDoc[];

    expect(session.locale).toBe("mr-IN");
    expect(plan.status).toBe("BLOCKED");
    expect(events[0]?.provenance).toBe("system_derived");
  });
});
