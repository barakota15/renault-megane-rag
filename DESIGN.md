# DESIGN.md — Carbon/Graphite macOS Workshop Design System

## Visual Direction
- **Mode**: `Operate` (precision, restraint, scanability, native macOS feel).
- **Palette (Neutral Carbon / Graphite + Warm Amber)**:
  - Canvas / Deepest background: `#0A0A0B`
  - Primary surface (sidebar, panels): `#111113`
  - Elevated surface (inputs, cards, popovers, active items): `#161618`
  - Hover / subtle interactive surface: `#1C1C1F`
  - Hairline borders: `rgba(255, 255, 255, 0.08)` (default), `rgba(255, 255, 255, 0.14)` (hover/active)
  - Primary text: `#F4F4F5` (≥15:1 contrast on `#0A0A0B`)
  - Secondary text: `#A1A1AA` (≥6.8:1 contrast on `#111113`)
  - Muted / metadata text: `#71717A` (used only for non-critical metadata; ≥4.5:1 where readable text is required -> `#8E8E93`)
  - Warm Amber accent: `#F59E0B` (primary accent), `#D97706` (hover/pressed), `rgba(245, 158, 11, 0.12)` (soft tint), `rgba(245, 158, 11, 0.28)` (citation border)
  - Semantic status: Emerald `#10B981` (verified/connected), Rose `#EF4444` (error/warning), Sky `#38BDF8` (wiring/info)

## Typography
- **Arabic UI**: `Cairo` (weights 400, 500, 600, 700) — clean geometric Arabic legibility in RTL.
- **English / Latin UI**: `IBM Plex Sans` (weights 400, 500, 600) — technical precision without coldness.
- **Data / Page Numbers / Pinouts / Wire Codes / Token Counts**: `JetBrains Mono` (weights 400, 500) with `font-variant-numeric: tabular-nums`.
- **Optical & Tracking Rules**: Negative tracking (`-0.02em`) on headings, `0` on body, `+0.02em` on small uppercase metadata.

## Motion & Interaction (Apple Design + Emil Design Eng)
- **Easing**: `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` for entrances/controls; `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)` for collapsible panels.
- **Tactile press feedback**: `transform: scale(0.97)` on `:active` with `transition: transform 120ms var(--ease-out)`.
- **No `transition: all`**: Explicitly transition only `transform`, `opacity`, `background-color`, `border-color`.
- **Keyboard actions**: Zero animation delay for keyboard shortcuts (`⌘K` jump to page, `⌘B` toggle sidebar, `Enter` send).
- **Direct manipulation**: 1:1 pointer-captured pan & wheel-to-cursor zoom on the Schematic Viewer.
- **Reduced motion**: Full `@media (prefers-reduced-motion: reduce)` support.
- **Browser surfaces**: Styled custom scrollbars, amber text selection (`rgba(245, 158, 11, 0.25)`), amber focus rings, custom caret color.

## Layout Architecture (3-Zone Workspace)
1. **Zone 1 — Collapsible Sidebar (272px)**:
   - App identity header + Language toggle (AR RTL / EN LTR)
   - Segmented navigation: Chats, Chapters, Coverage
   - Bottom pinned: Knowledge Base Coverage summary bar (`X / 2,492`) + Settings trigger
2. **Zone 2 — Center AI Mechanic Chat (Flex-1, min 420px)**:
   - Translucent macOS-style top toolbar (`backdrop-filter: blur(16px)`): Active thread title, Provider/Model switcher pill, Context Window meter
   - Scrollable conversation stream with markdown rendering, clickable `[Page X]` amber citation chips, retrieved source badges
   - Grounded composer with Shift+Enter newline, Enter send, quick diagnostic prompts on empty state
3. **Zone 3 — High-Res Schematic & Page Viewer (42%–48% resizable/collapsible)**:
   - Top bar: Page jump input (`#`), Prev/Next, Zoom controls (`-`, `%`, `+`, Fit, 300 DPI toggle), Rotate 90°, Inspector drawer toggle (shows agent-extracted transcription, visual description, component codes)
   - Direct-manipulation interactive canvas (drag to pan, scroll to zoom, double-click to reset)
   - Bottom retrieved pages filmstrip with page thumbnails & relevance scores
