/**
 * The screens `product-showcase.tsx` walks through. Each one is a whole window
 * of the product at 1200 by 700, built from the product's own tokens, labels
 * and navigation. Every person and role is fictional. Words only: no score, no
 * number beside an assessment, no progress bar.
 */
import type { ReactNode } from "react";
import {
  BellRing,
  Briefcase,
  Check,
  Compass,
  CreditCard,
  FileText,
  Gauge,
  LayoutDashboard,
  ListChecks,
  Lock,
  MessagesSquare,
  Mic,
  Send,
  Settings,
  ShieldCheck,
  UserRound,
  Users,
  Users2,
  type LucideIcon,
} from "lucide-react";

import { LogoGlyph, VivekiumAiMark } from "@/components/brand";
import { Badge, ratingVariant } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

import { PARAMETERS, SAMPLE_CANDIDATES } from "./sample-analysis";

export type SideKey = "company" | "candidate";

export const SIDES: Record<SideKey, { label: string; title: string }> = {
  company: {
    label: "Company workspace",
    title: "You define the role. You make the offer.",
  },
  candidate: {
    label: "Candidate interface",
    title: "The agents do everything between.",
  },
};

type NavEntry = [string, LucideIcon];

const COMPANY_NAV: NavEntry[] = [
  ["Dashboard", LayoutDashboard],
  ["Jobs", Briefcase],
  ["Candidates", Users2],
  ["Staff", Users],
  ["Company Profile", FileText],
  ["Leadership Intelligence", Compass],
  ["Intelligence", Gauge],
  ["Compliance", ShieldCheck],
  ["Billing", CreditCard],
  ["Settings", Settings],
];

const CANDIDATE_NAV: NavEntry[] = [
  ["New Jobs", Briefcase],
  ["Applied Jobs", ListChecks],
  ["Updates", BellRing],
  ["Messages", MessagesSquare],
  ["My Profile", UserRound],
];

