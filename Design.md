# Modern Brutalism UI/UX Design System & Architectural Blueprint

**Canonical Source:** Derived from the AyurYoga Web Platform (`frontend/tailwind.config.js`, `frontend/src/index.css`, `frontend/src/layouts/AppLayout.tsx`, `frontend/src/components/navigation/*`, and `frontend/src/components/common/*`).  
**Design Philosophy:** **Tactile Modern Brutalism** — stark bone-concrete canvases, `2px`/`3px` solid carbon-black structural boundaries, zero-radius geometry, hard-offset pixel shadows (`#111111`), deliberate typography pairing (**Space Grotesk** display/body + **JetBrains Mono** technical/meta), and high-contrast accessible status signaling.

This document is structured to be **project-agnostic and directly copy-pasteable** into any React + TypeScript + Tailwind CSS (or CSS-variable-based) web application.

---

## 1. Core Design Principles & Visual Identity

1. **Zero Softness / Structural Honesty:** No blurred drop shadows, no decorative gradients, and no pill rounding (`rounded-none` / `0px` default; Tailwind scale capped at `2px` where legacy rounding occurs). Hierarchy comes from border thickness (`1px` -> `2px` -> `3px`), spatial juxtaposition, and solid X/Y offset shadows.
2. **Dual-Register Typography:**
   - **Human / Narrative Register (`font-sans` — Space Grotesk):** Headlines, explanatory copy, descriptions, assistant replies, and multi-line form inputs (`16px` base body, `1.5` line height).
   - **Technical / Action Register (`font-mono` — JetBrains Mono):** Navigation labels, uppercase buttons, badges, metrics, form labels, timestamps, breadcrumbs, and system telemetry (`tracking-wider` / `tracking-widest`).
3. **Physical Tactile Feedback:** Interactive buttons sit `2px` above a solid `#111111` shadow plane. On hover they lift `(-1px, -1px)` with a `3px 3px` shadow; on active press (`:active`) they depress `(2px, 2px)` flush onto the canvas (`box-shadow: none`).
4. **Canvas-First Warm Neutrals + High-Contrast Accents:** Warm concrete bone (`#F4F3EE`) and sand (`#E8E5DA`) replace sterile `#FAFAFA` backgrounds, ensuring pure white (`#FFFFFF`) cards pop distinctly without eye strain while preserving WCAG contrast against `#111111`.
5. **Fail-Closed Clarity Over Decoration:** Status badges, diagnostic callouts, alerts, and empty states use unambiguous semantic fills (amber for caution/prototype, emerald for active/verified, red `#B91C1C` for errors/destructive actions) anchored in black outlines.

---

## 2. Design Tokens Reference

### 2.1 Color Palette (`theme.extend.colors.brutal`)

| Token Name | Hex Value | Visual Role | Usage Guidelines |
|---|---|---|---|
| `brutal.bg` | `#F4F3EE` | Stark Bone Concrete | Global page background, sidebar canvas, sticky top bar, inactive chat bubbles |
| `brutal.surface` | `#FFFFFF` | Pure White | Primary cards, active inputs on focus, header utility pills, chat panel shell |
| `brutal.cream` | `#E8E5DA` | Light Sand Container | Secondary cards (`variant="cream"`), secondary buttons, subtle nested zones, scrollbar tracks |
| `brutal.black` | `#111111` | Solid Carbon Black | Primary text, structural borders (`#111111` / `border-black`), solid offset shadows, dark cards, active nav items |
| `brutal.charcoal` | `#222222` | Dense Charcoal | High-legibility dark ink variant |
| `brutal.muted` | `#555555` | Muted Ink | Secondary labels and technical metadata |
| `brutal.subtle` | `#DCD8CD` | Heavy Divider Stone | Hairline structural dividers and hover fill for secondary buttons |
| `brutal.teal` | `#0D6862` | Clinical Teal (Primary CTA) | Primary action buttons (`hover: #094F4A`, deep accent token `tealDark: #084743`), scrollbar thumb hover |
| `brutal.sage` | `#26543E` | Deep Botanical Forest | Domain accent / secondary positive emphasis |
| `brutal.terracotta` | `#C2410C` | Sharp Terracotta | Strong warm highlight accent |
| `brutal.gold` | `#B45309` | Technical Amber Gold | Caution / prototype highlights |
| `brutal.error` | `#B91C1C` | Alert Red | Danger buttons (`hover: #991B1B`), validation error borders/text (`#991B1B` / `#DC2626`) |

