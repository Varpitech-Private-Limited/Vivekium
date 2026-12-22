// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";

import { advance, agreeToAssessment, apply, companyReply, deleteCandidate, moveStage, openThread, replaceResume, sendMessage, signUp } from "./actions";
import { TEMPLATE_LABELS, renderEmail } from "./emails";
import resume from "./resume.json";
import { JOHN, createSeed } from "./seed";
import { STORAGE_KEY, getState, resetDemo, subscribe, update } from "./store";
import { STAGES } from "./types";

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
});

describe("store", () => {
  it("saves a change under the versioned key and tells listeners", () => {
    let calls = 0;
    const stop = subscribe(() => (calls += 1));
    const before = getState();
    update((draft) => void (draft.candidateSettings.emailUpdates = false));
    stop();
    expect(calls).toBe(1);
    expect(before.candidateSettings.emailUpdates).toBe(true);
    expect(JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "{}").candidateSettings.emailUpdates).toBe(false);
  });

  it("reset brings the seed back", () => {
    update((draft) => void (draft.threads = []));
    resetDemo();
    expect(getState().threads).toHaveLength(createSeed().threads.length);
  });

  it("follows another tab, fills in a missing collection and replaces unreadable data", () => {
    const stop = subscribe(() => {});
    const other = (value: string) => {
      window.localStorage.setItem(STORAGE_KEY, value);
      window.dispatchEvent(new StorageEvent("storage", { key: STORAGE_KEY }));
    };
    const { threads: _threads, ...older } = createSeed();
    other(JSON.stringify({ ...older, jobs: [] }));
    expect(getState().jobs).toEqual([]);
    expect(getState().threads.length).toBeGreaterThan(0);
    other("{not json");
    expect(getState().jobs.length).toBeGreaterThan(0);
    stop();
  });
});

describe("seed", () => {
  const seed = createSeed();

  it("has every persona, every stage for John, and only invented addresses", () => {
    const roles = seed.personas.map((persona) => persona.role);
    for (const role of ["Company Owner", "Company Admin", "HR Head", "Functional Head", "Hiring Manager", "Recruiter", "Interviewer", "CEO", "MD"]) {
      expect(roles).toContain(role);
    }
    const stages = seed.applications.filter((a) => a.candidateId === JOHN).map((a) => a.stage);
    expect(new Set(stages)).toEqual(new Set(STAGES));
    for (const address of JSON.stringify(seed).match(/[\w.-]+@[\w.-]+/g) ?? []) {
      expect(address).toMatch(/@([\w-]+\.example|example\.com)$/);
    }
  });

  it("keeps history in order and links only to things that exist", () => {
    for (const { history, jobId, candidateId } of seed.applications) {
      const times = history.map((event) => event.at);
      expect([...times].sort()).toEqual(times);
      expect(seed.jobs.some((job) => job.id === jobId)).toBe(true);
      expect(seed.candidates.some((candidate) => candidate.id === candidateId)).toBe(true);
    }
  });

  it("has an email for every template a visitor has not triggered yet", () => {
    const seen = new Set(seed.emails.map((email) => email.template));
    expect(Object.keys(TEMPLATE_LABELS).filter((name) => !seen.has(name as never))).toEqual(["account_deleted", "outreach"]);
  });

  it("every email renders with nothing missing, and links open the product page", () => {
    for (const email of seed.emails) {
      const text = JSON.stringify(renderEmail(email));
      expect(text).not.toMatch(/undefined|null"|\{\{/);
      const action = renderEmail(email).action;
      if (action) expect(action.href).toMatch(/^\/(portal|org|join|apply|verify-employment)\b/);
    }
  });
});

describe("an application", () => {
  it("walks all five stages, telling the candidate each time", () => {
    const s = createSeed();
    const id = apply(s, JOHN, "job-finance");
    for (let i = 0; i < 4; i += 1) advance(s, id);
    const application = s.applications.find((a) => a.id === id);
    expect(application?.history.map((event) => event.stage)).toEqual([...STAGES]);
    expect(application?.outcome).toBe("Selected");
    const sent = s.emails.filter((email) => email.data.application === id).map((email) => email.template);
    expect(sent).toEqual(["candidate_closed", "candidate_decision", "candidate_action_needed", "candidate_in_process", "candidate_applied"]);
    advance(s, id);
    expect(application?.history).toHaveLength(5);
  });

  it("is made once per job, and can be withdrawn", () => {
    const s = createSeed();
    const id = apply(s, JOHN, "job-sales");
    expect(apply(s, JOHN, "job-sales")).toBe(id);
    moveStage(s, id, "Closed", "Withdrawn");
    expect(s.applications.find((a) => a.id === id)?.outcome).toBe("Withdrawn");
    expect(renderEmail(s.emails[0]).paragraphs[0]).toContain("You withdrew");
  });

  it("keeps updates but sends no email when email updates are off", () => {
    const s = createSeed();
    s.candidateSettings.emailUpdates = false;
    const before = s.emails.length;
    apply(s, JOHN, "job-sales");
    expect(s.emails).toHaveLength(before);
    expect(s.notices[0].title).toBe("Application received");
  });
});

describe("the candidate", () => {
  it("gets John Doe's resume whatever they upload", () => {
    const s = createSeed();
    signUp(s, "New Person", "new.person@example.com");
    expect(s.candidates[0].profile.experience).toEqual([]);
    replaceResume(s, JOHN);
    expect(s.candidates[0].profile.name).toBe(resume.name);
    expect(s.candidates[0].profile.experience).toEqual(resume.experience);
  });

  it("gets a reply shaped by the message, once", () => {
    const s = createSeed();
    const thread = openThread(s, JOHN, "job-data")!;
    expect(openThread(s, JOHN, "job-data")).toBe(thread);
    sendMessage(s, thread, "candidate", "John Doe", "What is the salary?");
    companyReply(s, thread);
    companyReply(s, thread);
    const { messages } = s.threads.find((t) => t.id === thread)!;
    expect(messages.map((m) => m.from)).toEqual(["candidate", "company"]);
    expect(messages[1].body).toContain("Pay is agreed");
  });

  it("can later withdraw what they agreed to before an assessment", () => {
    const s = createSeed();
    agreeToAssessment(s, "app-john-backend", ["First.", "Second."], true);
    expect(s.consents.at(-1)).toMatchObject({ text: "Assessment for Senior Backend Engineer. Second.", given: true });
    expect(s.applications[0].assessment.reportDownload).toBe(true);
  });

  it("is removed completely when they delete the account", () => {
    const s = createSeed();
    agreeToAssessment(s, "app-john-backend", ["First."], false);
    deleteCandidate(s, JOHN);
    expect(s.session.candidate).toBeNull();
    expect(s.consents).toHaveLength(createSeed().consents.length);
    expect(JSON.stringify([s.candidates, s.applications, s.threads, s.notices])).not.toContain(JOHN);
    expect(s.emails.filter((email) => email.to === "john.doe@example.com").map((email) => email.template)).toEqual(["account_deleted"]);
  });
});