function Window({
  side,
  active,
  title,
  note,
  action,
  children,
}: {
  side: SideKey;
  active: string;
  title: string;
  note: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  const company = side === "company";
  return (
    <div className="flex h-full bg-canvas text-ink">
      <aside className="flex w-[232px] shrink-0 flex-col border-r border-border bg-surface px-3 py-5">
        <div className="flex items-center gap-2 px-2">
          <LogoGlyph className="h-7 w-7" />
          <span className="font-display text-[22px] leading-none">Vivekium</span>
        </div>
        <p className="mt-4 px-2 text-[11px] font-semibold uppercase tracking-widest text-muted-foreground">
          {company ? "Client-Org Portal" : "Candidate Portal"}
        </p>
        <ul className="mt-3 space-y-1">
          {(company ? COMPANY_NAV : CANDIDATE_NAV).map(([label, Icon]) => (
            <li
              key={label}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium",
                label === active && "bg-brand-600 text-white",
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </li>
          ))}
        </ul>
        <div className="mt-auto flex items-center gap-3 rounded-lg bg-secondary px-3 py-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-full bg-brand-600 text-xs font-semibold text-white">
            {company ? "N" : "A"}
          </span>
          <span className="text-[13px] font-semibold">{company ? "Nisha Menon" : "Asha Rao"}</span>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col px-8 py-6">
        <div className="flex items-start justify-between gap-4 border-b border-border pb-4">
          <div>
            <h3 className="text-[26px] font-medium leading-tight">{title}</h3>
            <p className="mt-1 text-[13px] text-muted-foreground">{note}</p>
          </div>
          {action}
        </div>
        <div className="min-h-0 flex-1 pt-5">{children}</div>
      </div>
    </div>
  );
}

const Panel = ({ className, children }: { className?: string; children: ReactNode }) => (
  <div className={cn("rounded-xl border border-border bg-surface p-4", className)}>{children}</div>
);

const Button = ({ children, quiet = false }: { children: ReactNode; quiet?: boolean }) => (
  <span
    className={cn(
      "inline-flex items-center gap-2 rounded-lg px-4 py-2 text-[13px] font-semibold",
      quiet ? "border border-border bg-surface" : "bg-brand-600 text-white",
    )}
  >
    {children}
  </span>
);

const Chip = ({ children, evidence = false }: { children: ReactNode; evidence?: boolean }) => (
  <span
    className={cn(
      "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[12px] font-semibold",
      evidence ? "bg-teal-50 text-teal-700" : "bg-secondary",
    )}
  >
    {children}
  </span>
);

const Drafting = ({ children }: { children: string }) => (
  <span className="inline-flex items-center gap-2.5 rounded-full border border-border bg-surface px-4 py-2 text-[13px] font-semibold">
    <VivekiumAiMark size={20} thinking />
    <span className="vk-shimmer">{children}</span>
  </span>
);

function Table({ head, rows, widths }: { head: string[]; rows: ReactNode[][]; widths: string }) {
  return (
    <Panel className="p-0">
      <div className="grid gap-3 border-b border-border bg-canvas px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground" style={{ gridTemplateColumns: widths }}>
        {head.map((h) => (
          <span key={h}>{h}</span>
        ))}
      </div>
      {rows.map((row, i) => (
        <div
          key={i}
          className={cn("grid items-center gap-3 border-b border-border px-5 py-3.5 text-[13px] last:border-b-0", i === 0 && "bg-teal-50/60")}
          style={{ gridTemplateColumns: widths }}
        >
          {row.map((cell, k) => (
            <span key={k} className={cn(k === 0 && "font-semibold")}>
              {cell}
            </span>
          ))}
        </div>
      ))}
    </Panel>
  );
}

const Rating = ({ word }: { word: string }) => <Badge variant={ratingVariant(word)}>{word}</Badge>;

const TileList = ({ items }: { items: [string, string, string][] }) => (
  <div className="grid grid-cols-2 gap-4">
    {items.map(([title, body, state]) => (
      <Panel key={title} className="p-5">
        <div className="flex items-center justify-between gap-3">
          <p className="text-[15px] font-semibold">{title}</p>
          <Chip evidence>{state}</Chip>
        </div>
        <p className="mt-2 text-[13px] leading-6 text-muted-foreground">{body}</p>
      </Panel>
    ))}
  </div>
);

export interface Screen {
  id: string;
  side: SideKey;
  tab: string;
  summary: string;
  render: () => ReactNode;
}

export const SCREENS: Screen[] = [
  {
    id: "dashboard",
    side: "company",
    tab: "Dashboard",
    summary: "open roles with the stage each one has reached and what needs a person next.",
    render: () => (
      <Window side="company" active="Dashboard" title="Dashboard" note="Every open role and what it needs from you." action={<Button>Post a job</Button>}>
        <TileList
          items={[
            ["Senior Data Engineer", "Skills are locked. Invitations are out and assessments are coming in.", "Assessing"],
            ["Product Manager, Payments", "The job description is approved. The SWOT is waiting for your read.", "Review"],
            ["Finance Controller", "Published. Applications are arriving and AI Match is current.", "Published"],
            ["Head of Operations", "Assessments are complete. A decision is yours to make.", "Decision"],
          ]}
        />
        <Panel className="mt-4 flex items-center justify-between p-5">
          <p className="text-[13px] font-medium">Two roles are waiting on your team.</p>
          <Button quiet>Open Jobs</Button>
        </Panel>
      </Window>
    ),
  },
  {
    id: "jd",
    side: "company",
    tab: "Job Description",
    summary: "a job description drafted by Vivekium AI for the team to edit and approve.",
    render: () => (
      <Window side="company" active="Jobs" title="Senior Data Engineer" note="Job Description" action={<Drafting>Vivekium AI is drafting</Drafting>}>
        <Panel className="space-y-4 p-6 text-[13px] leading-6">
          {[
            ["About the role", "Own the pipelines the business reads every morning, from the source systems to the warehouse and the dashboards built on it."],
            ["What you will do", "Design ingestion that survives late and duplicate data. Keep the nightly run inside its window. Review the work of two engineers."],
            ["What success looks like", "Finance closes on figures it trusts. A failed run is found by the team before anyone else notices it."],
            ["Where you will work", "Hitec City, Hyderabad. Hybrid."],
          ].map(([h, body]) => (
            <div key={h}>
              <p className="text-[15px] font-semibold">{h}</p>
              <p className="mt-1">{body}</p>
            </div>
          ))}
          <div className="flex gap-3 pt-2">
            <Button>Approve</Button>
            <Button quiet>Edit</Button>
          </div>
        </Panel>
      </Window>
    ),
  },
  {
    id: "swot",
    side: "company",
    tab: "SWOT Analysis",
    summary: "strengths, weaknesses, opportunities and threats of the role in the market.",
    render: () => (
      <Window side="company" active="Jobs" title="SWOT Analysis" note="How this role sits in the market, and what it will take to fill it." action={<Button>Save SWOT Analysis</Button>}>
        <TileList
          items={[
            ["Strengths", "A modern warehouse, real ownership and a team that reviews its own incidents.", "Edited"],
            ["Weaknesses", "Documentation trails the systems, and one person holds much of the history.", "Edited"],
            ["Opportunities", "Streaming work is about to start, which draws engineers who want to build it.", "Drafted"],
            ["Threats", "Larger firms nearby hire the same people. A slow process will lose them.", "Drafted"],
          ]}
        />
      </Window>
    ),
  },
  {
    id: "skills",
    side: "company",
    tab: "Skills",
    summary: "the must-have, nice-to-have and behavioural skills the team locks for the role.",
    render: () => (
      <Window side="company" active="Jobs" title="Skills" note="What the assessment measures. Locked skills do not change under a candidate." action={<Button><Lock className="h-4 w-4" />Save skills</Button>}>
        <div className="grid grid-cols-3 gap-4">
          {[
            ["Must-have", ["Distributed data pipelines", "SQL performance", "Data modelling", "Incident ownership"]],
            ["Nice-to-have", ["Streaming systems", "Cost management", "Infrastructure as code"]],
            ["Behavioural", ["Explains trade-offs plainly", "Raises risk early", "Reviews with care"]],
          ].map(([bucket, skills]) => (
            <Panel key={bucket as string} className="p-5">
              <p className="text-[15px] font-semibold">{bucket as string}</p>
              <ul className="mt-4 space-y-2.5">
                {(skills as string[]).map((skill) => (
                  <li key={skill} className="flex items-center gap-2.5 rounded-lg border border-border bg-canvas px-3 py-2.5 text-[13px] font-medium">
                    <Check className="h-4 w-4 shrink-0 text-teal-600" />
                    {skill}
                  </li>
                ))}
              </ul>
            </Panel>
          ))}
        </div>
      </Window>
    ),
  },
  {
    id: "match",
    side: "company",
    tab: "AI Match",
    summary: "candidates ranked by AI Match in words, with source and stage.",
    render: () => (
      <Window side="company" active="Candidates" title="Candidates" note="Senior Data Engineer" action={<Button><Send className="h-4 w-4" />Send assessment invitations</Button>}>
        <Table
          widths="1.2fr 1.3fr 1fr 1fr 0.9fr"
          head={["Name", "AI Match", "Type of procurement", "Status", "Resume"]}
          rows={[
            ["Priya N.", <Rating key="r" word="Highly Matching" />, <Chip key="c">Applied</Chip>, <Chip key="s" evidence>Assessed</Chip>, "View Resume"],
            ["Daniel A.", <Rating key="r" word="Highly Matching" />, <Chip key="c">Sourced</Chip>, <Chip key="s" evidence>Assessed</Chip>, "View Resume"],
            ["Sofia R.", <Rating key="r" word="Matching" />, <Chip key="c">Applied</Chip>, <Chip key="s">Assessing</Chip>, "View Resume"],
            ["Tomas K.", <Rating key="r" word="Matching" />, <Chip key="c">Databank</Chip>, <Chip key="s">Invited</Chip>, "View Resume"],
            ["Meera S.", <Rating key="r" word="Partly Matching" />, <Chip key="c">Applied</Chip>, <Chip key="s">Applied</Chip>, "View Resume"],
            ["Arjun V.", <Rating key="r" word="Partly Matching" />, <Chip key="c">Sourced</Chip>, <Chip key="s">Applied</Chip>, "View Resume"],
          ]}
        />
      </Window>
    ),
  },
  {
    id: "analysis",
    side: "company",
    tab: "V-HINT Analysis",
    summary: "a fictional candidate's V-HINT Analysis, graded in words. The analysis also shows Join and Stay.",
    render: () => {
      const candidate = SAMPLE_CANDIDATES[0];
      return (
        <Window side="company" active="Candidates" title="V-HINT Analysis" note={`${candidate.name}, ${candidate.role}. Sample, fictional candidate.`} action={<Chip evidence>{candidate.nextRound}</Chip>}>
          <Panel className="flex items-center justify-between p-5">
            <p className="text-[15px] font-semibold">Overall analysis</p>
            <Rating word={candidate.overall} />
          </Panel>
          <div className="mt-4">
            <TileList items={PARAMETERS.map((p) => [p.name, candidate.grades[p.key].remark, candidate.grades[p.key].grade])} />
          </div>
          <p className="mt-4 text-[13px] font-semibold">The analysis also shows Join and Stay.</p>
        </Window>
      );
    },
  },
  {
    id: "leadership",
    side: "company",
    tab: "Leadership Intelligence",
    summary: "what leadership is building toward, written by leaders and read by every new role.",
    render: () => (
      <Window side="company" active="Leadership Intelligence" title="Leadership Intelligence" note="What your leaders want the next hires to move." action={<Button>Save</Button>}>
        <TileList
          items={[
            ["Where the business is going", "Move from monthly reporting to decisions made on the same day.", "CEO"],
            ["What the function lacks", "Someone who can own reliability and teach it to the rest of the team.", "Function head"],
            ["What must not change", "Customer data stays traceable from the report back to its source.", "MD"],
            ["What a good year shows", "Fewer surprises at month end and a team that can run without one hero.", "CEO"],
          ]}
        />
        <div className="mt-4">
          <Drafting>Vivekium AI is reading this into new roles</Drafting>
        </div>
      </Window>
    ),
  },
  {
    id: "intelligence",
    side: "company",
    tab: "Intelligence",
    summary: "operational dashboards covering pipeline health, assessments and compliance.",
    render: () => (
      <Window side="company" active="Intelligence" title="Intelligence" note="Operational views across every role." action={<Button quiet>Export</Button>}>
        <Table
          widths="1.4fr 2.4fr 0.8fr"
          head={["View", "What it answers", "State"]}
          rows={[
            ["Pipeline health", "Which roles are moving and which have stopped.", <Chip key="a" evidence>Current</Chip>],
            ["Assessment progress", "Who has been invited, who has started and who has finished.", <Chip key="b" evidence>Current</Chip>],
            ["Sourcing", "Where the candidates who reach a decision came from.", <Chip key="c" evidence>Current</Chip>],
            ["Team workload", "What is waiting on each person in your team.", <Chip key="d">Watch</Chip>],
            ["Verification", "Which background checks are open and what they wait on.", <Chip key="e">Watch</Chip>],
            ["Reports", "What has been used this month and what rolls over.", <Chip key="f" evidence>Current</Chip>],
          ]}
        />
      </Window>
    ),
  },
  {
    id: "jobs",
    side: "candidate",
    tab: "New Jobs",
    summary: "open roles a candidate can read and apply to.",
    render: () => (
      <Window side="candidate" active="New Jobs" title="New Jobs" note="Roles open to you now.">
        <div className="space-y-3">
          {[
            ["Senior Data Engineer", "Hitec City, Hyderabad. Hybrid."],
            ["Product Manager, Payments", "Bengaluru. Hybrid."],
            ["Finance Controller", "Mumbai. On site."],
            ["Platform Engineer", "Remote, India."],
            ["Head of Operations", "Pune. On site."],
          ].map(([role, place]) => (
            <Panel key={role} className="flex items-center justify-between px-5 py-4">
              <div>
                <p className="text-[15px] font-semibold">{role}</p>
                <p className="mt-0.5 text-[13px] text-muted-foreground">{place}</p>
              </div>
              <span className="flex gap-3">
                <Button quiet>Read the role</Button>
                <Button>Apply</Button>
              </span>
            </Panel>
          ))}
        </div>
      </Window>
    ),
  },
  {
    id: "applied",
    side: "candidate",
    tab: "Applied Jobs",
    summary: "a candidate's applications and the next step on each.",
    render: () => (
      <Window side="candidate" active="Applied Jobs" title="Applied Jobs" note="Where each application stands.">
        <Table
          widths="1.5fr 1.2fr 1.4fr"
          head={["Role", "Status", "Next step"]}
          rows={[
            ["Senior Data Engineer", <Chip key="a" evidence>Assessment open</Chip>, <Button key="b">Start assessment</Button>],
            ["Platform Engineer", <Chip key="c">Applied</Chip>, "The team is reading applications."],
            ["Analytics Lead", <Chip key="d" evidence>Assessment complete</Chip>, "Your answers were saved."],
            ["Data Architect", <Chip key="e">Under review</Chip>, "Nothing is needed from you."],
          ]}
        />
      </Window>
    ),
  },
  {
    id: "assessment",
    side: "candidate",
    tab: "Assessment",
    summary: "one question at a time from Vivekium AI, answered by typing or speaking.",
    render: () => (
      <Window side="candidate" active="Applied Jobs" title="Your assessment" note="Answer each question in order. Your draft is saved as you go." action={<Chip evidence>Monitoring on</Chip>}>
        <div className="mx-auto flex h-full max-w-[720px] flex-col">
          <div className="flex gap-3">
            <VivekiumAiMark size={30} />
            <div className="text-[14px] leading-7">
              <p className="font-semibold">Vivekium AI</p>
              <p>A nightly pipeline starts missing its window. What do you check, and why?</p>
            </div>
          </div>
          <div className="ml-auto mt-5 max-w-[520px] rounded-3xl bg-secondary px-5 py-3.5 text-[14px] leading-7">
            I compare the run history with changes in source volume, then look at the slowest step before I touch any capacity.
          </div>
          <div className="mt-5">
            <Drafting>Vivekium AI is thinking</Drafting>
          </div>
          <div className="chat-surface mt-auto rounded-3xl p-4">
            <p className="text-[14px] text-muted-foreground">Share a specific, honest example.</p>
            <div className="mt-4 flex items-center justify-between">
              <span className="text-[12px] text-muted-foreground">Draft saved</span>
              <span className="flex items-center gap-2">
                <span className="grid h-9 w-9 place-items-center rounded-full border border-border">
                  <Mic className="h-4 w-4" />
                </span>
                <span className="grid h-9 w-9 place-items-center rounded-full bg-brand-600 text-white">
                  <Send className="h-4 w-4" />
                </span>
              </span>
            </div>
          </div>
        </div>
      </Window>
    ),
  },
  {
    id: "messages",
    side: "candidate",
    tab: "Messages",
    summary: "a conversation between the company and the candidate.",
    render: () => (
      <Window side="candidate" active="Messages" title="Messages" note="Conversations with the companies you applied to.">
        <div className="grid h-full grid-cols-[260px_1fr] gap-4">
          <Panel className="space-y-1 p-2">
            {["Meridian Analytics", "Northwind Payments", "Kestrel Finance"].map((name, i) => (
              <div key={name} className={cn("rounded-lg px-3 py-3 text-[13px]", i === 0 && "bg-secondary")}>
                <p className="font-semibold">{name}</p>
                <p className="mt-0.5 text-muted-foreground">Senior Data Engineer</p>
              </div>
            ))}
          </Panel>
          <Panel className="flex flex-col p-5 text-[13px] leading-6">
            <div className="max-w-[420px] rounded-2xl border border-border bg-canvas px-4 py-3">
              Thank you for applying. Your assessment is open in Applied Jobs whenever you are ready.
            </div>
            <div className="ml-auto mt-3 max-w-[420px] rounded-2xl bg-brand-600 px-4 py-3 text-white">
              Thank you. I will take it this evening.
            </div>
            <div className="mt-3 max-w-[420px] rounded-2xl border border-border bg-canvas px-4 py-3">
              That works. Reply here if your camera or microphone gives you trouble.
            </div>
            <div className="chat-surface mt-auto flex items-center justify-between rounded-full py-2 pl-5 pr-2">
              <span className="text-muted-foreground">Write a reply</span>
              <span className="grid h-9 w-9 place-items-center rounded-full bg-brand-600 text-white">
                <Send className="h-4 w-4" />
              </span>
            </div>
          </Panel>
        </div>
      </Window>
    ),
  },
  {
    id: "profile",
    side: "candidate",
    tab: "My Profile",
    summary: "the candidate's resume, experience, projects and consent in one place.",
    render: () => (
      <Window side="candidate" active="My Profile" title="My Profile" note="What companies see when you apply." action={<Button>Save profile</Button>}>
        <TileList
          items={[
            ["Resume", "Your main resume is attached and used when you apply.", "Added"],
            ["Experience", "Employers, roles and dates, in your own words.", "Added"],
            ["Projects", "Work you want to be asked about, with what you did on it.", "Added"],
            ["Consent", "You decide how long your profile is kept and can delete it.", "Active"],
          ]}
        />
      </Window>
    ),
  },
];
