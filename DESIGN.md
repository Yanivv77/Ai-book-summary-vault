---
version: 2.0
name: AI Book Summary Vault
description: >-
  A calm, modern reading app. Warm paper ground, warm near-black ink, one blue for actions, tight
  display type for the interface and a book serif reserved for book titles. The books themselves
  (their covers, summaries and chapters) are the colour and the content; the chrome stays quiet.
  v2 replaces the Notion analysis of v1 and adopts the system, colour, type and motion rules of
  taste-skill (github.com/Leonxlnx/taste-skill), adapted from marketing pages to an application.

colors:
  ground: "#f7f6f3"        # page
  surface: "#ffffff"       # cards, fields, panels
  surface-sunk: "#efeeea"  # pills, chips, skeletons, hover fills
  ink: "#1c1b19"           # warm near-black; never #000
  ink-2: "#3d3b37"         # reading text on surfaces
  muted: "#6d6a64"         # labels, meta, dates (4.5:1 on ground)
  faint: "#a8a49c"         # placeholders, inactive glyphs only
  hairline: "rgba(28,27,25,.12)"
  hairline-strong: "rgba(28,27,25,.22)"
  action: "#1d5fd6"        # buttons, links, focus, selection; the only accent
  action-ink: "#ffffff"
  danger: "#c4321b"
  night: "#151514"         # the one dark band (library hero)
  # Cover palette: decoration only, never a button, ground or text colour in the UI.
  cover: ["#e8590c", "#0f9d8a", "#2b8a3e", "#3b82c4", "#d6336c", "#1f3a8a", "#7a4a1f", "#c99a2e", "#2f2e2b"]

typography:
  display: { family: "Inter Tight", weights: [600, 700], tracking: "-0.035em" }
  ui: { family: "Inter", weights: [400, 500, 600] }
  book: { family: "Newsreader", weights: [500, 600], use: "book titles, summary prose" }
  scale:  # desktop / phone
    h1: "56/40, 1.02, display 700"
    h2: "28/24, 1.15, display 600"
    h3: "20/18, 1.3, display 600"
    lead: "18/17, 1.6"
    body: "16, 1.65"
    prose: "19/18 book serif, 1.7, max 66ch"
    small: "14 (meta only)"
    label: "13/500, sentence case"

spacing: [4, 8, 12, 16, 24, 32, 48, 64, 96, 128]

radius: { sm: 8, md: 12, lg: 20, btn: 10, field: 10, pill: 9999 }

motion:
  ease: "cubic-bezier(.2,.8,.2,1)"
  ease-enter: "cubic-bezier(.22,1,.36,1)"
  hover-in: 150ms
  hover-out: 120ms
  press: 90ms
  card-in: 180ms
  image-in: 600ms
  image-out: 400ms
---

# AI Book Summary Vault design system (v2)

## 1. Principles

1. **The books are the colour.** The interface is 90–95% neutral: ground, white surfaces, warm ink.
   Colour comes from the generated covers and from the one action blue.
2. **One system.** One button shape, one card recipe, one radius scale, one hairline, one link look,
   one label style. Never add a second.
3. **Show the real thing.** The library hero shows the reader's own latest covers, not decoration.
   Empty states show what will appear (a cover, a summary) rather than an illustration.
4. **Quiet motion that answers the pointer.** Every link, card and button visibly reacts; nothing
   moves because the page scrolled; the hero enters once.
5. **Reading first.** Text people read is 16px or more at 1.6+ line height; summaries are set in a
   book serif at 18–19px, 66 characters wide at most.

## 2. Colour

