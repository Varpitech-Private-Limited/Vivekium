// The scripted interviewer. Questions come from a pool for the job's family,
// follow-ups depend on what was just said, and every path is six to eight
// answers long. There is no model behind it.
import { GRADES, PARAMETERS, type CandidateProfile, type Grade, type Job, type JobFamily, type Report, type Turn } from "./types";

interface Topic {
  ask: string;
  /** Asked when the answer mentions the subject. */
  listen: { heard: RegExp; ask: string }[];
  /** Asked when the answer is brief. */
  brief: string;
  /** Asked when a follow-up is wanted and nothing else fits. */
  deeper: string;
}

const t = (ask: string, heard: RegExp, onHeard: string, brief: string, deeper: string): Topic => ({
  ask,
  listen: [{ heard, ask: onHeard }],
  brief,
  deeper,
});

const POOLS: Record<JobFamily, Topic[]> = {
  engineering: [
    t("Tell me about a service you built that other people depended on. What did it do, and what was your part in it?", /queue|event|async|kafka|batch/i, "You mentioned work that happens in the background. How did you make sure nothing was lost or handled twice?", "Could you walk me through one specific piece you wrote yourself?", "What did you decide against, and why?"),
    t("Describe a time something you owned failed in front of users. What did you do in the first hour?", /rollback|roll back|revert|restor/i, "You went back to an earlier version. How did you know it was safe to do that?", "What was the first thing you checked?", "What did you change afterwards so it would not happen the same way?"),
    t("How do you decide when a change is ready to be released?", /test|review|staging/i, "Where have tests given you false confidence, and what did you do about it?", "Think of the last change you released. What made you comfortable?", "What would make you stop a release at the last moment?"),
    t("Tell me about a disagreement with a colleague over a technical choice. How did it end?", /data|measure|prototype|experiment/i, "You used evidence to settle it. What would have changed your mind?", "What was the other person worried about?", "Looking back, who was right, and what did you learn?"),
  ],
  data: [
    t("Describe a question a business team brought you. How did you turn it into something you could answer with data?", /sql|query|join|table/i, "How did you check that the query was counting what you thought it was?", "What did they ask, in their own words?", "What did you leave out of the answer, and why?"),
    t("Tell me about a time the numbers looked wrong. How did you find out what had happened?", /source|duplicate|missing|null/i, "How did you stop the same gap from reaching a report again?", "What was the first clue?", "Who did you tell, and when?"),
    t("How do you explain a finding to someone who does not work with data?", /chart|graph|dashboard/i, "When is a picture the wrong way to say it?", "Could you explain one to me now, in two or three sentences?", "Tell me about a time they misunderstood. What did you change?"),
    t("When have you told a team that the data could not answer their question?", /sample|bias|quality/i, "How did you decide the data was not good enough?", "How did they take it?", "What did you offer them instead?"),
  ],
  sales: [
    t("Walk me through a sale that took a long time. Who was involved, and what moved it forward?", /trust|relationship|listen/i, "You spoke about trust. What did you do, specifically, that earned it?", "Who was the hardest person to bring along?", "At what point did you nearly lose it?"),
    t("Tell me about a deal you lost. What do you believe the real reason was?", /price|cost|budget|discount/i, "If price was part of it, what would have made the same price acceptable?", "What did the customer tell you?", "What do you do differently now?"),
    t("How do you prepare for a first meeting with a customer you know little about?", /research|question/i, "Which question do you always ask, and why that one?", "What do you read beforehand?", "How do you know the meeting went well?"),
    t("Describe a time you advised a customer not to buy something.", /need|fit|honest/i, "How did your own team react to that advice?", "What made you say it?", "What happened to the relationship afterwards?"),
  ],
  support: [
    t("Tell me about the most difficult customer conversation you have handled. What made it difficult?", /angry|upset|frustrat/i, "What did you say first when they were upset?", "How did it begin?", "What would you do differently if it happened tomorrow?"),
    t("Describe a problem that kept coming back. How did you get it fixed for good?", /root|cause|product|engineer/i, "How did you convince the other team that it mattered?", "How did you notice it was the same problem?", "How did you know it was really gone?"),
    t("How do you help someone on your team who is struggling with the work?", /listen|coach|shadow/i, "Tell me about one person that worked for, without naming them.", "What is the first thing you do?", "When did your approach not work?"),
    t("When everything is urgent, how do you decide what comes first?", /impact|priorit|safety/i, "Give me an example where two urgent things clashed.", "Think of a recent busy day. What did you pick first?", "What did you let wait, and who did you tell?"),
  ],
  finance: [
    t("Describe a month-end close that did not go to plan. What happened?", /reconcil|journal|ledger/i, "How did you decide which difference to chase first?", "What was the first sign of trouble?", "What did you change before the next close?"),
    t("Tell me about a control you introduced or strengthened. What risk did it deal with?", /audit|approval|fraud/i, "How did people try to work around it, and what did you do?", "What was happening before it existed?", "How did you know it was working?"),
    t("How do you tell a senior leader something about cost that they do not want to hear?", /forecast|plan|variance/i, "What did you bring with you to support the message?", "Tell me about one time you did this.", "What did they decide, and did you agree?"),
    t("When have you had to make a call without complete information?", /assum|estimate|judg/i, "How did you record the assumption, and who checked it?", "What was missing?", "How did it turn out?"),
  ],
  people: [
    t("Tell me about a manager you helped through a hard conversation. What was your part?", /listen|private|confiden/i, "How did you protect everyone's privacy while still helping?", "What was the manager worried about?", "What did the manager do differently the next time?"),
    t("Describe a people decision you disagreed with. What did you do?", /policy|fair|process/i, "When policy and fairness pull apart, how do you choose?", "Who did you speak to?", "Would you handle it the same way again?"),
    t("How do you find out what is really happening in a team?", /survey|talk|floor|visit/i, "What do people tell you in person that they would never write down?", "Where do you start?", "Tell me about a time your first impression was wrong."),
    t("Tell me about a hiring decision that did not work out. What did you take from it?", /interview|culture|skill/i, "What would you ask today that you did not ask then?", "When did you first notice?", "What did you change in how you hire?"),
  ],
};

