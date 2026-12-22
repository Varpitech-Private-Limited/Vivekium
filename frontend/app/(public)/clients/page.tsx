import type { Metadata } from "next";

import { ClientsSections } from "@/components/landing/clients-sections";
import { CtaBand } from "@/components/landing/home-sections";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/clients",
  title: "Clients",
  description:
    "Vivekium is opening conversations with organisations interested in a more considered approach to acquiring Human Intelligence.",
});

export default function ClientsPage() {
  return (
    <main id="main">
      <ClientsSections />
      <CtaBand />
    </main>
  );
}
