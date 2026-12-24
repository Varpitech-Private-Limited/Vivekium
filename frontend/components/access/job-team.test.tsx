// @vitest-environment jsdom
//
// Team and permissions on a job. The wire is mocked, not the client, so these
// also pin the paths and bodies of the contract.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { JobPermission, JobTeam } from "@/lib/job-access";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPatch: vi.fn(),
  apiPut: vi.fn(),
  apiDelete: vi.fn(),
}));
vi.mock("@/lib/api", () => api);

import { jobTeamClient } from "@/lib/job-access-client";
import { JobTeamCard } from "./job-team";

const permission = (
  code: string,
  label: string,
  group: string,
  allowed: boolean,
  extra: Partial<JobPermission> = {}
): JobPermission => ({ code, label, group, allowed, source: "template", locked_reason: null, can_grant: true, ...extra });
const RECRUITER = [
  permission("view_company_jobs", "View the job", "Job", true),
  permission("publish_job", "Publish the job", "Job", true),
  permission("download_reports", "Download the V-HINT Analysis", "V-HINT Analysis", false),
  permission("share_reports", "Share the V-HINT Analysis", "V-HINT Analysis", false, { can_grant: false }),
  permission("view_bgv_findings", "View verification findings", "Background verification", false, {
    source: "ceiling",
    locked_reason: "Your company has switched this off for this job role.",
  }),
];
const INTERVIEWER = [permission("view_company_jobs", "View the job", "Job", true)];

const TEAM: JobTeam = {
  can_manage: true,
  job_roles: [
    { key: "recruiter", label: "Recruiter" },
    { key: "interview_manager", label: "Interviewer" },
  ],
  members: [
    {
      assignment_id: "a1",
      user_id: "u1",
      name: "Arjun Mehta",
      email: "arjun@example.com",
      title: "Talent Partner",
      job_role: "recruiter",
      job_role_label: "Recruiter",
      permissions: RECRUITER.map((item) =>
        item.code === "publish_job" ? { ...item, allowed: false, source: "job" as const } : item
      ),
      assigned_at: "2026-12-20T09:00:00Z",
      assigned_by_name: "Kavita Rao",
      can_edit: true,
    },
  ],
};
const failure = (status: number, message: string) => Object.assign(new Error(message), { status });

let team: JobTeam;
let suggested: string | null;
const client = jobTeamClient("job-1");
const onChanged = vi.fn();

beforeEach(() => {
  team = TEAM;
  suggested = null;
  onChanged.mockReset();
  for (const call of Object.values(api)) call.mockReset();
  api.apiGet.mockImplementation(async (path: string) => {
    if (path === "/jobs/job-1/team") return team;
    if (path.startsWith("/jobs/job-1/team/candidates")) {
      return [{ user_id: "u2", name: "Divya Rao", email: "divya@example.com", title: "Recruiter", suggested_job_role: suggested }];
    }
    if (path.startsWith("/jobs/job-1/team/template/recruiter")) return { permissions: RECRUITER };
    if (path.startsWith("/jobs/job-1/team/template/interview_manager")) return { permissions: INTERVIEWER };
    throw new Error(`unexpected ${path}`);
  });
});
afterEach(cleanup);

const show = () => render(<JobTeamCard client={client} onChanged={onChanged} />);
const button = (name: string | RegExp, scope: HTMLElement = document.body) =>
  within(scope).getByRole("button", { name }) as HTMLButtonElement;

async function openAdd() {
  show();
  fireEvent.click(await screen.findByRole("button", { name: "Add team member" }));
  return screen.findByRole("dialog");
}
/** Divya, as a Recruiter, ready to add. */
async function fillAdd() {
  const dialog = await openAdd();
  fireEvent.click(await within(dialog).findByRole("button", { name: /Divya Rao/ }));
  fireEvent.change(within(dialog).getByLabelText(/^Role on this job/), { target: { value: "recruiter" } });
  await within(dialog).findByRole("switch", { name: "Publish the job" });
  return dialog;
}
async function openEdit() {
  show();
  fireEvent.click(await screen.findByRole("button", { name: "Edit access for Arjun Mehta" }));
  return screen.findByRole("dialog");
}
async function removeArjun() {
  show();
  fireEvent.click(await screen.findByRole("button", { name: "Remove Arjun Mehta from this job" }));
  expect(api.apiDelete).not.toHaveBeenCalled();
  fireEvent.click(button("Remove", await screen.findByRole("alertdialog")));
}

