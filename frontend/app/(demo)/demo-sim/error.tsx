"use client";

import { Button } from "@/components/ui/button";
import { resetDemo } from "@/lib/demo-sim/store";
import { EntryCard } from "./_components/entry-card";

export default function DemoError({ reset }: { error: Error; reset: () => void }) {
  return (
    <EntryCard title="This page could not be shown" description="Try again. If it keeps happening, start the demo with fresh sample data.">
      <div className="flex flex-wrap gap-3" role="alert">
        <Button onClick={reset}>Try again</Button>
        <Button
          variant="outline"
          onClick={() => {
            resetDemo();
            reset();
          }}
        >
          Reset demo data
        </Button>
      </div>
    </EntryCard>
  );
}
