# Soft Civic Minimalism UI/UX Design System & Architectural Blueprint

**Design Philosophy:** **Soft Civic Minimalism** — calm light-sky canvases (`#F5F9FC`), crisp white cards (`#FFFFFF`), selected sky highlights (`#E3F2FD`), soft hairline borders (`#CAD9E4`), subtle diffused ambient elevation shadows, `10–16px` friendly rounded corners, approachable human-first typography (**Space Grotesk** + multi-script **Noto Sans**), and prominent accessible **Teal (`#0D6862`)** voice controls designed for Indian citizens across desktop, tablet, and mobile.

---

## 1. Core Design Principles & Visual Identity

1. **Calm Approachability Over Stark Rigidity:** Replace heavy black outlines, `0px` corners, and harsh offset shadows with `1px`–`1.5px` subtle borders (`#CAD9E4`), ambient slate-navy shadows, and generous whitespace (`p-4`/`p-6`) that lowers cognitive load for first-time citizens.
2. **Smooth 10–16px Geometry:**
   - **Buttons, Inputs, Badges & Language Chips (`10px` / `--radius-button`):** Friendly, legible interactive targets without pill bloat or harsh square edges.
   - **Standard Cards & Callouts (`12px` / `--radius-card`):** Clean separation over the `#F5F9FC` canvas.
   - **Elevated Panels, Drawers & Audio Consoles (`16px` / `--radius-panel`):** Soft hierarchy for primary workflows and copilot workspaces.
3. **Human-First Multilingual Typography:**
   - **Primary Sans (`font-sans`):** `'Space Grotesk'`, `'Noto Sans Devanagari'`, `'Noto Sans Bengali'`, `'Noto Sans Telugu'`, `'Noto Sans Tamil'`, `'Noto Sans Gujarati'`, `system-ui`, `sans-serif`. Used for headings, navigation, status pills, buttons, card titles, and descriptions in natural sentence/title case (avoiding jarring ALL-CAPS technical jargon).
   - **Monospace (`font-mono`):** `'JetBrains Mono'` reserved strictly for reference codes, masked IDs (`XXXX-XXXX-9012`), rupee amounts, and version strings (`v1`).
4. **Teal-Anchored Voice Accessibility (`#0D6862`):** Voice recording triggers, active playback consoles, spoken guidance panels, and audio status pills consistently use `#0D6862` accents with `#A8E6DB` soft mint highlights so citizens immediately recognize where to speak or listen.
5. **High-Contrast WCAG Semantics:** Preserve clear AAA/AA text contrast (`#1B365D` primary navy on `#FFFFFF` / `#F5F9FC` / `#E3F2FD`, `#475569` secondary slate, `#785300` on `#FFF4B5` amber notices, `#0D6862` on `#A8E6DB` mint readiness badges, and `#B91C1C` on `#FEE2E2` alerts), pairing color with descriptive text labels and icons rather than color alone.

---

## 2. Design Tokens Reference

### 2.1 Color Palette (`frontend/src/index.css` `@theme` & `:root`)

| CSS Token | Hex Value | Visual Role | Usage Guidelines |
|---|---|---|---|
| `--color-brand-navy` | `#1B365D` | Brand Navy / Primary Ink | Headings, primary copy, dark utility pills, active nav focus text |
| `--color-primary` | `#075A92` | Primary Civic Blue | Primary CTAs, active step completion, focus outlines (`2px`), active links |
| `--color-secondary` | `#0D6862` | Secondary Voice & Success Teal | Voice recording/playback triggers, current step indicator, `PASS` / verified readiness |
| `--color-background` | `#F5F9FC` | Soft Canvas | Global page canvas, sidebar background, subtle nested inset zones |
| `--color-surface` | `#FFFFFF` | Card Surface | Scheme cards, question cards, checklists, form controls |
| `--color-surface-highlight` | `#E3F2FD` | Selected / Interactive Highlight | Selected language/option cards, hover fills, neutral chips |
| `--color-border` | `#CAD9E4` | Hairline Structural Border | Subtle card outlines, dividers, input edges (`1px`–`1.5px`) |
| `--color-sky` | `#94CAF0` | Sky Accent | Active border focus ring accent, soft badge outlines |
| `--color-mint` | `#A8E6DB` | Mint Accent | Verified ready badges, voice-listening surface highlight |
| `--color-yellow` | `#FFF4B5` | Soft Warning / Notice Surface | Caution banners, unconfirmed OCR/voice drafts, machine-translation disclosure |
| `--color-text-secondary` | `#475569` | Secondary Slate | Helper captions, breadcrumbs, secondary labels |
| `--color-error` | `#B91C1C` | Accessible Alert Red | Validation errors, destructive confirmation, `FAIL` unmet rule callouts |

