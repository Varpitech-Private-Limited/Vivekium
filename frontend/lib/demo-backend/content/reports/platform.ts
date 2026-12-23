import type { Dossier } from "../types";

export const JOHN: Dossier = {
  marks: { conceptual: "RPVWRWRRVR", cases: "SAASASAAAKAAAASAKASS" },
  grades: { overall: "P", job: "P", functional: "M", business: "P", outcomes: "M" },
  narrative:
    "John comes from backend work and it shows in a good way. When labels lost their batch numbers he put the earlier version back, stopped the release to the other plants and thought about who had to load the trucks at five. He wants people on shift to have tried the recovery steps before they need them. These are the instincts of a dependable platform engineer.\n\nWhat he lacks is the platform itself. Two of the three must-have skills, infrastructure as code and observability, are only partly there, and his cloud knowledge has gaps around access and network rules. He would need a colleague who knows these tools well in the first months. The hiring question is whether the team can give him that time.",
  strengths: ["Restores service first and informs the people affected", "Writes recovery steps that others can carry out", "Moves a risky change forward in stages"],
  gaps: ["Little practice with infrastructure as code", "Watches machines more than the people who use them"],
  focus: ["How he would learn the missing tools", "Who in the team can support him at first"],
  skills: {
    AWS: ["P", "Knows how to keep storage traffic private. When costs rose he would switch off every system without a named owner. Protection against leaked credentials was only partly understood.", "Lists AWS among his skills. No service is named."],
    "Infrastructure as code": ["P", "Trusted the old scripts and not the systems that were running, and expected the tool to stop when somebody had changed a rule by hand.", undefined],
    Observability: ["P", "Measures what people on the plant floor feel, which is right. For an alert that nobody acts on, he wanted to tell more people.", undefined],
    Python: ["H", "Saw at once that one silent host would stop the whole check.", "Main language in both of his roles since 2019."],
    "Incident response and on-call": ["H", "Gets people working again before he looks for the cause, and names a time for the next update.", "Wrote the runbook that his on-call team uses."],
    "Technical writing": ["H", "Has the people on shift go through the steps once, so that the text is proved before it is needed.", "Wrote a runbook for the payments ledger."],
    "Containers and clusters": ["P", "Looked at the version of the image where the memory limit was the likely cause.", undefined],
    "Deployment pipelines": ["H", "Tests on the plant's own setup, keeps a way back that has been tried, and moves one plant fully before the next.", undefined],
    "Clear writing": ["M", "Gives reasons and times. News for a plant's management came a little late.", "His runbook is used by others."],
  },
  job: {
    remarks:
      "The three must-have skills are the weak side of this result. John understands why a plant needs private traffic and narrow access, but not yet all the means to get there. With infrastructure as code he trusted old scripts over the systems in use, which on a plant floor could undo years of small repairs. In observability he starts from the right place, the person waiting for a response, and is less sure what to do with a noisy alert. The useful extras are far better. Python, incident work, pipelines and writing are all skills he could use from the first week.",
    aligned: ["Python for checks and tools", "Pipelines with a tested way back", "Recovery steps that others can follow"],
    partial: ["Access rules in AWS", "Alerts that ask for an action"],
    gaps: ["Bringing hand-made systems into code"],
    contradictions: ["The resume lists AWS as a skill, and the answers on access rules do not yet support it."],
    probes: [
      "Which AWS services have you set up yourself, and which had somebody prepared for you?",
      "A running server differs from its script. What do you do first, and why?",
      "Which alert would you remove from your present system?",
    ],
    groups: {
      must: ["P", "All three are partly in place. None is ready for work without support."],
      nice: ["H", "Python, incident work, writing and pipelines are strong. Containers need practice."],
      capabilities: ["M", "Writes so that others can act."],
    },
  },
  functional: {
    remarks:
      "John does the work of a platform engineer in the right order. He stops the spread, restores the older version and then asks which check would have found the fault. He told the plant's management in the morning, though the shift lead needed to know at once, and that is easy to correct. In a talk about missed dates he was private, precise and fair. He took an unpopular decision to his team with its reasons and asked what would make it work. His leadership is steadier than one would expect from his title.",
    aligned: ["Order of steps in an incident", "Fair and private talks about performance", "Carrying a decision he had argued against"],
    partial: ["Telling the shift before telling its managers"],
    gaps: [],
    probes: [
      "Whom do you call first when a plant stops at night?",
      "Tell me about a decision you did not agree with and had to explain to others.",
      "How would you win over a plant lead who fears a new pipeline?",
    ],
    groups: {
      depth: ["M", "Good questions about cause, held back by missing practice with the tools."],
      leadership: ["M", "Direct and respectful. Knowledge is shared through guides more than by pairing."],
      execution: ["M", "Puts service first and sets a sensible order between two teams."],
      stakeholders: ["M", "Explains decisions well. The first message in an incident went to the wrong person."],
    },
  },
  business: {
    remarks:
      "John has worked for software companies and a plant is new to him. He accepted the machine supplier's standard connection and would change its password often. The plant gets its warning of faults, and the supplier gets a way into the network. He would have bought a large monitoring product because the plants will grow, though four people cannot look after it. With the finance lead he explained how the test systems work, where she needed an amount and a date. None of these answers is careless. They show somebody who still looks at the plant from the outside.",
    aligned: ["Open to ideas that reduce stoppages"],
    partial: ["Explaining cost to a finance team"],
    gaps: ["Weighing the plant's wish for fewer stoppages against its safety", "Buying in proportion to a small team"],
    assumptions: ["No manufacturing work appears in the resume, so we took this to be his first plant."],
    probes: [
      "What does an hour of stoppage cost a plant, and who would you ask?",
      "How could the supplier get machine readings without a way into the network?",
      "Which tool did you decide not to buy, and why?",
    ],
    groups: {
      sector: ["P", "Gained the warning that the plant wanted and opened a way into its network."],
      model: ["M", "Willing to explain cost, and does so in technical terms."],
      stage: ["M", "Prepares for growth earlier than a team of four can carry."],
      agenda: ["P", "Would collect every reading first and decide on the goal later."],
    },
  },
  outcomes: {
    remarks:
      "For the results that this job names, John is further along than his tool knowledge suggests. He moves one plant completely before he touches the next, writes steps that a shift has tried and states in advance what a purchase should save. Three of the five results rest on just these habits. The two that depend on health checks and automation will need the skills he is still missing. His ledger work is a fair sign: he moved a nightly batch to a queue and wrote the runbook that the on-call team uses.",
    aligned: ["Full move of one plant as proof", "Recovery steps tried by the people on shift", "Expected value written down in advance"],
    partial: ["Finding a bad release before people do"],
    gaps: [],
    probes: [
      "What changed for the on-call team after you wrote the runbook?",
      "How would you prove that an update went well at a plant you cannot visit?",
      "Which plant would you move first, and what would tell you that it is done?",
    ],
    groups: {
      impact: ["M", "States what should improve. Would cut unowned systems first when costs rise."],
      delivery: ["M", "Moves in full stages that teach something for the next one."],
      scale: ["M", "Would let all plants share one environment, which saves money and spreads a fault."],
      sustain: ["M", "Leaves behind something that others can run."],
    },
    results: [
      ["H", "Would move one plant fully, learn from it and plan the others."],
      ["P", "Rolls back quickly by hand. The automatic check still has to be learned."],
      ["H", "Has the shift carry out the steps while he watches."],
      ["M", "Stops a release to the other plants at the first sign of trouble."],
      ["H", "His own runbook is used by people who did not write it."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "John is likely to accept and could join within a month.",
    rationale: "He is looking actively, lives in Bengaluru and has a notice of no more than thirty days. He expects 34 LPA against 29 LPA today. The company has not entered a pay range for this job, so this should be checked before the next conversation.",
    unknowns: ["Whether his expected pay fits the budget"],
    probes: ["What attracts you to a manufacturer after software companies?", "Which other offers are you weighing?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "John may stay if the first year brings him the skills he is missing.",
    rationale: "He stayed close to three years with his first employer and longer with the present one. This role is a change from backend to platform work. If it turns into support without learning, he has a strong backend profile to go back to.",
    unknowns: ["Why he wants to leave backend work", "Whether plant shifts would suit him"],
    probes: ["Why platform work, and why now?", "What would make you return to backend work?"],
  },
};

export const PRANAV: Dossier = {
  marks: { conceptual: "RRWRRRRRPR", cases: "SSSSSSSASASASASSAASS" },
  grades: { overall: "H", job: "M", functional: "H", business: "M", outcomes: "H" },
  narrative:
    "Pranav thinks about reliability from the depot backwards. When half of the depots could not sign in, he compared one that worked with one that did not, and told the depots at once to use paper sheets from eight. He replaced the quarrel about Friday releases with a rule that both sides can accept: a team that stays within its budget of failures may release, and a team that does not has to pause.\n\nHe is as good with causes as with people. The nights that wear out his colleagues are traced to a few alerts and removed there. A small gap in how private networks are reached is the only technical point we noted. The next round can be about ambition and scope.",
  strengths: ["Finds the cause by comparing what works with what does not", "Turns arguments about risk into a shared rule", "Cuts work at its source and does not spread it over more people"],
  gaps: ["Network access for functions in a private network", "Asks for growth budgets a little late"],
  focus: ["The size of incident he has led", "What he wants to build in the next two years"],
  skills: {
    AWS: ["M", "Plans for the loss of a data centre and for a known evening peak. For a function that could not reach its database he suspected the size of the database and not the missing route.", "Runs the AWS infrastructure of a platform since 2020."],
    Observability: ["H", "Uses a budget of failures to steer releases, watches the slowest requests and tests sign-in from outside the network.", "Runs observability for the same platform."],
    "Incident response": ["H", "Names one lead, works from evidence and gives people an instruction with a time.", "Runs incident response at Sequoia Sample Cloud."],
    "Clear writing": ["H", "His first message told the depots what to do and when they would hear again.", undefined],
    Ownership: ["H", "Gives a fix one owner and one date, also when two teams share the cause.", undefined],
  },
  job: {
    remarks:
      "Pranav brings all three must-have skills, and he brings them as one practice. He measures from the outside, leads an incident with a clear division of roles and changes the system afterwards. Observability is the strongest of the three. In AWS he knows how to spread a service over zones, how to protect a database from a mistaken delete and how to prepare for a peak that comes every evening. The one wrong turn concerned a function that could not reach a private database. A review after an incident was described well, though one part of it was left out.",
    aligned: ["Budgets of failure as a steering tool", "Checks from the user's side", "Clear roles in an incident"],
    partial: ["What belongs in a review after an incident"],
    gaps: ["Routes into a private network"],
    probes: [
      "A function times out when it calls a database. Which three things do you check, in which order?",
      "What did your last review after an incident change in the system?",
      "Which of your alerts wakes somebody up, and why is each one worth it?",
    ],
    groups: {
      must: ["M", "Observability and incident response are strong. AWS is good, with a gap in network access."],
      capabilities: ["H", "Clear instructions and one owner for each action."],
    },
  },
  functional: {
    remarks:
      "Pranav leads without needing the title. In the morning failure he named a person in charge, tested the most likely cause first and kept the depots working. On Friday releases he offered both sides a rule in place of a compromise. He asked to talk alone with an engineer who kept missing dates, and named what each delay had caused. For the engineer who holds all the knowledge he would have a guide written, where a second person doing the work teaches more. That is the only place where he stayed below his own standard.",
    aligned: ["Leading an incident", "Rules that both sides can accept", "Private and factual feedback"],
    partial: ["Passing on knowledge by shared work"],
    gaps: [],
    probes: [
      "Describe the longest incident you have led. What would you do differently?",
      "Who disagreed with your release rule, and how did you win them over?",
      "What can your colleagues do today that only you could do a year ago?",
    ],
    groups: {
      depth: ["H", "Sees that a service can be healthy while the way to it is broken."],
      leadership: ["H", "Replaces opinions with an agreed rule."],
      execution: ["H", "Quick, ordered and based on a comparison."],
      stakeholders: ["H", "Tells people what to do until the fault is solved."],
    },
  },
  business: {
    remarks:
      "Pranav shows the leadership team how many trucks left late because of a system, and not how many hours a service was up. That single choice says a lot about how he sees his work. He is a little less sure of the depots' day: he planned a change for midnight because systems are quiet then, although some depots load at that hour. Work that would spare his team many nights was moved to spare hours and not put to the company as an investment. He would profit from a few days in a depot early on.",
    aligned: ["Reports reliability in the customer's terms"],
    partial: ["Knowing the depots' working hours", "Asking for time before growth arrives"],
    gaps: [],
    probes: [
      "What does a late truck cost, and who pays for it?",
      "How would you argue for three weeks of repair work in front of the finance team?",
      "What would you want to see on your first day in a depot?",
    ],
    groups: {
      sector: ["M", "Would benefit from time in a depot before he plans changes."],
      model: ["H", "Measures what the customer pays for."],
      stage: ["M", "Sees the need to invest, and asks for it quietly."],
      agenda: ["M", "Accepts more goals than the time allows."],
    },
  },
  outcomes: {
    remarks:
      "Everything in this part points the same way. Pranav builds releases that undo themselves, sets up the first new depot as code and corrects it twice before the other eight, and reviews two bad weekends together to find what they share. He looks for the few causes behind most of the night calls. These are the results this job exists for. He would do planned upkeep in small pieces beside other work, which is workable and easy to lose when pressure rises. His resume describes the area he runs and gives no figures, so the next round should ask for them.",
    aligned: ["Releases that go back by themselves", "Repeatable setup for new depots", "Fewer night calls by removing causes"],
    partial: ["A fixed share of time for upkeep"],
    gaps: ["No figures in the resume"],
    probes: [
      "How many times was your team woken last month, and a year ago?",
      "How long does it take you to set up a new environment today?",
      "Which release went back by itself, and what did you learn from it?",
    ],
    groups: {
      impact: ["H", "Finds the few causes behind most of the noise."],
      delivery: ["H", "Makes a release easy to undo before he makes it frequent."],
      scale: ["H", "Writes the setup of one depot down as code and improves it with each use."],
      sustain: ["M", "Learns from incidents as a group. Upkeep is fitted in between."],
    },
    results: [
      ["H", "Would test sign-in from the places where depots use it."],
      ["H", "Builds a release that reaches a small share first and returns without a person."],
      ["H", "Removes or repairs the causes behind most of the calls."],
      ["H", "Sets up the first depot as code, times it and corrects it."],
      ["M", "Reviews incidents together and gives each fix an owner. One part of the review was missed."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Pranav may join, and his notice period needs attention.",
    rationale: "He lives in Bengaluru, so there is no move to plan. His notice runs up to sixty days. His pay expectation is still open, and a candidate at this level is likely to have other offers soon.",
    unknowns: ["Expected pay", "Whether his employer would try to keep him"],
    probes: ["What would your employer have to change for you to stay?", "How firm is your notice period?"],
  },
  stay: {
    likelihood: "High",
    statement: "Pranav is likely to stay while there is something to build.",
    rationale: "He has worked for one employer since 2020. Ten new depots and an on-call rota in need of repair give him visible work for two years. The risk comes afterwards, if the role settles into upkeep alone.",
    unknowns: ["Whether he would like to lead a team"],
    probes: ["What would you want to have built here in two years?", "How do you feel about being on call in the long run?"],
  },
};
