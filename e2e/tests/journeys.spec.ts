import { expect, test } from "@playwright/test";

test.describe("JANSETU AI End-to-End Journeys (All 8 Screens + Live FastAPI + Firestore Emulator)", () => {
  test("Journey 1: Senior Citizen Pension with Marathi start, missing income resolution, submission confirmation & session resume", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));

    const tStart = Date.now();
    await page.goto("/");
    const welcomeDialog = page.locator('[role="dialog"]');
    await expect(welcomeDialog).toBeVisible();
    for (const langLabel of ["मराठी", "हिन्दी", "English", "বাংলা", "తెలుగు", "தமிழ்", "ગુજરાતી"]) {
      await expect(welcomeDialog).toContainText(langLabel);
    }
    const firstLoadMs = Date.now() - tStart;

    // Verify modal responsive layout on mobile (375x812), tablet (768x1024), desktop (1280x800)
    await page.setViewportSize({ width: 375, height: 812 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
    ).toBe(false);
    await page.setViewportSize({ width: 768, height: 1024 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
    ).toBe(false);
    await page.setViewportSize({ width: 1280, height: 800 });

    // Pick Marathi in welcome modal -> Continue reveals Screen 0 without creating a session yet
    await welcomeDialog.locator('button[lang="mr-IN"]').click();
    await welcomeDialog.getByRole("button", { name: /पुढे जा/ }).click();
    await expect(welcomeDialog).toBeHidden();

    await expect(page.locator("h1")).toBeVisible();
    for (const langLabel of ["मराठी", "हिन्दी", "English", "বাংলা", "తెలుగు", "தமிழ்", "ગુજરાતી"]) {
      await expect(page.locator("main")).toContainText(langLabel);
    }

    // Accessibility & keyboard sanity checks on Screen 0
    await expect(page.locator("main#main-content")).toBeVisible();
    await expect(page.locator('[role="progressbar"]').first()).toBeVisible();

    // Check mobile (375x812), tablet (768x1024) & desktop (1280x800) zero-overflow responsiveness on Screen 0
    await page.setViewportSize({ width: 375, height: 812 });
    const mobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(mobileOverflow).toBe(false);
    const mobileMenu = page.locator('button[aria-controls="mobile-nav-drawer"]');
    await expect(mobileMenu).toBeVisible();
    await mobileMenu.click();
    await expect(page.locator("#mobile-nav-drawer")).toBeVisible();
    await mobileMenu.click();

    await page.setViewportSize({ width: 768, height: 1024 });
    const tabletOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(tabletOverflow).toBe(false);

    await page.setViewportSize({ width: 1280, height: 800 });
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(desktopOverflow).toBe(false);

    // Start session in Marathi
    await page.getByRole("button", { name: /मराठी/ }).first().click();
    const checkboxes = page.locator('input[type="checkbox"]');
    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();
    await page.locator('button[type="submit"]').click();

    // Stage 1: /need -> search senior citizen pension; DRAFT must remain hidden
    await expect(page).toHaveURL(/\/need$/);
    const needBox = page.locator("textarea").first();
    await needBox.fill("मला ज्येष्ठ नागरिक पेन्शन योजना हवी आहे");
    await page.locator('button[type="submit"]').first().click();

    await expect(page.locator("body")).toContainText("ई२ई श्रावण बाळ ज्येष्ठ नागरिक पेन्शन");
    await expect(page.locator("body")).not.toContainText("E2E HIDDEN UNREVIEWED DRAFT PENSION");

    // Proceed to /eligibility and wait for initial adaptive questions
    const qInitResp = page.waitForResponse(
      (res) => res.url().includes("/api/v1/eligibility/questions") && res.status() === 200
    );
    await page.getByRole("button", { name: /पात्रता|Eligibility/i }).last().click();
    await expect(page).toHaveURL(/\/eligibility$/);
    await qInitResp;
    await expect(page.locator("main")).toContainText(/e2e_age|e2e_income/);

    // Answer e2e_income (15000) & e2e_age (68) in whichever adaptive order they appear
    for (let step = 0; step < 3; step += 1) {
      const hasInput = (await page.locator('main input[type="number"]').count()) > 0;
      if (!hasInput) break;

      const mainText = (await page.locator("main").textContent()) ?? "";
      if (mainText.includes("e2e_age")) {
        await page.locator('main input[type="number"]').first().fill("68");
      } else if (mainText.includes("e2e_income")) {
        await page.locator('main input[type="number"]').first().fill("15000");
      } else {
        break;
      }
      const ansResp = page.waitForResponse(
        (res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200
      );
      await page.getByRole("button", { name: /उत्तर निश्चित करा|Confirm/i }).first().click();
      await ansResp;
    }

    await expect(page.locator("main")).toContainText("1");
    await page.getByRole("button", { name: /योजना तपशिलाकडे पुढे जा|बाकी वगळून योजना पहा|Proceed to Scheme Details/i }).click();
    await expect(page).toHaveURL(/\/schemes$/);

    // Stage 3: /schemes -> inspect details, close cleanly, select Shravan Bal pension
    await expect(page.locator("main")).toContainText("ई२ई श्रावण बाळ ज्येष्ठ नागरिक पेन्शन");
    await page.getByRole("button", { name: /संपूर्ण तपशील पहा|View Complete Details/i }).first().click();
    await expect(page.locator("main")).toContainText("Maharashtra Social Justice Dept");
    await page.getByRole("button", { name: /यादीकडे परत जा|Back to Shortlist/i }).first().click();
    await expect(page.locator("main")).not.toContainText("Maharashtra Social Justice Dept");
    await page
      .getByRole("button", { name: /ही योजना निवडा|FIRESTORE मध्ये निवडलेली|Select This Scheme|SELECTED IN FIRESTORE/i })
      .first()
      .click();
    await expect(page.locator("main")).toContainText(/निवडलेली|SELECTED/i);

    await page.getByRole("button", { name: /अर्ज मार्गदर्शनाकडे पुढे जा|Proceed to Application Guidance/i }).first().click();
    await expect(page).toHaveURL(/\/apply$/);

    // Stage 4: /apply -> sees missing Income Certificate obstacle blocking step 1, routes to /documents
    await expect(page.locator("main")).toContainText(/पूर्व-अटी|प्रलंबित|prerequisite/i);
    await page.getByRole("button", { name: /कागदपत्रे पूर्ण करा|Resolve Prerequisites/i }).first().click();
    await expect(page).toHaveURL(/\/documents$/);

    // Stage 5: /documents -> verify Dependency Graph service appears, confirm Income Certificate available
    await expect(page.locator("main")).toContainText("आपले सरकार उत्पन्न दाखला सेवा");
    await page.getByRole("button", { name: /उपलब्ध निश्चित करा|Confirm Available/i }).first().click();
    await expect(page.locator("main")).toContainText("100%");

    // Return to /apply -> Plan automatically recomputes & unblocks steps
    await page.getByRole("button", { name: /अर्ज मार्गदर्शनाकडे परत|Back to Application/i }).click();
    await expect(page).toHaveURL(/\/apply$/);
    await expect(page.locator("main")).not.toContainText("प्रलंबित कागदपत्र पूर्व-अटी आहेत");

    // Confirm Step 1 & Step 2 complete manually
    const t1 = page.waitForResponse(
      (res) => res.url().includes("/api/v1/plans/") && res.request().method() === "PATCH" && res.status() === 200
    );
    await page.getByRole("button", { name: /पूर्ण झाल्याची पुष्टी|Confirm Task Complete/i }).first().click();
    await t1;
    const t2 = page.waitForResponse(
      (res) => res.url().includes("/api/v1/plans/") && res.request().method() === "PATCH" && res.status() === 200
    );
    await page.getByRole("button", { name: /पूर्ण झाल्याची पुष्टी|Confirm Task Complete/i }).first().click();
    await t2;
    const reviewBtn = page.getByRole("button", { name: /अंतिम तपासणीकडे जा|Proceed to Readiness Review/i });
    await expect(reviewBtn).toBeEnabled();

    // Proceed to /review
    await reviewBtn.click();
    await expect(page).toHaveURL(/\/review$/);
    await expect(page.locator("main")).toContainText(/अर्ज करण्यासाठी सज्ज|READY TO SUBMIT/i);

    // Explicit submission confirmation with Aadhaar-like number -> must mask cleanly & never store raw 12 digits!
    await page.locator("#submission-ref-input").fill("123456789012");
    await page.locator('main input[type="checkbox"]').check();
    await page.getByRole("button", { name: /अर्ज सादरीकरण नोंदवा|Confirm Citizen Submission/i }).click();

    // Stage 7: /follow-up -> masked reference + CITIZEN-REPORTED + reload resumption + switch to English
    await expect(page).toHaveURL(/\/follow-up$/);
    await expect(page.locator("main")).toContainText("XXXX-XXXX-9012");
    await expect(page.locator("main")).not.toContainText("123456789012");
    await expect(page.locator("main")).toContainText(/नागरिकाने नोंदवलेले|CITIZEN-REPORTED/i);

    await page.reload();
    await expect(page.locator('[role="dialog"]')).toHaveCount(0);
    await expect(page.locator("main")).toContainText("XXXX-XXXX-9012");

    // Reopen welcome modal from header mid-session, switch to English, close via Escape cleanly
    await page.locator('button:visible', { hasText: /सर्व भाषा|सभी भाषाएँ|All languages/i }).first().click();
    await expect(page.locator('[role="dialog"]')).toBeVisible();
    await page.locator('[role="dialog"] button[lang="en-IN"]').click();
    await page.keyboard.press("Escape");
    await expect(page.locator('[role="dialog"]')).toBeHidden();
    await expect(page.locator("main")).toContainText("E2E Shravan Bal Senior Citizen Pension");

    // Verify switching into a newly added regional script preserves confirmed status + machine-translation banner
    await page.getByRole("button", { name: /বাংলা/ }).first().click();
    await expect(page.locator("body")).toContainText("মেশিন অনুবাদে");
    await expect(page.locator("main")).toContainText("XXXX-XXXX-9012");
    expect(consoleErrors).toEqual([]);
    console.log(`[E2E PERF] Journey 1 initial load: ${firstLoadMs} ms`);
  });

  test("Journey 2: Student Scholarship with answer correction, document alternative, copilot & session deletion", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));

    await page.goto("/");
    await page.evaluate(() => window.localStorage.clear());
    await page.reload();

    // First-visit welcome modal -> choose English & Continue
    const j2Dialog = page.locator('[role="dialog"]');
    await expect(j2Dialog).toBeVisible();
    await j2Dialog.locator('button[lang="en-IN"]').click();
    await j2Dialog.getByRole("button", { name: /Continue/i }).click();
    await expect(j2Dialog).toBeHidden();

    // Start in English
    await page.getByRole("button", { name: "English" }).first().click();
    const checkboxes = page.locator('input[type="checkbox"]');
    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/need$/);

    // Search student scholarship
    await page.locator("textarea").first().fill("tuition fee scholarship Maharashtra student");
    await page.locator('button[type="submit"]').first().click();
    await expect(page.locator("main")).toContainText("E2E Rajarshi Shahu Tuition Scholarship");

    await page.getByRole("button", { name: /Proceed to Eligibility/i }).click();
    await expect(page).toHaveURL(/\/eligibility$/);

    // Answer e2e_income = 950000 -> short-circuits scholarship AND pension to FAIL; then correct to 450000 to unlock e2e_stream
    await expect(page.locator("main")).toContainText(/e2e_income|e2e_stream/);
    const firstText = (await page.locator("main").textContent()) ?? "";
    if (firstText.includes("e2e_income") && (await page.locator('main input[type="number"]').count()) > 0) {
      await page.locator('main input[type="number"]').first().fill("950000");
      const r1 = page.waitForResponse((res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200);
      await page.getByRole("button", { name: /Confirm & Save Answer/i }).click();
      await r1;
    }

    // Correct annual income from 950000 -> 450000 using Correct Answer flow
    await expect(page.locator("main")).toContainText("950000");
    await page.getByRole("button", { name: "Correct Answer" }).first().click();
    await page.locator('main input[type="number"]').first().fill("450000");
    const fixResp = page.waitForResponse((res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200);
    await page.getByRole("button", { name: /Save Corrected Answer|Confirm & Save Answer/i }).click();
    await fixResp;
    await expect(page.locator("main")).toContainText("450000");

    // Now answer e2e_stream -> Technical (and skip e2e_age if surfaced)
    for (let i = 0; i < 2; i += 1) {
      const text = (await page.locator("main").textContent()) ?? "";
      if (text.includes("e2e_stream")) {
        await page.getByRole("radio", { name: /Technical/i }).first().click();
        const r = page.waitForResponse((res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200);
        await page.getByRole("button", { name: /Confirm & Save Answer/i }).click();
        await r;
      } else if (text.includes("e2e_age")) {
        await page.getByRole("button", { name: /I Don't Know/i }).click();
        await page.waitForTimeout(250);
      } else {
        break;
      }
    }

    await page.getByRole("button", { name: /Proceed to Scheme Details|Skip Remaining/i }).click();
    await expect(page).toHaveURL(/\/schemes$/);

    await page
      .getByRole("button", { name: /Select This Scheme|SELECTED IN FIRESTORE/i })
      .first()
      .click();
    await page.getByRole("button", { name: /Proceed to Application Guidance/i }).first().click();
    await expect(page).toHaveURL(/\/apply$/);

    // Jump to /documents and satisfy residency group via ALTERNATIVE document (Maharashtra Ration Card)
    await page.getByRole("button", { name: /Open Document Resolver/i }).first().click();
    await expect(page).toHaveURL(/\/documents$/);

    const confirmButtons = page.getByRole("button", { name: "Confirm Available" });
    await confirmButtons.nth(1).click(); // Maharashtra Ration Card!
    await expect(page.locator("main")).toContainText("ALL MANDATORY GROUPS READY");

    // Open Shared Stage Copilot drawer and verify grounded Q&A
    await page.getByRole("button", { name: /Open Stage Copilot/i }).click();
    const copilotBox = page.locator("section[aria-label*='COPILOT' i] textarea").last();
    await copilotBox.fill("Are my documents ready?");
    const copilotResp = page.waitForResponse(
      (res) => res.url().includes("/api/v1/conversation/message") && res.status() === 200
    );
    await page.locator("section[aria-label*='COPILOT' i] button[type='submit']").last().click();
    await copilotResp;
    await expect(page.locator("main")).toContainText("E2E Rajarshi Shahu Tuition Scholarship");

    // Complete mandatory step in /apply, skip optional info step, submit on /review, append status event on /follow-up
    await page.getByRole("button", { name: /Back to Application Guidance/i }).click();
    await expect(page).toHaveURL(/\/apply$/);
    const taskPatch = page.waitForResponse(
      (res) => res.url().includes("/api/v1/plans/") && res.request().method() === "PATCH" && res.status() === 200
    );
    await page.getByRole("button", { name: "Confirm Task Complete" }).first().click();
    await taskPatch;
    const j2ReviewBtn = page.getByRole("button", { name: /Proceed to Readiness Review/i });
    await expect(j2ReviewBtn).toBeEnabled();

    await j2ReviewBtn.click();
    await expect(page).toHaveURL(/\/review$/);
    await page.locator("#submission-ref-input").fill("MHA2026998877");
    await page.locator('main input[type="checkbox"]').check();
    await page.getByRole("button", { name: /Confirm Citizen Submission/i }).click();
    await expect(page).toHaveURL(/\/follow-up$/);
    await expect(page.locator("main")).toContainText("MHA***8877");

    // Append citizen self-reported correction status event
    await page.locator("#followup-new-ref").fill("COR2026776655");
    await page.getByRole("button", { name: /Record Self-Reported Status Event/i }).click();
    await expect(page.locator("main")).toContainText("COR***6655");

    // Finally verify Clear & Start New Session purges session cleanly back to /
    await page.getByRole("button", { name: /Clear & Start New Session/i }).first().click();
    await expect(page).toHaveURL(/\/$/);
    expect(consoleErrors).toEqual([]);
  });
});
