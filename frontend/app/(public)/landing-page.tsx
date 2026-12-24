import { HomeSections } from "@/components/site/home/home-sections";

import PublicLayout from "./layout";
import { LandingView } from "./landing-view";

/**
 * The home page (owner brief 2026-12-24, "Home page (/)"). `/` sits at the
 * app root, outside the (public) group, so it borrows the group's frame here
 * rather than keeping a second copy of it.
 */
export function LandingPage() {
  return (
    <PublicLayout>
      <LandingView />
      <main id="main">
        <HomeSections />
      </main>
    </PublicLayout>
  );
}
