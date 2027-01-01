import type { Config } from "tailwindcss";
import plugin from "tailwindcss/plugin";

/**
 * Vivekium Tailwind theme.
 *
 * Every colour reads a CSS variable in `app/globals.css`, so the light/dark
 * toggle is a variable swap and no component branches on theme.
 *
 * VIOLET IS THE BRAND (owner brief, 2026-12-24, register W-102). `violet-*`
 * is the ramp; `brand-*` is an alias onto it kept for existing call sites.
 * TEAL IS ONLY "CONFIRMED": what a third party confirmed, nothing else.
 *
 *   bg-canvas / bg-surface       product page background / card and public page
 *   text-ink                     headings and primary text
 *   text-muted-foreground        paragraphs (#434A68)
 *   bg-violet-600                primary action, link, icon, highlighted card
 *   bg-violet-700                hover and pressed; the "Very High" chip
 *   bg-violet-50                 alternate section, subtle fill, selected row
 *   bg-teal-50 text-teal-700     the Confirmed label
 *   text-rating-1 / bg-rating-1-bg .. 5   the word-label rating chips
 */
const config: Config = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    container: {
      center: true,
      padding: { DEFAULT: "1.5rem", lg: "2.5rem" },
      screens: { "2xl": "1280px" },
    },
    extend: {
      colors: {
        // --- brand: VIOLET --------------------------------------------------
        violet: {
          50: "hsl(var(--violet-50) / <alpha-value>)",
          100: "hsl(var(--violet-100) / <alpha-value>)",
          200: "hsl(var(--violet-200) / <alpha-value>)",
          300: "hsl(var(--violet-300) / <alpha-value>)",
          400: "hsl(var(--violet-400) / <alpha-value>)",
          500: "hsl(var(--violet-500) / <alpha-value>)",
          600: "hsl(var(--violet-600) / <alpha-value>)",
          700: "hsl(var(--violet-700) / <alpha-value>)",
          800: "hsl(var(--violet-800) / <alpha-value>)",
          900: "hsl(var(--violet-900) / <alpha-value>)",
          DEFAULT: "hsl(var(--violet-600) / <alpha-value>)",
        },

        // --- TEAL: the Confirmed label only (#DDF5F1 fill, #07564F text) ----
        teal: {
          50: "hsl(var(--teal-50) / <alpha-value>)",
          100: "hsl(var(--teal-100) / <alpha-value>)",
          400: "hsl(var(--teal-400) / <alpha-value>)",
          500: "hsl(var(--teal-500) / <alpha-value>)",
          600: "hsl(var(--teal-600) / <alpha-value>)",
          700: "hsl(var(--teal-700) / <alpha-value>)",
          900: "hsl(var(--teal-900) / <alpha-value>)",
          DEFAULT: "hsl(var(--teal-600) / <alpha-value>)",
        },

        // --- brand-* : the product's fills and borders, in ink and grey -------
        // Owner 2026-12-24: violet is about a quarter of the product; solid
        // fills, selected states and pale surfaces are ink, white and grey.
        // Violet text stays violet (text-violet-*).
        brand: {
          100: "hsl(var(--neutral-fill) / <alpha-value>)",
          500: "hsl(var(--violet-400) / <alpha-value>)",
          600: "hsl(var(--ink) / <alpha-value>)",
          700: "hsl(var(--ink-hover) / <alpha-value>)",
          DEFAULT: "hsl(var(--ink) / <alpha-value>)",
        },

        // --- held for review ----------------------------------------------
        // Not `destructive`. A flag is not a rejection, and colouring it like
        // one would make the platform look as though it had decided.
        warning: {
          DEFAULT: "hsl(var(--warning) / <alpha-value>)",
          foreground: "hsl(var(--warning-foreground) / <alpha-value>)",
        },

        // --- semantic surfaces -------------------------------------------
        ink: "hsl(var(--ink) / <alpha-value>)",
        canvas: "hsl(var(--canvas) / <alpha-value>)",
        surface: "hsl(var(--surface) / <alpha-value>)",

        // --- interactive field affordance ---------------------------------
        // `border-field` is the idle boundary of anything you can click or
        // type into; `border-field-hover` is the saturation step-up. `input`
        // already resolves to the idle one, so a primitive that reads
        // `border-input` gets it without any call-site change.
        field: {
          DEFAULT: "hsl(var(--field-border) / <alpha-value>)",
          hover: "hsl(var(--field-border-hover) / <alpha-value>)",
        },

        // --- shadcn aliases (kept so existing primitives keep working) ----
        border: "hsl(var(--border) / <alpha-value>)",
        input: "hsl(var(--input) / <alpha-value>)",
        ring: "hsl(var(--ring) / <alpha-value>)",
        background: "hsl(var(--background) / <alpha-value>)",
        foreground: "hsl(var(--foreground) / <alpha-value>)",
        primary: {
          DEFAULT: "hsl(var(--primary) / <alpha-value>)",
          foreground: "hsl(var(--primary-foreground) / <alpha-value>)",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary) / <alpha-value>)",
          foreground: "hsl(var(--secondary-foreground) / <alpha-value>)",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive) / <alpha-value>)",
          foreground: "hsl(var(--destructive-foreground) / <alpha-value>)",
        },
        muted: {
          DEFAULT: "hsl(var(--muted) / <alpha-value>)",
          foreground: "hsl(var(--muted-foreground) / <alpha-value>)",
        },
        accent: {
          DEFAULT: "hsl(var(--accent) / <alpha-value>)",
          foreground: "hsl(var(--accent-foreground) / <alpha-value>)",
        },
        popover: {
          DEFAULT: "hsl(var(--popover) / <alpha-value>)",
          foreground: "hsl(var(--popover-foreground) / <alpha-value>)",
        },
        card: {
          DEFAULT: "hsl(var(--card) / <alpha-value>)",
          foreground: "hsl(var(--card-foreground) / <alpha-value>)",
        },

        // --- rating ramp: five word labels, one shared ramp ---------------
        rating: {
          "1": "hsl(var(--rating-1-fg) / <alpha-value>)",
          "1-bg": "hsl(var(--rating-1-bg) / <alpha-value>)",
          "2": "hsl(var(--rating-2-fg) / <alpha-value>)",
          "2-bg": "hsl(var(--rating-2-bg) / <alpha-value>)",
          "3": "hsl(var(--rating-3-fg) / <alpha-value>)",
          "3-bg": "hsl(var(--rating-3-bg) / <alpha-value>)",
          "4": "hsl(var(--rating-4-fg) / <alpha-value>)",
          "4-bg": "hsl(var(--rating-4-bg) / <alpha-value>)",
          "5": "hsl(var(--rating-5-fg) / <alpha-value>)",
          "5-bg": "hsl(var(--rating-5-bg) / <alpha-value>)",
        },
      },
      // Brief: buttons 12px, cards 20px. `rounded-xl` is the button and
      // field corner, `rounded-2xl` the card. `rounded-full` stays circular.
      borderRadius: {
        sm: "0.375rem",
        DEFAULT: "0.5rem",
        md: "0.5rem",
        lg: "0.75rem",
        xl: "0.75rem",
        "2xl": "1.25rem",
        "3xl": "1.5rem",
      },
      // TWO FACES (brief): Outfit for headings (`font-display`, which every
      // h1 to h6 carries), Figtree for text (`font-sans`, on `body`). Geist
      // Mono is kept for reference codes and code only. No serif.
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      // THE TYPE SYSTEM (DESIGN.md section 3). Two layers, one scale.
      //
      // 1. The STEPS: 12 / 13 / 15 / 16 / 18 / 24 / 32 / 40 / 48 / 64. Their
      //    line heights are unchanged from 2026-09-19 except `lg`, which is
      //    overwhelmingly a heading size and read gappy at 30px when it wrapped.
      //    TRACKING FOLLOWS SIZE: Outfit is spaced for text, so the text
      //    sizes keep their natural spacing and every step from `lg` up closes
      //    a little more as it grows. Large type set at body spacing is what
      //    makes a heading look typed rather than set.
      //
      // 2. The ROLES: named for what the text IS, each carrying its size, line
      //    height, tracking and weight, so a page title or a table header cannot
      //    drift one call site at a time. `lib/utils.ts` teaches tailwind-merge
      //    these names; without that, `cn("text-label", "text-ink")` would treat
      //    both as colours and silently drop the size.
      //
      // An explicit `leading-*`, `tracking-*` or `font-*` at a call site still
      // wins (those utilities are emitted after `fontSize`), so a deliberate
      // exception stays expressible and stays visible in the diff.
      fontSize: {
        // --- steps ---------------------------------------------------------
        "2xs": ["0.75rem", { lineHeight: "1rem" }],
        xs: ["0.8125rem", { lineHeight: "1.25rem" }],
        sm: ["0.9375rem", { lineHeight: "1.625rem" }],
        base: ["1rem", { lineHeight: "1.75rem" }],
        lg: ["1.125rem", { lineHeight: "1.75rem", letterSpacing: "-0.006em" }],
        xl: ["1.5rem", { lineHeight: "2rem", letterSpacing: "-0.014em" }],
        "2xl": ["2rem", { lineHeight: "2.375rem", letterSpacing: "-0.018em" }],
        "3xl": ["2.5rem", { lineHeight: "2.875rem", letterSpacing: "-0.022em" }],
        "4xl": ["3rem", { lineHeight: "3.25rem", letterSpacing: "-0.024em" }],
        "5xl": ["4rem", { lineHeight: "4.25rem", letterSpacing: "-0.028em" }],

        // --- roles ---------------------------------------------------------
        // Page title: the one h1 of an app screen (PageHeader). 24px under
        // `sm`, 28px from `sm` up; `.type-page-title` carries the switch.
        title: ["1.75rem", { lineHeight: "2.125rem", letterSpacing: "-0.02em", fontWeight: "600" }],
        "title-sm": ["1.5rem", { lineHeight: "1.875rem", letterSpacing: "-0.018em", fontWeight: "600" }],
        // Section heading: a page-level h2, a dialog or sheet title.
        heading: ["1.25rem", { lineHeight: "1.75rem", letterSpacing: "-0.012em", fontWeight: "600" }],
        // Subsection heading and card title: an h3 inside a page or a card.
        subheading: ["1rem", { lineHeight: "1.5rem", letterSpacing: "-0.006em", fontWeight: "600" }],
        // Body: running text and descriptions. The same metrics as `sm`.
        body: ["0.9375rem", { lineHeight: "1.625rem" }],
        // Body small and helper text: hints under a field, secondary lines.
        "body-sm": ["0.8125rem", { lineHeight: "1.25rem" }],
        // Form label: sits above a 15px value, so it is a step smaller and
        // heavier. 14px rather than 13 because the same primitive labels an
        // inline checkbox or radio, where it is the only text the option has.
        label: ["0.875rem", { lineHeight: "1.25rem", fontWeight: "500" }],
        // Metadata: timestamps, counts, reference lines. Pair with tabular-nums.
        meta: ["0.75rem", { lineHeight: "1.125rem", letterSpacing: "0.01em" }],
        // Eyebrow / overline: the small uppercase kicker. `.type-eyebrow`
        // adds the uppercase; the tracking is here so it is one value.
        eyebrow: ["0.75rem", { lineHeight: "1rem", letterSpacing: "0.1em", fontWeight: "600" }],
        // Table cell and table header. 14/20 in a py-3 cell is the 44px row
        // DESIGN.md section 4 specifies; 15/26 made every row 54px and wrapped
        // a job title onto three loose lines.
        table: ["0.875rem", { lineHeight: "1.25rem" }],
        "table-head": ["0.75rem", { lineHeight: "1rem", letterSpacing: "0.06em", fontWeight: "600" }],
        // Chip: the text inside a status, rating, evidence or procurement chip,
        // and a count pill. The one size below `2xs`, and only for text that
        // sits in a bordered box a row has to stay short around.
        chip: ["0.6875rem", { lineHeight: "1rem" }],
        // Reference: a COMPANY-JOB-CANDIDATE code or a system id, set in Geist
        // Mono by `.type-ref`. 12px at 500 reads as a label, not as code.
        ref: ["0.75rem", { lineHeight: "1rem", fontWeight: "500" }],

        // --- marketing roles ------------------------------------------------
        // The public site is spacious and expressive; the product stays dense.
        // None of these belongs on an app screen. Each responsive pair or
        // triple is switched by one class in `globals.css` (`.type-display`,
        // `.type-section-title`, `.type-lead`), never at a call site.
        //
        // Display: a page headline, Outfit. Brief: 64px desktop, 42px phone.
        display: ["4rem", { lineHeight: "1.05", letterSpacing: "-0.02em", fontWeight: "700" }],
        "display-md": ["3.25rem", { lineHeight: "1.06", letterSpacing: "-0.02em", fontWeight: "700" }],
        "display-sm": ["2.625rem", { lineHeight: "1.08", letterSpacing: "-0.02em", fontWeight: "700" }],
        // Section title: a section heading, Outfit. Brief: 42px desktop, 31px phone.
        section: ["2.625rem", { lineHeight: "1.14", letterSpacing: "-0.02em", fontWeight: "650" }],
        "section-md": ["2.25rem", { lineHeight: "1.15", letterSpacing: "-0.02em", fontWeight: "650" }],
        "section-sm": ["1.9375rem", { lineHeight: "1.18", letterSpacing: "-0.018em", fontWeight: "650" }],
        // Lead: the paragraph under a headline. 18 / 21px.
        lead: ["1.3125rem", { lineHeight: "1.5" }],
        "lead-sm": ["1.125rem", { lineHeight: "1.6" }],
        // Marketing prose: body text on a public page. Brief: 18px.
        "prose-lg": ["1.125rem", { lineHeight: "1.6" }],
        // The public site's smaller fixed sizes, from the brief's preview.
        // A call site's own `leading-*` still wins where it sets one.
        // 15px: the sample report's header line, the phone header button.
        "site-sm": ["0.9375rem", { lineHeight: "1.5" }],
        // 16.5px: a header link, a sample report row.
        "site-md": ["1.03rem", { lineHeight: "1.5" }],
        // 17px: a button, a role tab, a /why table cell.
        "site-lg": ["1.0625rem", { lineHeight: "1.5" }],
        // 23px: a card heading.
        "card-title": ["1.4375rem", { lineHeight: "1.25" }],
        // 30px on a phone, 38px from `md` up: the sign-in and sign-up heading.
        "auth-title-sm": ["1.875rem", { lineHeight: "1.25", letterSpacing: "-0.025em", fontWeight: "600" }],
        "auth-title": ["2.375rem", { lineHeight: "1.25", letterSpacing: "-0.025em", fontWeight: "600" }],
        // 28px: a leader's name on /company.
        "leader-name": ["1.75rem", { lineHeight: "1.25" }],
        // 25px: the violet line under a headline, on a phone.
        subline: ["1.5625rem", { lineHeight: "1.25" }],
        // 32px: a plan's price.
        price: ["2rem", { lineHeight: "1.25" }],
        // 40px: a step's number.
        "step-number": ["2.5rem", { lineHeight: "1" }],
        // 62px and 84px: a headline figure, on a phone and from `md` up.
        stat: ["3.875rem", { lineHeight: "1" }],
        "stat-lg": ["5.25rem", { lineHeight: "1" }],
      },
      boxShadow: {
        // Elevation is for what floats; page surfaces stay flat. Tinted ink.
        card: "0 1px 2px hsl(var(--violet-900) / 0.04), 0 1px 3px hsl(var(--violet-900) / 0.03)",
        "card-hover":
          "0 2px 6px hsl(var(--violet-900) / 0.07), 0 1px 3px hsl(var(--violet-900) / 0.05)",

        overlay:
          "0 2px 4px hsl(var(--violet-900) / 0.06), 0 4px 12px hsl(var(--violet-900) / 0.10)",

        modal:
          "0 8px 24px hsl(var(--violet-900) / 0.12), 0 2px 6px hsl(var(--violet-900) / 0.08)",

        hero: "0 16px 48px hsl(var(--violet-900) / 0.16)",

        pop: "0 2px 4px hsl(var(--violet-900) / 0.06), 0 4px 12px hsl(var(--violet-900) / 0.10)",
        brand: "0 1px 2px hsl(var(--violet-900) / 0.06)",
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" },
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" },
        },
        // --- Magic UI keyframes, expressed for Tailwind v3 ----------------
        marquee: {
          from: { transform: "translateX(0)" },
          to: { transform: "translateX(calc(-100% - var(--gap)))" },
        },
        "marquee-vertical": {
          from: { transform: "translateY(0)" },
          to: { transform: "translateY(calc(-100% - var(--gap)))" },
        },
        "aurora-drift": {
          "0%, 100%": { transform: "translate3d(0,0,0) scale(1)" },
          "50%": { transform: "translate3d(4%, -3%, 0) scale(1.08)" },
        },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
        marquee: "marquee var(--duration) infinite linear",
        "marquee-vertical": "marquee-vertical var(--duration) linear infinite",
        "aurora-drift": "aurora-drift 18s ease-in-out infinite",
      },
    },
  },
  plugins: [
    require("tailwindcss-animate"),
    // How much room a block has, not the window: the V-HINT Analysis opens on a
    // page beside the menu and in a dialog. Needs an ancestor with
    // `[container-type:inline-size]`; without one the narrow layout stays.
    plugin(({ addVariant }) => {
      addVariant("roomy", "@container (min-width: 36rem)");
      addVariant("broad", "@container (min-width: 50rem)");
    }),
  ],
};

export default config;
