import Link from "next/link";

import { Button } from "@/components/ui/button";
import { EntryCard } from "./_components/entry-card";

export default function DemoNotFound() {
  return (
    <EntryCard title="Page not found" description="There is nothing at this address in the demo.">
      <Button asChild>
        <Link href="/demo-sim">Back to portals</Link>
      </Button>
    </EntryCard>
  );
}
