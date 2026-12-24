# Vivekium design system

**Status:** current. Built, release pending (register W-102). **Reviewed:** 2026-12-24 against the owner's [website brief](docs/product/website-brief-2026-12-24.md), `frontend/app/globals.css`, `frontend/tailwind.config.ts` and `frontend/app/layout.tsx`.

This is the visual contract for the public site, every product portal, admin,
the demo, sign-in, registration, emails and the share image. It is
current-state documentation only. Retired palettes, marks and typefaces are
recorded in [docs/history/](docs/history/2026-12-24-navy-theme-and-old-public-site.md).

## 1. Direction

Vivekium is calm, evidence-led enterprise software. White surfaces, violet
actions and ink structure; hierarchy comes from spacing, type and borders.

The system rejects:

- navy, green and cream as brand colours, and any serif face;
- multicolour gradients and glowing colour fields;
- decoration that competes with candidate evidence;
- heavy shadows and floating card stacks;
- colour as the only carrier of status.

## 2. Palette

The tokens in `frontend/app/globals.css` resolve to these anchors. Never
hardcode a hex in a component: the tokens carry the dark theme.

| Name | Token | Hex | Use |
|---|---|---|---|
| Violet | `violet-600` | `#7F43EC` | Buttons, links, icons, highlighted card |
| Deep violet | `violet-700` | `#5A25C4` | Button hover, "Very High" chip |
| Mid violet | `violet-200` | `#BFA0F7` | "High" chip, borders |
| Light violet | `violet-100` | `#E6DAFF` | "Medium" chip, slanted shapes |
| Pale violet | `violet-50` | `#F5F0FF` | Alternate section, subtle fill, selected row |
| Ink | `--ink`, `violet-900` | `#060E36` | Headings, dark sections, footer |
| Text | `--muted-ink` | `#434A68` | Paragraphs |
| White | `--surface` | `#FFFFFF` | Cards and the public page |
| Product canvas | `--canvas` | `#F7F5FC` | The product's page behind cards |
| Line | `--border-token` | `#E3E4EE` | Dividers and passive borders |
| Soft teal | `teal-50`, `teal-700` | `#DDF5F1`, `#07564F` | Only the "Confirmed" label |

### Semantic rules

- `brand-*` is an alias of `violet-*`.
- Teal marks what a third party confirmed and nothing else.
- Rating chips, strongest first: Very High deep violet with white text, High
  mid violet with ink text, Medium light violet with ink text, Low white with
  an ink border. The word is always printed. Never green, never red.
- Red and amber serve destructive, warning and operational states only.
- A control's idle boundary uses `--field-border`, which reaches WCAG 1.4.11.

### Dark theme

Page `#060E36`, cards `#101942`, headings white, text `#C9CCDF`, links and
icons `#BFA0F7`. Buttons stay violet with white labels. A dark band
(`.band-dark`) re-points the same tokens inside a light page.

### Public site

- Seven pages, described in [docs/product/LANDING_PAGE.md](docs/product/LANDING_PAGE.md),
  built from `frontend/components/site/`.
- The owner's text is used word for word; text that does not fit changes the
  layout, not the words.
- Page text is real text, never a picture of text.
- Drawings are one library, `frontend/components/illustrations/`: realistic
  human silhouettes in detailed scenes, inline SVG in the brand tokens, with
  the brief's alt text as the accessible name.

## 3. Brand mark

The owner's violet logo and icon (`frontend/public/brand/`) serve the
navigation, footer, sign-in, registration, emails, browser and app icons, and
the share image. On a dark area the logo sits on a white panel. Product-facing
copy must not use ReadyPick as a brand name.

## 4. Typography

| Role | Face | Use |
|---|---|---|
| Heading | Outfit | Every `h1` to `h6`, display and section titles |
| Body and interface | Figtree | Navigation, controls, prose, forms, tables, reports |
| Reference | Geist Mono | Codes, identifiers, filenames, URLs and code |

No serif. Public page headline about 64px on desktop and 42px on a phone,
section heading 42px and 31px, body 18px. Fonts are self-hosted through
`next/font`; no runtime font CDN. Use the semantic type roles in
`frontend/tailwind.config.ts` and `frontend/app/globals.css`.

Headings carry no full stop and no comma, and no em dash anywhere (owner,
2026-12-24). A heading with two sentences or a clause break sets each part on
its own line (`Lines` in `frontend/components/site/primitives.tsx`); a hero's
second line may take the violet accent. Question marks stay. An eyebrow is
used at most once per page, and only where the copy has one.

## 5. Shape, depth and spacing

- Buttons and fields have 12px corners (`rounded-xl`), cards 20px
  (`rounded-2xl`). Chips are pills.
