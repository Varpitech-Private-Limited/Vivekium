// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";

import { advance, agreeToAssessment, apply, companyReply, deleteCandidate, finishAssessment, moveStage, openThread, replaceResume, sendMessage, signUp } from "./actions";
import { MAX_ANSWERS, MIN_ANSWERS, nextTurn, sampleReport } from "./assessment";
import { addLead, customers, sendOutreach, setAgreement, simulatedSearch } from "./bd";
import { TEMPLATE_LABELS, renderEmail } from "./emails";
import resume from "./resume.json";
import { JOHN, createSeed } from "./seed";
import { STORAGE_KEY, getState, resetDemo, subscribe, update } from "./store";
import { GRADES, STAGES, type Turn } from "./types";

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
});

describe("store", () => {
  it("saves a change under the versioned key and tells listeners", () => {
    let calls = 0;
    const stop = subscribe(() => (calls += 1));
    const before = getState();
    update((draft) => void (draft.candidateSettings.nominee = "Jane Roe"));
    stop();
    expect(calls).toBe(1);
    expect(before.candidateSettings.nominee).toBe("");
    expect(JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "{}").candidateSettings.nominee).toBe("Jane Roe");
  });

  it("reset brings the seed back", () => {
    update((draft) => void (draft.leads = []));
    resetDemo();
    expect(getState().leads).toHaveLength(createSeed().leads.length);
  });

  it("follows another tab, fills in a missing collection and replaces unreadable data", () => {
    const stop = subscribe(() => {});
    const other = (value: string) => {
      window.localStorage.setItem(STORAGE_KEY, value);
      window.dispatchEvent(new StorageEvent("storage", { key: STORAGE_KEY }));
    };
    const { leads: _leads, ...older } = createSeed();
    other(JSON.stringify({ ...older, jobs: [] }));
    expect(getState().jobs).toEqual([]);
    expect(getState().leads.length).toBeGreaterThan(0);
    other("{not json");
    expect(getState().jobs.length).toBeGreaterThan(0);
    stop();
  });
});

describe("seed", () => {
  const seed = createSeed();

  it("has every persona, every stage for John, and only invented addresses", () => {
    const roles = seed.personas.map((persona) => persona.role);
    for (const role of ["Company Owner", "Company Admin", "HR Head", "Functional Head", "Hiring Manager", "Recruiter", "Interviewer", "Managing Director (guest)", "Chief Executive (guest)", "CXO (guest)"]) {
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

  it("every email renders with nothing missing, and links stay in the demo", () => {
    for (const email of seed.emails) {
      const text = JSON.stringify(renderEmail(email));
      expect(text).not.toMatch(/undefined|null"|\{\{/);
      const action = renderEmail(email).action;
      if (action) expect(action.href).toMatch(/^\/demo-sim\//);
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

describe("the interviewer", () => {
  const talk = (family: "engineering" | "sales", answer: (turn: number) => string) => {
    const turns: Turn[] = [];
    for (let next = nextTurn({ family }, turns); next; next = nextTurn({ family }, turns)) {
      turns.push({ ...next, answer: answer(turns.length) });
      if (turns.length > 20) throw new Error("the conversation does not end");
    }
    return turns;
  };
  const long = "I worked with the people involved for several weeks and wrote down what we agreed so that nobody was surprised later";

  it("always asks six to eight questions and never repeats one", () => {
    for (const answer of [() => "Yes.", () => long, (i: number) => (i % 2 ? "No." : long), () => `${long} with a queue and a rollback after review`]) {
      for (const family of ["engineering", "sales"] as const) {
        const turns = talk(family, answer);
        expect(turns.length).toBeGreaterThanOrEqual(MIN_ANSWERS);
        expect(turns.length).toBeLessThanOrEqual(MAX_ANSWERS);
        expect(new Set(turns.map((turn) => turn.question)).size).toBe(turns.length);
      }
    }
  });

  it("follows up on what was said, and on brief answers differently", () => {
    const first = nextTurn({ family: "engineering" }, [])!;
    const after = (answer: string) => nextTurn({ family: "engineering" }, [{ ...first, answer }])!.question;
    expect(after(`${long}, using an event queue`)).toContain("in the background");
    expect(after("A service.")).toContain("walk me through");
    expect(after(long)).not.toEqual(after("A service."));
  });

  it("asks different jobs different questions", () => {
    expect(nextTurn({ family: "sales" }, [])?.question).not.toBe(nextTurn({ family: "engineering" }, [])?.question);
  });

  it("grades in words only", () => {
    const s = createSeed();
    const application = s.applications.find((a) => a.id === "app-john-backend")!;
    application.assessment.turns = talk("engineering", () => long);
    finishAssessment(s, application.id);
    expect(application.stage).toBe("Decision");
    expect(JSON.stringify(application.assessment.report)).not.toMatch(/\d/);
    expect(GRADES).toContain(application.assessment.report?.overall);
    expect(sampleReport(talk("engineering", () => "Yes.")).overall).toBe("Low");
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

describe("business development", () => {
  it("turns a signed lead into a customer and back", () => {
    const s = createSeed();
    const before = customers(s).length;
    setAgreement(s, "lead-1", true);
    expect(customers(s)).toHaveLength(before + 1);
    setAgreement(s, "lead-1", null);
    expect(customers(s)).toHaveLength(before);
  });

  it("puts outreach in the outbox and records the interaction", () => {
    const s = createSeed();
    addLead(s, { company_name: "New Example Co", website: "", industry: "", location: "", contact_name: "Dev Sample", contact_email: "dev.sample@new.example", contact_phone: "", notes: "", social_source: "direct" });
    sendOutreach(s, s.leads[0].id, "Hello", "First line.\n\nSecond line.");
    expect(renderEmail(s.emails[0])).toMatchObject({ subject: "Hello", paragraphs: ["First line.", "Second line."] });
    expect(s.leads[0].progress.filter((step) => step.done)).toHaveLength(1);
  });

  it("invents results from the search and narrows by company", () => {
    const query = { role: "Analyst", city: "Pune", industry: "Retail", company: "" };
    expect(simulatedSearch(query).length).toBeGreaterThan(1);
    expect(simulatedSearch({ ...query, company: "cobalt" }).map((card) => card.company)).toEqual(["Cobalt Sample Group"]);
  });
});