describe("the team", () => {
  it("shows each person with their role and what they can and cannot do", async () => {
    show();
    const row = (await screen.findByText("Arjun Mehta")).closest("li") as HTMLElement;
    expect(within(row).getByText("Recruiter")).toBeTruthy();
    expect(within(row).getByLabelText("Can").textContent).toContain("View the job");
    expect(within(row).getByLabelText("Cannot").textContent).toContain("Publish the job");
  });

  it("offers no control to somebody who may only read it", async () => {
    team = { ...TEAM, can_manage: false };
    show();
    await screen.findByText("Arjun Mehta");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("offers no control over a person the server says they may not change", async () => {
    team = { ...TEAM, members: [{ ...TEAM.members[0], can_edit: false }] };
    show();
    await screen.findByRole("button", { name: "Add team member" });
    expect(screen.queryByRole("button", { name: /Edit access|Remove/ })).toBeNull();
  });

  it("says a failed read is a failure, not an empty team", async () => {
    api.apiGet.mockRejectedValue(failure(500, "The server is busy."));
    show();
    expect(await screen.findByText("The team could not be loaded")).toBeTruthy();
    expect(screen.queryByText("Nobody is on this job yet")).toBeNull();
  });
});

describe("adding somebody", () => {
  it("searches colleagues, loads the role's defaults and sends only what was changed", async () => {
    api.apiPost.mockResolvedValue({});
    const dialog = await openAdd();
    fireEvent.change(within(dialog).getByLabelText(/^Colleague$/), { target: { value: "div" } });
    await waitFor(() => expect(api.apiGet).toHaveBeenCalledWith("/jobs/job-1/team/candidates?q=div"));
    fireEvent.click(await within(dialog).findByRole("button", { name: /Divya Rao/ }));
    expect(button("Add to the team", dialog).disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText(/^Role on this job/), { target: { value: "recruiter" } });
    fireEvent.click(await within(dialog).findByRole("switch", { name: "Download the V-HINT Analysis" }));
    expect(api.apiGet).toHaveBeenCalledWith("/jobs/job-1/team/template/recruiter?user_id=u2");
    fireEvent.click(button("Add to the team", dialog));
    await waitFor(() =>
      expect(api.apiPost).toHaveBeenCalledWith("/jobs/job-1/team", {
        user_id: "u2",
        job_role: "recruiter",
        permissions: { download_reports: true },
      })
    );
    expect(await screen.findByText("Divya Rao is on the team.")).toBeTruthy();
    expect(onChanged).toHaveBeenCalledOnce();
  });

  it("locks a switch the server locks, and says why", async () => {
    const dialog = await openAdd();
    fireEvent.change(within(dialog).getByLabelText(/^Role on this job/), { target: { value: "recruiter" } });
    const locked = (await within(dialog).findByRole("switch", {
      name: "View verification findings",
    })) as HTMLButtonElement;
    expect(locked.disabled).toBe(true);
    const why = document.getElementById(locked.getAttribute("aria-describedby") ?? "");
    expect(why?.textContent).toContain("Your company has switched this off for this job role.");
    // Not held by the person giving it: off, and staying off.
    const beyond = within(dialog).getByRole("switch", { name: "Share the V-HINT Analysis" }) as HTMLButtonElement;
    expect(beyond.disabled).toBe(true);
    expect(within(dialog).getByText("You can only give a permission you hold on this job.")).toBeTruthy();
  });

  it("starts from the role their own account serves in", async () => {
    suggested = "interview_manager";
    const dialog = await openAdd();
    fireEvent.click(await within(dialog).findByRole("button", { name: /Divya Rao/ }));
    await within(dialog).findByRole("switch", { name: "View the job" });
    expect((within(dialog).getByLabelText(/^Role on this job/) as HTMLSelectElement).value).toBe("interview_manager");
  });

  it("sends once however often the button is pressed, on a slow network", async () => {
    let finish: (value: unknown) => void = () => undefined;
    api.apiPost.mockReturnValue(new Promise((resolve) => (finish = resolve)));
    const dialog = await fillAdd();
    fireEvent.click(button("Add to the team", dialog));
    fireEvent.click(button("Saving", dialog));
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.getByRole("dialog")).toBeTruthy();
    expect(api.apiPost).toHaveBeenCalledOnce();
    await act(async () => finish({}));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("keeps the last role chosen when an earlier one answers late", async () => {
    let late: (value: unknown) => void = () => undefined;
    const usual = api.apiGet.getMockImplementation() as (path: string) => Promise<unknown>;
    api.apiGet.mockImplementation((path: string) =>
      path.includes("/template/recruiter") ? new Promise((resolve) => (late = resolve)) : usual(path)
    );
    const dialog = await openAdd();
    const role = within(dialog).getByLabelText(/^Role on this job/);
    fireEvent.change(role, { target: { value: "recruiter" } });
    expect(within(dialog).getByRole("status", { name: "Loading the role's permissions" })).toBeTruthy();
    fireEvent.change(role, { target: { value: "interview_manager" } });
    await within(dialog).findByRole("switch", { name: "View the job" });
    await act(async () => late({ permissions: RECRUITER }));
    expect(within(dialog).queryByRole("switch", { name: "Publish the job" })).toBeNull();
  });

  it.each([
    [409, "Divya Rao is already on this job."],
    [403, "You cannot give a permission you do not hold."],
    [422, "This role can never hold this permission."],
  ])("keeps the form open on a %s with the server's sentence", async (status, sentence) => {
    api.apiPost.mockRejectedValue(failure(status, sentence));
    const dialog = await fillAdd();
    fireEvent.click(button("Add to the team", dialog));
    expect(await within(dialog).findByText(sentence)).toBeTruthy();
    expect(button("Add to the team", dialog).disabled).toBe(false);
    expect(onChanged).not.toHaveBeenCalled();
  });
});

describe("changing somebody", () => {
  it("sends the one switch that moved, so settings already made for this job stay", async () => {
    api.apiPatch.mockResolvedValue({});
    const dialog = await openEdit();
    const publish = within(dialog).getByRole("switch", { name: "Publish the job" });
    expect(publish.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(within(dialog).getByRole("switch", { name: "Download the V-HINT Analysis" }));
    fireEvent.click(button("Save access", dialog));
    await waitFor(() =>
      expect(api.apiPatch).toHaveBeenCalledWith("/jobs/job-1/team/a1", {
        job_role: "recruiter",
        permissions: { download_reports: true },
      })
    );
  });

  it("goes back to the role's defaults by undoing what was set for this job", async () => {
    api.apiPatch.mockResolvedValue({});
    const dialog = await openEdit();
    fireEvent.click(button("Use the role's defaults", dialog));
    await waitFor(() =>
      expect(
        within(dialog).getByRole("switch", { name: "Publish the job" }).getAttribute("aria-checked")
      ).toBe("true")
    );
    fireEvent.click(button("Save access", dialog));
    await waitFor(() =>
      expect(api.apiPatch).toHaveBeenCalledWith("/jobs/job-1/team/a1", {
        job_role: "recruiter",
        permissions: { publish_job: true },
      })
    );
  });

  it("starts a new role from its own defaults, not from the old role's settings", async () => {
    api.apiPatch.mockResolvedValue({});
    const dialog = await openEdit();
    fireEvent.change(within(dialog).getByLabelText(/^Role on this job/), { target: { value: "interview_manager" } });
    await waitFor(() => expect(within(dialog).queryByRole("switch", { name: "Publish the job" })).toBeNull());
    await within(dialog).findByRole("switch", { name: "View the job" });
    fireEvent.click(button("Save access", dialog));
    await waitFor(() =>
      expect(api.apiPatch).toHaveBeenCalledWith("/jobs/job-1/team/a1", {
        job_role: "interview_manager",
        permissions: {},
      })
    );
  });

  it("reads the team again when that person was removed meanwhile", async () => {
    api.apiPatch.mockRejectedValue(failure(404, "Not found"));
    const dialog = await openEdit();
    team = { ...TEAM, members: [] };
    fireEvent.click(button("Save access", dialog));
    expect(await screen.findByText(/no longer on the job's team/)).toBeTruthy();
    expect(await screen.findByText("Nobody is on this job yet")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("removing somebody", () => {
  it("asks first, then empties the list when they were the last one", async () => {
    api.apiDelete.mockImplementation(async () => {
      team = { ...TEAM, members: [] };
    });
    await removeArjun();
    expect(await screen.findByText("Nobody is on this job yet")).toBeTruthy();
    expect(api.apiDelete).toHaveBeenCalledWith("/jobs/job-1/team/a1");
    expect(onChanged).toHaveBeenCalledOnce();
  });

  it("shows the server's reason when it keeps them, and leaves them on the list", async () => {
    api.apiDelete.mockRejectedValue(failure(409, "Somebody must be able to manage this job."));
    await removeArjun();
    expect(await screen.findByText("Somebody must be able to manage this job.")).toBeTruthy();
    expect(screen.getByText("Arjun Mehta")).toBeTruthy();
  });

  it("treats somebody already gone as gone", async () => {
    api.apiDelete.mockImplementation(async () => {
      team = { ...TEAM, members: [] };
      throw failure(404, "Not found");
    });
    await removeArjun();
    expect(await screen.findByText(/no longer on the job's team/)).toBeTruthy();
    expect(screen.queryByText("Arjun Mehta")).toBeNull();
  });
});