### 2.2 Semantic Status & Categorization Fills (Used in `StatusBadge` & Banners)

| Semantic State | Background | Text | Border & Shadow |
|---|---|---|---|
| `active` / Verified | `#15803D` (`bg-emerald-200` on light pills) | `#FFFFFF` (`#111111` on light pills) | `border-2 border-black`, `shadow-[1px_1px_0px_0px_#111111]` |
| `prototype` / Caution Banner | `#FEF08A` (or `bg-amber-100` / `bg-amber-200`) | `#111111` | `border-2 border-black`, `shadow-[1px..3px]` |
| `warning` / Escalation | `#EA580C` | `#FFFFFF` | `border-2 border-black` |
| `not_configured` / Disabled Spec | `#E5E7EB` | `#111111` | `border-2 border-black` |
| `neutral` | `#E8E5DA` | `#111111` | `border-2 border-black` |
| Category Tag A (`vata` example) | `#38BDF8` (Sky Cyan) | `#111111` | `border-2 border-black` |
| Category Tag B (`pitta` example) | `#FB923C` (Amber Orange) | `#111111` | `border-2 border-black` |
| Category Tag C (`kapha` example) | `#4ADE80` (Mint Green) | `#111111` | `border-2 border-black` |

### 2.3 Typography Scale & Font Pairing

- **Primary Sans (`font-sans`):** `'Space Grotesk', system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif` (weights `400, 500, 600, 700`)
- **Technical Mono (`font-mono`):** `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace` (weights `400, 500, 600, 700`)

| Element | Font Family | Size / Line-Height | Weight & Tracking |
|---|---|---|---|
| Page H1 (`PageHeader`) | `font-sans` | `text-2xl sm:text-3xl lg:text-[2.5rem]` (`leading-tight`) | `font-black` (`tracking-tight`) |
| Hero / Section H2 | `font-mono` uppercase | `text-xl sm:text-3xl` | `font-black` (`leading-tight`) |
| Card Title H3 | `font-mono` uppercase | `text-base sm:text-xl` | `font-black` |
| Body Copy / Descriptions | `font-sans` | `16px` base (`text-sm sm:text-base` or `text-base sm:text-lg` in heroes), `leading-relaxed` (`1.5–1.625`) | `font-normal` |
| Chat Message Bubbles | `font-sans` (assistant) / `font-mono` (user) | `text-base sm:text-[17px]` (`leading-relaxed`) | `font-normal` / `font-medium` |
| Technical Labels (`.tech-label`) | `font-mono` uppercase | `0.875rem` (`14px`) | `font-weight: 600`, `letter-spacing: 0.05em` |
| Form Labels | `font-mono` uppercase | `text-xs sm:text-sm` | `font-bold tracking-wider` |
| Micro Badges / Nav Counters | `font-mono` uppercase | `text-[11px]`–`text-xs` | `font-bold tracking-wider` |

### 2.4 Borders, Radii & Elevation Shadows

- **Border Radius Policy:** Enforce `rounded-none` (`0px`) on all Brutalist primitives. Even Tailwind `sm`/`md`/`lg`/`xl`/`2xl`/`3xl` utilities are constrained to `2px` in `tailwind.config.js` so no accidental pill shapes appear unless explicitly styled cleanly.
- **Border Hierarchy:**
  - `1px solid #111111` (`border border-black`): Subtle inner micro-boxes, status indicator squares, inline key-value chips.
  - `2px solid #111111` (`border-2 border-black`): Standard interactive controls (`Button`), `Card`, header bar, alert banners, form inputs, modals.
  - `3px solid #111111` (`border-3 border-black` / `border-r-3` / `border-t-3`): Structural landmarks — desktop `Sidebar` right divider, `MobileHeader` bottom rule, `PageHeader` bottom divider (`sm:border-b-[3px]`), Hero Card, Chat Workspace shell, and global `<footer>` top border.
- **Hard-Edge Offset Shadow Scale (0px Blur):**
  - `shadow-[1px_1px_0px_0px_#111111]`: Micro-badges, square avatar tiles (`32x32px`), suggested-question chips.
  - `shadow-brutal-sm` (`2px 2px 0px 0px #111111`): Buttons, header auth/health pills, sidebar brand mark, compact banners, chat bubbles.
  - `shadow-brutal` (`3px 3px 0px 0px #111111`): Standard Cards, EmptyState boxes, PrototypeDisclaimer.
  - `shadow-[4px_4px_0px_0px_#111111]` / `shadow-brutal-lg` (`5px 5px 0px 0px #111111`): Elevated spotlight cards (e.g., active profile summary) and Chat Workspace container.
  - `shadow-[6px_6px_0px_0px_#111111]`: Desktop module card hover elevation.
  - `shadow-brutal-teal` (`3px 3px 0px 0px #0D6862`): Branded accent elevation.