| Token | Value | Use |
|---|---|---|
| `--ground` | #f7f6f3 | page background (never pure white for a whole page) |
| `--surface` | #ffffff | cards, panels, fields, popovers |
| `--surface-sunk` | #efeeea | chips, pills, skeletons, hover fills |
| `--ink` | #1c1b19 | headings, text, icons, button borders |
| `--ink-2` | #3d3b37 | reading text on surfaces |
| `--muted` | #6d6a64 | labels, meta, dates (4.5:1 on ground and surface) |
| `--faint` | #a8a49c | placeholders and inactive glyphs only, never text people need |
| `--line` / `--line-strong` | ink at 12% / 22% | hairlines, borders, hover borders |
| `--action` | #1d5fd6 | the filled primary button, links, focus ring, selection, active toggle |
| `--night` | #151514 | the single dark band: the library hero |

- **One accent.** `--action` is the only interface colour. It fills exactly one button per view (the
  main action); everything else is ink, surface or hairline.
- **Never violet or lavender** (OKLCH hue 270–330) anywhere: UI, covers, tags, highlights.
- **Cover palette** (`colors.cover`) is decoration only: book covers and the reading-status dot.
  A cover's text colour is chosen for 4.5:1 on its colour.
- **Status dots:** want to read = blue-grey `#3b82c4`, reading = orange `#e8590c`, finished = green
  `#2b8a3e`, always next to their word (colour is never the only signal).
- **Search highlight:** a warm yellow `#fff0a6` behind the matched word inside snippets only.

## 3. Type

- **Inter Tight** (600/700, tracking −0.035em) for h1–h3, numbers in stats and the wordmark.
- **Inter** (400/500/600) for everything else in the interface.
- **Newsreader** (500/600) only for book titles (cards, covers, book header, chapter titles) and the
  summary prose. Never for UI labels or buttons.
- **Labels** (section labels such as "In one sentence", "Contents", stat names) are 13px/500, sentence case,
  in `--muted`. Never tracked capitals or small caps.
- One size per kind of element across the app (every card title the same, every meta line the same).
  Nothing below 13px. Numbers use tabular figures.

## 4. Layout

- Content width 1200px (`max-w-6xl`) with 24px side gutters on phones, 32px from 640px; every block
  sits on the same left and right edges (equal edges).
- Spacing only from the scale 4, 8, 12, 16, 24, 32, 48, 64, 96, 128. Heading to content 24px inside a
  card, 48px between page sections (32 on phones).
- Library grid: 2 / 3 / 4 / 5 columns at 0 / 640 / 768 / 1024px, 24px column gap, 40px row gap.
- Book page: header (cover + details), then a two-column body from 1024px (reading column + a 260px
  sticky aside for the contents); one column below.

## 5. Components

### Header
Opaque `--ground` bar, 64px, with a 1px hairline from the first paint. No blur, transparency,
shadow, shrink or hide on scroll. Wordmark left (three-spine mark + "AI Book Summary Vault" in Inter Tight
600), the one primary action ("Add book") right.

### Buttons
One shape: 40px tall (44px on touch), radius 10px, 16px side padding, label 14px/600.
- **Primary** (one per view): `--action` fill, white label.
- **Secondary:** `--surface` fill, 1px `--line-strong` border, ink label.
- **Ghost/icon:** no fill until hover (`--surface-sunk`).
Hover: fill steps ~12% toward ink (secondary: border to ink 35%), lifts 1px. Press: 1px below rest,
scale .985. No gradients, shadows or pill-shaped variants.

### Segmented controls (status filter, view toggle, summary mode)
A `--surface-sunk` track (radius 10px, 3px inset) holding segments; the active segment is a white
`--surface` chip with the hairline and ink text. Counts in `--muted` tabular figures.

### Fields
40px, radius 10px, `--surface`, 1px `--line-strong`; focus: `--action` border and a 3px ring at 18%
opacity. Search fields carry a leading 16px glyph.

### Cards
One recipe: `--surface`, 1px `--line`, radius 12px (`--r-md`), padding 24px (20 on phones), no
shadow at rest. Linked card hover: lifts 2px, border to `--line-strong`, a soft shadow (blur 24px,
ink at 8%). Never a box inside a box inside a box.

