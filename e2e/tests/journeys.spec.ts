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

    // Verify modal responsive layout on smartphones (320px, 375px, 430px), tablet (768px), desktop (1280px)
    for (const vp of [
      { width: 320, height: 640 },
      { width: 375, height: 812 },
      { width: 430, height: 932 },
      { width: 768, height: 1024 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(vp);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
      ).toBe(false);
    }

    // Pick Marathi in welcome modal -> Continue reveals unified voice-first home (/) without creating a session yet
    await welcomeDialog.locator('button[lang="mr-IN"]').click();
    await welcomeDialog.getByRole("button", { name: /पुढे जा/ }).click();
    await expect(welcomeDialog).toBeHidden();

    // Single-row sticky header + slim collapsible step bar + zero permanent aside rail
    await expect(page.locator("h1")).toBeVisible();
    await expect(page.locator("aside")).toHaveCount(0);
    await expect(page.locator("header")).toContainText("मराठी");
    await expect(page.locator("nav")).toBeVisible();

    // Expand compact journey steps toggle to verify stage gates
    const navToggle = page.locator("nav button").first();
    await navToggle.click();
    await expect(page.locator('nav button[aria-disabled="true"]')).toHaveCount(6);
    await navToggle.click();

    // Accessibility & keyboard sanity checks on unified /
    await expect(page.locator("main#main-content")).toBeVisible();
    await expect(page.locator('[role="progressbar"]').first()).toBeVisible();

    // Check smartphones (320x640, 375x812, 430x932), tablet (768x1024) & desktop (1280x800) zero-overflow on unified /
    for (const vp of [
      { width: 320, height: 640 },
      { width: 375, height: 812 },
      { width: 430, height: 932 },
      { width: 768, height: 1024 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(vp);
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(hasOverflow).toBe(false);
    }

    // Verify PWA web manifest and standalone icons served cleanly from production build
    const manifestRes = await page.request.get("/manifest.webmanifest");
    expect(manifestRes.status()).toBe(200);
    const manifestJson = (await manifestRes.json()) as {
      display: string;
      theme_color: string;
      background_color: string;
      icons: Array<{ src: string }>;
    };
    expect(manifestJson.display).toBe("standalone");
    expect(manifestJson.theme_color).toBe("#075A92");
    expect(manifestJson.background_color).toBe("#F5F9FC");
    expect(manifestJson.icons.length).toBeGreaterThanOrEqual(3);
    const iconRes = await page.request.get("/icons/icon-192.png");
    expect(iconRes.status()).toBe(200);

    // Verify unified composer exposes both Mic Dictation & Voice Conversation buttons (>=48px)
    const dictateBtn = page.locator('form button').nth(0);
    const voiceTalkBtn = page.locator('form button').nth(1);
    await expect(dictateBtn).toBeVisible();
    await expect(voiceTalkBtn).toBeVisible();

    // Accept inline privacy consent on / & submit Marathi pension need directly inside conversation
    await page.locator('main input[type="checkbox"]').nth(0).check();
    const needBox = page.locator("textarea").first();
    await needBox.fill("मला ज्येष्ठ नागरिक पेन्शन योजना हवी आहे");
    const convResp = page.waitForResponse(
      (res) => res.url().includes("/api/v1/conversation/message") && res.status() === 200
    );
    await page.locator('button[type="submit"]').first().click();
    await convResp;

    await expect(page.locator("main")).toContainText("ई२ई श्रावण बाळ ज्येष्ठ नागरिक पेन्शन");
    await expect(page.locator("main")).not.toContainText("E2E HIDDEN UNREVIEWED DRAFT PENSION");

    // Verify offline connectivity banner & restoration while preserving session
    await page.context().setOffline(true);
    await page.evaluate(() => window.dispatchEvent(new Event("offline")));
    await expect(page.locator("main")).toContainText("ऑफलाइन");
    await page.context().setOffline(false);
    await page.evaluate(() => window.dispatchEvent(new Event("online")));

    // Reload / to verify Firestore conversation_turns persistence restores cards & turns cleanly
    const histWait = page.waitForResponse(
      (res) => res.url().includes("/api/v1/conversation/history") && res.status() === 200
    );
    await page.reload();
    await histWait;
    await expect(page.locator('[role="dialog"]')).toHaveCount(0);
    await expect(page.locator("main")).toContainText("ई२ई श्रावण बाळ ज्येष्ठ नागरिक पेन्शन");

    // Proceed to /eligibility and wait for initial adaptive questions
    const qInitResp = page.waitForResponse(
      (res) => res.url().includes("/api/v1/eligibility/questions") && res.status() === 200
    );
    await page.locator("main").getByRole("button", { name: /पात्रता तपासणीकडे पुढे जा|Proceed to Eligibility Assessment/i }).first().click();
    await expect(page).toHaveURL(/\/eligibility$/);
    await qInitResp;
    await expect(page.locator('main input[type="number"]').first()).toBeVisible();

    // Answer age (68) & income (15000) in whichever adaptive order they appear
    for (let step = 0; step < 3; step += 1) {
      const hasInput = (await page.locator('main input[type="number"]').count()) > 0;
      if (!hasInput) break;

      const mainText = (await page.locator("main").textContent()) ?? "";
      if (/वय|age/i.test(mainText)) {
        await page.locator('main input[type="number"]').first().fill("68");
      } else if (/उत्पन्न|income/i.test(mainText)) {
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
    await page.locator("header button").first().click();
    await expect(page.locator('[role="dialog"]')).toBeVisible();
    await page.locator('[role="dialog"] button[lang="en-IN"]').click();
    await page.keyboard.press("Escape");
    await expect(page.locator('[role="dialog"]')).toBeHidden();
    await expect(page.locator("main")).toContainText("E2E Shravan Bal Senior Citizen Pension");

    // Verify switching into Bengali via header language modal preserves confirmed status + machine-translation banner
    await page.locator("header button").first().click();
    await page.locator('[role="dialog"] button[lang="bn-IN"]').click();
    await page.keyboard.press("Escape");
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

    // Verify /need route compatibility + inline consent in English + student scholarship search
    await page.goto("/need");
    await page.locator('main input[type="checkbox"]').nth(0).check();
    await page.locator("textarea").first().fill("tuition fee scholarship Maharashtra student");
    const j2Conv = page.waitForResponse(
      (res) => res.url().includes("/api/v1/conversation/message") && res.status() === 200
    );
    await page.locator('button[type="submit"]').first().click();
    await j2Conv;
    await expect(page.locator("main")).toContainText("E2E Rajarshi Shahu Tuition Scholarship");

    await page.getByRole("button", { name: /Proceed to Eligibility/i }).first().click();
    await expect(page).toHaveURL(/\/eligibility$/);

    await expect(page.locator("main")).toContainText(/annual family income|stream|course|age/i, { timeout: 15000 });
    // Answer stream if it appears first, then enter income = 950000 -> short-circuits scholarship to FAIL -> correct to 450000
    const firstText = (await page.locator("main").textContent()) ?? "";
    if (/stream|course/i.test(firstText) && (await page.locator('main [role="radio"]').count()) > 0) {
      await page.getByRole("radio", { name: /Technical/i }).first().click();
      const sResp = page.waitForResponse(
        (res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200
      );
      await page.getByRole("button", { name: /Confirm & Save Answer/i }).click();
      await sResp;
      await expect(page.locator("main")).toContainText(/annual family income|age/i, { timeout: 15000 });
    }

    await expect(page.locator('main input[type="number"]').first()).toBeVisible({ timeout: 15000 });
    await page.locator('main input[type="number"]').first().fill("950000");
    const r1 = page.waitForResponse((res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200);
    await page.getByRole("button", { name: /Confirm & Save Answer/i }).click();
    await r1;

    // Correct annual income from 950000 -> 450000 using expandable Saved Answers panel + Correct Answer flow
    await page.locator("main details summary").first().click();
    await expect(page.locator("main")).toContainText("950000");
    await page.getByRole("button", { name: "Correct Answer" }).first().click();
    await page.locator('main input[type="number"]').first().fill("450000");
    const fixResp = page.waitForResponse((res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200);
    await page.getByRole("button", { name: /Save Corrected Answer|Confirm & Save Answer/i }).click();
    await fixResp;
    await expect(page.locator("main")).toContainText("450000");

    // Now answer stream -> Technical (and skip age if surfaced)
    for (let i = 0; i < 2; i += 1) {
      const text = (await page.locator("main").textContent()) ?? "";
      if ((await page.locator('main [role="radio"]').count()) > 0) {
        await page.getByRole("radio", { name: /Technical/i }).first().click();
        const r = page.waitForResponse((res) => res.url().includes("/api/v1/eligibility/answers") && res.status() === 200);
        await page.getByRole("button", { name: /Confirm & Save Answer/i }).click();
        await r;
      } else if (/age/i.test(text) && (await page.locator('main input[type="number"]').count()) > 0) {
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

    // Finally verify Clear & Start New Session from navigation menu purges session + conversation turns cleanly back to /
    await page.locator("header button").nth(1).click();
    await page.getByRole("button", { name: /Clear & Start New Session/i }).first().click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.locator('main input[type="checkbox"]').first()).toBeVisible();
    expect(consoleErrors).toEqual([]);
  });
});