---

## 3. Reusable Configuration & CSS Foundation

### 3.1 Reusable `tailwind.config.js` Template

```javascript
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brutal: {
          bg: "#F4F3EE",        // Global concrete canvas
          surface: "#FFFFFF",   // Crisp card surface
          black: "#111111",     // Structural ink & borders
          charcoal: "#222222",  // High-contrast body ink
          muted: "#555555",     // Secondary ink
          subtle: "#DCD8CD",    // Heavy warm divider
          teal: "#0D6862",      // Primary brand CTA
          tealDark: "#084743",  // Primary hover/pressed accent
          terracotta: "#C2410C",
          sage: "#26543E",
          gold: "#B45309",
          cream: "#E8E5DA",     // Sand secondary surface
          error: "#B91C1C",     // Danger / validation error
        },
      },
      fontFamily: {
        sans: ['"Space Grotesk"', "system-ui", "-apple-system", "BlinkMacSystemFont", '"Segoe UI"', "Roboto", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "Menlo", "Monaco", "Consolas", "monospace"],
      },
      borderWidth: {
        2: "2px",
        3: "3px",
      },
      borderRadius: {
        none: "0px",
        sm: "2px",
        md: "2px",
        lg: "2px",
        xl: "2px",
        "2xl": "2px",
        "3xl": "2px",
      },
      boxShadow: {
        "brutal-sm": "2px 2px 0px 0px #111111",
        brutal: "3px 3px 0px 0px #111111",
        "brutal-lg": "5px 5px 0px 0px #111111",
        "brutal-teal": "3px 3px 0px 0px #0D6862",
      },
    },
  },
  plugins: [],
};
```

### 3.2 Reusable `index.css` Foundation

```css
@import "tailwindcss/base";
@import "tailwindcss/components";
@import "tailwindcss/utilities";
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');

@layer base {
  :root {
    color-scheme: light;
  }

  body {
    background-color: #F4F3EE;
    color: #111111;
    font-family: 'Space Grotesk', system-ui, -apple-system, sans-serif;
    font-size: 16px;
    line-height: 1.5;
    overflow-x: clip;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
  }

  /* Accessible sharp keyboard focus ring */
  *:focus-visible {
    outline: 2px solid #111111 !important;
    outline-offset: 2px !important;
  }

  /* Inverted Brutalist text selection */
  ::selection {
    background-color: #111111;
    color: #FFFFFF;
  }

  /* Custom geometric technical scrollbar */
  ::-webkit-scrollbar { width: 8px; height: 8px; }
  ::-webkit-scrollbar-track { background: #E8E5DA; border-left: 2px solid #111111; }
  ::-webkit-scrollbar-thumb { background: #111111; }
  ::-webkit-scrollbar-thumb:hover { background: #0D6862; }
}

@layer components {
  .btn-brutal {
    border: 2px solid #111111;
    box-shadow: 2px 2px 0px 0px #111111;
    transition: all 0.1s ease-in-out;
    border-radius: 0px;
  }
  .btn-brutal:hover:not(:disabled) {
    box-shadow: 3px 3px 0px 0px #111111;
    transform: translate(-1px, -1px);
  }
  .btn-brutal:active:not(:disabled) {
    box-shadow: 0px 0px 0px 0px #111111;
    transform: translate(2px, 2px);
  }

  .card-brutal {
    border: 2px solid #111111;
    box-shadow: 3px 3px 0px 0px #111111;
    background-color: #FFFFFF;
    border-radius: 0px;
  }

  .tech-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.875rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    font-weight: 600;
  }
}

@layer utilities {
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .animate-fadeIn {
    animation: fadeIn 0.2s cubic-bezier(0, 0, 0.2, 1) forwards;
  }
}
```

---

## 4. Layout & Application Shell Architecture

The responsive shell splits cleanly at Tailwind's `lg` (`1024px`) breakpoint inside a flex container (`min-h-screen flex flex-col lg:flex-row bg-[#F4F3EE] text-[#111111]`):

