# JANSETU AI — Civic Conversational Minimalism Design System

**Design Philosophy:** **Civic Conversational Minimalism** — spacious pure white primary canvas (`#FFFFFF`), calm secondary light-sky wash (`#F5F9FC`), deep navy headings (`#1B365D`), Civic Blue primary actions (`#075A92`), Teal voice & positive readiness anchors (`#0D6862`), selected highlights (`#E3F2FD`), subtle hairline borders (`#CAD9E4`), an `8px` spatial rhythm, and `12–16px` rounded geometry designed for low cognitive load from `320px` smartphones up to `1920px` desktops.

---

## 1. Core Principles

1. **Conversation First, Chrome Second:** Keep global chrome minimal — one compact single-row sticky header (brand, language picker button, menu trigger) plus a sleek single-line active step bar & expandable 7-step navigator. Never consume a third of a mobile viewport with stacked badges, raw session IDs, or API versions.
2. **Low Cognitive Load via Progressive Disclosure:** Show one clear focus per step. Move platform background, 5-domain overviews, privacy details, PWA installation, and 7-step tutorials into a clean **How It Works** sheet/drawer rather than multi-thousand-pixel landing walls.
3. **Calm `8px` Spatial Rhythm & Restrained Surfaces:** Use `#FFFFFF` as primary page background, `#F5F9FC` as subtle container surface (bubbles, composer tray, grouped options, drawers), hairline `1px` borders (`#CAD9E4`), soft shadows (`0 2px 10px rgba(27,54,93,0.06)`), and consistent `12px–16px` corner radii (`100%` avoiding stacked cards-inside-cards).
4. **Voice-First Clarity (`#0D6862`):** Keep text input, **Mic Dictation** (STT -> editable text), and prominent **Voice Conversation** (two-way STT -> AI -> TTS) inside **one** unified bottom-anchored composer with explicit Listening, Processing, Speaking, Retry, and Cancel states and strict mutual exclusion between mic recording and speaker playback.
5. **Multilingual Regional Typography (`7` Locales):** Primary sans-serif stack pairs `'Space Grotesk'` with regional Google Noto Sans fonts (`'Noto Sans Devanagari'`, `'Noto Sans Bengali'`, `'Noto Sans Telugu'`, `'Noto Sans Tamil'`, `'Noto Sans Gujarati'`) with generous line height (`1.6–1.7`) so Indic conjuncts and matras never clip.

---

## 2. Design Tokens Reference (`frontend/src/index.css`)

| Role | Token | Value | Notes |
|---|---|---|---|
| **Primary Accent** | `--color-primary` | `#075A92` | Primary CTAs, focus rings, completed step progress, send button |
| **Brand & Heading Ink** | `--color-brand-navy` | `#1B365D` | Headings, wordmark, high-contrast body text |
| **Primary Canvas** | `--color-background` | `#FFFFFF` | Main viewport & uncluttered reading background |
| **Secondary Surface** | `--color-surface-secondary` | `#F5F9FC` | Assistant message bubbles, composer dock, input wells, sheets |
| **Positive / Voice Teal** | `--color-secondary` | `#0D6862` | Voice conversation trigger, listening/speaking states, `PASS` badges |
| **Selected Surface** | `--color-surface-highlight` | `#E3F2FD` | Active language card, checked options, user message bubble accent |
| **Hairline Border** | `--color-border` | `#CAD9E4` | Subtle `1px` card, divider, and input borders |
| **Secondary Slate Ink** | `--color-text-secondary` | `#475569` | Captions, muted metadata, timestamps |
| **Soft Amber Notice** | `--color-yellow` / `--color-warning` | `#FFF4B5` / `#785300` | Caution banners, unverified dates, machine-translation notices |
| **Accessible Alert Red** | `--color-error` | `#B91C1C` | Validation errors, unmet mandatory criteria, destructive actions |
| **Radius Scale** | `--radius-card` / `--radius-panel` | `12px` / `16px` | Consistent smooth rounding (`12px` controls/cards, `16px` panels/drawers) |

---

## 3. Layout & Responsive Architecture Rules

