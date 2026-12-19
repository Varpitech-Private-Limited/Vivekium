"use client";

import { Section, DetailItem } from "@/components/page-primitives";
import { act, useDemo } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import { DemoPage } from "./demo-shell";
import { RecordEditor } from "./record-editor";
import { ThemeCard } from "./theme-card";

type Account = { name: string; email: string };

/** Account and appearance for a portal whose people are only personas. */
export function AccountSettings({ portal, onSave }: { portal: "bd" | "provider"; onSave?: (draft: DemoState, id: string, account: Account) => void }) {
  const state = useDemo();
  const me = state.personas.find((persona) => persona.id === state.session[portal]);
  if (!me) return null;
  return (
    <DemoPage title="Settings" description="Your account details and how the product looks.">
      <div className="mx-auto max-w-3xl space-y-6">
        <RecordEditor
          title="Account"
          fields={[
            { key: "name", label: "Name", required: true },
            { key: "email", label: "Email", type: "email", required: true },
          ]}
          rows={[{ name: me.name, email: me.email }]}
          onSave={([row]) =>
            act((draft) => {
              const persona = draft.personas.find((item) => item.id === me.id);
              if (persona) Object.assign(persona, row);
              onSave?.(draft, me.id, row);
            })
          }
        />
        <Section title="Access"><dl><DetailItem label="Role">{me.role}</DetailItem></dl></Section>
        <ThemeCard />
      </div>
    </DemoPage>
  );
}
