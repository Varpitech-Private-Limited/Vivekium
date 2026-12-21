import { describe, expect, it } from "vitest";

import {
  COMPANY_ROLE_LABELS,
  LEADERSHIP_ROLES,
  isPlausiblePhone,
  manageableRoles,
  requiresDepartment,
  roleGroups,
  seatTitle,
} from "./staff-roles";

describe("manageableRoles mirrors services/role_hierarchy", () => {
  it("offers the Super Admin the whole chain and every leadership seat", () => {
    expect(manageableRoles("client")).toEqual([
      "recruitment_manager",
      "hr_manager",
      "recruiter",
      "coordinator",
      "hiring_manager",
      "interview_manager",
      "bgv_officer",
      "ceo",
      "md",
      "chro",
      "cxo",
      "functional_head",
    ]);
  });

  it("never offers a leadership seat below the Super Admin", () => {
    for (const actor of ["recruitment_manager", "hr_manager", "recruiter"] as const) {
      const offered = manageableRoles(actor);
      for (const leader of LEADERSHIP_ROLES) {
        expect(offered).not.toContain(leader);
      }
    }
    expect(manageableRoles("recruitment_manager")).toEqual([
      "recruiter",
      "coordinator",
      "hiring_manager",
      "interview_manager",
      "bgv_officer",
    ]);
  });

  it("gives a leadership role nobody to manage", () => {
    for (const leader of LEADERSHIP_ROLES) {
      expect(manageableRoles(leader)).toEqual([]);
    }
    for (const last of ["interview_manager", "coordinator", "bgv_officer"] as const) {
      expect(manageableRoles(last)).toEqual([]);
    }
    expect(manageableRoles(undefined)).toEqual([]);
  });
});


describe("the staff form's rules", () => {
  it("requires a department for a Functional Head only", () => {
    expect(requiresDepartment("functional_head")).toBe(true);
    expect(requiresDepartment("ceo")).toBe(false);
    expect(requiresDepartment("recruiter")).toBe(false);
  });

  it("accepts a mobile number and refuses what is not one", () => {
    expect(isPlausiblePhone("+91 98765 43210")).toBe(true);
    expect(isPlausiblePhone("9876543210")).toBe(true);
    expect(isPlausiblePhone("call me")).toBe(false);
    expect(isPlausiblePhone("12")).toBe(false);
    expect(isPlausiblePhone("+91 98765 43210 98765 43210")).toBe(false);
  });

  it("labels every staff role", () => {
    for (const label of Object.values(COMPANY_ROLE_LABELS)) {
      expect(label.length).toBeGreaterThan(0);
    }
  });
});

describe("the company's own names for a seat", () => {
  it("offers each leadership title under the side it writes for", () => {
    const groups = roleGroups(manageableRoles("client"), [
      { role: "ceo", role_title: "Group President" },
    ]);
    const titles = Object.fromEntries(
      groups.map((group) => [group.label, group.seats.map(seatTitle)])
    );
    expect(titles["Company leaders"]).toEqual([
      "Founder", "Chairman", "Group President", "CEO", "MD", "CHRO", "CXO",
    ]);
    expect(titles["Department heads"]).toEqual([
      "Functional Head", "CFO", "CTO",
    ]);
  });

  it("offers no leadership title to somebody who may not add a leader", () => {
    const labels = roleGroups(manageableRoles("hr_manager"), []).map((group) => group.label);
    expect(labels).toEqual(["Hiring team"]);
  });
});