- **Mobile-First Breakpoints (`320px` -> `1920px`):** Root conversational workspace centers inside `max-w-[800px]` on tablet/desktop (`max-w-[960px]`–`1040px` only where side-by-side comparison tables or document/detail grids benefit). Never stretch paragraphs or chat inputs edge-to-edge on `1440px–1920px` screens.
- **Single Primary Scroll Flow:** Establish one primary document scroll container per route with dynamic viewport sizing (`min-height: 100vh; min-height: 100dvh;`) and `env(safe-area-inset-top)` / `env(safe-area-inset-bottom)`. Never rely on global `overflow-x: hidden` to hide layout bugs; enforce `min-width: 0; min-height: 0;` and `overflow-wrap: anywhere` on URLs and scheme names.
- **Touch Targets & Keyboard Resilience:** Every interactive composer action, answer option, modal tile, and header utility maintains at least `44px–48px` hit targets (`min-h-[48px]` inside the primary composer & choice buttons) with zero fixed-footer overlap when the virtual keyboard opens (`visualViewport` / `dvh` aware spacing).
- **Accessible Semantics:** Visible `2px` focus rings (`#075A92`), `role="dialog"` focus traps, `prefers-reduced-motion` support, and clear separation between confirmed citizen facts, preliminary eligibility, document readiness, and self-reported follow-up status.

---

## 4. Unslop Polish Mode Refinements

- **Typography Restraint:** Citizen-facing headings and section headers across `DependencyResolutionView`, `ApplicationGuidePage`, `ReadinessReviewPage`, `SchemeDetailPage`, and `LanguageSelectionModal` avoid `font-black`, `font-extrabold`, all-caps `uppercase`, `font-mono`, and excessive `tracking-wider` letter spacing, preserving calm hierarchy (`font-semibold` / `font-bold`) and clean regional-script legibility.
- **Unified Line Iconography:** Decorative Unicode emojis (`🌐`, `📱`) were replaced with consistent `1.75px` stroke-weight SVG line icons (`GlobeIcon`, `SmartphoneIcon` in `frontend/src/components/ui/CivicIcons.tsx`) using `currentColor` and `aria-hidden="true"`.
- **Desktop Composer Seam Removal & Card Calm:** `ConversationLayout` renders the sticky bottom border and shadow only on mobile (`border-t sm:border-t-0`, `shadow-[...] sm:shadow-none`) so the `800px` desktop reading lane remains seamless; `NeedIntakePage` example prompt cards use `gap-3`, `p-3.5 sm:p-4`, `border-[#CAD9E4]/80`, and `font-medium` labels.
- **Citizen-Friendly Multilingual Copy:** Replaced technical `"{{count}} candidate(s) retrieved"` strings (and election-candidate mistranslations in `bn-IN`, `gu-IN`, `ta-IN`, `te-IN`) with natural scheme-discovery phrasing across all 7 `frontend/src/i18n/*-IN.json` files (`"{{count}} potentially matching scheme(s) found"` in English) and simplified `footer.disclaimerTitle` to `"Informational civic guidance only"`. Static decorative pulsing (`animate-pulse`) on the language-modal badge was removed while retaining meaningful recording, processing, and loading indicators.

---

## 5. Guided Eligibility Profiling (`Stage 2 /eligibility`)

- **Reusable Canonical Question Bank (`backend/app/services/question_bank.py`):** Organizes all 47 canonical eligibility `fact_key`s into 6 citizen-friendly categories (`personal`, `residence`, `income`, `social_family`, `education`, `employment_domain`) with 7-locale prompts, contextual help texts, option labels, and semantic alias deduplication (`state_of_residence` ↔ `residency_state`, `family_annual_income_inr` ↔ `family_income_inr`).
- **Accessible Controls (`QuestionCard.tsx`):** Automatically selects `12px`-rounded selectable option cards for 2–4 choices, native accessible `<select>` dropdowns for `>= 5` choices, `min-h-[56px]` Yes/No cards, `inputMode="numeric"` / `"decimal"` inputs with live `INR` formatting, Sarvam spoken question playback, and explicit confirmation of voice transcripts.
- **Honest Adaptive Progress & Discovery Separation (`EligibilityPage.tsx`):** Displays confirmed vs currently remaining counts with a segmented progress bar and explicit `"Questions adapt dynamically based on your answers."` note, supports `Back` (including quick jump back to edit the last confirmed answer), `Skip / I Don't Know`, and renders a dedicated `"Information-Only Schemes"` block for `REVIEWED_DISCOVERY` candidates so they are never marked eligible automatically.
