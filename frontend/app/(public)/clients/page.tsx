import type { Metadata } from "next";
import Link from "next/link";

import { ClientsSections } from "@/components/landing/clients-sections";
import { CtaBand } from "@/components/landing/home-sections";
import { Button } from "@/components/ui/button";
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
      <CtaBand>
        <Button asChild size="xl">
          <Link href="/demo">Start a conversation</Link>
        </Button>
      </CtaBand>
    </main>
  );
}
