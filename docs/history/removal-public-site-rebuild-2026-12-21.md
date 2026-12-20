# Public site rebuild, 2026-12-21

**What was removed.** The home page's city drawing and its pointer shift (`components/ui/sketch-city-hero.tsx` and `.css`, motion exception U-11), the "Explore Vivekium" list of one-liners with the fictional sample card (`components/landing/home-summary.tsx`), the seven-purpose wheel (`why-wheel.tsx`), the six-step process, four question-style parameter cards, five-stage candidate block and trust grid on `/company` (`company-vivekium.tsx`), and the old `/why`, `/report` sections (`contrast-section.tsx`, `parameters-section.tsx`, `analysis-section.tsx`, `trust-section.tsx`).

**Why.** The founder's walkthrough of 2026-12-21 rejected the site: eyebrow labels, full stops in headings, one-line cards with no collective meaning, copy that revealed how Vivekium works inside (agents, steps, who confirms what, probing questions), and phrases such as "in plain words", "fictional candidate" and "One analysis per candidate".

**Replaced by.** The rebuilt site described in [../product/LANDING_PAGE.md](../product/LANDING_PAGE.md) and DESIGN.md section 2 and section 8. The sign-in art (`public/hero-city/*`, `scripts/draw-hero-city.mjs`, used by `components/auth-shell.tsx`) stays.

**Earlier text.** `git show HEAD~1:frontend/components/landing/company-vivekium.tsx` and siblings, on the site lane branch.