const CLOSING: Topic = t(
  "Last question. What would you want to have done in your first few months here for you to feel it had gone well?",
  /learn|team|people/i,
  "What would you need from the team to get there?",
  "What is the first thing you would want to understand?",
  "How would your manager know it had gone well?",
);

const ACKNOWLEDGE = ["Thank you, that helps.", "I see.", "That is a useful example.", "Thank you for being specific.", "Understood."];

const words = (text: string) => text.trim().split(/\s+/).filter(Boolean).length;
const BRIEF = 12;
export const MIN_ANSWERS = 6;
export const MAX_ANSWERS = 8;

export function topicsFor(job: Pick<Job, "family">): Topic[] {
  return [...POOLS[job.family], CLOSING];
}

/** The next question, or null when the conversation is finished. */
export function nextTurn(job: Pick<Job, "family">, turns: Turn[]): Turn | null {
  const topics = topicsFor(job);
  const last = turns.at(-1);
  if (!last) return { topic: 0, kind: "main", question: topics[0].ask, answer: null };
  if (last.answer === null) return last;

  const followups = turns.filter((turn) => turn.kind === "followup").length;
  const topic = topics[last.topic];
  if (last.kind === "main" && followups < MAX_ANSWERS - topics.length) {
    const answer = last.answer;
    const heard = topic.listen.find((item) => item.heard.test(answer));
    // Long and off-script answers move on, unless that would end too early.
    const lastChance = followups === 0 && last.topic === topics.length - 2;
    const ask = words(answer) < BRIEF ? topic.brief : heard ? heard.ask : lastChance ? topic.deeper : null;
    if (ask) return { topic: last.topic, kind: "followup", question: ask, answer: null };
  }
  const next = last.topic + 1;
  if (next >= topics.length) return null;
  const acknowledgement = ACKNOWLEDGE[(words(last.answer) + next) % ACKNOWLEDGE.length];
  return { topic: next, kind: "main", question: `${acknowledgement} ${topics[next].ask}`, answer: null };
}