```text
+--------------------------- Desktop (>= 1024px) ---------------------------+
| Sidebar (320px fixed) | Main Column (flex-1 min-w-0 flex-col)             |
| border-r-3 #111111    |---------------------------------------------------|
| - Brand Tile (36x36)  | Sticky Top Utilities Bar (border-b-2 #111111)     |
| - Env/DB Status Box   | [SYSTEM // SUBSYSTEM TAG]    [Health] [Auth Pill] |
| - PRIMARY MODULES     |---------------------------------------------------|
| - GOVERNANCE & AUDIT  | <main> max-w-[1440px] mx-auto w-full              |
| - Bottom Sync Card    |   padding: lg:px-8 lg:py-6, space-y-6             |
|                       |   (PageHeader -> Disclaimer -> Page Grid/Workspace)
|                       |---------------------------------------------------|
|                       | Global Footer (border-t-3 #111111 bg-white p-6)   |
+-----------------------+---------------------------------------------------+
```

### Key Layout Invariants
1. **Un-truncated Sidebar Width (`w-[320px]`):** Wide enough for `text-sm font-mono font-bold` labels plus right-aligned category badges (`SPEC`, `M1`–`M3`, `RBAC`) without mid-word clipping.
2. **Prevent Flex Overflow (`min-w-0`):** Both the main column wrapper (`flex-1 flex flex-col min-w-0`), `<main>`, `PageHeader`, and split panes explicitly apply `min-w-0` so long tokens, code strings, or `overflow-x-auto` containers never force horizontal page scroll.
3. **Mobile Header (`lg:hidden sticky top-0 z-40`):** Compact top strip (`border-b-3 border-black`) containing `32x32` logo box, compact API health badge, and square hamburger toggle (`32x32`/`p-1.5 border-2 border-black shadow-[2px_2px_0px_0px_#111111]`) opening an inline accordion drawer with session controls and grouped links.
4. **Content Container Budgets:**
   - Standard workspace container: `max-w-[1440px] mx-auto` (`AppLayout`).
   - Focused reading / form / wizard pages: `max-w-6xl mx-auto` (`PersonalizationProfilePage`, `RiskPatternObservationPage`).
   - Conversational / split-pane workspace: `max-w-[1380px] mx-auto` (`AssistantChatPage`).

---

## 5. Component Specifications & Variant Contracts

### 5.1 `Button`
- **Base Class:** `inline-flex items-center justify-center font-mono font-bold tracking-wider uppercase transition-all duration-100 rounded-none focus:outline-none focus:ring-2 focus:ring-black focus:ring-offset-1 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none select-none active:translate-x-[2px] active:translate-y-[2px] active:shadow-none`
- **Variants:**
  - `primary`: `bg-[#0D6862] text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#094F4A]`
  - `secondary`: `bg-[#E8E5DA] text-black border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#DCD8CD]`
  - `outline`: `border-2 border-black text-black bg-white shadow-[2px_2px_0px_0px_#111111] hover:bg-[#F4F3EE]`
  - `ghost`: `text-black hover:bg-black hover:text-white border-2 border-transparent hover:border-black`
  - `danger`: `bg-[#B91C1C] text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#991B1B]`
  - `dark`: `bg-[#111111] text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111] hover:bg-[#262626]`
- **Sizes:** `sm` (`text-sm px-3.5 py-1.5 gap-1.5`), `md` (`text-sm sm:text-base px-4 py-2 gap-2`), `lg` (`text-base px-6 py-3 gap-2.5`).
- **Accessibility:** Sets `type="button"` by default and `aria-busy={isLoading}` with inline SVG spinner when loading.

### 5.2 `Card`
- **Base:** `rounded-none transition-all`
- **Variants:**
  - `surface`: `bg-white border-2 border-black shadow-[3px_3px_0px_0px_#111111]`
  - `cream`: `bg-[#E8E5DA] border-2 border-black shadow-[3px_3px_0px_0px_#111111]`
  - `flat`: `bg-white border-2 border-black`
  - `outline`: `bg-transparent border-2 border-black`
  - `dark`: `bg-[#111111] text-white border-2 border-black shadow-[3px_3px_0px_0px_#111111]`
- **Paddings:** `none` (`p-0`), `sm` (`p-4`), `md` (`p-6`), `lg` (`p-8`).

