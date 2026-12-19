"use client";

import { act, useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";
import { RecordEditor } from "../../_components/record-editor";
import { ThemeCard } from "../../_components/theme-card";

export default function BDSettingsPage() {
  const state = useDemo();
  const me = state.personas.find((persona) => persona.id === state.session.bd);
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
            })
          }
        />
        <ThemeCard />
      </div>
    </DemoPage>
  );
}
