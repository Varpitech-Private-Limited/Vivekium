// Whether a job is IT, by the server's rule (backend/app/services/
// stem_classification.py, is_it_role): its title decides, and a title that
// does not is read with the department and the skills. A test holds the lists
// and the patterns to the server's.

export const WORDS = {
  TITLE_NOISE: "senior sr junior jr lead principal staff chief head deputy associate assistant trainee intern graduate apprentice entry level mid i ii iii iv of the and for in to a an at vp svp evp avp president vice full part time contract freelance remote onsite global regional national corporate group team 1 2 3 4 i.".split(" "),
  STEM_PHRASES: "business intelligence, machine learning, deep learning, artificial intelligence, computer vision, natural language, data science, data engineering, data platform, site reliability, control systems, power systems, signal processing, information security, information technology, quality assurance, test automation, full stack, front end, back end, web3, supply chain analytics, operations research, research and development, product security, cloud infrastructure, computer science".split(", "),
  OTHER_PHRASES: "business development, human resources, talent acquisition, people operations, public relations, customer success, customer support, customer service, client servicing, account management, inside sales, field sales, pre sales, presales, post sales, corporate communications, media relations, investor relations, content marketing, brand marketing, digital marketing, growth marketing, social media, learning and development, office administration, front office, back office, general administration, facility management, real estate, event management, community management".split(", "),
  OTHER_DOMAINS: "sales selling revenue business commercial account accounts client clients customer partnership partnerships channel distribution retail merchandising category procurement purchasing sourcing vendor hr human people talent recruitment recruiting staffing payroll compensation benefits workforce finance financial accounting audit auditing tax taxation treasury credit collections billing invoicing marketing brand branding advertising communications communication pr publicity copywriting editorial content creative campaign legal compliance governance regulatory paralegal contracts secretarial admin administration administrative office clerical reception facilities housekeeping hospitality travel logistics warehouse dispatch fleet transport training learning onboarding culture engagement strategy consulting advisory transformation change insurance underwriting claims mortgage wealth banking property leasing estate tourism catering fashion sports entertainment publishing translation counselling counseling welfare social csr fundraising membership".split(" "),
  STEM_HEADS: "engineer engineers engineering developer developers programmer programmers coder scientist scientists technologist mathematician statistician actuary cryptographer biologist chemist physicist geologist biochemist microbiologist pharmacologist epidemiologist toxicologist radiologist astronomer meteorologist ecologist zoologist botanist virologist immunologist neuroscientist agronomist metallurgist seismologist draughtsman draftsman machinist electrician welder surveyor pathologist sysadmin devops".split(" "),
  OTHER_HEADS: "recruiter recruiters accountant accountants bookkeeper salesperson salesman saleswoman marketer merchandiser buyer broker agent agents realtor underwriter lawyer attorney solicitor paralegal notary receptionist secretary clerk typist steward copywriter editor journalist publicist storyteller counsellor counselor trainer facilitator coach cashier teller bursar registrar librarian chef waiter concierge housekeeper driver courier generalist partner evangelist ambassador representative rep closer hunter farmer".split(" "),
  QUALIFIED_HEADS: "analyst analysts manager managers director directors officer officers executive executives specialist specialists consultant consultants coordinator lead leader architect architects administrator administrators technician technicians researcher associate advisor adviser supervisor planner strategist owner expert professional staff operator operative assistant intern trainee apprentice designer writer auditor inspector controller principal head chief vp president".split(" "),
  COMPUTING_HEADS: "developer developers programmer programmers coder sysadmin devops".split(" "),
  BUILDER_HEADS: "engineer engineers engineering scientist scientists architect architects technologist".split(" "),
  COMPUTING_DOMAINS: "software firmware embedded backend frontend fullstack web mobile android ios api microservices blockchain devops sre cloud platform infrastructure database data ai ml nlp algorithms computational computing computer cryptography bioinformatics machine_learning deep_learning artificial_intelligence computer_vision natural_language data_science data_engineering data_platform site_reliability full_stack front_end back_end test_automation computer_science cloud_infrastructure web3".split(" "),
  SCIENTIFIC_ENDINGS: "ologist ometrician ographer".split(" "),
  IT_SIGNALS: "python, java, javascript, typescript, c++, c#, golang, rust, kotlin, swift, scala, php, ruby on rails, sql, nosql, react, angular, vue, django, flask, spring boot, node.js, nodejs, tensorflow, pytorch, keras, algorithms, data structures, system design, api development, microservices, cloud architecture, devops, ci/cd, containerisation, containerization, kubernetes, docker, aws, gcp, azure, linux, unix, terraform, ansible, software development, software engineering, machine learning, deep learning, neural networks, natural language processing, computer vision, reinforcement learning, data engineering, data pipeline, etl, data warehouse, spark, hadoop, kafka, airflow".split(", "),
};