### 5.3 `PageHeader`
- Bottom separator: `pb-5 mb-8 border-b-2 sm:border-b-[3px] border-black flex flex-col xl:flex-row xl:items-end justify-between gap-4 min-w-0`
- Optional **Breadcrumb bar** above title: uppercase `text-xs font-mono font-bold` with active segment boxed in `bg-white px-1.5 py-0.5 border border-black`.
- Optional **Badge** next to `<h1>`: `bg-black text-white px-2.5 py-0.5 text-xs font-mono font-bold border-2 border-black shadow-[1px_1px_0px_0px_#111111]`.
- Right-hand `action` slot wraps cleanly below description under `xl` (`self-start xl:self-end xl:flex-shrink-0`).

### 5.4 `StatusBadge` & `HealthBadge`
- **StatusBadge:** `inline-flex items-center font-mono font-bold rounded-none tracking-wider uppercase select-none shadow-[1px_1px_0px_0px_#111111]` (`sm`: `text-xs px-2.5 py-0.5`, `md`: `text-sm px-3 py-1`).
- **HealthBadge:** Live polling pill (`border-2 border-black shadow-[2px_2px_0px_0px_#111111] whitespace-nowrap shrink-0`): `bg-neutral-200 animate-pulse` (loading), `bg-amber-200` (offline), `bg-emerald-200` + `2x2` square dot + `bg-black text-white` version sub-chip (live).

### 5.5 `FormField` & Form Inputs
- Uses `React.useId()` to bind `<label htmlFor={id}>`, `aria-describedby` (pointing to `hint` or `error`), and `aria-invalid`.
- **Label:** `text-xs sm:text-sm font-mono font-bold uppercase tracking-wider text-black`. Required star in `text-red-600`.
- **Input / Textarea Baseline:** `w-full px-3.5 py-2 text-base border-2 border-black bg-[#F4F3EE] text-black focus:outline-none focus:bg-white rounded-none` (rests in stone `#F4F3EE`, flips crisp `#FFFFFF` when actively edited).
- **Error Alert Box:** `text-xs sm:text-sm font-mono font-bold text-red-700 bg-red-100 border border-black p-1.5` prefixed with solid square marker `■`.

### 5.6 `EmptyState` & `DisclaimerBanner` / `PrototypeDisclaimer`
- **EmptyState:** Dashed structural boundary (`border-2 border-dashed border-black bg-[#F4F3EE] p-8 sm:p-12 text-center shadow-[3px_3px_0px_0px_#111111]`) with centered `w-14 h-14 bg-white border-2 border-black shadow-[2px_2px_0px_0px_#111111]` icon box.
- **Disclaimers:** High-visibility amber notice (`bg-amber-100 border-2 border-black rounded-none shadow-[3px_3px_0px_0px_#111111]`) with `ShieldAlert` icon, uppercase monospace header, and `font-sans` readable explanation (`role="note"`).

---

## 6. Complex Interactive Patterns

### 6.1 Navigation Items (Sidebar & Drawer)
- **Active Item:** `bg-black text-white border-2 border-black shadow-[2px_2px_0px_0px_#111111]`. Module badge inside inverts to `bg-white text-black border border-black`.
- **Inactive Item:** `border-2 border-transparent text-neutral-900 hover:border-black hover:bg-white`. Module badge sits on `#E5E5E0` (`neutral-200`).

### 6.2 Dashboard Hero + KPI Strip + 3-Column Module Grid
- **Hero Spotlight:** `<Card variant="surface" padding="lg" className="border-3 border-black space-y-5">` with inline session badge + database connection chip, uppercase monospace H2 (`text-2xl sm:text-3xl font-black`), `text-base sm:text-lg` prose paragraph, and `Button size="lg"` primary CTA + `ghost` secondary links.
- **KPI Metric Trio:** `grid grid-cols-1 sm:grid-cols-3 gap-4`, each tile `bg-white p-3.5 border-2 border-black shadow-[2px_2px_0px_0px_#111111]` with `text-xs font-bold uppercase text-neutral-600` caption and `text-base`/`text-lg font-black` value.
- **Module Grid:** `grid grid-cols-1 md:grid-cols-3 gap-6`; each card pairs a `40x40` solid black square icon container (`shadow-[2px_2px_0px_0px_#111111]`), module tag + `StatusBadge`, equal-height body copy (`flex flex-col justify-between`), `border-t-2 border-black` footer link, and `hover:shadow-[6px_6px_0px_0px_#111111]`.

