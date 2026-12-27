// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";

import { reportOf } from "@/lib/demo-backend/content/reports";
import { advance, finishAssessment } from "./actions";
import { STATUS_LABEL } from "@/lib/intelligence";
import { context, detail, overview } from "./intelligence";
import { COMPANY_ROLE_LABELS } from "@/lib/staff-roles";
import { createSeed } from "./seed";
import { PLANS, addMonths } from "./seed-workspace";
import { act, getState, resetDemo } from "./store";
import type { DemoState } from "./types";
import {
  CAPABILITIES,
  ROLE_COLUMNS,
  acceptInvite,
  addDepartment,
  balance,
  buyPlan,
  byRole,
  companyHome,
  canEverHold,
  departmentsOf,
  documentSlots,
  editStaff,
  expireReports,
  fileDocument,
  findStaff,
  needReportToStart,
  needReportsForNewJob,
  holds,
  inviteStaff,
  openSupport,
  passMonth,
  removeDepartment,
  renameDepartment,
  replySupport,
  saveLeadership,
  setActive,
  setPins,
  teamOf,
  titleOf,
  transferOwnership,
  workspaceFor,
  type CompanyRole,
  type StaffMember,
} from "./workspace";

const NW = "co-northwind";
const OWNER = "p-owner";
let s: DemoState;
beforeEach(() => {
  s = createSeed();
});

const person = (id: string) => findStaff(s, id) as StaffMember;
const owners = () => teamOf(s, NW).filter((member) => member.role === "client").map((member) => member.id);
const values = (id: string, change = {}) => {
  const { name, phone, role, department } = person(id);
  return { name, phone, role: role as Exclude<CompanyRole, "client">, department, ...change };
};
const invite = (change = {}) => ({ name: "Swati Sample", email: "swati.sample@northwind.example", phone: "+91 90000 00000", role: "recruiter" as const, department: null, ...change });

describe("permissions", () => {
  it("match the table in docs/ROLES.md, cell by cell", () => {
    const doc = readFileSync(resolve(__dirname, "../../../docs/ROLES.md"), "utf8");
    // The column order is the document's own, by the names people read.
    const head = doc.match(/^\| Permission \|(.+)\|\s*$/m)?.[1].split("|").map((name) => name.trim()) ?? [];
    const roles = head.map((name) => ROLE_COLUMNS.find((role) => COMPANY_ROLE_LABELS[role] === name) as CompanyRole);
    expect([...roles].sort()).toEqual([...ROLE_COLUMNS].sort());
    const rows = [...doc.matchAll(/^\| `(\w+)` \|(.+)\|\s*$/gm)].map(([, name, cells]) => ({ name, cells: cells.split("|").map((cell) => cell.trim()) })).filter((row) => row.cells.length === roles.length);
    expect(rows.length).toBeGreaterThan(40);
    // "yes*" is a grant the ceiling refuses, so the person does not have it.
    for (const { name, cells } of rows) {
      expect(CAPABILITIES).toContain(name);
      cells.forEach((cell, i) => expect(byRole(roles[i], name), `${name} for ${roles[i]}`).toBe(cell === "yes"));
    }
  });

  it("a personal setting beats the role, and never the ceiling", () => {
    setPins(s, OWNER, "p-interviewer", { view_staff: true, view_dashboard: false });
    expect(holds(person("p-interviewer"), "view_staff")).toBe(true);
    expect(holds(person("p-interviewer"), "view_dashboard")).toBe(false);
    expect(() => setPins(s, OWNER, "p-recruiter", { manage_staff: true })).toThrow(/can never hold/);
    person("p-recruiter").pins = { manage_staff: true };
    expect(holds(person("p-recruiter"), "manage_staff")).toBe(false);
    expect(canEverHold("recruiter", "view_staff")).toBe(true);
  });

  it("refuses to grant a permission the owner does not hold", () => {
    expect(() => setPins(s, OWNER, "p-hr", { author_leadership_intelligence: true })).toThrow(/you hold yourself/);
  });
});

