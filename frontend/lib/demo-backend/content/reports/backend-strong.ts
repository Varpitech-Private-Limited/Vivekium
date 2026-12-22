import type { Dossier } from "../types";

export const JANE: Dossier = {
  marks: { conceptual: "RRRRRPRRRR", cases: "SSSSSAAASAKKAAAAAASA" },
  grades: { overall: "M", job: "H", functional: "M", business: "P", outcomes: "M" },
  narrative:
    "Jane is a careful backend engineer who thinks about what happens when a system fails half way. Faced with a settlement run that had stopped, she first established which payments had reached the bank and only then decided how to go on. Her design choices follow the same habit: every payment carries its own state, and a repeated message does no harm.\n\nThe picture is less settled away from the code. She treated a new transport rule and a very large customer as technical tasks, and did not first ask what the rule or the contract required. With a missed deadline on her team she spoke to everybody instead of to the person concerned. Both can be learned in this role, and both deserve time in the next conversation.",
  strengths: [
    "Makes payment processing safe to repeat, and explains why that matters more than speed",
    "Reads how the database runs a slow query before she changes anything",
    "Releases in small steps and compares old and new results before customers depend on them",
  ],
  gaps: ["Rarely asks what the business promised before she designs", "Has not yet shown how she handles one person's missed commitments directly"],
  focus: ["A real example of a requirement she challenged with a commercial team", "How she has given difficult feedback to a colleague"],
  skills: {
    Python: ["H", "Understands how Python shares a default value between calls, processes large files without loading them whole, and chose to compare the old and new pricing service before moving any caller.", "Lists Python as a main language in backend roles since 2020."],
    PostgreSQL: ["H", "Picked the index that serves both the filter and the sort, and started from the slow query's plan instead of adding indexes by guesswork. She missed one safe step when changing a large live table.", "Lists databases among her main skills, without naming the size of the systems."],
    "System design": ["H", "Gives each payment its own record and state, so that a stopped run can be repeated safely. Her plan for the next year of growth was sound but named no limit.", undefined],
    "Event queues": ["H", "Knows that a message can arrive twice, keeps the messages of one order together, and fixed the cause of a double message in the handler itself.", undefined],
    Ownership: ["M", "Follows a failure through to a lasting fix and a test. She takes less initiative when the problem is a person and not a system.", undefined],
    "Clear writing": ["M", "Chose written agreements over meetings in most situations, though she invited the other teams to a review where they had asked for a contract.", undefined],
  },
  job: {
    remarks:
      "The job asks for Python, PostgreSQL and system design, and Jane showed all three in depth. What stands out is that she connects them: the state she keeps for each payment, the index that serves the nightly query and the handler that ignores a repeated message belong to one way of thinking about reliable money movement. The one technical slip was a missing step in changing a large live table, which a reviewer would catch. Event queues, a useful extra here, are already a strength of hers.",
    aligned: ["Safe repetition of payment work", "Reading query plans before changing indexes", "Handling messages that arrive twice"],
    partial: ["Changing a large table while people are using it"],
    gaps: [],
    probes: [
      "Which large table have you changed on a live system, and in what order did you make the change?",
      "Describe a payment or order process you made safe to repeat. How did you prove it?",
      "When did you decide against adding an index, and what did you do in its place?",
    ],
    groups: {
      must: ["H", "All three must-have skills were shown in applied decisions as well as in knowledge."],
      nice: ["H", "Event queues are understood in practice, including what happens when a worker stops half way."],
      capabilities: ["M", "Ownership and clear writing are both present, more so in technical work than in work with people."],
    },
  },
  functional: {
    remarks:
      "Jane works at the depth this role needs. In an incident she sets facts before action, and in design she looks for the version that still holds when something goes wrong. Leading others is at an earlier stage. She settled a stalled design review by asking which option most people preferred, and she answered one engineer's missed dates with a reminder to the whole team. Neither choice does damage, but an engineering manager will want to see her decide against stated needs and speak to the person concerned.",
    aligned: ["Calm first steps in an incident", "Design that survives partial failure"],
    partial: ["Closing a technical disagreement with a reasoned decision"],
    gaps: ["Addressing one person's performance directly"],
    probes: [
      "Tell me about a design argument that you ended. What did you decide, and how did the others take it?",
      "When did somebody on your team miss a commitment you relied on? What did you say to them?",
      "Who else on your present team could run your service this week?",
    ],
    groups: {
      depth: ["H", "Goes to the cause and designs for the repeat, not only for the good day."],
      leadership: ["M", "Shares knowledge well. Settling arguments and speaking about performance are less sure."],
      execution: ["M", "Acts in a sensible order under pressure, and informs people a little late."],
      stakeholders: ["M", "Carried an unpopular decision to her team fairly and gave the reasons."],
    },
  },
  business: {
    remarks:
      "This is the thinnest part of Jane's result. When a new rule on goods in transit arrived she wanted to store everything for five years, where a short talk with the compliance lead would have shown how little was missing. With a customer about to double the volume, she asked whether the contract could start later and not what had been promised about each order. Her engineering answers to growth were sound. She has not yet made a habit of asking what a change is worth or what the contract says.",
    aligned: ["Accepts a burst of work without losing any of it"],
    partial: ["Linking a quarter's plan to what the company wants this year"],
    gaps: ["Asking what a rule or a contract requires before building"],
    probes: [
      "What did your last service earn or save for the company, and how do you know?",
      "Describe a requirement that turned out to be smaller than it sounded. Who told you?",
      "What would you ask the commercial team before a customer of this size goes live?",
    ],
    assumptions: ["Her employers' customers and contracts are not described in the resume, so experience there may be larger than it appears."],
    groups: {
      sector: ["P", "Treated a transport rule as a storage task and did not check what the rule asks for."],
      model: ["P", "Asked for more time where the promise to the customer was the deciding fact."],
      stage: ["M", "Saw how a sudden rise in volume could be softened, and went to the customer for help first."],
      agenda: ["M", "Put a customer promise and a leader's request first, and moved the team's upkeep to later."],
    },
  },
  outcomes: {
    remarks:
      "Jane's choices point towards the results this job is measured on. She stops a failed settlement run before it can pay anyone twice, designs the repeat into the system and checks her changes against last week's figures. Those habits lead to settlement without manual steps and to incidents that end with a lasting fix. The runbook and the early release by new engineers rest on teaching and on writing for others, where her answers were good without being exceptional. Her resume states no results that could be checked.",
    aligned: ["Proves a change with the figures people see on a Monday", "Turns an incident into a permanent fix"],
    partial: ["Planning for growth with a stated limit"],
    gaps: ["No measured results in the resume"],
    probes: [
      "Which incident of yours has not come back, and what made the difference?",
      "What was the last manual step you removed, and who used to do it?",
      "How long did your newest colleague need before their first release?",
    ],
    groups: {
      impact: ["H", "Compares before and after on the days that matter to the depots."],
      delivery: ["M", "Moves one caller at a time and keeps the old prices beside the new ones."],
      scale: ["M", "Expects growth, but would begin a long project before naming the limit of the present one."],
      sustain: ["M", "Fixes causes and adds tests. Upkeep is done alongside other work, without a fixed share."],
    },
    results: [
      ["H", "Designed the settlement run so that it can continue by itself after a stop."],
      ["M", "Would write recovery steps down, though others had not yet tried them out."],
      ["M", "Supports reviews before work begins, and needs a firmer way to end them."],
      ["H", "Went past the restart to the handler that caused the failure, and added a test for it."],
      ["M", "Small releases help new colleagues, and she would have a guide written. No example from her own work yet."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Jane is likely to accept and join within the time this job allows.",
    rationale: "She can resign this month and her notice of thirty days is well inside the joining window. She lives in Pune and wrote nothing about moving to Bengaluru, so the working arrangement should be agreed early. Her expected pay is open and should be settled before an offer is written.",
    unknowns: ["Her expected pay", "Whether she would move or travel to Bengaluru"],
    probes: ["What would make you say no to this offer?", "How would you like to work with a team in Bengaluru?"],
  },
  stay: {
    likelihood: "High",
    statement: "Jane is likely to stay if she owns a service and understands the decisions around it.",
    rationale: "She wants to own a service and see it through, with people who explain their decisions. The role offers that ownership. She has moved after two to three years before, so a visible next step in the second year would help to keep her.",
    unknowns: ["What led to her last change of employer"],
    probes: ["What made you leave Birch Example Labs?", "What would you like to be responsible for in two years?"],
  },
};

export const ANITA: Dossier = {
  marks: { conceptual: "RRPRWRRRRR", cases: "SSSSSSSSSAASSSSAAASS" },
  grades: { overall: "H", job: "M", functional: "H", business: "M", outcomes: "H" },
  narrative:
    "Anita answers like somebody who has already done this job. In every situation she looked for the decision that other people could act on: a named order of work when two teams needed one engineer, a written contract for four calling teams, a reason for the design that was chosen and a record of why. Her judgement in an incident is quick without being hasty.\n\nHer knowledge is solid, with two gaps that surprised us at this level: how two transactions come to block each other, and part of how a payment provider should be tested. Neither changes our view of her. The next round can concentrate on scope: what she wants to lead, and how far she would like to be from the code.",
  strengths: [
    "Turns a stalled discussion into a decision with written reasons",
    "Plans releases so that a mistake is found before a customer meets it",
    "Speaks to one person privately about one problem, with facts",
  ],
  gaps: ["Unsure how to prevent transactions from blocking each other", "Leans on the customer to change when volume rises sharply"],
  focus: ["Database locking under load", "The size of team she has led without the title"],
  skills: {
    Python: ["M", "Reads Python accurately and works in small, comparable releases. She left out one case that belongs in the test of a payment call.", "Has run Python workers behind a billing service since 2021."],
    PostgreSQL: ["M", "Chose well on indexes and on changing a live table. She expected a longer wait to cure two transactions that block each other, where a fixed order of rows is needed.", "Runs a billing service on PostgreSQL."],
    "System design": ["H", "Named the size at which today's design stops working and planned for it in advance, and compared two designs against written needs.", "Took part in design reviews for order services at Pine Sample Systems."],
    "Event queues": ["M", "Handles repeated and ordered messages correctly. For a daily burst she turned first to the customer and not to a queue.", undefined],
    Ownership: ["H", "Follows a problem from the first call to the check that prevents the next one, and says who will do what by when.", undefined],
    "Clear writing": ["H", "Consistently chose short written agreements that name a date and a person.", undefined],
  },
  job: {
    remarks:
      "Anita meets every must-have skill of this job, with system design clearly ahead of the other two. Her Python is reliable and her sense for safe releases is better than reliable. In PostgreSQL she knows how to find a slow query and how to change a large table without stopping the depots. The gap is in locking: she would let transactions wait longer, which hides the fault instead of removing it. Billing work of the kind she describes should have shown her this problem, so it is worth asking how it was solved there.",
    aligned: ["Design decisions tied to written needs", "Safe changes to large live tables"],
    partial: ["Tests around a payment provider", "Queues as a way to absorb a burst"],
    gaps: ["Preventing transactions from blocking each other"],
    probes: [
      "Two billing workers block each other every evening. How do you find out why, and what do you change?",
      "Which cases do you always test when money moves through another company's system?",
      "Which design of yours reached its limit, and how did you see it coming?",
    ],
    groups: {
      must: ["M", "All three are in place. System design is the strongest and locking in PostgreSQL the weakest."],
      nice: ["M", "Understands delivery and ordering in queues, and used them less readily when volume rose."],
      capabilities: ["H", "Ownership and clear writing run through nearly every decision she took."],
    },
  },
  functional: {
    remarks:
      "Anita already works at the level of a lead engineer. She compared the cost of two delays before she gave the only available engineer a task, and told both teams the same day. She ended a design argument by writing down what the callers need and deciding against that list. When a good engineer kept missing dates she met him alone and named the facts. To bring late work into view she asked for a written status every evening, which is heavier than it needs to be and a small point beside the consistency of the rest.",
    aligned: ["Decides and explains", "Shares knowledge by having others do the work", "Keeps other teams informed before they ask"],
    partial: ["A lighter way to follow work that is running late"],
    gaps: [],
    probes: [
      "Tell me about a decision you made that a senior colleague disagreed with. What happened next?",
      "How many people look to you for direction today, and who decided that?",
      "What have you stopped doing yourself in the last year?",
    ],
    groups: {
      depth: ["H", "Moves from the symptom to the cause and states what would prove her wrong."],
      leadership: ["H", "Closes arguments fairly and spreads knowledge by pairing."],
      execution: ["H", "Sets an order of work by what each delay costs."],
      stakeholders: ["H", "Agrees the contract first and stands behind decisions she had argued against."],
    },
  },
  business: {
    remarks:
      "Anita sees the business behind a request and usually asks for it. On the new transport rule she went straight to the compliance lead and mapped what the drivers already record, which is the cheapest and safest first step. On the very large customer she asked how many orders to expect, a fair question that comes second to what was promised about each order. She accepted a customer's deadline into the quarter without showing openly what it displaced. With a little more exposure to contracts and cost, this could become a real strength.",
    aligned: ["Goes to the person who owns the rule", "Uses what already exists before building"],
    partial: ["Showing what a new promise pushes out of the plan"],
    gaps: ["Asking what a late order costs the company"],
    probes: [
      "What does an hour of billing downtime cost your present company?",
      "When did you last tell a commercial colleague that something would not fit?",
      "How would you decide whether this customer needs its own capacity?",
    ],
    groups: {
      sector: ["H", "Settled what the rule needs with the person responsible before any build."],
      model: ["M", "Thinks in volume first and in promises second."],
      stage: ["M", "Would ask the customer to spread its orders, which may work and cannot be relied on."],
      agenda: ["M", "Respects the company's priorities, and could be more open about what gives way."],
    },
  },
  outcomes: {
    remarks:
      "The results this job needs are results Anita already aims for. She stops a failing run, makes the repeat safe, proves the improvement in one region and only then releases it to the rest. She writes down what a purchase should save before anybody has to judge it. The one weaker answer concerned upkeep, which she would do bit by bit without a plan, although the runbooks and lasting fixes in this job depend on protected time. Her former employers have confirmed the periods of her work, though one records a different title.",
    aligned: ["Proves improvement with a planned comparison", "Fixes causes and tests for their return"],
    partial: ["Protecting time for upkeep"],
    gaps: [],
    contradictions: ["Pine Sample Systems records her title as Associate Engineer, while her resume says Software Engineer."],
    probes: [
      "Which result from the last year are you proudest of, and how was it measured?",
      "How do you make room for upkeep when every team wants a feature?",
      "Your title at Pine Sample Systems differs from their record. How did that come about?",
    ],
    groups: {
      impact: ["H", "States the expected result first and checks it afterwards."],
      delivery: ["H", "Releases in steps and brings hidden delays into the open."],
      scale: ["H", "Names the limit of a design while there is still time to act."],
      sustain: ["M", "Lasting fixes are natural to her. Planned upkeep is not yet."],
    },
    results: [
      ["H", "Would stop, account for each payment and continue without paying anyone twice."],
      ["M", "Transfers knowledge by pairing. Written recovery steps were mentioned less."],
      ["H", "Settles a review against written needs and records the reasons."],
      ["H", "Repairs the handler and adds a test that repeats the failure."],
      ["H", "Lets the second engineer make the next change while the first one reviews."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Anita is likely to join, provided the pay is agreed early.",
    rationale: "She lives in Bengaluru, her notice is no longer than thirty days and she is looking actively. She has kept her present and expected pay for the offer stage, so the range should be discussed before the final round. Strong candidates in this market usually have a second conversation open.",
    unknowns: ["Expected pay", "Other processes she is in"],
    probes: ["Which pay range would you accept today?", "Which other roles are you considering, and what attracts you to them?"],
  },
  stay: {
    likelihood: "High",
    statement: "Anita is likely to stay where her scope can grow.",
    rationale: "She has stayed more than two years with one employer and more than five with the next, which is a steady pattern. She already acts as a lead, so the risk is a role that stays smaller than she is. A clear path to leading a team would answer it.",
    unknowns: ["Whether she wants to manage people or lead technically"],
    probes: ["What would the next step after this role be for you?", "What kept you at Maple Example Tech for so long?"],
  },
};

export const FARID: Dossier = {
  marks: { conceptual: "RRRRWRRWRW", cases: "AAAAAKASAASASSAKAKAK" },
  grades: { overall: "M", job: "M", functional: "M", business: "M", outcomes: "P" },
  narrative:
    "Farid is an experienced engineer whose judgement is sound and seldom surprising. He knows Python well, understands what a contract between teams is for and asks the commercial team the right first question. He looks after people: knowledge is shared by working together, and the busiest person is not simply asked to do more.\n\nHis answers weaken where a result has to be proved or planned for. He released a faster search to everybody and waited for the calls to stop, and he would delete old shipments to make room for growth. The role is judged on lasting results, so this is where the next conversation should go. The session was also flagged for a person to review, which has no part in any grade.",
  strengths: ["Asks what was promised before he designs", "Agrees clear contracts between teams", "Spreads knowledge by letting a second person do the work"],
  gaps: ["Seldom measures whether a change worked", "Meets growth by removing data"],
  focus: ["Results he can show with before and after figures", "How he plans capacity for shipment tracking"],
  skills: {
    Python: ["H", "Every Python problem was read correctly, including a shared default value and the cases a payment test must cover.", "Leads the Python services for shipment tracking at Oak Sample Software."],
    PostgreSQL: ["M", "Good on indexes and on changing a live table. He would raise the waiting time when two transactions block each other.", "Wrote reporting jobs on PostgreSQL between 2016 and 2019."],
    "System design": ["M", "Makes requests safe to repeat. For a slow service he would hold back the whole page until everything has arrived.", "Senior engineer for tracking services since 2020."],
    "Event queues": ["P", "Knows that messages may repeat. He would use a single worker to keep order, which gives up most of the speed.", undefined],
    Ownership: ["M", "Takes responsibility for people and agreements. Follow-up after a release is lighter.", undefined],
    "Clear writing": ["M", "Prefers a written contract with examples when other teams depend on him.", undefined],
  },
  job: {
    remarks:
      "Farid covers what the job lists. Python is his strongest skill and he uses it with care, down to details that many people at this level miss. PostgreSQL and system design are good enough to start with, although two answers suggest that he has met less pressure on the database than this role will bring. Event queues are the least certain area: his way of keeping messages in order would slow the evening peak. These are gaps in exposure more than in ability, and his shipment tracking work gives him a base to learn from quickly.",
    aligned: ["Thorough knowledge of Python", "Requests that can be repeated without harm"],
    partial: ["Behaviour of a page when one service is slow", "Locking in PostgreSQL"],
    gaps: ["Keeping order in a queue without losing speed"],
    probes: [
      "How does your tracking service keep events of one shipment in order today?",
      "What does the customer see when one of your services is slow?",
      "Which database problem took you longest to solve, and why?",
    ],
    groups: {
      must: ["M", "Python is strong. PostgreSQL and system design are sound with a few gaps under load."],
      nice: ["P", "Understands the basics of queues and would need support with ordering at volume."],
      capabilities: ["M", "Reliable towards people and agreements."],
    },
  },
  functional: {
    remarks:
      "Farid would fit into the working rhythm of a lead role. He compares the cost of delays before he sets an order, prepares a second engineer to take over a system and asks other teams to sign up to a written contract. When a design discussion had stalled he went with the majority, which ends the meeting and may not end the disagreement. His first response to a failed run was to start it again while reading the logs. That is understandable, and with money involved it can be expensive.",
    aligned: ["Sets priorities with both teams at the table", "Develops a second person for every system"],
    partial: ["First response when payments are at stake"],
    gaps: [],
    probes: [
      "A run has paid half of the drivers. What do you need to know before you touch it?",
      "Tell me about a design where the majority was wrong.",
      "How do you find out that a colleague needs help before a date is missed?",
    ],
    groups: {
      depth: ["M", "Solves the problem in front of him in a sensible way, and sometimes stops one step early."],
      leadership: ["M", "Strong at sharing knowledge. Decisions lean on agreement."],
      execution: ["M", "Good order of work, a little quick to restart."],
      stakeholders: ["M", "Clear and fair with other teams."],
    },
  },
  business: {
    remarks:
      "Farid pays attention to the business in a way that many engineers do not. For the very large customer his first question was what had been promised about each order and what a late one costs, which is the fact that shapes the design. On the transport rule he moved to a signature step in the driver app before checking what the rule asks for. His plan for the quarter favoured visible promises over upkeep. He would gain from a commercial partner he meets regularly, and is likely to use one well.",
    aligned: ["Starts from the promise made to the customer"],
    partial: ["Checking a rule before building for it", "Weighing upkeep against visible work"],
    gaps: [],
    probes: [
      "What does a late shipment cost your present employer's customer?",
      "Which feature did you talk a commercial team out of, and how?",
      "How would you find out what this new rule really requires?",
    ],
    groups: {
      sector: ["M", "Knows the world of shipments, and acted on the rule before reading it closely."],
      model: ["H", "Connected the design to the promise in the contract at once."],
      stage: ["M", "Would ask the customer to spread its orders."],
      agenda: ["M", "Follows the company's wishes and postpones the team's."],
    },
  },
  outcomes: {
    remarks:
      "This is the part of the result that keeps the recommendation cautious. Farid improves things and then moves on. A faster search went out to every region at once with no comparison, a purchase was judged by whether the supplier delivered on time and old shipments would be deleted to make room. Upkeep waits for a fault to make the case. None of this is careless, and his managers may simply not have asked for evidence. The job will ask for it every month, so he needs to show that he can work this way.",
    aligned: ["Fixes the point of failure and saves progress"],
    partial: ["Stating openly that a date is at risk"],
    gaps: ["Comparing before and after", "Planning capacity ahead of need"],
    probes: [
      "Pick one improvement you made. What were the figures before and after?",
      "When will your tracking service reach its limit, and how do you know?",
      "What would you measure in your first month here?",
    ],
    groups: {
      impact: ["P", "Relies on the absence of complaints as a sign of success."],
      delivery: ["P", "Moves one caller and watches for a day, which would miss a wrong price at month end."],
      scale: ["P", "Would delete old shipments, which operations may still need."],
      sustain: ["P", "Good fixes for single faults, no plan for upkeep."],
    },
    results: [
      ["P", "Would restart the run and read the logs at the same time, which risks a double payment."],
      ["M", "Shares knowledge by pairing, which is a good start for a runbook."],
      ["M", "Holds reviews and settles them by majority."],
      ["P", "Would reduce the workers to one, which hides the fault."],
      ["M", "Lets a second engineer make the next change under review."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Farid may join, and his notice period uses all of the time available.",
    rationale: "His notice runs up to sixty days, which is the whole joining window for this job. He lives in Hyderabad and we do not know whether he would move. An early talk about dates and place would show quickly whether this can work.",
    unknowns: ["Willingness to move to Bengaluru", "Whether his notice can be shortened", "Expected pay"],
    probes: ["Could your employer release you earlier?", "Would you move, and what would you need for that?"],
  },
  stay: {
    likelihood: "High",
    statement: "Farid is likely to stay once he has settled.",
    rationale: "He has worked for two employers in about ten years and stayed for several years with each. He values the people around him and builds them up. The open point is place: a long commute between cities would wear down an otherwise steady pattern.",
    unknowns: ["Family or other ties to Hyderabad"],
    probes: ["What has kept you at Oak Sample Software?", "What would a good third year here look like for you?"],
  },
  flagged: {
    summary:
      "The session was completed. Two moments were marked for a person to look at. They do not show that anything was wrong, and they have no effect on any grade in this report.",
    events: [
      { minute: 22, label: "Left the camera view", detail: "The candidate was out of view for about half a minute and returned to the same case." },
      { minute: 47, label: "Second voice heard", detail: "A second voice was heard in the room for a few seconds. The words could not be made out." },
    ],
  },
};
