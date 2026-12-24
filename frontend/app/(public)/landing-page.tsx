import { HomePage } from "@/components/site/v/home";

import PublicLayout from "./layout";
import { LandingView } from "./landing-view";

/**
 * The home page, from the owner's Vivekium Website Preview. `/` sits at the
 * app root, outside the (public) group, so it borrows the group's frame here.
 */
export function LandingPage() {
  return (
    <PublicLayout>
      <LandingView />
      <main id="main">
        <HomePage />
      </main>
    </PublicLayout>
  );
}