describe("the team", () => {
  it("is managed by the owner, the admins and the HR Head, and nobody else", () => {
    for (const actor of teamOf(s, NW).filter((member) => ![OWNER, "p-admin", "p-hr", "p-interviewer"].includes(member.id))) {
      const before = JSON.stringify(s);
      expect(() => inviteStaff(s, actor.id, invite()), actor.role).toThrow(/^Only the Company Owner/);
      expect(() => editStaff(s, actor.id, "p-interviewer", values("p-interviewer")), actor.role).toThrow(/^Only the Company Owner/);
      expect(() => setActive(s, actor.id, "p-interviewer", false), actor.role).toThrow(/^Only the Company Owner/);
      expect(() => setPins(s, actor.id, "p-interviewer", {}), actor.role).toThrow(/^Only the Company Owner/);
      expect(() => transferOwnership(s, actor.id, "p-interviewer"), actor.role).toThrow(/^Only the Company Owner/);
      expect(JSON.stringify(s)).toBe(before);
    }
  });

  it.each(["p-admin", "p-hr"])("lets %s manage strictly below, and never a peer, the owner or a leader", (actor) => {
    const peer = actor === "p-hr" ? "p-admin" : "p-hr";
    editStaff(s, actor, "p-recruiter", values("p-recruiter", { role: "hiring_manager" }));
    setActive(s, actor, "p-interviewer", false);
    expect(person(inviteStaff(s, actor, invite())).status).toBe("invited");
    for (const id of [peer, OWNER]) expect(() => setActive(s, actor, id, false), id).toThrow(/below your own level/);
    for (const id of ["p-staff-ceo", "p-staff-md", "p-functional"]) expect(() => setActive(s, actor, id, false), id).toThrow(/Only the Company Owner manages company leaders/);
    expect(() => setActive(s, actor, actor, false)).toThrow(/your own role/);
    for (const role of ["recruitment_manager", "hr_manager", "ceo", "functional_head"] as const) {
      expect(() => inviteStaff(s, actor, invite({ email: "c@northwind.example", role, department: "Planning" })), role).toThrow(/a role you manage/);
      expect(() => editStaff(s, actor, "p-manager", values("p-manager", { role, department: "Planning" })), role).toThrow(/a role you manage/);
    }
    expect(() => transferOwnership(s, actor, peer)).toThrow(/Only the Company Owner can transfer/);
  });

  it("lets an admin grant only what an admin holds", () => {
    setPins(s, "p-admin", "p-interviewer", { view_staff: true });
    expect(holds(person("p-interviewer"), "view_staff")).toBe(true);
    expect(() => setPins(s, "p-admin", "p-recruiter", { manage_departments: true })).toThrow(/you hold yourself/);
  });

  it("refuses another company, and changing yourself", () => {
    expect(() => setActive(s, OWNER, "staff-tanvi", false)).toThrow(/not in your company/);
    expect(() => transferOwnership(s, OWNER, "staff-tanvi")).toThrow(/not in your company/);
    expect(() => setActive(s, OWNER, OWNER, false)).toThrow(/Transfer ownership first/);
    expect(() => editStaff(s, OWNER, OWNER, values(OWNER, { role: "recruiter" }))).toThrow(/Transfer ownership first/);
    expect(owners()).toEqual([OWNER]);
  });

  it("invites, accepts and lets the new person be chosen", () => {
    const id = inviteStaff(s, OWNER, invite());
    expect(person(id).status).toBe("invited");
    expect(holds(person(id), "view_dashboard")).toBe(false);
    expect(s.emails[0]).toMatchObject({ template: "staff_invite", to: "swati.sample@northwind.example" });
    expect(() => inviteStaff(s, OWNER, invite())).toThrow(/already uses/);
    expect(() => inviteStaff(s, OWNER, invite({ email: "b@northwind.example", role: "functional_head" }))).toThrow(/department/);
    expect(() => inviteStaff(s, OWNER, invite({ email: "b@northwind.example", role: "client" }))).toThrow(/below your own level/);
    acceptInvite(s, id);
    expect(s.personas.find((item) => item.id === id)).toMatchObject({ portal: "company", role: "Recruiter" });
    expect(() => acceptInvite(s, id)).toThrow(/no longer open/);
  });

  it("changes a role and the persona follows", () => {
    editStaff(s, OWNER, "p-manager", values("p-manager", { role: "md" }));
    expect(s.personas.find((item) => item.id === "p-manager")?.role).toBe("MD");
  });

  it("deactivates and reactivates, and an unaccepted invitation stays one", () => {
    setActive(s, OWNER, "p-recruiter", false);
    expect(holds(person("p-recruiter"), "view_dashboard")).toBe(false);
    setActive(s, OWNER, "p-recruiter", true);
    expect(person("p-recruiter").status).toBe("active");
    setActive(s, OWNER, "staff-nila", false);
    setActive(s, OWNER, "staff-nila", true);
    expect(person("staff-nila").status).toBe("invited");
  });

  it("has exactly one owner through every transfer", () => {
    person("p-hr").pins = { view_staff: false };
    transferOwnership(s, OWNER, "p-hr");
    expect(owners()).toEqual(["p-hr"]);
    expect(person(OWNER)).toMatchObject({ role: "recruitment_manager" });
    expect(person("p-hr")).toMatchObject({ role: "client", pins: {} });
    expect(() => transferOwnership(s, OWNER, "p-admin")).toThrow(/Only the Company Owner/);
    expect(() => transferOwnership(s, "p-hr", "staff-nila")).toThrow(/active/);
    transferOwnership(s, "p-hr", OWNER);
    expect(owners()).toEqual([OWNER]);
    expect(s.audit[0]).toMatchObject({ actor: "Meera Sample", target: "Asha Sample" });
  });

  it("writes every change to the audit log, and nothing for a save that changed nothing", () => {
    const seen = s.audit.length;
    const changes: (() => void)[] = [
      () => inviteStaff(s, OWNER, invite()),
      () => editStaff(s, OWNER, "p-recruiter", values("p-recruiter", { role: "hiring_manager" })),
      () => editStaff(s, OWNER, "p-recruiter", values("p-recruiter", { phone: "+91 90000 00001" })),
      () => setPins(s, OWNER, "p-recruiter", { view_bgv: false }),
      () => setActive(s, OWNER, "p-recruiter", false),
      () => setActive(s, OWNER, "p-recruiter", true),
      () => transferOwnership(s, OWNER, "p-recruiter"),
    ];
    changes.forEach((change, i) => {
      change();
      expect(s.audit.length).toBe(seen + i + 1);
      expect(s.audit[0]).toMatchObject({ companyId: NW, actor: "Asha Sample" });
    });
    editStaff(s, "p-recruiter", "p-hr", values("p-hr"));
    expect(s.audit.length).toBe(seen + changes.length);
  });

  it("saves nothing when a change is refused", async () => {
    window.localStorage.clear();
    resetDemo();
    const before = getState();
    await expect(act((draft) => setActive(draft, "p-recruiter", "p-interviewer", false))).rejects.toThrow(/Only the Company Owner/);
    expect(getState()).toBe(before);
  });
});