### 2.2 Semantic Status & Pill States

| Semantic State | Surface | Ink | Border |
|---|---|---|---|
| `active` / Ready / Eligible | `bg-[#A8E6DB]/45` | `text-[#0D6862]` | `border border-[#0D6862]/30` |
| `prototype` / Draft Notice | `bg-[#FFF4B5]` | `text-[#785300]` | `border border-[#785300]/25` |
| `warning` / Action Needed | `bg-[#FFF4B5]` | `text-[#785300]` | `border border-[#785300]/35` |
| `error` / Unmet / Alert | `bg-[#FEE2E2]` | `text-[#B91C1C]` | `border border-[#B91C1C]/30` |
| `not_configured` / Unavailable | `bg-[#F5F9FC]` | `text-[#475569]` | `border border-[#CAD9E4]` |
| `neutral` | `bg-[#E3F2FD]` | `text-[#1B365D]` | `border border-[#CAD9E4]` |

### 2.3 Elevation & Corners

- `--radius-button: 10px` — buttons, form inputs, tabs, inline language pills, badges.
- `--radius-card: 12px` — standard `Card`, `SchemeCard`, `QuestionCard`, `DocumentChecklist`, alerts.
- `--radius-panel: 16px` — drawers, `AudioPlayer` / `VoiceRecorder` consoles, highlighted onboarding panels.
- `--shadow-soft`: `0 2px 8px rgba(27, 54, 93, 0.06)` (cards & interactive controls).
- `--shadow-panel`: `0 6px 20px rgba(27, 54, 93, 0.08)` (selected/active panels & drawers).
- Respect `@media (prefers-reduced-motion: reduce)` by disabling transforms/pulse motion automatically.

---

## 3. Component & Journey Architecture Guidelines

- **Minimal Header & Horizontal Seven-Step Navigation (`AppLayout.tsx`, `ProgressIndicator.tsx`):** Clean sticky header without a permanent sidebar, housing brand identity, compact 7-locale switcher + `All languages` modal trigger (`LanguageSelectionModal`), session status/reset control, and `/api/v1/health` badge. Immediately below sits the horizontal 7-step navigation box (`01 Need` at `/` & `/need` through `07 Follow-up` at `/follow-up`) with capsule progress segments (`#075A92` completed, `#0D6862` current, `#FFFFFF` upcoming) and clear progression gates.
- **Unified Voice-First Home & Need Workspace (`NeedIntakePage.tsx`):** Combines first-time consent/preferences, localized `"What is your problem today?"` greeting, dual-mode voice console (**Voice Dictation** editable transcript + **Voice Conversation** auto-speak without mic/speaker overlap), persisted Firestore conversation stream (`conversation_turns` with inline `SchemeCard`s, clarifying questions, and next actions), and five calm explanatory sections below (About, Five Domains, 7-Step Process, Voice Accessibility, Privacy).
- **Voice Components (`VoiceRecorder.tsx`, `AudioPlayer.tsx`):** Rounded `12–16px` teal-accented cards (`border-[#0D6862]/25`), intuitive Record / Cancel / Stop & Transcribe / Play / Pause controls with `speechCoordination.ts` mutual exclusion between mic capture and TTS playback, and editable draft transcript box for dictation mode.
- **Stage Workspaces (`/need` through `/follow-up`):** Soft `#FFFFFF` cards separated by subtle `#CAD9E4` hairlines and generous vertical rhythm, clear citizen-language labels (avoiding internal code/enum strings in primary headings), expandable scheme details, intuitive dependency order cards, and non-fabricated `CITIZEN-REPORTED` timeline badges.
