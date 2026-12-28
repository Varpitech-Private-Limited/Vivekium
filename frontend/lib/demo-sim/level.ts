// The job level the duties, the title and the reporting line suggest, by the
// fixed rules of backend services/vhint/job_settings.py `suggest_level`
// (build document section 2). Null when the rules do not decide: the server
// then asks a model once the job is saved, which the demo does not.

export const JOB_LEVELS = ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"] as const;
export type JobLevel = (typeof JOB_LEVELS)[number];

/** What each level means, shown beside it while the job is created. No examples and no years. */
export const LEVEL_DEFINITIONS: Record<JobLevel, string> = {
  "Entry Level": "Freshers with no work experience, who will learn the work under guidance",
  Junior: "Has some work experience and does the work personally, following given instructions and goals",
  Managerial: "Manages a team, or is responsible for a sub-function or specialised area",
  Leadership: "Responsible for a complete function, business unit or region",
  CXO: "Part of the top team, responsible for the direction and results of the whole company",
};

const words = (...patterns: string[]) => new RegExp(`\\b(?:${patterns.join("|")})\\b`, "i");

/** Title words, first match wins. "Vice president" is read before "president". */
const TITLE_RULES: [RegExp, JobLevel][] = [
  [words("vice president", "vp", "svp", "avp"), "Leadership"],
  [words("chief \\w+ officer", "chief", "ceo", "cfo", "cto", "coo", "chro", "cmo", "cio", "cxo", "managing director", "president", "founder"), "CXO"],
  [words("head of", "head", "director", "general manager", "country manager", "regional manager", "business head"), "Leadership"],
  [words("manager", "team lead", "team leader", "supervisor"), "Managerial"],
  [words("intern", "trainee", "fresher", "graduate", "apprentice", "entry level"), "Entry Level"],
  [words("executive", "associate", "analyst", "engineer", "developer", "specialist", "officer", "coordinator", "assistant", "representative", "designer", "accountant", "consultant"), "Junior"],
];

/** Duty phrases; the highest level any of them names is the duties' level. */
const DUTY_RULES: [RegExp, JobLevel][] = [
  [words("whole company", "entire company", "company strategy", "board of directors", "company-wide", "direction of the company"), "CXO"],
  [words("entire function", "whole function", "complete function", "business unit", "p&l", "profit and loss", "region", "regional", "all teams"), "Leadership"],
  [words("manage a team", "manages a team", "lead a team", "leads a team", "manage the team", "lead the team", "team of \\d+", "direct reports", "reportees", "people management", "sub-function", "specialised area", "specialized area", "supervise"), "Managerial"],
  [words("under guidance", "under supervision", "no prior experience", "no work experience", "freshers?"), "Entry Level"],
];

const TO_BOARD = words("board", "chairman", "chairperson");
const TO_TOP = words("ceo", "managing director", "md", "founder", "chief executive");
const TO_LEAD = words("team lead", "team leader", "supervisor");

const rank = (level: JobLevel) => JOB_LEVELS.indexOf(level);

/** The duties and the title each give a level; the higher one stands. The reporting line decides only when neither does, and lifts a Leadership role that reports to the board to CXO. */
export function suggestLevel(title: string, duties: string, reportingTo: string): JobLevel | null {
  const found = DUTY_RULES.filter(([pattern]) => pattern.test(duties)).map(([, level]) => level);
  const byTitle = TITLE_RULES.find(([pattern]) => pattern.test(title))?.[1];
  if (byTitle) found.push(byTitle);
  const level = found.length ? found.reduce((high, next) => (rank(next) > rank(high) ? next : high)) : null;
  if (level === null) {
    if (TO_BOARD.test(reportingTo)) return "CXO";
    if (TO_TOP.test(reportingTo)) return "Leadership";
    if (TO_LEAD.test(reportingTo)) return "Junior";
    return null;
  }
  return level === "Leadership" && TO_BOARD.test(reportingTo) ? "CXO" : level;
}