- Cards use `--surface`, one quiet border and little or no shadow.
- Public content is 1200px wide with 88px above and below a section.
- Product surfaces stay denser than the public site because recruiters scan;
  candidate assessment surfaces stay calm and mobile-first because candidates
  read and answer.

## 6. Components

### Buttons

Primary buttons are violet with white labels and deep violet on hover, in both
themes. Secondary buttons use a surface fill, ink text and a visible border.
Every state keeps a visible focus ring and a minimum 44 pixel touch target where
the surrounding layout permits it.

### Fields

Fields use a white or card-surface interior with an explicit boundary. Idle, hover,
focus, error and disabled states must remain distinguishable without relying on
placeholder text. Labels are always visible.

### Cards and tables

Cards group one concept. A border does not justify a card by itself. Tables use
real headers, stable alignment and quiet row separators. Dense data stays dense;
mobile layouts expose the same information without horizontal page overflow.

### Evidence and status

Evidence surfaces use the rating fills of section 2. Each state also carries text or an icon. Destructive and warning
states use their semantic ramps and never masquerade as evidence grades.

### Waiting and failure

A whole-page wait (a route, the session check, an entry step) shows the
Vivekium mark turning a quarter and resting (`BrandLoader`, W-74). It appears
after a short delay and never inside a panel. Panels, lists and forms load as
skeletons shaped like their content. An error uses `ErrorState`, `InlineError`,
`RouteError` or the destructive toast: a neutral surface, a small
destructive-coloured icon, what failed, the server's own sentence, and Try again
where the step can be repeated. Red fills and borders belong only to destructive
buttons and status words. The public marketing pages have no loader: their HTML
is served complete.

### Theme choice

Settings in every portal and the public footer offer System, Light and Dark
(W-73). Settings use `ThemePicker`: the heading "Theme" and nothing else, beside
three 120 by 90 miniature windows, the selected one with a 3px violet outline. The
miniatures keep fixed colours in either theme. System follows the device live;
with nothing stored the product is light. The choice never sits in a navigation
bar.

### Legal card

Terms, privacy and consent content in the portals uses
`components/legal/legal-card.tsx` (W-75; adapted from Uiverse.io, Admin12121,
MIT): at most 500px by 400px, a document icon and title, a scrolling body the
keyboard can reach, and a ruled footer under a 50px fade. The accent is violet. Its 16px radius and deeper shadow are an owner-approved
exception to section 5. A read-only document has Close and no footer; Accept or
Decline appears only where the answer is recorded. Below 600px a consent card
takes its natural height, and the assessment consent card does so at every
width, so nothing the tick covers sits under a scroll. The text comes only from `lib/legal/documents.ts`.

## 7. Layout and responsive behaviour

- Public pages use the 1200px container; on a phone every group of cards is one
  column and a wide table scrolls inside its own box.
- Product pages prioritise the current task and the next permitted action.
- Candidate assessment is one-column and mobile-first.
- Recruiter tables may become stacked records on narrow screens, but no field
  or action may disappear solely because the viewport is small.
- Verify at 320, 768, 1024 and 1440 pixels.
- Signed-in shell (`components/app-shell.tsx`): a 264px rail with the brand,
  the workspace name, the navigation in plain-label groups (Company, Hiring,
  Insights, Account in the company workspace, Company Profile first), one
  solid active item, and the person with sign out at the foot. The search
  field sits in a sticky bar above the content, with no keyboard-shortcut
  hint.
- A page opens with `PageHeader`: the title alone, never a label above it,
  then one line about the task running the container's full width.

## 8. Motion and interaction

Motion explains state change. Use short opacity, colour and small positional
transitions. Nothing enters on load or on scroll (U-01). Two owner-approved
exceptions loop: the Vivekium AI mark while it works (U-07) and the page loader
(W-74). Both stop under reduced motion. On the public site, motion is limited to
tabs, open and close, menus and hover. Otherwise avoid decorative looping
motion, spring overshoot, parallax and large transforms. Respect
`prefers-reduced-motion`.

Keyboard focus is visible on every interactive element. Dialogs restore focus,
menus support arrow-key behaviour through their primitives, and async states
announce useful progress or failure text.

## 9. Accessibility and enforcement

Normal text must meet WCAG AA at 4.5:1. Large text and non-text controls must
meet 3:1. `frontend/scripts/check-contrast.mjs` enforces the token pairs. The
typography contract is enforced by `frontend/lib/typography.test.ts`.

Before release:

1. Run `npm run contrast` in `frontend/`.
2. Run the frontend test suite and production build.
3. Inspect public and authenticated surfaces at mobile and desktop widths.
4. Confirm the rendered logo, browser icon and social card use the violet artwork.
5. Search production source for retired navy, green and cream literals, serif
   faces and product-facing ReadyPick copy.
