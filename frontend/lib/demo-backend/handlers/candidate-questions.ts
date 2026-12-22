// The demo's assessment questionnaire: eight questions for each of the four
// parameters, written from the job itself (its JD, its skills, its outcomes
// and the company), so every role reads differently. The structured items
// carry no correct answer anywhere: the candidate view of the product never
// does, and the demo grades from the words given, not from a key.
import { draftOutcomes, setupOf } from "@/lib/demo-sim/hiring";
import { findCompany } from "@/lib/demo-sim/actions";
import type { DemoState, Job, JobFamily } from "@/lib/demo-sim/types";
import type { QuestionOut, QuestionType } from "@/lib/assessment/contracts";

export const PER_PARAMETER = 8;

export interface DemoQuestion {
  /** The parameter index (0 to 3) this question gives evidence for. */
  topic: number;
  type: Exclude<QuestionType, "coding">;
  prompt: string;
  options?: string[];
  multi?: boolean;
  /** Fill-blank: the template, one `___` per blank, and each blank's size. */
  template?: string;
  blanks?: number[];
}

const TIME: Record<DemoQuestion["type"], number> = {
  evidence_based: 300,
  short_answer: 180,
  mcq_single: 90,
  mcq_multi: 120,
  fill_blank: 120,
};

const prose = (topic: number, prompt: string): DemoQuestion => ({ topic, type: "evidence_based", prompt });
const short = (topic: number, prompt: string): DemoQuestion => ({ topic, type: "short_answer", prompt });
const single = (topic: number, prompt: string, options: string[]): DemoQuestion => ({ topic, type: "mcq_single", prompt, options });
const multi = (topic: number, prompt: string, options: string[]): DemoQuestion => ({ topic, type: "mcq_multi", prompt, options, multi: true });
const blank = (topic: number, template: string, blanks: number[]): DemoQuestion => ({
  topic,
  type: "fill_blank",
  prompt: "Fill in each blank.",
  template,
  blanks,
});