### Book cover
Generated from the title: one cover colour, the title in Newsreader, the author in 13px/500, a thin
spine shade at the left edge and one geometric mark (a circle and a small dot, or a bar). Aspect 2:3,
radius 8px, a 1px inner hairline. On a linked card the cover image scales 1.03 inside its frame on
hover (the frame never grows).

### Chips and tags
Height 24px, radius 8px, `--surface-sunk`, 13px/500 ink-2. Removable tags carry a 16px close glyph.
Keywords are used internally (ranking, search) and are not shown in the UI.

### Reading status pill
24px, radius 9999, `--surface-sunk`, a 6px status dot + the word.

### Toasts, dialogs, menus
Surface, hairline, radius 12px (dialogs 20px), the elevated shadow; dialogs always have a visible
close or Cancel control.

## 6. Pages

### Library
1. **Hero band** (the one dark band, `--night`): h1 "Your reading, distilled." with a one-line lead,
   the stats (Books, Reading, Finished) as display numbers with 13px labels, and on the right the
   reader's three latest covers, fanned slightly (−6°, 0°, 6°) and overlapping, as the real content.
   Empty library: three blank cover outlines in hairline.
2. **Toolbar** on one line from 1024px: search (grows), status segments, tag select, sort select,
   view toggle; wraps to two rows below.
3. **Results:** "N books" in `--muted` above the grid or list. Loading: cover-shaped skeletons. Empty
   library, filtered-empty (with "Clear filters") and error (with "Try again") states as one
   centred card each.

### Book
Header: cover (192px), Newsreader title 40px, author, meta line (format · pages · size · added ·
summarized in), status segments, rating, tags, and the actions menu. Body: summary card (serif prose,
"Rewritten / Extracted" segments when AI text exists), "Main points" as numbered cards in two columns,
chapter cards; aside: contents. With the AI rewrite the summary card opens with "In one sentence"
(serif 24-28px), main points carry a bold 3-6 word title, and each chapter card shows a 1-2 sentence
takeaway (serif 19px/500, ink) above its main points. Chapter main points are a list with a 6px
`--action` dot per item, 17px ink-2, max 66ch. Processing: a centred card with a spinner, a live timer
and one sentence on what is happening.

## 7. Motion

Tokens (`motion` above). One UI ease for every step; the entrance ease only for the hero.

| Element | Behaviour | Timing |
|---|---|---|
| Button | fill step + 1px lift on hover; press sinks 1px, scale .985 | 150 in / 120 out / 90 press |
| Linked card | lifts 2px, border darkens, soft shadow | 180 in / 120 out |
| Cover in a linked card | scales 1.03 inside its frame | 600 in / 400 out |
| Link | ink underline draws left to right | 150 / 120 |
| Field | action border + 3px ring | 140 |
| Library hero | on first load: heading lines rise from 12px (700ms, 80ms apart), stats and covers follow (520ms), once per visit | entrance ease |

- No scroll-triggered fades, parallax, tilt, carousels or auto-advancing anything.
- `prefers-reduced-motion: reduce`: no transforms or entrance; state changes are instant; nothing
  stays hidden.
- The focus ring (2px `--action`, 2px offset) appears instantly and is never animated.

## 8. Accessibility

- Every control has a visible or `aria` name; icon-only buttons have `aria-label`.
- Text contrast: reading text 7:1, labels and meta 4.5:1; never `--faint` for needed text.
- Touch targets 44px on touch devices; nothing overflows horizontally at 320px.
- Headings step down one level at a time; the page language is `en`.

## 9. Never

- Pure black text, violet/lavender, gradients on buttons, glassmorphism/blur bars.
- Tracked uppercase labels, text under 13px, 14px paragraphs.
- A second button shape, card style or radius; shadows at rest on cards.
- Decorative confetti/dots, stock illustrations, fake data.
- Motion tied to scroll, or any motion under reduced-motion settings.