describe("reports and plans", () => {
  const nw = () => workspaceFor(s, NW);
  const lotsLeft = () => nw().lots.reduce((sum, lot) => sum + lot.left, 0);

  it("sells the five plans at the agreed prices", () => {
    expect(PLANS.map(({ name, reports, price }) => [name, reports, price])).toEqual([
      ["Trial", 20, 9_999],
      ["Starter", 48, 24_000],
      ["Growth", 110, 52_800],
      ["Scale", 260, 119_600],
      ["Pro", 550, 242_000],
    ]);
  });

  it("starts every sample company with a statement that adds up", () => {
    for (const workspace of s.workspaces) expect(balance(workspace)).toBe(workspace.lots.reduce((sum, lot) => sum + lot.left, 0));
    expect(balance(nw())).toBe(52);
    expect(balance(workspaceFor(s, "co-bluefinch"))).toBe(0);
  });

  it("sells the Trial once, and other plans again", () => {
    expect(() => buyPlan(s, OWNER, "trial")).toThrow(/once/);
    buyPlan(s, OWNER, "starter");
    buyPlan(s, OWNER, "starter");
    expect(balance(nw())).toBe(52 + 96);
    s.workspaces = s.workspaces.filter((item) => item.companyId !== NW);
    buyPlan(s, OWNER, "trial");
    expect(() => buyPlan(s, OWNER, "trial")).toThrow(/once/);
    expect(balance(nw())).toBe(20);
  });

  it("gives each purchase its own invoice, and refuses a role that only reads billing", () => {
    buyPlan(s, OWNER, "growth");
    buyPlan(s, OWNER, "scale");
    const invoices = s.workspaces.flatMap((item) => item.purchases.map((row) => row.invoice));
    expect(new Set(invoices).size).toBe(invoices.length);
    expect(() => buyPlan(s, "p-staff-ceo", "pro")).toThrow(/not buy/);
  });

  it("expires the Trial's reports 30 days after purchase, and not a moment before", () => {
    const workspace = nw();
    const trial = workspace.lots[0];
    expect(Date.parse(trial.expiresAt) - Date.parse(trial.at)).toBe(30 * 86_400_000);
    const before = new Date(Date.parse(trial.expiresAt) - 1).toISOString();
    expireReports(workspace, before);
    expect(balance(workspace, before)).toBe(52);
    // Counted as gone the moment it lapses, even before the statement has its line.
    expect(balance(workspace, trial.expiresAt)).toBe(48);
    expireReports(workspace, trial.expiresAt);
    expect(workspace.ledger.filter((row) => row.event === "expired")).toMatchObject([{ delta: -4 }]);
    expect(balance(workspace, trial.expiresAt)).toBe(48);
    expireReports(workspace, trial.expiresAt);
    expect(workspace.ledger.filter((row) => row.event === "expired")).toHaveLength(1);
  });

  it("rolls a new purchase over for three demo months, then expires it", () => {
    buyPlan(s, OWNER, "growth");
    passMonth(s, NW);
    passMonth(s, NW);
    expect(balance(nw())).toBeGreaterThanOrEqual(110);
    passMonth(s, NW);
    expect(balance(nw())).toBe(0);
  });

  it("ends a month on its last day", () => {
    expect(addMonths("2026-11-30T10:00:00.000Z", 3)).toBe("2027-02-28T10:00:00.000Z");
    expect(addMonths("2026-03-31T10:00:00.000Z", -1)).toBe("2026-02-28T10:00:00.000Z");
  });

  it("uses the oldest reports first when an assessment finishes", () => {
    finishAssessment(s, "app-john-backend", reportOf("app-jane-backend")!);
    expect(nw().lots.map((lot) => lot.left)).toEqual([3, 48]);
    expect(balance(nw())).toBe(51);
  });

  it("asks before a start and a new job, never before an invitation, and finishes into the negative", () => {
    const { lots } = nw();
    const jobOf = (id: string) => s.jobs.find((job) => job.id === s.applications.find((item) => item.id === id)!.jobId);
    const open = s.applications.filter((item) => item.stage === "Action needed" && jobOf(item.id)!.companyId === NW).length;
    const holds = (reports: number) =>
      Object.assign(nw(), { lots: [{ ...lots[0], left: reports }], ledger: [{ id: "led-one", at: lots[0].at, event: "added", delta: reports, note: "Test" }] });

    // Sending uses no credits (build document 2026-12-27, section 10).
    holds(0);
    expect(() => advance(s, "app-john-frontend")).not.toThrow();
    // A start still asks: every open invitation, the new one too, holds a report.
    holds(open + 1);
    expect(() => needReportToStart(s, jobOf("app-john-backend"), "app-john-backend")).not.toThrow();
    holds(open);
    expect(() => needReportToStart(s, jobOf("app-john-backend"), "app-john-backend")).toThrow("This assessment cannot be started right now.");
    expect(() => needReportsForNewJob(s, NW)).not.toThrow();
    holds(0);
    expect(() => needReportsForNewJob(s, NW)).toThrow("Your reports are used up, so new jobs cannot be created.");

    finishAssessment(s, "app-john-backend", reportOf("app-jane-backend")!);
    expect([balance(nw()), lotsLeft()]).toEqual([-1, 0]);
    // The next plan pays for it first.
    buyPlan(s, OWNER, "growth");
    expect(lotsLeft()).toBe(balance(nw()));
  });

  it("uses no report for a session that monitoring ended", () => {
    const before = balance(nw());
    finishAssessment(s, "app-john-backend", reportOf("app-jane-backend")!, false);
    expect(balance(nw())).toBe(before);
  });
});

