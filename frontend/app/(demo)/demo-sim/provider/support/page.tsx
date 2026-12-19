"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { providerName } from "@/lib/demo-sim/provider";
import { useDemo } from "@/lib/demo-sim/store";
import type { SupportThreadStatus } from "@/lib/types";
import { DemoPage } from "../../_components/demo-shell";
import { SupportDesk } from "../../_components/support-desk";

const FILTERS: { value: SupportThreadStatus | "all"; label: string }[] = [
  { value: "open", label: "Waiting on us" },
  { value: "awaiting_customer", label: "Waiting on the customer" },
  { value: "resolved", label: "Resolved" },
  { value: "all", label: "All" },
];

export default function ProviderSupportPage() {
  const state = useDemo();
  const [filter, setFilter] = React.useState<SupportThreadStatus | "all">("open");
  const [openId, setOpenId] = React.useState<string | null>(null);
  const waiting = state.supportThreads.filter((thread) => thread.status === "open").length;
  return (
    <DemoPage title="Support" description={`Conversations from every customer. ${waiting} waiting on us.`}>
      <div role="group" aria-label="Show" className="mb-6 flex flex-wrap gap-2">
        {FILTERS.map((item) => (
          <Button
            key={item.value}
            size="sm"
            variant={filter === item.value ? "default" : "outline"}
            aria-pressed={filter === item.value}
            onClick={() => {
              setFilter(item.value);
              setOpenId(null);
            }}
          >
            {item.label}
          </Button>
        ))}
      </div>
      <SupportDesk
        threads={state.supportThreads.filter((thread) => filter === "all" || thread.status === filter)}
        side="staff"
        name={providerName(state)}
        openId={openId}
        onOpen={setOpenId}
        empty="No conversation is in this state."
      />
    </DemoPage>
  );
}