const SUMMARIES: Record<Grade, string> = {
  "Very High": "Detailed, specific answers with clear personal ownership throughout.",
  High: "Clear, practical answers with real examples. A few points are worth asking about in person.",
  Medium: "Understands the work. Some answers stayed general and would benefit from examples.",
  Low: "Answers were brief, so there is little evidence to read. Speak to the candidate before deciding.",
};

const NOTES: Record<Grade, string> = {
  "Very High": "Several specific examples, each with a result.",
  High: "A specific example, explained clearly.",
  Medium: "Some relevant detail, mostly in general terms.",
  Low: "Very little was said about this.",
};

const gradeFor = (count: number): Grade => GRADES[count >= 45 ? 0 : count >= 25 ? 1 : count >= BRIEF ? 2 : 3];

/**
 * Sample grades in words, from how much detail each answer gave.
 * shortcut: length stands in for judgement; the demo says so on screen.
 */
export function sampleReport(turns: Turn[]): Report {
  const average = (list: Turn[]) =>
    list.length ? list.reduce((sum, turn) => sum + words(turn.answer ?? ""), 0) / list.length : 0;
  const overall = gradeFor(average(turns));
  return {
    overall,
    summary: SUMMARIES[overall],
    parameters: Object.fromEntries(
      PARAMETERS.map((name, i) => {
        const grade = gradeFor(average(turns.filter((turn) => turn.topic === i)));
        return [name, { grade, note: NOTES[grade] }];
      }),
    ) as Report["parameters"],
  };
}

export interface SkillEvidence {
  name: string;
  status: "Demonstrated" | "Partly shown" | "Not shown";
}

/** What the answers, then the resume, show for each must-have skill. */
export function mustHaveEvidence(skills: string[], profile: CandidateProfile | undefined, turns: Turn[]): SkillEvidence[] {
  const spoken = turns.map((turn) => turn.answer ?? "").join(" ").toLowerCase();
  const written = JSON.stringify([profile?.skills, profile?.experience]).toLowerCase();
  return skills.map((name) => ({
    name,
    status: spoken.includes(name.toLowerCase()) ? "Demonstrated" : written.includes(name.toLowerCase()) ? "Partly shown" : "Not shown",
  }));
}

/** The grade that evidence supports, so the word and the list beneath it cannot disagree. */
export function mustHaveGrade(evidence: SkillEvidence[]): Grade {
  const missing = evidence.filter((item) => item.status === "Not shown").length;
  if (missing) return missing === evidence.length ? "Low" : "Medium";
  return evidence.every((item) => item.status === "Demonstrated") ? "Very High" : "High";
}

const lower = (a: Grade, b: Grade) => GRADES[Math.max(GRADES.indexOf(a), GRADES.indexOf(b))];

/** As in the product, a must-have skill that was not shown limits the overall word to Medium.
 * A candidate may read these words, so they never name the list a skill is on. */
export function withMustHaves(report: Report, evidence: SkillEvidence[]): Report {
  const first = report.parameters["Job-based requirements"];
  const grade = lower(first.grade, mustHaveGrade(evidence));
  const missing = evidence.some((item) => item.status === "Not shown");
  return {
    overall: missing ? lower(report.overall, "Medium") : report.overall,
    summary: missing ? `${report.summary} Not every skill this role needs was shown.` : report.summary,
    parameters: {
      ...report.parameters,
      "Job-based requirements": grade === first.grade ? first : { grade, note: missing ? "Not every skill this role needs was shown." : "Some of the skills this role needs are on the resume but did not come up in the answers." },
    },
  };
}