describe("the other pages", () => {
  const renderedRole = () => s.emails[0].data.staffRole;

  it("calls a seat what the company calls it, which grants nothing", () => {
    const founder = person(inviteStaff(s, OWNER, invite({ role: "ceo", roleTitle: " Founder " })));
    expect([titleOf(founder), founder.role]).toEqual(["Founder", "ceo"]);
    expect(renderedRole()).toBe("Founder");
    acceptInvite(s, founder.id);
    expect(s.personas.at(-1)?.role).toBe("Founder");
    expect(companyHome(s, founder.id)).toBe("/org/leadership");
    expect(companyHome(s, OWNER)).toBe("/org");
    expect(() => inviteStaff(s, OWNER, invite({ email: "cfo@northwind.example", role: "functional_head", roleTitle: "CFO" }))).toThrow(/department/);
    expect(() => inviteStaff(s, OWNER, invite({ email: "b@northwind.example", roleTitle: "company owner" }))).toThrow(/already a role here/);
    editStaff(s, OWNER, founder.id, values(founder.id, { roleTitle: "Chairman" }));
    expect(s.audit[0].summary).toBe("Role changed from Founder to Chairman.");
  });

  it("lets only the owner add, rename and remove departments", () => {
    for (const id of ["p-admin", "p-hr", "p-staff-ceo"]) expect(() => addDepartment(s, id, "Legal"), id).toThrow(/Only the Company Owner/);
    addDepartment(s, OWNER, " Legal ");
    expect(departmentsOf(s, NW)).toEqual(["Engineering", "Finance", "Legal", "People", "Planning"]);
    expect(() => addDepartment(s, OWNER, "legal")).toThrow("You already have a department called Legal.");
    removeDepartment(s, OWNER, "Legal");
    expect(departmentsOf(s, NW)).not.toContain("Legal");
    expect(() => removeDepartment(s, OWNER, "Engineering")).toThrow(/Rahul Sample heads Engineering/);

    renameDepartment(s, OWNER, "Engineering", "Technology");
    expect(person("p-functional").department).toBe("Technology");
    expect(s.jobs.find((item) => item.id === "job-backend")?.department).toBe("Technology");
    expect(s.leadership.map((item) => item.department)).toEqual([null, "Technology", "Finance", "Planning"]);
    expect(departmentsOf(s, "co-saffron")).toEqual(["Finance", "People", "Production", "Quality", "Supply Chain", "Technology"]);
    setActive(s, OWNER, "p-functional", false);
    removeDepartment(s, OWNER, "Technology");
    expect(departmentsOf(s, NW)).toEqual(["Finance", "People", "Planning"]);
  });

  it("keeps unusable leadership lines out and counts versions by author", () => {
    const save = (id: string, requirements: string) => saveLeadership(s, id, { goals: "", requirements, ideal: "", usedDraft: false });
    save("p-functional", "Passionate people only.\nReview a design before building it.\nNo married applicants.");
    const mine = s.leadership.find((item) => item.authorId === "p-functional");
    expect(mine).toMatchObject({ version: 2, department: "Engineering" });
    expect(mine?.notUsed.map((line) => line.reason)).toEqual(["not_observable", "protected_attribute"]);
    save("p-staff-md", "Finish what you start.");
    expect(s.leadership).toHaveLength(5);
    expect(() => save(OWNER, "Anything")).toThrow(/Only your company's leaders/);
    expect(() => save("p-staff-ceo", " ")).toThrow(/at least one of the three/);
  });

  it("files and replaces one document in its slot", () => {
    fileDocument(s, NW, "pan_card", "Asha Sample", { fileName: "pan-old.pdf", size: 10 });
    fileDocument(s, NW, "pan_card", "Meera Sample", { fileName: "pan-new.pdf", size: 10 });
    const filed = documentSlots(workspaceFor(s, NW).documents).filter((slot) => slot.document);
    expect(filed).toHaveLength(3);
    expect(filed.find((slot) => slot.document_type === "pan_card")?.document?.uploaded_by_name).toBe("Meera Sample");
  });

  it("passes a support conversation between the two sides", () => {
    const id = openSupport(s, OWNER, "A question", "Hello");
    const thread = () => s.supportThreads.find((item) => item.id === id);
    replySupport(s, id, "staff", "Priya Sample", "Hello Asha");
    expect(thread()).toMatchObject({ status: "awaiting_customer", assignedTo: "Priya Sample" });
    replySupport(s, id, "customer", "Asha Sample", "Thank you");
    expect(thread()?.status).toBe("open");
    expect(() => openSupport(s, "p-staff-ceo", "A", "B")).toThrow(/cannot write/);
  });

  it("shows seven sections, every status once or more, and a number only where one exists", () => {
    const state = createSeed();
    const sample = context(state, findStaff(state, "p-owner")!);
    const shown = overview(sample);
    expect(shown.sections.map((section) => section.number)).toEqual([1, 2, 3, 4, 5, 6, 7]);
    const metrics = shown.sections.flatMap((section) => section.metrics);
    expect(new Set(metrics.map((metric) => metric.status))).toEqual(new Set(Object.keys(STATUS_LABEL)));
    for (const metric of metrics) {
      expect(metric.value !== null, metric.id).toBe(metric.status === "available" || metric.status === "partial");
      if (metric.value === null) expect(metric.status_reason, metric.id).toBeTruthy();
      expect(detail(sample, metric.id, null).definition).toBeTruthy();
    }
  });
});
