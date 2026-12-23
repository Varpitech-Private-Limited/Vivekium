import type { Dossier } from "../types";

export const NISHA: Dossier = {
  marks: { conceptual: "RRRRRRPRWRRRRPR", cases: "SSSSSSAASASASSA" },
  grades: { overall: "H", job: "M", functional: "H", business: "M", outcomes: "H" },
  narrative:
    "Nisha gives a team the two things it wants from testing: a clear opinion before a release and an answer it can trust. She found a wrong refund two hours before the release, worked out whom it touched and offered to go out with those refunds held back. A product owner can decide on that. When the tests had lost their meaning she took the unreliable ones out the same day.\n\nShe works on a payments app today and knows how to test the calculation beneath a page. Two smaller points remain. She was unsure how a system should answer a request for another customer's order, and with a new provider she would begin later than she could. This is one of the clearest results for this role.",
  strengths: ["Offers a way to release and not only a reason to stop", "Restores trust in a test suite", "Measures whether her work made a difference"],
  gaps: ["Answers that reveal another customer's data", "Joins a project later than she could"],
  focus: ["Early work with developers", "Her wish to stay in testing or move on"],
  skills: {
    "Test automation": ["H", "Chooses what to automate by what a miss would cost, and turns a customer's fault into a test.", "Owns the test automation of a payments app since 2021."],
    "API testing": ["M", "Tests the calculation with a table of orders. She would answer a request for another customer's order with a warning, which shows that it exists.", "Owns the API testing of the same app."],
    Playwright: ["H", "Finds elements by role and name, reuses a session and handles a payment page inside a frame.", "Names Playwright as her main tool."],
    "Clear writing": ["M", "States effect and alternatives in a few words.", undefined],
    Ownership: ["H", "Told both teams at once about a wrong figure and then closed the gap that let it through.", undefined],
  },
  job: {
    remarks:
      "Nisha has all three must-have skills, and test automation and Playwright are strong. Her tests look for what a person sees, set up their own data and wait for a thing and not for a time. In API testing she covers the calculation where most people check only the page. The answer to a request for somebody else's order was the one real mistake. In a payments setting it matters, since a helpful warning can tell a stranger that an order exists. She will understand this once it has been explained, and it should be explained before she writes such a test here.",
    aligned: ["Tests that survive a change in the code", "Checking a calculation with a table of cases"],
    partial: ["What to collect when a test fails on the server"],
    gaps: ["Protecting other customers' data in an answer"],
    probes: [
      "What should a system say when I ask for an order that is not mine?",
      "Which test of yours has found the most faults?",
      "What did you decide not to automate, and why?",
    ],
    groups: {
      must: ["M", "Test automation and Playwright are strong, API testing has one gap."],
      capabilities: ["H", "Takes responsibility and says so in plain words."],
    },
  },
  functional: {
    remarks:
      "Nisha handles the difficult part of testing, which is other people. A product owner told her that testing slows the team down. She proposed to go through the last ten faults together and agree which checks would have caught them sooner, so that a complaint became a shared list. Before the release she gave the effect in numbers of customers and a way forward. For the new payment provider she would prepare a plan and begin when the first version is ready. Writing the cases with the developers in the first week would have shaped the work. That is the step from very good tester to partner.",
    aligned: ["A release opinion that helps to decide", "Calm answer to criticism"],
    partial: ["Starting before there is something to test"],
    gaps: [],
    probes: [
      "When did you last advise against a release, and what happened?",
      "How early do developers show you their work today?",
      "Tell me about a product owner who did not agree with you.",
    ],
    groups: {
      depth: ["H", "Goes beneath the page to the rule that produced the amount."],
      leadership: ["M", "Prepares well and could step in earlier."],
      execution: ["H", "Quick, clear and with a way out."],
      stakeholders: ["H", "Turns a complaint into a list of real cases."],
    },
  },
  business: {
    remarks:
      "Nisha knows what a small error means when it repeats. Among several currency faults she picked rounding, because it adds up over a month and the books no longer agree. For the new provider she put a wrong card number first. The worse case is a payment the bank has taken while our side gave up waiting. For two more countries she would write a full test plan, thorough and slow, where three things decide whether a launch can happen. She understands money well. She can still learn to choose the few things that a plan depends on.",
    aligned: ["Sees how a small fault grows in the accounts"],
    partial: ["Ordering tests by the harm they prevent", "Fitting quality work to a launch date"],
    gaps: [],
    probes: [
      "What is the worst thing that can happen to a customer in a payment?",
      "Which three checks would you want before we open in a new country?",
      "How does your present app earn its money?",
    ],
    groups: {
      sector: ["M", "Knows payments. The case with the greatest harm did not come first."],
      model: ["H", "Follows a rounding fault from one order to the monthly books."],
      stage: ["M", "Would choose a tool before asking which gap costs most."],
      agenda: ["M", "Plans in full where a few checks decide."],
    },
  },
  outcomes: {
    remarks:
      "Nisha leaves things better than she finds them and can show it. After a month she would report the waiting time, the false alarms and the faults that reached customers, before and after. She shortens a run by measuring it first and moving checks to where they are quick. One set of cases would serve both providers, so that a third costs little. When she found a wrong figure of her own she told both teams before their meeting and added a check. These choices describe a person who can be given a goal and left to reach it.",
    aligned: ["Reports results that a team can feel", "One set of tests for several providers", "Prevents the repeat of a mistake"],
    partial: [],
    gaps: ["No figures from her present work in the resume"],
    probes: [
      "How long did your test run take when you started, and how long today?",
      "Which fault reached a customer last year, and what changed afterwards?",
      "How would you organise tests for a third provider?",
    ],
    groups: {
      impact: ["H", "Measures what developers and customers notice."],
      delivery: ["H", "Finds the slow tests before asking for faster machines."],
      scale: ["H", "Writes the cases once and runs them against each provider."],
      sustain: ["H", "Makes a red result mean something again."],
    },
    results: [
      ["H", "Would measure, move and split the run until people wait for it again."],
      ["H", "Takes unreliable tests out at once and brings them back repaired."],
      ["M", "Covers payments well. The case of a lost answer from the bank needs a higher place."],
      ["H", "Gives the effect and an alternative before a release."],
      ["M", "Repeats a customer's fault as a test. Early work with developers is the next step."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Nisha is likely to join.",
    rationale: "She is looking actively and her notice is no more than thirty days. She lives in Pune, so place and working arrangement have to be agreed. Her expected pay is open, and a result like this one will bring other offers.",
    unknowns: ["Expected pay", "Willingness to move or travel"],
    probes: ["Which working arrangement suits you?", "What other roles are you looking at?"],
  },
  stay: {
    likelihood: "High",
    statement: "Nisha is likely to stay if she can shape how the team works.",
    rationale: "She has been with her present employer since 2021 and owns her area there. She would be under-used in a role that only checks finished work. Early influence on new projects is what will hold her.",
    unknowns: ["Whether she wants to lead testing later on"],
    probes: ["What would you change first in a team like ours?", "Where do you see testing in your career?"],
  },
};

export const REKHA: Dossier = {
  marks: { conceptual: "RRRPRRWRRRRRRWR", cases: "AAASAAASAKAAKKS" },
  grades: { overall: "M", job: "M", functional: "M", business: "M", outcomes: "P" },
  narrative:
    "Rekha knows accounts from daily practice. She compares bill, order and goods received without being asked, records a cost in the month it belongs to and claims only the tax credit that the portal supports. Both of her former and present employers have confirmed her record.\n\nShe is careful with figures and a little trusting with people. An email with new bank details was answered by email, which is where a fraud would be waiting. She corrects an error well and seldom asks what let it through. For an entry level post in a team with a clear rule book this is a good match, and the rule about bank details should be the first one she learns.",
  strengths: ["Sound knowledge of payables, reconciliation and GST", "Searches for a difference in a clever order", "A confirmed work record"],
  gaps: ["Checks a changed bank account through the same email", "Corrects errors without removing their cause"],
  focus: ["Payment safety", "One routine she has improved"],
  skills: {
    "Accounts payable": ["M", "Matches bill, order and goods, and holds a bill that arrives twice. She did not name every step that needs a second person.", "Handles accounts payable at Elm Example Traders since 2021."],
    Reconciliation: ["H", "Looks at half of a difference and at swapped digits before the slow search begins.", "Prepares bank reconciliations in her present job."],
    GST: ["M", "Sure about tax between states and about credit notes. She compared the purchase register with the bank and not with the portal.", "Handles GST filings in her present job."],
    "Clear writing": ["M", "Polite and correct. A call would sometimes move things faster.", undefined],
    Ownership: ["M", "Stays with a difference until it is found, also in the evening.", "Supported the monthly close at Fig Sample Distributors."],
  },
  job: {
    remarks:
      "Rekha can do this job from the first month. Reconciliation is her best skill: she halves a difference to look for an entry on the wrong side and knows what a multiple of nine suggests. In payables she matches the three papers that belong together and stops a double bill. In GST she knows which tax applies between two states and what a credit note does. She compared the purchase register with the bank statement, where the portal shows what suppliers have reported. That is a gap in one step and not in her understanding of the tax.",
    aligned: ["A clear order when searching for a difference", "Matching bill, order and goods", "Tax between states"],
    partial: ["Which payments need a second person"],
    gaps: ["Comparing purchases with the statement on the portal"],
    probes: [
      "Which record do you open first before you claim credit, and why?",
      "Tell me about the most stubborn difference you have found.",
      "Who has to approve what in your present company?",
    ],
    groups: {
      must: ["M", "All three skills are in daily use. Reconciliation is the strongest."],
      capabilities: ["M", "Patient, correct and polite."],
    },
  },
  functional: {
    remarks:
      "Rekha works carefully and stays calm. She told a caller who threatened to stop deliveries that the matter was with the controller, which is polite and safe, though it left the caller without a next step. With a payment of nine lakh and a new account number she replied to the email and asked for confirmation. Whoever sent it would have confirmed. She reminded all suppliers about missing bills in the same way, although one of them caused most of the problem. Clear rules and the habit of picking up the phone would help her in all three cases.",
    aligned: ["Searches in a sensible order", "Remains polite under pressure"],
    partial: ["Moving other people to act before a deadline"],
    gaps: ["Checking a change of bank details on a known number"],
    probes: [
      "A supplier you know well sends you new bank details. What do you do, step by step?",
      "How do you get a bill from somebody who is always late?",
      "What do you say to a caller who is angry about a payment?",
    ],
    groups: {
      depth: ["H", "Removes the common causes before the slow search."],
      leadership: ["M", "Reminds everybody in the same way."],
      execution: ["M", "Holds the payment, and asks the wrong address for confirmation."],
      stakeholders: ["M", "Polite, and good at handling two instructions that do not agree."],
    },
  },
  business: {
    remarks:
      "Rekha knows what the rules allow and stays within them. On the last day before the return she claimed only what the portal showed and listed the rest for the next month. She saw that a supplier who files late costs the company money, and suggested changing the supplier. Holding back the tax part of the payment would be easier and just as effective. For the many new bills she would pay small ones without a check, which saves time and opens a door. Her judgement is good where a rule exists and still growing where she has to weigh one thing against another.",
    aligned: ["Claims only what can be supported"],
    partial: ["Finding a mild answer to a late supplier", "Speed and control at the same time"],
    gaps: [],
    probes: [
      "What does it cost a company when tax credit arrives a month late?",
      "Which check would you never give up, however busy you are?",
      "What would make the monthly close faster in your present job?",
    ],
    groups: {
      sector: ["H", "Stays within the tax rules when time is short."],
      model: ["M", "Sees the cost of a late supplier, and reaches for a large remedy."],
      stage: ["M", "Would let small bills through without a check."],
      agenda: ["M", "Hopes for a new system where a daily habit would do more."],
    },
  },
  outcomes: {
    remarks:
      "The daily work will be right, and improvement will need encouragement. Rekha found the receipt that had been entered twice, corrected it and finished the close. Whether the same thing happened in earlier months was not asked. She warned colleagues to be careful with emails where one short rule would protect everybody. With many more bills to come she would ask for a third person before looking at where bills wait. This is normal for somebody who has assisted others so far. A controller who asks what will stop the error next time would bring out more in her.",
    aligned: ["Finishes the close with correct figures"],
    partial: ["Staying on schedule when a difference will not close"],
    gaps: ["Looking for earlier cases of the same error", "Turning a warning into a rule", "Finding out where bills wait"],
    probes: [
      "Which error have you seen more than once, and what did you do about it?",
      "Where do bills wait longest in your present company?",
      "How early do you tell your controller that something will be late?",
    ],
    groups: {
      impact: ["P", "Corrects the case in hand, and asked her manager whether others needed to know of a wrong figure."],
      delivery: ["M", "Stays late to finish, and could ask sooner."],
      scale: ["P", "Asks for more people before she looks at the process."],
      sustain: ["P", "Warns colleagues and relies on their care."],
    },
    results: [
      ["M", "Matches papers reliably. Payments with changed bank details need a rule."],
      ["H", "Has done this for years and knows the common causes."],
      ["M", "Claims correctly, and has to use the portal as her source."],
      ["M", "Her part of the close is complete, sometimes late in the evening."],
      ["P", "Keeps to a process and has not yet improved one."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Rekha is likely to join at once.",
    rationale: "She lives in Bengaluru and can start immediately. Her employers have confirmed her record, so nothing on the company's side stands in the way. Expected pay should be agreed.",
    unknowns: ["Expected pay"],
    probes: ["How is it that you can start immediately?", "What are you hoping for in this change?"],
  },
  stay: {
    likelihood: "High",
    statement: "Rekha is likely to stay.",
    rationale: "She has stayed two years and then more than four with her employers and has grown from trainee to assistant. The job continues this path in the same city. A clear next step after two years would secure it.",
    unknowns: ["Whether she plans further studies"],
    probes: ["Which part of finance would you like to learn next?", "What made your present job a good one?"],
  },
};

export const TANYA_TALENT: Dossier = {
  marks: { conceptual: "WRWPWWRPWWRWPRR", cases: "KKAKKAKKAKAAKKA" },
  grades: { overall: "P", job: "N", functional: "P", business: "P", outcomes: "P" },
  narrative:
    "Tanya works in planning and wants to move into hiring. She has a feeling for people: her messages to candidates and managers are honest and useful, and she knows which questions must never be asked in an interview.\n\nThe craft itself is new to her. She searched for the exact title of a job, saw equal questions as a way to save time and left the decision between two interviewers to the more senior one. Her resume holds no hiring work, and the answers confirm it. We suggest a hold for this role. Her result for the planning post was better, and the two should be looked at together before anybody calls her.",
  strengths: ["Honest and clear messages", "Knows what may not be asked", "Sees what a leader has time for"],
  gaps: ["No experience in finding or interviewing candidates", "Leaves difficult decisions to others"],
  focus: ["Whether planning or hiring is the work she wants"],
  skills: {
    Sourcing: ["N", "Writes a good first message. She would place an advert on more sites and search by the exact title.", undefined],
    Interviewing: ["N", "Asks for real examples, and did not see why equal questions and early notes make interviews fair.", undefined],
    "Stakeholder updates": ["M", "Tells a manager who is where and what is stuck, and gives a candidate a clear no.", "Prepares weekly packs for a planning team."],
    "Clear writing": ["M", "Short, friendly and true.", undefined],
    Ownership: ["P", "Asks others to push a manager who cannot decide.", undefined],
  },
  job: {
    remarks:
      "Two of the three must-have skills are missing. In sourcing Tanya relied on more adverts and on the exact title of a job, which finds the people everybody finds. She did not see that a long list of demands may keep good candidates away. In interviewing she asked for real examples, which is right, and would write her notes at the end of the week, when memory has already mixed the candidates up. Updates to managers are her natural strength. That is not enough for a post in which she would have to run searches alone from the first month.",
    aligned: ["Updates that a manager can use", "Knows the limits of fair questions"],
    partial: ["Asking for past behaviour"],
    gaps: ["Finding candidates beyond the obvious search", "Running a fair interview"],
    contradictions: ["The resume describes planning work only, and the job asks for hiring experience."],
    probes: [
      "Have you ever helped to hire somebody? What did you do?",
      "How would you look for a planner without using the word planner?",
      "Why do you want to move from planning to hiring?",
    ],
    groups: {
      must: ["N", "Updates to stakeholders are good. Sourcing and interviewing have not been learned."],
      capabilities: ["P", "Writes well, and hands over the harder conversations."],
    },
  },
  functional: {
    remarks:
      "Tanya sees what is wrong and turns to somebody else to put it right. The manager who had refused eleven people would be pushed by the head of planning. The two interviewers who disagreed would be settled by the more senior one. The candidate with a deadline would be asked for more time. What two planners had told her in confidence she kept to herself. That was loyal, and it left the manager unaware that his team was close to breaking. A talent partner has to say such things aloud and in a good way. She has the tact for it and not yet the practice.",
    aligned: ["Keeps a confidence"],
    partial: ["Widening a search"],
    gaps: ["Helping a manager to decide", "Bringing interviewers back to what was said"],
    probes: [
      "How would you tell a manager that his own demands are the problem?",
      "Two interviewers disagree. What do you ask them?",
      "When did you raise something that nobody wanted to hear?",
    ],
    groups: {
      depth: ["P", "Looks for the same title at other companies."],
      leadership: ["P", "Lets seniority settle a disagreement."],
      execution: ["P", "Asks a leader to step in where a talk would help."],
      stakeholders: ["M", "Discreet, and careful when two requests do not agree."],
    },
  },
  business: {
    remarks:
      "Tanya's planning background gives her an understanding of why hiring matters, and she uses only part of it. For the drivers she would have described the company in more detail, although the last ones left because of the hours. She works with depots today and could have known this. When finance asked why hiring should start early she answered that good people are hard to find. A planner could have shown what an empty place costs in overtime and late trucks. If she joins hiring one day, this link between the two fields will be her advantage.",
    aligned: ["Knows the teams that need people"],
    partial: ["Explaining the cost of an empty place", "Choosing what a leader should hear"],
    gaps: ["Speaking openly about working hours"],
    probes: [
      "What does an unfilled place cost a planning team in a week?",
      "Why do drivers leave in the first month?",
      "What would you tell the head of HR in ten minutes?",
    ],
    groups: {
      sector: ["P", "Describes the company where the hours are what counts."],
      model: ["M", "Gives a true reason without its cost."],
      stage: ["P", "Asks managers what worries them, and leaves past searches unused."],
      agenda: ["M", "Comments on every role where three would decide."],
    },
  },
  outcomes: {
    remarks:
      "There are no hiring results yet, and the choices do not suggest quick ones. Twelve drivers would be left to an agency. Success would mean that all twelve places are filled, although three people left within a month last year. Interviewers would be asked for longer notes and not for a topic each. She also took a wrong figure to her manager before telling the teams that relied on it. As a first step into hiring, a post as coordinator beside an experienced partner would let her learn all of this in a year. This role expects it at the start.",
    aligned: [],
    partial: ["Looking back at whether a search worked"],
    gaps: ["Hiring many people well", "Judging a hire by whether the person stays", "Improving how a team interviews"],
    probes: [
      "How would you know after three months that a hire was a good one?",
      "What would you do yourself, and what would you give to an agency?",
      "Would you consider starting as a coordinator?",
    ],
    groups: {
      impact: ["P", "Counts filled places and not people who stay."],
      delivery: ["P", "Asks the candidate for time where a short call would do."],
      scale: ["P", "Hands the whole task to an agency."],
      sustain: ["P", "Asks for longer notes from the same interviews."],
    },
    results: [
      ["N", "Would search where everybody searches."],
      ["P", "Knows what may not be asked. Fair comparison has to be learned."],
      ["M", "Keeps managers informed in a useful way."],
      ["P", "Did not think of early leavers when judging a search."],
      ["M", "Tells people clearly and kindly that they were not chosen."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Tanya could join quickly.",
    rationale: "Her notice is no more than thirty days and she is looking actively. She has also applied for a planning role in this company. We do not know which of the two she would take.",
    unknowns: ["Which role she prefers", "Whether she would work outside Chennai"],
    probes: ["If both roles were offered, which would you choose?", "What do you expect a talent partner to do all day?"],
  },
  stay: {
    likelihood: "Low",
    statement: "Tanya is unlikely to stay in this role as it is written.",
    rationale: "The post would ask for skills she has not used before, without an experienced partner beside her. Her other application points to the field she knows. People who are thrown into a new profession alone often return to the old one.",
    unknowns: ["How long she has thought about this change"],
    probes: ["What have you done so far to learn about hiring?", "What would you miss about planning?"],
  },
};
