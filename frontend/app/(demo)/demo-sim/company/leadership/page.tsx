"use client";

import * as React from "react";
import { Check, Sparkles } from "lucide-react";

import { EmptyState, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { day } from "@/lib/demo-sim/format";
import { latency } from "@/lib/demo-sim/store";
import { NOT_USED, departmentsOf, leaderInput, saveLeadership, type LeadershipInput, type StaffMember } from "@/lib/demo-sim/workspace";
import { COMPANY_ROLE_LABELS } from "@/lib/staff-roles";
import { CompanyPage, useRun, useWorkspace } from "../../_components/workspace";

type Fields = Pick<LeadershipInput, "requirements" | "ideal" | "departments">;

const savedLine = (input: LeadershipInput) => `Version ${input.version}, saved by ${input.savedBy} on ${day(input.at)}.`;

/** The words a draft offers. They are scripted: nothing is generated. */
const draftFor = (departments: string[], head: string | null): Fields =>
  head
    ? {
        requirements: `Show a piece of ${head} work they finished and what changed because of it.\nAsk for a review before the work is released.`,
        ideal: "Handle the team's regular work without supervision within three months.",
        departments: {},
      }
    : {
        requirements: "Explain a decision in plain words to someone outside the team.\nTake a problem from first report to a fix that stays fixed.",
        ideal: "",
        departments: Object.fromEntries(departments.map((name) => [name, `Describe how their work in ${name} helped a customer.`])),
      };

function Editor({ me, saved, departments }: { me: StaffMember; saved: LeadershipInput | undefined; departments: string[] }) {
  const head = me.role === "functional_head" ? me.department : null;
  const { busy, run } = useRun();
  const [drafting, setDrafting] = React.useState(false);
  const [drafted, setDrafted] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [fields, setFields] = React.useState<Fields>({
    requirements: saved?.requirements ?? "",
    ideal: saved?.ideal ?? "",
    departments: saved?.departments ?? {},
  });

  const draft = async () => {
    setDrafting(true);
    await latency();
    setFields(draftFor(departments, head));
    setDrafted(true);
    setDrafting(false);
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const empty = !fields.requirements.trim();
    setError(empty ? "Write at least one requirement." : null);
    if (empty) return;
    if (await run((state) => saveLeadership(state, me.id, { ...fields, usedDraft: drafted }), { title: "Leadership Intelligence saved" })) setDrafted(false);
  };

  return (
    <Section
      title={head ? `Your input for ${head}` : "Your input for the company"}
      description={
        head
          ? `What ${head} needs from its people. Write one requirement on each line.`
          : "What the company needs from the people it hires, across the company and for each department."
      }
    >
      <form onSubmit={save} noValidate className="space-y-5">
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" variant="outline" disabled={drafting || busy} onClick={() => void draft()}>
            <Sparkles aria-hidden="true" /> {drafting ? "Drafting" : "Generate draft with AI"}
          </Button>
          {drafted ? <Badge variant="outline">Sample draft, not saved</Badge> : null}
        </div>
        {drafted ? (
          <div className="rounded-lg border border-border p-3 text-sm">
            <p className="font-medium">Draft prepared using:</p>
            <ul className="mt-1 space-y-1">
              {["Company profile", "Open jobs and their JDs"].map((source) => (
                <li key={source} className="flex items-center gap-2"><Check className="h-4 w-4" aria-hidden="true" />{source}</li>
              ))}
            </ul>
            <p className="mt-2">In this demo the wording is a fixed sample.</p>
          </div>
        ) : null}
        <FormField label={head ? "Department requirements" : "Company-wide hiring requirements"} htmlFor="lead-requirements" required error={error}>
          <Textarea id="lead-requirements" rows={5} value={fields.requirements} onChange={(event) => setFields({ ...fields, requirements: event.target.value })} />
        </FormField>
        {head ? (
          <FormField label={`What should a person joining ${head} be able to do?`} htmlFor="lead-ideal">
            <Textarea id="lead-ideal" rows={4} value={fields.ideal} onChange={(event) => setFields({ ...fields, ideal: event.target.value })} />
          </FormField>
        ) : (
          departments.map((name, index) => (
            <FormField key={name} label={`${name} expectations`} htmlFor={`lead-department-${index}`}>
              <Textarea
                id={`lead-department-${index}`}
                rows={3}
                value={fields.departments[name] ?? ""}
                onChange={(event) => setFields({ ...fields, departments: { ...fields.departments, [name]: event.target.value } })}
              />
            </FormField>
          ))
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={busy || drafting}>{busy ? "Saving" : "Save"}</Button>
          {saved ? <p className="text-sm">{savedLine(saved)}</p> : null}
        </div>
        {saved?.notUsed.length ? (
          <div className="rounded-lg border border-border p-3 text-sm">
            <p className="font-medium">Lines not used in hiring</p>
            <p className="mt-1">
              These were saved with your version but are kept out of job drafting and assessment. Rewrite each as something a person could be seen doing.
            </p>
            <ul className="mt-2 space-y-2">
              {saved.notUsed.map((line, index) => (
                <li key={index}><span className="font-medium">&ldquo;{line.text}&rdquo;</span> {NOT_USED[line.reason]}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </form>
    </Section>
  );
}

function Saved({ input }: { input: LeadershipInput }) {
  return (
    <li className="space-y-2 py-4 text-sm">
      <p className="font-semibold">{COMPANY_ROLE_LABELS[input.role]}{input.department ? `, ${input.department}` : ""}</p>
      <p className="whitespace-pre-line">{input.requirements}</p>
      {input.ideal ? <p className="whitespace-pre-line">{input.ideal}</p> : null}
      {Object.entries(input.departments)
        .filter(([, text]) => text.trim())
        .map(([name, text]) => <p key={name}><span className="font-medium">{name}:</span> {text}</p>)}
      <p>{savedLine(input)}</p>
    </li>
  );
}

export default function LeadershipPage() {
  const { state, me, can } = useWorkspace();
  if (!me) return null;
  const saved = leaderInput(state, me.companyId, me.role, me.role === "functional_head" ? me.department : null);
  const all = state.leadership.filter((item) => item.companyId === me.companyId);
  const canWrite = can("author_leadership_intelligence");
  return (
    <CompanyPage
      title="Leadership Intelligence"
      needs={["author_leadership_intelligence", "view_leadership_intelligence"]}
      description="What your leaders want from the people you hire. Saved versions shape how jobs are drafted and how candidates are assessed."
    >
      <div className="max-w-4xl space-y-6">
        {canWrite ? <Editor key={me.id} me={me} saved={saved} departments={departmentsOf(state, me.companyId)} /> : null}
        {can("view_leadership_intelligence") ? (
          <Section title="Across the company" description="Every leader's latest saved version. Each leader edits only their own.">
            <ReadOnlyNotice
              canEdit={canWrite}
              resource="Leadership Intelligence"
              message="Leadership Intelligence is written by your CEO, your MD and each department's Functional Head. You can read what they saved."
            />
            {all.length === 0 ? <EmptyState title="Nothing saved yet" description="Each leader's input appears here once they save it." /> : null}
            <ul className="divide-y divide-border">{all.map((input) => <Saved key={input.id} input={input} />)}</ul>
          </Section>
        ) : null}
      </div>
    </CompanyPage>
  );
}