export const PATTERNS = {
  usuallyIt:
    /\b(?:(?:qa|quality[\s-]+assurance|test|testing|support|network|networking|systems?|security|cyber[\s-]?security)[\s-]+(?:\w+[\s-]+)?(?:engineer|analyst|administrator|admin)|tester|developer)\b/i,
  otherField:
    /\b(?:mechanical|civil|electrical|electronics?|chemical|structural|metallurg\w+|mining|petroleum|automotive|aerospace|biomedical|textiles?|garments?|food|pharma\w*|clinical|laboratory|manufacturing|production(?![\s-]+support)|plant|construction|curriculum|hvac|cnc|gmp|hplc|welding|machining|six[\s-]+sigma|iso[\s-]+\d+|autocad|solidworks|catia|ansys|plc|scada|hmi)\b/i,
  itField:
    /\b(?:information[\s-]+technology|software|technology|programming|coding|cloud|databases?|networking|cyber[\s-]?security|html5?|css3?|git|selenium|cypress|playwright|postman|rest[\s-]+apis?|(?:manual|api|regression|functional|automation|software)[\s-]+testing|test[\s-]+automation|data[\s-]+(?:analysis|analytics))\b/i,
};
const IT_TITLE = new RegExp(
  `\\b(?:sdet|devops|programmer|(?:${WORDS.COMPUTING_DOMAINS.map((name) => name.replaceAll("_", "[\\s-]+")).join("|")}|it)[\\s-]+(?:support[\\s-]+)?(?:engineer|developer|analyst|scientist|administrator|admin|architect|tester|technician))\\b`,
  "i"
);

/** A whole word or phrase. "c++" keeps its signs, and a space stands for any gap or hyphen. */
const phrase = (text: string) =>
  new RegExp(`(?<![A-Za-z0-9])${text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/ /g, "[\\s\\-]+")}${/[a-z0-9]$/i.test(text) ? "(?![A-Za-z0-9+#])" : "(?![+#])"}`, "i");
const SIGNALS = WORDS.IT_SIGNALS.map(phrase);

/** What a title says of the work: whether it is of a field outside technology, and whether it builds software. */
function occupation(title: string): { other: boolean; computing: boolean } {
  let left = title.trim().toLowerCase();
  if (WORDS.OTHER_PHRASES.some((name) => phrase(name).test(left))) return { other: true, computing: false };
  const domains: string[] = [];
  for (const name of WORDS.STEM_PHRASES) {
    const pattern = new RegExp(phrase(name), "gi");
    if (left.search(pattern) < 0) continue;
    domains.push(name.replaceAll(" ", "_"));
    left = left.replace(pattern, " ");
  }
  const tokens = left.split(/[^a-z0-9+#.]+/).filter((token) => token && !WORDS.TITLE_NOISE.includes(token));
  if (tokens.some((token) => WORDS.OTHER_DOMAINS.includes(token))) return { other: true, computing: false };
  const scientific = (token: string) => token !== "technologist" && WORDS.SCIENTIFIC_ENDINGS.some((ending) => token.endsWith(ending));
  const isHead = (token: string) => [WORDS.STEM_HEADS, WORDS.OTHER_HEADS, WORDS.QUALIFIED_HEADS].some((heads) => heads.includes(token)) || scientific(token);
  const head = [...tokens].reverse().find(isHead) ?? "";
  const builds = !head || WORDS.BUILDER_HEADS.includes(head) || WORDS.COMPUTING_HEADS.includes(head);
  const fields = [...tokens.filter((token) => token !== head), ...domains];
  return { other: WORDS.OTHER_HEADS.includes(head), computing: builds && fields.some((field) => WORDS.COMPUTING_DOMAINS.includes(field)) };
}

export function isItRole(title: string, department: string | null, skills: string[]): boolean {
  const { other: outside, computing } = occupation(title);
  if (IT_TITLE.test(title) || computing) return true;
  if (PATTERNS.otherField.test(title)) return false;
  const evidence = [department ?? "", ...skills].filter(Boolean);
  const other = evidence.filter((text) => PATTERNS.otherField.test(text)).length;
  // "IT" only in capitals: in a skill, "it" is a pronoun.
  const it = evidence.filter((text) => /\bIT\b/.test(text) || PATTERNS.itField.test(text) || SIGNALS.some((signal) => signal.test(text))).length;
  if (PATTERNS.usuallyIt.test(title)) return it >= other + (outside ? 2 : 0);
  // A title that says nothing needs the job to say it more than once.
  return !outside && it >= 2 && it > other;
}
