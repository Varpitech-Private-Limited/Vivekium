# Vivekium design system

**Status:** current. Released 2026-12-24 (register W-102, W-104, W-105). **Reviewed:** 2026-12-24 against the owner's [website brief](docs/product/website-brief-2026-12-24.md), `frontend/app/globals.css`, `frontend/tailwind.config.ts` and `frontend/app/layout.tsx`.

This is the visual contract for the public site, every product portal, admin,
the demo, sign-in, registration, emails and the share image. It is
current-state documentation only. Retired palettes, marks and typefaces are
recorded in [docs/history/](docs/history/2026-12-24-navy-theme-and-old-public-site.md).

## 1. Direction

Vivekium is calm, evidence-led enterprise software. White surfaces, ink
actions and structure, violet as the accent (about a quarter of the colour,
W-105); hierarchy comes from spacing, type and borders. Light only (W-104).

The system rejects:

- navy, green and cream as brand colours, and any serif face;
- multicolour gradients and glowing colour fields;
- decoration that competes with candidate evidence;
- heavy shadows and floating card stacks;
- colour as the only carrier of status.

## 2. Palette

The tokens in `frontend/app/globals.css` resolve to these anchors. Never
hardcode a hex in a component.

| Name | Token | Hex | Use |
|---|---|---|---|
| Violet | `violet-600` | `#7F43EC` | Links, the logo, focus rings, grade chips, the AI indicator |
| Deep violet | `violet-700` | `#5A25C4` | Button hover, "Very High" chip |
| Mid violet | `violet-200` | `#BFA0F7` | "High" chip, borders |
| Light violet | `violet-100` | `#E6DAFF` | "Medium" chip, slanted shapes |
| Pale violet | `violet-50` | `#F5F0FF` | Alternate section, subtle fill, selected row |
| Ink | `--ink`, `violet-900` | `#060E36` | Headings, dark sections, footer |
| Text | `--muted-ink` | `#434A68` | Paragraphs |
| White | `--surface` | `#FFFFFF` | Cards and the public page |
| Product canvas | `--canvas` | `#F6F6F8` | The product's page behind cards |
| Neutral fill | `--neutral-fill`, `brand-100` | `#F4F4F6` | Pale fill, selected row, chip |
| Ink hover | `--ink-hover`, `brand-700` | `#2A2B33` | A solid ink fill on hover |
| Line | `--border-token` | `#E3E4EE` | Dividers and passive borders |
| Soft teal | `teal-50`, `teal-700` | `#DDF5F1`, `#07564F` | Only the "Confirmed" label |

### Semantic rules

- `brand-600` is ink and `brand-100` the neutral fill: solid fills, selected
  states and pale surfaces are ink, white and grey. Violet text uses `text-violet-*`.
- Teal marks what a third party confirmed and nothing else.
- Rating chips, strongest first: Very High deep violet with white text, High
  mid violet with ink text, Medium light violet with ink text, Low white with
  an ink border. The word is always printed. Never green, never red.
- Red and amber serve destructive, warning and operational states only.
- A control's idle boundary uses `--field-border`, which reaches WCAG 1.4.11.

### Light only

There is no dark theme and no theme choice (W-104). A dark band
(`.band-dark`) is an ink section inside the light page.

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

Primary buttons are ink with white labels and `#2A2B33` on hover. Secondary buttons use a surface fill, ink text and a visible border.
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

### Sign-in

`AuthShell` is the one frame for sign-in, registration and invitations (owner,
2026-12-31). On a wide display the drawing takes 30% and the card side 70%. The
card is 780px wide with 19px text; on a phone it takes the full width with 17px
text. `.auth-card` in `globals.css` sets those sizes, and the 56px fields and
main buttons, for everything inside it; an element that differs sets its own
`--auth-text`. Nothing scales with the screen height: the card is centred with
`my-auto`, so it is never cut off at the top, and its side scrolls when the
screen is too short. Login, Register your company and Create your account show
"Back to Home" at the top left, above the card on a phone; the staff sign-in,
team invitation and assessment invitation pages do not.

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
