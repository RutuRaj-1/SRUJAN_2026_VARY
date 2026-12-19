# JANSETU AI — Pre-Implementation UI/UX Audit

**Audit Date:** 2026-12-18  
**Environment:** Vite Production Preview (`http://127.0.0.1:4173`) + FastAPI (`127.0.0.1:8012`) + Isolated Firestore Emulator (`demo-jansetu-ai`, seeded `40` `e2e_*` fixtures)  
**Viewports Inspected in Chromium:** `320x640`, `375x812`, `768x1024`, `1280x800` across `/` and all 7 journey stages (`/need`, `/eligibility`, `/schemes`, `/apply`, `/documents`, `/review`, `/follow-up`)

---

## 1. Captured Pre-Redesign Screenshots & Measured Baseline

- **Mobile (`375x812`) Home (`/`):** [before_home_mobile_375.png](file:///C:/Users/bhome/.gemini/antigravity/brain/1773e26e-4bd1-4055-b926-dd116a20eb19/audit_screenshots/before_home_mobile_375.png) (full scroll height: `6,171px`)
- **Mobile (`375x812`) Need Results:** [before_need_results_mobile_375.png](file:///C:/Users/bhome/.gemini/antigravity/brain/1773e26e-4bd1-4055-b926-dd116a20eb19/audit_screenshots/before_need_results_mobile_375.png)
- **Tablet (`768x1024`) Home (`/`):** [before_home_tablet_768.png](file:///C:/Users/bhome/.gemini/antigravity/brain/1773e26e-4bd1-4055-b926-dd116a20eb19/audit_screenshots/before_home_tablet_768.png) (full scroll height: `4,908px`)
- **Desktop (`1280x800`) Home (`/`):** [before_home_desktop_1280.png](file:///C:/Users/bhome/.gemini/antigravity/brain/1773e26e-4bd1-4055-b926-dd116a20eb19/audit_screenshots/before_home_desktop_1280.png) (full scroll height: `3,181px`)

| Viewport / Route | Viewport Width | Document Height | Header + Step Nav Height | Horizontal Overflow | Elements Beyond Viewport Width |
|---|---:|---:|---:|---:|---:|
| `/` at `320x640` | `320px` | `6,730px` | `194 + 116 = 310px` (`48%` of fold) | `0px` (hidden via `clip`) | `10+` inside horizontal scroll strips |
| `/` at `375x812` | `375px` | `6,171px` | `160 + 116 = 276px` (`34%` of fold) | `0px` | `10+` (`தமிழ்` clipped, `ગુજરાતી` & `All languages` off-screen) |
| `/` at `768x1024` | `768px` | `4,908px` | `175 + 184 = 358px` | `0px` | `0` (all stage pills truncated `...`) |
| `/` at `1280x800` | `1280px` | `3,181px` | `128 + 131 = 259px` | `0px` | `0` (all 7 stage nav labels truncated `...`) |
| `/apply` at `375x812` | `375px` | `1,474px` | `160 + 116 = 276px` | **`4px` overflow (`379 > 375`)** | `10+` |

---

## 2. Prioritized Defect Inventory & Root Causes

### D01 — Oversized Multi-Row Chrome & Clipped Language/Stage Strips
- **Affected Files:** `frontend/src/components/layout/AppLayout.tsx`, `frontend/src/components/ui/ProgressIndicator.tsx`, `frontend/src/components/ui/HealthBadge.tsx`
- **Observed Symptoms:** Sticky `<header>` wraps onto 3 stacked rows on mobile (`194px` at `320px`, `160px` at `375px`), plus a second sticky-like `116px–184px` horizontal step card box directly below (`276px–358px` total chrome). The 7-language inline strip clips `தமிழ்` and hides `ગુજરાતી` + `All languages` inside an unscrolled `overflow-x-auto` track. On tablet and desktop (`768px` and `1280px`), every 7-step pill truncates (`Need Identi... 01`, `Eligibility As...`). Permanent technical badges (`v0.1.0`, `No Active Session`, `Service Online`, `01..07` codes) consume primary real estate.
- **Root Cause:** Putting all 7 inline locale buttons, modal button, session badge, reset button, PWA install CTA, and full health/version badge directly inside `<header>`, paired with a permanent 7-tile `grid-cols-7` step strip box.

### D02 — Card-Inside-Card Nesting & Excessive Above-the-Fold Cognitive Load on `/` and `/need`
- **Affected Files:** `frontend/src/pages/NeedIntake/NeedIntakePage.tsx`, `frontend/src/components/ui/ConversationLayout.tsx`, `frontend/src/components/VoiceRecorder/VoiceRecorder.tsx`
- **Observed Symptoms:** Root `/` stretches to **`6,171px` on mobile** and **`3,181px` on desktop**. Citizens see a large hero title, `0 candidate(s) retrieved` status badge, card header (`Stage 1 — Understand Your Need // LIVE DISCOVERY // REVIEW-GATED`), an inner assistant bubble box, a second large `AudioPlayer` container, a huge `Voice Input (Sarvam STT) (English)` card containing 2 side-by-side radio boxes and a full-width green `● Speak (Record)` button, consent + voice toggle footer, and then a sticky bottom composer — BEFORE reaching 5 massive domain cards (each with `01..05` monospace pills + underlined category buttons + quoted italic cards + buttons), 7 duplicated step cards, voice/privacy cards, and the QR install section.
- **Root Cause:** Landing marketing cards, explanatory prose, voice mode switchers, and conversation history all stack inside one sprawling container (`max-w-[1380px]`) without progressive disclosure ("How It Works" sheet) or conversational centering (`~800px`).

### D03 — Undersized Interactive Touch Targets (`< 44px / 48px`)
- **Affected Files:** `AppLayout.tsx`, `HealthBadge.tsx`, `NeedIntakePage.tsx`, `AudioPlayer.tsx`, `VoiceRecorder.tsx`
- **Observed Symptoms:** Audit measured `33–38px` tall header locale & `HealthBadge` pills, `16px` tall inline buttons (`SOCIAL WELFARE`, `ENERGY & EV`), and `16x16px` bare `<input type="checkbox">` targets on the first screen.
- **Root Cause:** Overriding `Button` heights with `!min-h-[38px]` / `!py-1.5` and rendering bare unpadded checkboxes/link buttons without `44px–48px` hit targets.

### D04 — Duplicate Conversational Assistants & Competing Sticky Composer Footprint
- **Affected Files:** `AppLayout.tsx` (`LazyStageAssistantPanel`), `StageAssistantPanel.tsx`, `ConversationLayout.tsx`, `VoiceRecorder.tsx`
- **Observed Symptoms:** On `/` mobile, `VoiceRecorder` renders inside the scrollable area while `composerFooterPre` + sticky `<form>` (`border-t sticky bottom-0`) stack below, creating disconnected voice vs text controls. On Steps 2–7 (`/eligibility` .. `/follow-up`), a full heavy `StageAssistantPanel` (with a second rail `id: sess_...`, confirmed facts counter, review badge, `AudioPlayer`, `VoiceRecorder`, and form) appends permanently below every page, adding visual bloat.
- **Root Cause:** Embedding `VoiceRecorder` inside the scrollable turn list rather than integrating Mic (dictation) & Voice Conversation triggers directly inside one unified composer bar, and rendering `StageAssistantPanel` permanently inline instead of an on-demand compact drawer/sheet.

### D05 — Horizontal Overflow (`4px`) & Unnecessary Truncation / Raw Identifiers on Downstream Screens
- **Affected Files:** `frontend/src/index.css`, `ApplicationGuidePage.tsx`, `SchemeCard.tsx`, `EligibilityPage.tsx`, `ReadinessReviewPage.tsx`, `FollowUpPage.tsx`
- **Observed Symptoms:** `/apply` measured `4px` horizontal overflow at `375x812` (`scrollWidth: 379`). Multiple screens (`PageHeader`, `SchemeCard`, `ReadinessReviewPage`, `ApplicationGuidePage`, `FollowUpPage`) display raw technical version strings (`scheme_version_id`, `LIVE DISCOVERY // REVIEW-GATED`), uppercase `font-mono` badges, or dense multi-grid walls instead of one calm primary action at a time (e.g., `EligibilityPage` mixes the current question with answered-fact edit summary grids and scores; `SchemeCard` renders 5 stacked metadata zones before benefit/CTA; `FollowUpPage` puts raw technical status grids alongside event forms).
- **Root Cause:** Fixed/non-wrapping `font-mono` badges without `min-w-0` / `break-words`, `overflow-x: clip` hiding underlying layout overflows on `body`, and card layouts stretching full desktop `max-w-7xl` width (`1280px+`).
