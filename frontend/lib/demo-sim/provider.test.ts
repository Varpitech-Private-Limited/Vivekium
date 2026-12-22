// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";

import { finishAssessment } from "./actions";
import { setAgreement } from "./bd";
import { acceptInvitation, workspace } from "./hiring";
import { costSummary, customerRecords, deleteBDMember, editCustomer, inviteOwner, onboardCustomer, reclassify, saveBDMember, setArchived, setBDActive, signInBDMember } from "./provider";
import { createSeed } from "./seed";
import type { DemoState } from "./types";
import { adjustReports, ownerOf } from "./workspace";

let s: DemoState;
beforeEach(() => {
  s = createSeed();
});
const record = (id: string) => customerRecords(s).find((item) => item.id === id);
const fresh = { name: "Cedar Example Labs", email: "owner@cedar.example", industry: "Technology", culture: "word ".repeat(100), about: "" };

describe("customers", () => {
  it("lists companies and signed leads, with figures from the same data the portals use", () => {
    expect(customerRecords(s).map((item) => item.id)).toEqual(["lead-3", "lead-6", "co-northwind", "co-bluefinch", "co-saffron"]);
    expect(record("co-northwind")).toMatchObject({ contact: "Asha Sample", reports: 52, candidates: 26 });
    setAgreement(s, "lead-1", true);
    expect(record("lead-1")?.reports).toBe(0);
  });

  it("archives and restores without deleting anything", () => {
    const jobs = s.jobs.length;
    setArchived(s, "lead-3", true);
    expect(record("lead-3")?.workspace?.archivedAt).toBeTruthy();
    setArchived(s, "lead-3", false);
    expect(record("lead-3")?.workspace?.archivedAt).toBeNull();
    expect(s.jobs).toHaveLength(jobs);
    expect(s.audit[0].summary).toMatch(/Restored/);
  });

  it("edits a company and a signed lead, and gives reports to either", () => {
    for (const id of ["co-northwind", "lead-3"]) {
      const before = record(id)?.reports ?? 0;
      editCustomer(s, id, { industry: "Retail", website: "new.example", notes: "Called." });
      adjustReports(s, id, 5, "Goodwill", "Priya Sample");
      expect(record(id)).toMatchObject({ industry: "Retail", reports: before + 5, workspace: { website: "new.example", notes: "Called." } });
    }
  });

  it("gives a signed lead a Company Owner, who can join and enter the workspace", () => {
    expect(() => onboardCustomer(s, { ...fresh, name: "Lotus Example Finance" })).toThrow(/invite its Company Owner/);
    expect(() => inviteOwner(s, "lead-3", { name: "", email: "x" })).toThrow(/valid email/);
    inviteOwner(s, "lead-3", { name: "Suresh Sample", email: "suresh.sample@lotus-finance.example" });
    expect(customerRecords(s).filter((item) => item.name === "Lotus Example Finance")).toHaveLength(1);
    expect(record("lead-3")).toMatchObject({ contact: "Suresh Sample", signedAt: expect.any(String) });
    inviteOwner(s, "lead-3", { name: "", email: "" });
    expect(s.emails.filter((item) => item.to === "suresh.sample@lotus-finance.example")).toHaveLength(2);
    acceptInvitation(s, s.emails[0].id, "Suresh Sample");
    expect(workspace(s)).toMatchObject({ me: { role: "client", status: "active" }, company: { name: "Lotus Example Finance", location: "Mumbai" }, jobs: [] });
    expect(() => inviteOwner(s, "lead-3", { name: "B", email: "b@lotus-finance.example" })).toThrow(/already has/);
  });

  it("onboards a customer with one invited owner, and refuses a bad form", () => {
    onboardCustomer(s, fresh);
    const company = s.companies.at(-1);
    expect(ownerOf(s, company?.id ?? "")).toMatchObject({ email: "owner@cedar.example", status: "invited" });
    expect(s.emails[0]).toMatchObject({ template: "staff_invite", to: "owner@cedar.example" });
    expect(() => onboardCustomer(s, fresh)).toThrow(/already exists/);
    expect(() => onboardCustomer(s, { ...fresh, name: "Other", culture: "Too short" })).toThrow(/100 and 500/);
  });
});

describe("the Business Development team", () => {
  it("adds, signs in, disables and enables a member", () => {
    saveBDMember(s, null, { name: "Uma Sample", email: "uma.sample@example.com", phone: "" });
    const id = s.bdTeam.at(-1)?.id ?? "";
    expect(s.personas.some((item) => item.id === id)).toBe(false);
    signInBDMember(s, id);
    expect(s.personas.some((item) => item.id === id && item.portal === "bd")).toBe(true);
    setBDActive(s, id, false);
    expect(s.bdTeam.at(-1)?.status).toBe("disabled");
    setBDActive(s, id, true);
    expect(s.bdTeam.at(-1)?.status).toBe("active");
    expect(() => saveBDMember(s, null, { name: "", email: "uma.sample@example.com", phone: "" })).toThrow(/already uses/);
  });

  it("releases leads when an account is deleted, and renames them with their owner", () => {
    saveBDMember(s, "p-bd", { name: "Ishaan New", email: "ishaan.sample@example.com", phone: "" });
    expect(s.leads.every((lead) => lead.owner_name === "Ishaan New")).toBe(true);
    const count = s.leads.length;
    deleteBDMember(s, "p-bd");
    expect(s.leads).toHaveLength(count);
    expect(s.leads.every((lead) => lead.owner_user_id === null)).toBe(true);
  });
});

describe("classification and cost", () => {
  it("reclassifies with a reason until an assessment has finished", () => {
    reclassify(s, "job-support", "Mostly systems troubleshooting");
    expect(s.classifications[1]).toMatchObject({ kind: "STEM", overridden: true });
    expect(() => reclassify(s, "job-support", " ")).toThrow(/reason/);
    expect(() => reclassify(s, "job-platform", "Wrong")).toThrow(/locked/);
  });

  it("counts the reports Billing shows, by customer and by role type", () => {
    const { total, byCustomer, byKind } = costSummary(s);
    const sum = (rows: { total: number }[]) => rows.reduce((all, row) => all + row.total, 0);
    for (const company of s.companies) {
      const used = s.workspaces.find((item) => item.companyId === company.id)?.ledger.filter((row) => row.event === "used").length;
      expect(byCustomer.find((row) => row.name === company.name)?.assessments, company.name).toBe(used);
    }
    expect(byCustomer.map((row) => row.assessments)).toEqual([16, 13, 4]);
    expect(total.assessments).toBe(33);
    finishAssessment(s, "app-john-backend");
    expect(costSummary(s).byCustomer[0].assessments).toBe(17);
    expect(sum(byCustomer)).toBe(total.total);
    expect(sum(byKind)).toBe(total.total);
  });
});