/** Knowledge the role needs, by job family: four structured items each. */
const FAMILY: Record<JobFamily, DemoQuestion[]> = {
  engineering: [
    single(0, "A background job that sends payment receipts sometimes runs twice for the same order. Which change most directly stops a customer receiving two receipts?", [
      "Make the job idempotent, keyed on the order",
      "Run the job less often",
      "Add more servers to the job",
      "Log every run of the job",
    ]),
    single(0, "A database query that was fast last month is now slow. What would you check first?", [
      "The query plan and the indexes it uses",
      "Restart the database",
      "Add memory to the server",
      "Rewrite the query in another language",
    ]),
    multi(0, "Which of these make a release safer to roll back? Choose all that apply.", [
      "Database changes that work with both the old and the new code",
      "Feature flags around new behaviour",
      "Releasing many unrelated changes together",
      "Monitoring that shows errors by release",
    ]),
    blank(0, "A change that gives the same result however many times it is applied is called ___. Splitting a system so each part can be released on its own lowers the ___ of a change.", [10, 6]),
  ],
  data: [
    single(0, "A daily report shows deliveries doubled overnight, but nothing changed in operations. What would you check first?", [
      "A join that duplicated rows",
      "A real rise in orders",
      "A slow dashboard",
      "A change of chart type",
    ]),
    single(0, "Which chart best shows how one measure changed day by day over a quarter?", [
      "A line chart",
      "A pie chart",
      "A table of totals",
      "A scatter plot",
    ]),
    multi(0, "Which of these would you do before sharing a finding with a planning team? Choose all that apply.", [
      "Check the figures against a second source",
      "Write the finding in one plain sentence",
      "Say what the data cannot tell them",
      "Leave out the rows that looked unusual",
    ]),
    blank(0, "In SQL, rows from two tables are combined with a ___, and grouped totals are filtered with ___.", [4, 6]),
  ],
  sales: [
    single(0, "A hospital group's buyer says your proposal is too expensive. What do you do first?", [
      "Ask what they are comparing it with and what matters most to them",
      "Offer a discount straight away",
      "Send the proposal again",
      "Hand it to your manager",
    ]),
    single(0, "Which question is most useful in a first discovery meeting?", [
      "What would have to be true for this to be worth changing this year?",
      "Can I show you our product?",
      "Who supplies you today?",
      "What is your budget?",
    ]),
    multi(0, "Which of these belong in a clean handover to the service team after a sale? Choose all that apply.", [
      "What was promised, and by when",
      "Who makes the decisions in the account",
      "The customer's main worries",
      "Your own commission details",
    ]),
    blank(0, "The person who signs off the budget is the economic ___, and the person who argues for you inside the account is your ___.", [5, 8]),
  ],
  support: [
    single(0, "A customer writes in, angry, for the third time about the same fault. What do you do first?", [
      "Acknowledge the history and own the next step",
      "Ask them to explain the fault again",
      "Send the standard troubleshooting guide",
      "Pass the case to another team",
    ]),
    single(0, "Two urgent issues arrive at once: one stops a hospital recording patient notes, the other is a billing error. Which comes first?", [
      "The one that stops patient notes",
      "The billing error",
      "Whichever arrived first",
      "The one from the larger customer",
    ]),
    multi(0, "Which of these help a recurring problem get fixed for good? Choose all that apply.", [
      "Linking every case to one problem record",
      "Showing the product team how many customers it affects",
      "Closing duplicate cases quickly",
      "A written workaround while the fix is made",
    ]),
    blank(0, "Finding the underlying reason a problem keeps happening is ___ cause analysis. The agreed time within which a case must be answered is set out in the service level ___.", [4, 9]),
  ],
  finance: [
    single(0, "At month end, the bank balance and the ledger differ. What do you do first?", [
      "Reconcile the items and find each difference",
      "Post an adjustment so they match",
      "Wait for next month's statement",
      "Ask the auditors",
    ]),
    single(0, "Which control best reduces the risk of a payment to a fake supplier?", [
      "A separate approval for any new or changed supplier bank details",
      "A monthly report of every payment",
      "Paying suppliers less often",
      "Asking suppliers to email their invoices",
    ]),
    multi(0, "Which of these would you bring to a plant head when a cost has risen sharply? Choose all that apply.", [
      "What changed, and when",
      "The effect on the forecast for the year",
      "Options to bring it down",
      "Who is to blame",
    ]),
    blank(0, "The difference between planned and actual cost is a ___. Matching two records to confirm they agree is a ___.", [8, 14]),
  ],
  people: [
    single(0, "A manager asks you how to tell an employee their role is changing. What do you suggest first?", [
      "Plan the conversation together, starting with the reason and what happens next",
      "Send an email so it is on record",
      "Let the employee hear it from the team",
      "Wait until the change is final",
    ]),
    single(0, "An employee raises a concern in confidence about their manager. What do you do first?", [
      "Listen, record it accurately and explain what happens next",
      "Tell the manager straight away",
      "Promise it will stay secret whatever happens",
      "Ask the team whether it is true",
    ]),
    multi(0, "Which of these help you find out what is really happening in a team? Choose all that apply.", [
      "Time on the floor with the team",
      "Conversations with people who are leaving",
      "Turnover and absence trends",
      "The yearly survey on its own",
    ]),
    blank(0, "A plan for the people a business will need in future is a ___ plan. Treating similar cases alike, with the reasons written down, is the basis of ___.", [9, 8]),
  ],
};

const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
const sentence = (text: string) => (/[.!?]$/.test(text.trim()) ? text.trim() : `${text.trim()}.`);
const unique = (items: string[]) => [...new Set(items.map((item) => item.trim()).filter(Boolean))];

