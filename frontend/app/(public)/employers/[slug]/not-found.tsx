import type { Metadata } from "next";

import { EmployerNotFound } from "./employer-profile";

export const metadata: Metadata = { title: "Employer page not found" };

/** An unknown or hidden employer: the page's own words, with status 404. */
export default function NotFound() {
  return (
    <main id="main">
      <EmployerNotFound />
    </main>
  );
}
