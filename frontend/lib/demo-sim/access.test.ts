// @vitest-environment jsdom
// Job teams, limits and approvals keep the product's rules in the demo.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, expect, it } from "vitest";

import { demoApprovals, demoCompanyAccess, demoJobApprovals, demoTeam } from "./access";
import { publishJob } from "./hiring";
import { getState, resetDemo, update } from "./store";
import { findStaff, holds } from "./workspace";

const as = (id: string) => update((draft) => void (draft.session.company = id));
const team = demoTeam("job-backend");
const answer = async (staffId: string, code: string) =>
  (await team.team()).members.find((member) => member.user_id === staffId)?.permissions.find((item) => item.code === code);

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
});

it("adds, changes and removes somebody, and only for a person who may", async () => {
  await team.add({ user_id: "p-interviewer", job_role: "interview_manager", permissions: {} });
  await expect(team.add({ user_id: "p-interviewer", job_role: "recruiter", permissions: {} })).rejects.toThrow(/already on/);
  const seat = getState().access.assignments.at(-1)!;
  await team.update(seat.id, { job_role: "interview_manager", permissions: { view_candidate_reports: false } });
  expect(await answer("p-interviewer", "view_candidate_reports")).toMatchObject({ allowed: false, source: "job" });
  as("p-recruiter");
  expect((await team.team()).can_manage).toBe(false);
  await expect(team.remove(seat.id)).rejects.toThrow(/can change a job's team/);
  as("p-owner");
  await team.remove(seat.id);
  await expect(team.remove(seat.id)).rejects.toThrow(/no longer on/);
});

it("puts the company's limit above a setting made on the job", async () => {
  expect(await answer("p-manager", "download_reports")).toMatchObject({ allowed: true });
  await demoCompanyAccess.saveLimits("hiring_manager", ["download_reports"]);
  expect(await answer("p-manager", "download_reports")).toMatchObject({ allowed: false, source: "ceiling" });
});

it("lists every permission the server lets a company switch off, and switches it off for the account", async () => {
  const source = readFileSync(resolve(process.cwd(), "../backend/app/services/capabilities.py"), "utf-8");
  const labels = (name: string) => [...source.slice(source.indexOf(`${name}: dict`)).split("\n}")[0].matchAll(/^ {4}(\w+): \("([^"]+)", _/gm)].map(([, code, label]) => [code.toLowerCase(), label]);
  const stated = labels("PERMISSION_CATALOGUE");
  const listed = (await demoCompanyAccess.limits())[0].capabilities.map(({ code, label }) => [code, label]);
  expect(listed).toEqual([...stated.slice(0, 2), ...labels("JOB_PERMISSIONS"), ...stated.slice(2)]);

  const recruiter = () => findStaff(getState(), "p-recruiter");
  expect(holds(recruiter(), "view_databank")).toBe(true);
  await demoCompanyAccess.saveLimits("recruiter", ["view_bgv_findings", "view_databank"]);
  expect(holds(recruiter(), "view_databank")).toBe(false);
});

it("holds publishing until the requisition is approved, step by step", async () => {
  const requisition = demoJobApprovals("job-fleet");
  await demoCompanyAccess.savePolicy({ ...(await demoCompanyAccess.policy()), requisition_approval_required: true });
  const publish = () => update((draft) => {
    draft.hiring.setups["job-fleet"].skillsSaved = true;
    draft.hiring.setups["job-fleet"].analysis.resultsConfirmed = true;
    publishJob(draft, "job-fleet");
  });
  expect(publish).toThrow(/approves a requisition/);
  const offered = (await requisition.approvers("requisition")).map((person) => person.user_id);
  expect(offered).toContain("p-hr");
  expect(offered).not.toContain("p-owner");
  await requisition.request("requisition", ["p-hr", "p-staff-ceo"]);
  as("p-staff-ceo");
  const [second] = await demoApprovals.mine();
  expect(second.can_decide).toBe(false);
  await expect(demoApprovals.decide(second.id, "approved")).rejects.toThrow(/earlier approval/);
  as("p-hr");
  await demoApprovals.decide((await demoApprovals.mine())[0].id, "approved");
  expect(publish).toThrow(/approves a requisition/);
  as("p-staff-ceo");
  await demoApprovals.decide(second.id, "approved");
  expect(publish).not.toThrow();
});
