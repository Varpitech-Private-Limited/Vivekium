"use client";

import * as React from "react";
import { Check, Sparkles } from "lucide-react";

import { Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { day } from "@/lib/demo-sim/format";
import { latency } from "@/lib/demo-sim/store";
import { NOT_USED, leaderInput, leadersOf, saveLeadership, titleOf, type LeadershipInput, type StaffMember } from "@/lib/demo-sim/workspace";
import { CompanyPage, useRun, useWorkspace } from "../../_components/workspace";

type Fields = Pick<LeadershipInput, "goals" | "requirements" | "ideal">;

const savedLine = (input: LeadershipInput) => `Version ${input.version}, saved by ${input.savedBy} on ${day(input.at)}.`;

/** The three fields every leader has, about the company or about their one department. */
function questions(department: string | null): { key: keyof Fields; label: string; hint: string }[] {
  const whose = department ?? "the company";
  return [
    {
      key: "goals",
      label: department ? "Department goals" : "Company goals",
      hint: `Where is ${whose} heading, and what must new people help it achieve?`,
    },
    {
      key: "requirements",
      label: department ? "Department requirements" : "Company requirements",
      hint: department
        ? `What does ${department} need from its people and future hires?`
        : "What does the company need from everybody it hires, and what standards matter across it?",
    },
    {
      key: "ideal",
      label: "The ideal person",
      hint: `What should ${department ? "a" : "any"} person joining ${whose} be able to do, demonstrate or achieve?`,
    },
  ];
}

/** The words a draft offers. They are scripted: nothing is generated. */
const draftFor = (department: string | null): Fields =>
  department
    ? {
        goals: `Make ${department} the team other teams plan around.\nFinish what is started before taking on more.`,
        requirements: `Show a piece of ${department} work they finished and what changed because of it.\nAsk for a review before the work is released.`,
        ideal: "Handle the team's regular work without supervision within three months.",
      }
    : {
        goals: "Open in new regions while keeping the customers we have.\nMake each service easier to run than it was last year.",
        requirements: "Explain a decision in plain words to someone outside the team.\nFinish work to the standard agreed at the start.",
        ideal: "Take a problem from first report to a fix that stays fixed.",
      };

function Editor({ me, saved }: { me: StaffMember; saved: LeadershipInput | undefined }) {
  const { department } = me;
  const { busy, run } = useRun();
  const [drafting, setDrafting] = React.useState(false);
  const [drafted, setDrafted] = React.useState(false);
  const [fields, setFields] = React.useState<Fields>({
    goals: saved?.goals ?? "",
    requirements: saved?.requirements ?? "",
    ideal: saved?.ideal ?? "",
  });

  const draft = async () => {
    setDrafting(true);
    await latency();
    setFields(draftFor(department));
    setDrafted(true);
    setDrafting(false);
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (await run((state) => saveLeadership(state, me.id, { ...fields, usedDraft: drafted }), { title: "Leadership Intelligence saved" })) setDrafted(false);
  };

  return (
    <Section
      title={department ? `What ${department} needs` : "What the company needs"}
      description="Your words are used to rank candidates and to write and score their assessments. They never hold up a job."
    >
      <form onSubmit={save} noValidate className="space-y-5">
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" variant="outline" disabled={drafting || busy} onClick={() => void draft()}>
            <Sparkles aria-hidden="true" /> {drafting ? "Drafting" : "Generate draft with AI"}
          </Button>
          {drafted ? <Badge variant="outline">AI draft, not saved</Badge> : null}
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
        {questions(department).map(({ key, label, hint }) => (
          <FormField key={key} label={label} htmlFor={`lead-${key}`} hint={hint}>
            <Textarea id={`lead-${key}`} rows={5} maxLength={4000} value={fields[key]} onChange={(event) => setFields({ ...fields, [key]: event.target.value })} />
          </FormField>
        ))}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={busy || drafting}>{busy ? "Saving" : "Save"}</Button>
          {saved ? <p className="text-sm">{savedLine(saved)}</p> : null}
        </div>
        {saved?.notUsed.length ? (
          <div className="rounded-lg border border-border p-3 text-sm">
            <p className="font-medium">Lines not used in hiring</p>
            <p className="mt-1">
              These were saved with your version but are not used for ranking or assessments. Rewrite each as something a person could be seen doing.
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

function Leader({ title, input, department }: { title: string; input: LeadershipInput | undefined; department: string | null }) {
  return (
    <li className="space-y-3 py-4 text-sm">
      <div>
        <h4 className="font-semibold">{title}</h4>
        <p>{input ? savedLine(input) : "Nothing saved yet."}</p>
      </div>
      {questions(department).map(({ key, label }) =>
        input?.[key] ? (
          <div key={key}>
            <p className="font-medium">{label}</p>
            <p className="whitespace-pre-line">{input[key]}</p>
          </div>
        ) : null,
      )}
    </li>
  );
}

export default function LeadershipPage() {
  const { state, me, can } = useWorkspace();
  if (!me) return null;
  const canWrite = can("author_leadership_intelligence");
  const { company, departments } = leadersOf(state, me.companyId);
  // A department's input stays in use after its head leaves.
  const unheaded = state.leadership.filter((item) => item.companyId === me.companyId && item.department && !departments.some((head) => head.department === item.department));
  return (
    <CompanyPage
      title="Leadership Intelligence"
      needs={["author_leadership_intelligence", "view_leadership_intelligence"]}
      description="What your leaders need from the people you hire. It shapes how candidates are ranked and assessed."
    >
      <div className="max-w-4xl space-y-6">
        {canWrite ? <Editor key={me.id} me={me} saved={leaderInput(state, me)} /> : null}
        {can("view_leadership_intelligence") ? (
          <Section title="Across the company" description="What every leader last saved. Each leader edits only their own." contentClassName="space-y-6">
            <ReadOnlyNotice
              canEdit={canWrite}
              resource="Leadership Intelligence"
              message="Leadership Intelligence is written by your company's leaders and department heads. You can read what they saved."
            />
            {([["Company leaders", company, []], ["Department heads", departments, unheaded]] as const).map(([title, leaders, others]) => (
              <section key={title} aria-label={title}>
                <h3 className="text-subheading font-semibold">{title}</h3>
                {leaders.length + others.length === 0 ? <p className="mt-2 text-sm">None on your team yet. Your Super Admin adds them on the Departments and Staff page.</p> : null}
                <ul className="divide-y divide-border">
                  {leaders.map((leader) => (
                    <Leader
                      key={leader.id}
                      title={[leader.name, titleOf(leader), leader.department].filter(Boolean).join(", ")}
                      input={leaderInput(state, leader)}
                      department={leader.department}
                    />
                  ))}
                  {others.map((input) => <Leader key={input.id} title={`Functional Head, ${input.department}`} input={input} department={input.department} />)}
                </ul>
              </section>
            ))}
          </Section>
        ) : null}
      </div>
    </CompanyPage>
  );
}