### 6.3 Split-Pane Conversational Workspace (`AssistantChatPage` Pattern)
- **Outer Shell:** `border-3 border-black bg-white shadow-[4px_4px_0px_0px_#111111] flex flex-col md:flex-row overflow-hidden` bounded smoothly to desktop viewport (`md:h-[clamp(340px,calc(100vh-27.5rem),660px)]`) so both the transcript feed and bottom composer remain visible without awkward page scrolling.
- **Collapsible Sessions Rail (`w-full md:w-72 bg-[#F4F3EE] border-b-2 md:border-b-0 md:border-r-2 border-black`):** Top "New" CTA, scrollable session buttons (`bg-black text-white` when active vs `bg-white hover:bg-neutral-200`), pinned active session ID footer.
- **Chat Transcript Pane (`flex-1 flex flex-col min-w-0 min-h-0 bg-white`):**
  - Top Telemetry Bar (`bg-[#F4F3EE] border-b-2 border-black`): Context badge on left, square live-provider dot + mode label on right.
  - Scrollable Feed (`flex-1 overflow-y-auto p-4 sm:p-5 space-y-4`):
    - **Message Row:** `max-w-[94%] sm:max-w-[88%] lg:max-w-[80%]`, `32x32` square icon avatar (`bg-black text-white` user / `bg-white text-black` assistant).
    - **User Bubble:** `ml-auto flex-row-reverse`, `bg-black text-white font-mono font-medium border-2 border-black shadow-[2px_2px_0px_0px_#111111]`.
    - **Assistant Bubble:** `bg-[#F4F3EE] text-black font-sans border-2 border-black shadow-[2px_2px_0px_0px_#111111]`, followed by compact monospace telemetry tags and bordered citation cards when present.
  - Prompt Composer (`border-t-2 border-black p-3 bg-white flex flex-col sm:flex-row sm:items-end gap-2`): `min-h-[60px]` resizable textarea with inline `↵ SEND` monospace hint + `h-[46px]` submit button.

---

## 7. Known Style Harmonization Notes (Clean Migration Checklist)

When reusing or tightening this design system across an entire app, audit older helper components so **100% of primitives adhere strictly to Brutalist geometry** (no accidental `rounded-2xl` / `1px` soft borders from pre-Brutalist drafts):

| Component / Layer | Observed Legacy Style in Source Repo | Target Brutalist Harmonization |
|---|---|---|
| `SafetyNotice.tsx` | Uses `rounded-2xl border border-wellness-teal/20 bg-wellness-cream/70` | Convert to `rounded-none border-2 border-black bg-[#E8E5DA] shadow-[3px_3px_0px_0px_#111111]` |
| `ErrorMessage.tsx` | Uses `rounded-2xl border border-rose-200 bg-rose-50/70` | Convert to `rounded-none border-2 border-black bg-red-100 text-black shadow-[3px_3px_0px_0px_#111111]` |
| `ConfirmationDialog.tsx` | Uses `rounded-2xl border border-wellness-subtle shadow-card` | Convert to `rounded-none border-3 border-black bg-white shadow-[5px_5px_0px_0px_#111111]` with solid square header icon |
| `RootLayout.tsx` | Uses legacy `wellness-bg` / `Navbar` | Use `AppLayout` (`#F4F3EE`, `Sidebar`, `MobileHeader`, sticky top bar, `border-t-3 border-black` footer) |

---

## 8. Accessibility, Spacing & Responsive Breakpoints

- **Responsive Breakpoints:**
  - `< 640px` (Mobile): `p-4`, stacked single-column cards, sticky `MobileHeader` drawer navigation, `min-h-[420px]` chat shell.
  - `640px–1023px` (`sm`/`md`): `p-6`, 2–3 column metric rows, collapsible side-by-side chat pane (`md:flex-row`).
  - `>= 1024px` (`lg`): Persistent `320px` left `Sidebar`, sticky desktop utility bar, `3`-column module grids (`md:grid-cols-3`), constrained `max-w-[1440px]` workspace.
- **Accessibility Baseline:**
  - Mandatory global `*:focus-visible` `2px solid #111111` outline with `2px` offset (never obscured on dark backgrounds when combined with focus rings).
  - Semantic landmarks: `<aside aria-label="Desktop Navigation Sidebar">`, `<header>`, `<main>`, `<footer>`, `role="note"`, `role="alert"`, `role="dialog" aria-modal="true"`.
  - Accessible contrast: `#111111` on `#F4F3EE` (>15:1) and `#FFFFFF` (>18:1); `#FFFFFF` on `#0D6862` (~6.8:1) and `#B91C1C` (~6.5:1) all exceed WCAG AA normal-text thresholds.
  - Never rely on color alone: pair state colors with uppercase monospace labels, icons, or square geometric indicators (`■`).