/** The questions for one job, in the order they are asked: 32 in all. */
export function questionsFor(state: DemoState, job: Job): DemoQuestion[] {
  const setup = setupOf(state, job.id);
  const company = findCompany(state, job.companyId);
  const companyName = company?.name ?? "the company";
  const team = job.department || "the team";

  const skills = unique([...setup.skills.must, ...job.jd.skills, ...setup.skills.nice]);
  const topics = [...skills, "the core work of this role", "the tools you use every day", "the standards your work is held to"].slice(0, 3);
  const requirements: DemoQuestion[] = [
    ...topics.map((skill) =>
      prose(0, `Tell us about recent work where you relied on ${skill}. What was the problem, what did you do yourself, and how did you know it worked?`),
    ),
    short(0, `In two or three sentences, how would you explain ${topics[0]} to a new colleague in ${team}?`),
    ...FAMILY[job.family],
  ];

  const duties = unique([...job.jd.responsibilities, "Work closely with the teams around you", "Improve how the work is done"]).slice(0, 3);
  const functional: DemoQuestion[] = [
    ...duties.map((duty) =>
      prose(1, `In this role you will ${lower(duty.replace(/\.$/, ""))}. Describe a time you did something similar. Who else was involved, and how did you keep the work moving?`),
    ),
    short(1, `Which teams do you expect to work with most closely as ${job.title}, and what would each of them need from you?`),
    short(1, `What would you want to understand in your first week about how ${team} works today?`),
    single(1, "When a request from another team conflicts with your own priorities, what do you usually do first?", [
      "Raise it with both sides and agree an order",
      "Do the other team's request first",
      "Finish my own work first",
      "Ask my manager to decide",
    ]),
    multi(1, "Which of these would you set up in your first month to keep the people around you informed? Choose all that apply.", [
      "A short written update each week",
      "A shared list of what I am working on",
      "A regular conversation with my manager",
      "Updates only when something goes wrong",
    ]),
    blank(1, `The first thing I would do when I join ${team} is ___, so that ___.`, [24, 24]),
  ];

  const about = company ? sentence(lower(company.about)) : "described on its employer page.";
  const business: DemoQuestion[] = [
    prose(2, `${companyName} is ${about} What do you understand about the people it serves, and how would your work as ${job.title} make a difference to them?`),
    prose(2, `The team describes its culture like this: ${sentence(company?.culture ?? "Direct, careful and kind to each other")} Tell us about a team you worked in that was like this, or very different. What did you learn from it?`),
    short(2, `Why does ${company ? lower(company.industry) : "this industry"} interest you as a place to do this work?`),
    short(2, `What do you think matters most to ${companyName}'s customers, and what could put that at risk?`),
    prose(2, "Describe a time your work changed because of something the business needed rather than something you chose. How did you handle it?"),
    single(2, "Which of these matters most to you in your next role?", [
      "The work itself",
      "The people I work with",
      "Room to grow",
      "Stability",
    ]),
    single(2, `This role is ${{ Office: `office-based in ${job.location}`, Remote: `remote, from ${job.location}`, Hybrid: `hybrid, based in ${job.location}` }[job.mode]}. Which best describes how that fits you?`, [
      "It fits me as it is",
      "It fits with small changes",
      "I would need to discuss it",
      "It does not fit me",
    ]),
    multi(2, `Which of these would you look at to judge whether ${companyName} is doing well? Choose all that apply.`, [
      "What customers say",
      "Repeat business",
      "Costs against plan",
      "How long people stay",
      "Quality problems reported",
    ]),
  ];

  const outcomes = unique([...setup.analysis.outcomes, ...draftOutcomes(job)]).slice(0, 5);
  const performance: DemoQuestion[] = [
    ...outcomes.map((outcome) =>
      prose(3, `One result expected in this role is: "${outcome.replace(/\.$/, "")}". How would you work towards it in your first six months, and how would you show your progress?`),
    ),
    prose(3, "Tell us about a result you are proud of. How was it judged, and what was your own part in it?"),
    multi(3, "How would you like your progress in this role to be judged? Choose all that apply.", [
      "Results agreed at the start",
      "Feedback from the people I work with",
      "Regular conversations with my manager",
      "How much I get done",
    ]),
    short(3, `What would you need from your manager in your first three months to reach these results as ${job.title}?`),
  ];

  return [requirements, functional, business, performance].flatMap((group) => group.slice(0, PER_PARAMETER));
}

/** The question as the candidate view carries it: options, no key. */
export function questionOut(id: string, question: DemoQuestion): QuestionOut {
  const base = { id, question_type: question.type, time_allocation_seconds: TIME[question.type] };
  if (question.options) {
    return {
      ...base,
      payload: {
        options: question.options.map((text, index) => ({ id: `${id}-o${index + 1}`, text })),
        select_count: question.multi ? null : 1,
      },
    };
  }
  if (question.template) {
    return {
      ...base,
      payload: {
        template: question.template,
        blanks: (question.blanks ?? []).map((expected_length, index) => ({ index, case_sensitive: false, expected_length })),
      },
    };
  }
  return { ...base, payload: {} };
}

export const allocationOf = (question: DemoQuestion) => TIME[question.type];
