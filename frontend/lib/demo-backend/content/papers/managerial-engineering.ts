// Managerial, IT: a senior backend engineer who runs a team's direction. Ten
// conceptual and twenty case questions that ask for judgement: what to
// protect, what to trade away, who carries the risk and what it is worth.
import { buildPaper, caseStudy, concept } from "./types";

const DESIGN = "System design";
const QUEUES = "Event queues";
const DATA = "PostgreSQL";
const PYTHON = "Python";
const LEAD = "Team leadership";
const PLAN = "Planning and priorities";
const RISK = "Risk and resilience";
const MONEY = "Money and value";

// ── Conceptual ───────────────────────────────────────────────────────────

export const ERROR_BUDGET = concept(
  {
    skill: RISK,
    topic: 0,
    prompt: "A service promises to answer 99.9 percent of requests each month. By the 10th, it has used up nine tenths of the failures that promise allows. What should that change?",
    when: "asked what should change once most of the month's failure allowance is gone",
    ask: "Tell us about a time when your service was becoming less reliable. What did you stop doing, and who had to agree?",
    explanation: "The allowance exists to be spent on change. When little is left, the team slows risky releases and works on stability until it recovers.",
  },
  [["Risky releases pause while the team works on what caused the failures", "paused risky releases and turned the team to what had caused the failures", "A reliability target used this way steers the work before a customer has to complain."]],
  [
    ["Nothing, since the promise has not been broken yet", "saw no reason to change anything while the promise was still unbroken", "A lead who waits for the breach finds out about trouble at the same moment as the customers do."],
    ["The promise to customers is lowered to 99.5 percent for the rest of the month", "wanted to lower the promise to customers for the rest of the month", "Customers plan around that promise, and moving it to suit a bad month would cost their trust."],
    ["All releases stop until the end of the quarter", "stopped every release until the end of the quarter", "Safe and useful work would have been held up for weeks along with the risky changes."],
  ]
);

export const AT_LEAST_ONCE = concept(
  {
    skill: QUEUES,
    topic: 0,
    prompt: "A queue promises to deliver each message at least once. Two teams will build on it. What must the design of every consumer allow for?",
    when: "asked what every team must allow for when it builds on a queue that can repeat a message",
    ask: "Describe a system you built in which the same message could arrive twice. What went wrong the first time?",
    explanation: "At least once means that a message can come twice, and retries can change the order. A consumer must give the same result either way.",
  },
  [
    ["The same message may be handled more than once", "designed for the same message being handled more than once", "Repeated deliveries then do no harm, which is what keeps bookings and payments from doubling."],
    ["Messages may arrive in a different order after a retry", "allowed for messages arriving in a different order after a retry", "This is the detail that most often surprises teams in production, and it was seen in advance."],
  ],
  [
    ["A message is lost if the consumer restarts while handling it", "expected a message to be lost when the reading service restarts", "The design would guard against a loss that does not happen and leave the real danger, repeats, uncovered."],
    ["The queue waits for every consumer before accepting new messages", "assumed the queue waits for every reader before it accepts more", "Planning on that would tie the whole platform to its slowest part."],
  ]
);

export const REPORTS_SLOW_ORDERS = concept(
  {
    skill: DATA,
    topic: 0,
    prompt: "Reports for managers slow down the same PostgreSQL database that takes orders. Reports may be a few minutes old. Which direction fits best for the next two years?",
    when: "asked how to stop managers' reports from slowing the database that takes orders",
    ask: "When did you last have to separate two uses of one database? What did you consider and reject?",
    explanation: "A replica keeps heavy reads away from orders and accepts the delay the business has already accepted. It is far smaller than a second platform.",
  },
  [["Send the reports to a read replica and watch how far it falls behind", "sent the reports to a copy of the database and watched how far it falls behind", "Orders stay quick, at a small lasting cost, and the delay is one the business had already accepted."]],
  [
    ["Buy the largest database server on offer and keep everything in one database", "bought the largest server on offer and kept everything together", "The company would pay heavily for time, and the two uses would still collide later."],
    ["Build a data platform with its own team before the next peak", "proposed a separate data platform with its own team", "A small need would be answered with a commitment of people and money for years."],
    ["Ask managers to run their reports only after 8 pm", "asked managers to run their reports only late in the evening", "The cost of a technical limit would be handed to the people the reports are meant to help."],
  ]
);

export const SPLIT_SERVICES = concept(
  {
    skill: DESIGN,
    topic: 0,
    prompt: "Which are sound reasons to split one application into several services?",
    when: "asked for sound reasons to split one application into several services",
    ask: "Tell us about a system you chose not to split, or wished you had not. What decided it?",
    explanation: "Separate release schedules and very different load are lasting forces that a split serves. Fashion and a slow query are not solved by one.",
  },
  [
    ["Two teams keep waiting for each other to release", "saw that two teams who keep waiting for each other's releases need separating", "Architecture is being used here to free people, which is where a split pays for itself."],
    ["One part needs twenty times the capacity of the rest", "would split off the part that needs far more capacity than the rest", "Money then goes only to the part of the system that is truly under load."],
  ],
  [
    ["Most companies of the same size have already done so", "pointed to other companies of the same size having done so", "Following others is no reason, and a split made for fashion leaves a small team with more to run."],
    ["One slow query makes several pages slow", "took one slow query as grounds for a split", "A repair of an hour would become a project of months, and the query would still be slow."],
  ]
);

export const HOURLY_COPY = concept(
  {
    skill: PYTHON,
    topic: 0,
    prompt: "This job copies orders to a partner every hour. It has run well for a year, and volume will grow tenfold. What is the first limit it will meet?",
    code: {
      language: "python",
      text: `def sync_orders(db, partner):
    orders = db.fetch_all("SELECT * FROM orders WHERE synced = false")
    for order in orders:
        partner.send(order)
    db.execute("UPDATE orders SET synced = true WHERE synced = false")
`,
    },
    when: "asked what would fail first in an hourly job that copies orders to a partner as volume grows",
    ask: "Tell us about a fault that lost data without any error. How did you find it, and what did you check afterwards?",
    explanation: "Orders that arrive while it sends are marked as synced without ever being sent. The longer a run takes, the more are lost, so growth turns a rare fault into a steady one.",
  },
  [["Orders that arrive during a run are marked as sent and never are", "found that orders arriving during a run are marked as sent and never are", "Silent loss of customers' orders is the costliest fault in that code, and it was spotted by reading."]],
  [
    ["The loop is slow, so the job should be written in a faster language first", "blamed a slow loop and wanted a faster language", "The rewrite would lose the same orders more quickly, and nobody would know."],
    ["`SELECT *` reads more columns than the partner needs", "pointed at the query for reading more columns than needed", "That is untidy and harmless, while orders are being lost a few lines below it."],
    ["The partner receives orders in the wrong sequence", "worried about orders reaching the partner in the wrong sequence", "The job never promised a sequence, and the real loss of orders went unnoticed."],
  ]
);

export const MANAGED_QUEUE = concept(
  {
    skill: MONEY,
    topic: 2,
    prompt: "A managed queue costs 9 lakh rupees a year. Running your own costs 2 lakh in servers and about a quarter of one engineer. The engineer costs 40 lakh a year. Which comparison is fair?",
    when: "asked to compare a bought service with one that the team would run itself",
    ask: "Walk us through a time you compared buying with building. Which costs did you nearly leave out?",
    explanation: "A quarter of 40 lakh is 10 lakh. With the servers, running it yourself costs about 12 lakh and takes attention away from the product.",
  },
  [["About 12 lakh against 9 lakh, before counting the attention it takes", "counted the engineer's hours as money beside the server bill", "The true price of doing it in-house came out higher than the service, a comparison Finance can trust."]],
  [
    ["2 lakh against 9 lakh, since the engineer is employed anyway", "left out the engineer's time because the salary is paid anyway", "Decisions made this way fill a team with upkeep that looks free and slowly crowds out the product."],
    ["42 lakh against 9 lakh, since the engineer has to be paid", "charged a whole engineer to a job that takes a small part of one", "The in-house option would be turned down on a figure that Finance could easily disprove."],
    ["They cannot be compared, since one is a member of staff and one is a service", "held that a service and a member of staff cannot be compared", "A lead has to make this comparison every budget season, and declining it leaves the choice to others."],
  ]
);

export const TEAM_HEALTH = concept(
  {
    skill: LEAD,
    topic: 3,
    prompt: "What tells you most about whether a team is healthy enough to take on a harder goal?",
    when: "asked what shows that a team is ready for a harder goal",
    ask: "How did you last learn that a project was in trouble? Who told you, and how early?",
    explanation: "A team that says early when something is slipping can be trusted with risk. Activity counts and long hours can look fine right up to the failure.",
  },
  [["People raise problems early, and plans change because of it", "looked for problems being raised early and plans changing because of it", "A team in which bad news travels can be trusted with risk, and this lead knows to look for that."]],
  [
    ["The number of changes released each week is rising", "took a rising number of weekly releases as the sign", "Activity can rise while the results stand still, so a tired team could be handed more."],
    ["Nobody has disagreed with the plan in a planning meeting this quarter", "read an absence of disagreement in planning meetings as health", "Silence often means that people have stopped trying, and the warning would be missed."],
    ["The team often stays late to finish what it promised", "took regular late evenings as commitment", "A team already under strain would be given a harder goal, and the best people would leave first."],
  ]
);

export const FOUR_PROJECTS = concept(
  {
    skill: PLAN,
    topic: 3,
    prompt: "Four projects compete for one team. Which facts matter most in choosing the order?",
    when: "asked what should decide the order of competing projects",
    ask: "Tell us about a project you put second although somebody senior wanted it first. How did you explain it?",
    explanation: "What a delay costs and how much work each needs decide the order together. Age on the list and the rank of the sponsor say nothing about value.",
  },
  [
    ["What each month of delay costs the customer or the company", "put a price on every month of delay", "Order set this way follows value and can be defended to any sponsor."],
    ["How much of the team each project takes, and for how long", "weighed how much of the team each project uses, and for how long", "Capacity is treated as something to be spent, so small valuable work does not wait behind large work."],
  ],
  [
    ["Which of them has been on the list the longest", "put the project that had waited longest first", "Age on a list says nothing about worth, and the costly delay would go on."],
    ["Which of them was asked for by the most senior person", "put the most senior person's request first", "The loudest voice would set the plan, and the team would learn that arguments do not count."],
  ]
);

export const UNTRIED_BACKUP = concept(
  {
    skill: RISK,
    topic: 1,
    prompt: "A backup of the main database runs every night, and the job has reported success for two years. What do you still not know?",
    when: "asked what two years of successful backups still leave unknown",
    ask: "When did you last restore a system from its backup? How long did it take, and what surprised you?",
    explanation: "A backup proves itself only when it is restored. Until that is tried and timed, nobody knows whether it works or how long the company would be down.",
  },
  [["Whether it can be restored, and how long that would take", "asked whether the backup can be restored, and how long that takes", "Proof of the result is demanded and not proof of the task, and that decides how long a disaster lasts."]],
  [
    ["Whether the database is large enough to need a backup", "asked whether the database is large enough to need a backup", "Orders and money sit in that database, so the question starts from the wrong end."],
    ["Whether the job could run faster on a newer server", "wondered whether the job could run faster on a newer server", "Speed is beside the point while nobody knows that the copy works."],
    ["Nothing important, since two years of success is strong evidence", "took two untroubled years as enough evidence", "The first real test would come during a disaster, with the company down and no plan."],
  ]
);

export const SLOW_PARTNER = concept(
  {
    skill: DESIGN,
    topic: 1,
    prompt: "Your service calls a partner's service that sometimes takes 30 seconds to answer. During those minutes, your own service stops answering everyone. What is the main fault in your design?",
    when: "asked why a slow partner could stop the whole service from answering",
    ask: "Tell us about an outage that began in somebody else's system. What did you change in yours?",
    explanation: "Waiting calls hold on to threads and connections until none are left. A short time limit and a cap on waiting calls keep a partner's trouble from becoming yours.",
  },
  [["Calls to the partner can use up everything your service needs to answer others", "saw that calls waiting on the partner use up everything the service needs for others", "With that understood, a partner's bad hour can be kept from becoming the company's own."]],
  [
    ["The partner was chosen without checking how fast it is", "blamed the choice of partner", "Every partner is slow one day, and the design would fail in the same way with the next one."],
    ["Your service does not try the failed calls to the partner again quickly enough to recover", "wanted the failed calls repeated more quickly", "More calls at the worst moment would turn a slowdown into a full stop."],
    ["Your service runs on too few servers for the number of users", "asked for more servers", "The slow partner would use those up as well, and the bill would grow without an end to the outages."],
  ]
);

// ── Case studies ─────────────────────────────────────────────────────────

export const OUTAGE = caseStudy(
  "managerial-outage",
  "The morning the bookings stopped",
  "You lead six engineers who run the booking service of a logistics software company. At 9:20 am on a Monday, bookings begin to fail for about a third of customers. A release went out at 9:05. Undoing it takes ten minutes, and it would also undo a price change that Sales promised to the largest customer for today.\n\nYour most experienced engineer believes the release is not the cause and wants thirty minutes to prove it. The support team already has 140 open messages. The head of Sales is calling you.",
  [
    {
      skill: RISK,
      topic: 1,
      prompt: "What do you decide at 9:25?",
      when: "with bookings failing for a third of customers minutes after a release",
      ask: "Tell us about the last release you had to undo. How long did you wait, and what decided it?",
      explanation: "The harm grows every minute and undoing is quick and safe. If the engineer is right, ten minutes are lost. If he is wrong, thirty minutes of failures are avoided.",
      options: [
        ["strongest", "Undo the release now, and let him go on looking for the cause while it happens", "undid the release at once and let the search for the cause go on beside it", "Customers were put before the wish to be right, and the outage ends in minutes whoever was right about the cause."],
        ["acceptable", "Give him ten minutes to look for the cause, then undo the release unless he has proof", "gave the engineer a short time to find the cause before undoing the release", "The limit is sensible, though customers paid for that patience with more failed bookings."],
        ["weak", "Wait for the thirty minutes, since he knows the system best", "waited the full half hour because the engineer knows the system best", "One person's confidence outweighed the customers' harm, and in a real outage that means lost pick-ups all morning."],
        ["harmful", "Restart every server and see whether the failures stop", "restarted every server to see whether the failures stopped", "A second outage could have followed, and the evidence of the first would have been wiped."],
      ],
    },
    {
      skill: "Calm under pressure",
      topic: 2,
      prompt: "What do you tell the head of Sales?",
      when: "with the head of Sales waiting for news in the middle of the outage",
      ask: "Describe a call in which you had to give a commercial colleague bad news. What did you say first?",
      explanation: "He has a customer to face. What is affected, what it means for his promise and when he hears more let him act. A guess about the cause does not.",
      options: [
        ["strongest", "A third of bookings fail, the undo takes the price change with it, and you will call at 9:45", "said what was failing, what it would cost the promised price change and when the next call would come", "Sales can speak to its largest customer honestly, and trust in engineering grows on a bad day."],
        ["acceptable", "There is a fault, the team is on it, and you will call when it is fixed", "said that there was a fault and promised a call once it was fixed", "That is true and calm, but it leaves Sales with nothing to tell a customer who is waiting."],
        ["weak", "He should ask Support, since you have to concentrate on the repair", "sent the head of Sales to Support so as to concentrate on the repair", "A colleague with a customer to face was turned away, and that is remembered long after the repair."],
        ["harmful", "It is a small fault and the price change will be live today as promised", "called it a small fault and promised the price change for the same day", "Undoing the release takes that change away, so a second broken promise to the largest customer was likely."],
      ],
    },
    {
      skill: LEAD,
      topic: 3,
      prompt: "Bookings are back at 9:40. The cause was in the release after all: a check that your engineer had approved. How do you handle the review?",
      when: "with bookings restored and the fault traced to a check that a trusted engineer had approved",
      ask: "Tell us about a mistake by a good engineer in your team. What did you change, and what did you say to the person?",
      explanation: "The question that helps is why a careful person could approve it and nothing caught it. If people are blamed, the next review learns less.",
      options: [
        ["strongest", "Ask what made the mistake easy to miss, and have him help design the check that finds it", "asked what had made the mistake easy to miss and had the engineer help to build the check for it", "The gap is closed by the person who knows it best, and others will still own up to mistakes."],
        ["acceptable", "Write the review yourself and leave his name out of it", "wrote the review alone and kept the engineer's name out of it", "The engineer was spared, but the one person who knew how it was missed was left out of the lesson."],
        ["weak", "Decide that two people must approve every release from now on", "made two approvals compulsory for every release", "All work slows down, and nothing shows that a second approver would have seen this fault."],
        ["harmful", "Take away his right to approve until he has shown more care", "took away the engineer's right to approve releases", "The team would learn to hide mistakes, which makes the next outage longer."],
      ],
    },
    {
      skill: MONEY,
      topic: 2,
      prompt: "A month later you may choose one lasting investment. Failures after releases cost about 20 lakh rupees last year, in four events, and each was noticed first by customers. Which do you choose?",
      when: "choosing one lasting investment after a year of costly failures that customers noticed first",
      ask: "What is the best investment in reliability you have made? What did it cost, and how do you know that it worked?",
      explanation: "The cost comes from every customer being hit and from learning it late. Releasing to a few first, with an automatic undo, shrinks both.",
      options: [
        ["strongest", "Releases that go to one customer in twenty first and undo themselves when errors rise", "chose releases that reach a few customers first and undo themselves when errors rise", "Fewer people are hit and for a shorter time, so both parts of the yearly loss shrink."],
        ["acceptable", "Alerts that tell the team about failed bookings within one minute, at any hour of the day", "chose alerts that reach the team within a minute", "Each failure would be shorter, although every customer would still be hit by it."],
        ["weak", "A larger set of tests that must pass before each release", "chose a larger set of tests before each release", "Tests would stop some faulty releases and slow all the good ones, and customers would still be first to notice the rest."],
        ["harmful", "One release a month, so that there are fewer chances to fail", "cut releases down to one a month", "Each release would carry more changes, so failures would be rarer, larger and harder to trace."],
      ],
    },
  ]
);

export const PROMISE = caseStudy(
  "managerial-promise",
  "A promise made without you",
  "Sales has signed a contract worth 1.8 crore rupees a year. It promises live vehicle tracking by 1 March, ten weeks away. Your team learns this from the announcement. Your own estimate for the full feature is eighteen weeks.\n\nThe team is half way through replacing an old payment component whose supplier ends support on 30 April. The customer's operations head is known to be reasonable, and to dislike surprises.",
  [
    {
      skill: PLAN,
      topic: 2,
      prompt: "What do you do in the first week?",
      when: "on learning that Sales had promised a large customer a feature in half the time it needs",
      ask: "Tell us about a date that somebody else promised for you. What was the first conversation you had?",
      explanation: "\"Live tracking\" can mean many things. What the customer needs on 1 March decides whether this is a crisis or a plan, and nobody has asked yet.",
      options: [
        ["strongest", "Meet the customer with Sales to learn what they must be able to do on 1 March", "went to the customer with Sales to learn what must work on the promised day", "The promise turns into a need that can be planned for, and Sales becomes a partner in it."],
        ["acceptable", "Work out what could be ready in ten weeks and take it to Sales", "worked out what could be ready by then and took it to Sales", "The team moved quickly and offered a way forward, built on a guess at what the customer needs."],
        ["weak", "Explain to your director that eighteen weeks is the estimate and cannot change", "told the director that the estimate was fixed", "The estimate was right, but the customer, the contract and the date were all left without an answer."],
        ["harmful", "Accept the date and tell the team they will have to find a way", "accepted the date and told the team to find a way", "People would be asked for the impossible, and the customer would hear the truth in the last week."],
      ],
    },
    {
      skill: "Understanding the need",
      topic: 1,
      prompt: "The customer needs to know, within five minutes, which trucks will miss their slot. A map can wait. How do you shape the first release?",
      when: "shaping a first release for a customer who mainly needs to hear about late trucks",
      ask: "Describe a first version you made much smaller than the request. What did you leave out, and why?",
      explanation: "A late alert answers the need with a fraction of the work, and the event flow behind it is the one the full feature will use.",
      options: [
        ["strongest", "Take in positions as events and send late alerts first, so the map can use the same events later", "sent late alerts first, on a flow of events that the later map can use", "The customer's need is met on time, and no part of the work has to be thrown away."],
        ["acceptable", "Have the customer's system ask yours for late trucks every five minutes", "had the customer's system ask for late trucks every few minutes", "The need is met by the date, with a link that will have to be rebuilt for the full feature."],
        ["weak", "Build the map first, since it is what the contract describes", "built the map first because the contract described one", "The wording of the contract was served, while the customer would still not hear about late trucks."],
        ["harmful", "Let dispatchers type in positions and present it as live tracking", "had dispatchers type positions in and called it live tracking", "The customer would be shown a false picture, and the contract would not survive its discovery."],
      ],
    },
    {
      skill: PLAN,
      topic: 3,
      prompt: "The payment component must still be replaced by 30 April. The team can do one of the two well at a time. What do you propose?",
      when: "with two fixed dates and a team that can do only one thing well at a time",
      ask: "How did you last order two pieces of work that were both urgent? What did you test early?",
      explanation: "Both dates are real. Finishing the alerts first leaves eight weeks for the replacement, if the riskiest part is tested now so that nothing about it comes as a surprise.",
      options: [
        ["strongest", "Alerts to 1 March, then the replacement, with its riskiest part tried out now by one person", "put the customer's alerts first and had one person try out the riskiest part of the replacement early", "Both dates stay within reach because the later risk becomes known while there is time to act."],
        ["acceptable", "Ask for a contractor to finish the payment replacement while the team builds the alerts for March", "asked for a contractor to finish the replacement", "Both pieces keep moving, although the team would lose time explaining an old component to a newcomer."],
        ["weak", "Split the team evenly and move both forward together", "split the team evenly between the two", "It looks fair, and it leaves both dates at risk with nobody able to concentrate."],
        ["harmful", "Let the component run past its end date and say nothing about it", "let the component run past the end of its support without telling anyone", "The company would carry a risk to its payments that it had never been asked to accept."],
      ],
    },
    {
      skill: "Working across teams",
      topic: 3,
      prompt: "The alerts are live on 26 February. How do you keep this from happening with the next contract?",
      when: "looking for a way to stop dates from being promised without engineering",
      ask: "How do commercial colleagues in your present company get an estimate from you? How long does it take?",
      explanation: "Sales needs a quick answer while it is negotiating. A named engineer who gives a range within two days makes asking easier than guessing.",
      options: [
        ["strongest", "Agree with Sales that a named engineer gives a range within two days for any dated promise", "agreed that a named engineer gives Sales a range within two days", "Asking becomes easier than guessing, so the habit is likely to last."],
        ["acceptable", "Give Sales a list of what the team can deliver this year, and renew it monthly", "gave Sales a list of what the team can deliver, renewed each month", "The list helps until a customer asks for something that is not on it."],
        ["weak", "Ask your director to remind Sales to involve engineering", "asked the director to remind Sales to involve engineering", "A reminder fades within weeks, and the next surprise contract would arrive as this one did."],
        ["harmful", "Require your signature on every contract from now on", "demanded a signature from engineering on every contract", "Deals would slow down behind one person, and Sales would soon look for a way round."],
      ],
    },
  ]
);

export const TWO_ENGINEERS = caseStudy(
  "managerial-two-engineers",
  "Two good engineers and one design",
  "Asha and Vikram have disagreed for three weeks about how to store shipment history. Asha wants to keep every event for ever, and Vikram wants to keep only the latest state. Both have good arguments, and both have stopped replying in the shared document. Two other engineers cannot start their work until this is settled.\n\nAuditors ask about shipments up to three years back, about ten times a year. Customers look at the latest state thousands of times a day.",
  [
    {
      skill: LEAD,
      topic: 3,
      prompt: "How do you move this forward?",
      when: "with two good engineers in a deadlock over a design and others waiting for them",
      ask: "Tell us about two strong people who disagreed in your team. How long did you let it run, and how did it end?",
      explanation: "They are arguing about answers and have not agreed on the question. Settling the needs together, with a date for the decision, gives the design something to be judged against.",
      options: [
        ["strongest", "Meet with both, agree on the needs first, and decide by Thursday if they have not", "brought both together, agreed on the needs first and set a day for the decision", "The argument moves from positions to needs, and the people who are waiting know when they can start."],
        ["acceptable", "Read both arguments again tonight and announce your decision tomorrow, with your reasons", "read both arguments and announced a decision the next day with reasons", "The wait ends quickly, though the two engineers had no part in the answer they must now build."],
        ["weak", "Give them another week, since they are close to the subject", "gave the two another week to settle it", "Two colleagues would stay blocked behind a conversation that had already stopped."],
        ["harmful", "Let each build their own version and see which one wins", "let each engineer build a version to see which wins", "The company would pay twice, and a difference of opinion would become a contest with a loser."],
      ],
    },
    {
      skill: DESIGN,
      topic: 1,
      prompt: "Which design serves the needs in the situation?",
      when: "choosing how to keep shipment history for both auditors and customers",
      ask: "Describe a design in which two groups needed the same data in different ways. What did you store, and where?",
      explanation: "The two needs are different, so each gets what suits it. Events answer the auditors, and a small current table answers the customers quickly.",
      options: [
        ["strongest", "Keep events for three years and a table of the latest state that is built from them", "kept the full history for the auditors and a small table of the latest state built from it", "Each group gets what suits it from one source, so the two can never disagree."],
        ["acceptable", "Keep events for three years and work out the latest state from them each time it is read", "kept the full history and worked out the latest state on every read", "The answers are right, but customers would wait on the path that is used most."],
        ["weak", "Keep the latest state, and add a log that people can search when auditors ask", "kept the latest state and added a searchable log for audits", "An audit would rest on a log that nobody designed to be complete."],
        ["harmful", "Keep the latest state only, since audits come up just ten times a year", "kept only the latest state because audits are rare", "The company would be unable to answer its auditors at all."],
      ],
    },
    {
      skill: LEAD,
      topic: 3,
      prompt: "The decision leans towards Asha's idea. Vikram does good work and has gone quiet. What do you do?",
      when: "with a good engineer gone quiet after losing an argument",
      ask: "Think of somebody in your team who lost an argument. What did you do in the week after?",
      explanation: "His concern about cost was real and shaped the result. Saying so in private, and giving him a part where it matters, is honest and keeps him in the work.",
      options: [
        ["strongest", "Speak with him alone, say what his argument changed, and ask him to own the three-year limit", "spoke with the engineer alone, named what the argument had changed and offered a part to own", "An honest word and real ownership keep a strong engineer in the work, and in the company."],
        ["acceptable", "Ask him in your next one-to-one how he feels about the decision", "asked about it at the next regular one-to-one", "The door is opened, a little late for somebody who has already withdrawn."],
        ["weak", "Give him some time, since people get over these things", "left the engineer alone to get over it", "A silence like that hardens, and the first sign of the damage may be a resignation."],
        ["harmful", "Promise him that the next design decision will go his way", "promised that the next design decision would go the other way", "Technical decisions would become favours, and the whole team would see it."],
      ],
    },
    {
      skill: DATA,
      topic: 2,
      prompt: "Six months later the event table is growing twice as fast as planned. What do you look at first?",
      when: "with stored data growing twice as fast as planned",
      ask: "Tell us about a cost that grew faster than you had planned. What did you look at first?",
      explanation: "Growth that beats the plan has a cause. If one source writes events that nobody needs, stopping it is cheaper than any amount of storage.",
      options: [
        ["strongest", "Which kinds of events make up the growth, and whether anyone reads them", "looked at which kinds of events make up the growth and whether anyone reads them", "A cause found here costs nothing to remove, and storage is bought only if it is needed."],
        ["acceptable", "How to move events older than a year to cheaper storage", "looked at moving older data to cheaper storage", "The bill goes down for a while, and the unexplained growth goes on."],
        ["weak", "The price of a larger database for the next two years", "asked for the price of a larger database", "The company would pay for growth that nobody has explained."],
        ["harmful", "Cutting the three years to one now, and telling the auditors about it later", "cut the period that auditors rely on and planned to tell them later", "An obligation would be broken to save space, which costs far more than storage."],
      ],
    },
  ]
);

export const BUDGET = caseStudy(
  "managerial-budget",
  "Fifteen percent less",
  "Finance asks every team to cut next year's spending by 15 percent. Your budget is 4 crore rupees: 2.8 crore for people, 90 lakh for cloud services and 30 lakh for tools. One engineer is leaving in March, and that position costs 36 lakh a year.\n\nA quick look at the cloud bill shows test environments that run day and night, and data copies nobody can explain. Your team's service carries 70 percent of the company's revenue.",
  [
    {
      skill: MONEY,
      topic: 2,
      prompt: "The target is 60 lakh. Where do you look first?",
      when: "told by Finance to cut the yearly budget by a sixth",
      ask: "Walk us through the last budget you had to cut. What went first, and what did you protect?",
      explanation: "Test systems that run at night and copies nobody can explain cost money and give nothing back. That is the saving with the least harm.",
      options: [
        ["strongest", "Cloud waste first, then tools, and the open position only for what is still missing", "went first for cloud services that nobody uses, then tools, and left the open post until last", "Spending without value goes before people do, so the team can still carry its work."],
        ["acceptable", "Do not replace the engineer who is leaving in March, and find the rest in the cloud bill", "left the departing engineer's post empty and looked for the rest in the cloud bill", "The target is met, but the team pays for waste that could have gone first."],
        ["weak", "Take 15 percent off each line, so that the cut is fair", "took the same share off every line", "Waste and need were treated alike, so useful work would shrink while idle servers kept running."],
        ["harmful", "Drop the second data centre, since it was not needed this year", "gave up the second data centre because it had not been needed that year", "The protection behind most of the company's revenue would be gone on the day it was needed."],
      ],
    },
    {
      skill: "Speaking with leaders",
      topic: 2,
      prompt: "You find 45 lakh without harm. The last 15 lakh would mean fewer people on call for the main service. What do you take to Finance?",
      when: "with most of the saving found and the rest reachable only by thinner on-call cover",
      ask: "When did you last tell Finance that a saving carried a risk? How did you put it, and what did they decide?",
      explanation: "Finance can weigh a risk only if it is told in its own terms. A clear offer, with the choice and its price, lets the company decide with open eyes.",
      options: [
        ["strongest", "The 45 lakh, and what the last 15 would put at risk in revenue, for them to decide", "offered the safe saving and set out what the rest would put at risk in revenue", "Finance can weigh the risk in its own terms, and the choice is made by the people who own it."],
        ["acceptable", "The 45 lakh, and a request to be let off the rest", "offered the safe saving and asked to be let off the rest", "That is honest, but Finance was not told what it would be risking by saying no."],
        ["weak", "The full 60 lakh, and a private hope that nothing breaks", "promised the whole saving and hoped that nothing would break", "The company would run its main service with a danger that only one person knew about."],
        ["harmful", "A higher budget to begin with, so that taking 15 percent off it changes nothing for the team", "raised the starting budget so that the cut would change nothing", "Finance relies on those figures, and trust lost there affects every later request."],
      ],
    },
    {
      skill: LEAD,
      topic: 3,
      prompt: "Rumours start in the team. What do you tell them, before Finance has answered?",
      when: "with rumours of cuts in the team and no answer yet from Finance",
      ask: "Tell us about a time your team was worried about jobs or money. What did you say before you knew the outcome?",
      explanation: "People fill silence with something worse. Saying what is known, what is open and when they will hear more is honest without promising anything.",
      options: [
        ["strongest", "What the target is, what you have proposed, what is still open, and when you will know", "told the team what was proposed, what was still open and when there would be an answer", "People can go on working when they know what is known and when they will hear more."],
        ["acceptable", "That a cut is being discussed and you will share it once it is settled", "said that a cut was being discussed and that news would follow", "It is truthful, and it leaves everybody free to imagine the worst."],
        ["weak", "Nothing for now, so as not to worry anyone", "said nothing so as not to worry anyone", "The rumours would do the telling, and the best people would start looking first."],
        ["harmful", "That nobody has anything to worry about", "assured the team that nobody had anything to worry about", "That was not in a lead's power to promise, and one departure would end the team's trust."],
      ],
    },
  ]
);

export const SUPPLIER = caseStudy(
  "managerial-supplier",
  "The supplier everyone depends on",
  "All text messages to drivers go through one supplier. It is cheap and has been reliable, with two failures of about an hour each this year. During each one, drivers missed their pick-ups. The supplier has just been bought by a company that also sells a product competing with yours. Your contract runs for eight more months.",
  [
    {
      skill: RISK,
      topic: 2,
      prompt: "What do you recommend?",
      when: "with all messages to drivers depending on one supplier that a competitor's owner has just bought",
      ask: "Which supplier could stop your present service tomorrow? What have you done about it?",
      explanation: "The risk is depending on one supplier, more than this supplier in particular. A second route, tested in use, protects drivers now and gives you a choice in eight months.",
      options: [
        ["strongest", "Add a second supplier for part of the messages now, and decide on the first in six months", "added a second supplier for part of the messages and left the final choice for later", "Drivers are protected now, and the company can bargain when the contract ends."],
        ["acceptable", "Ask the supplier for written assurances and prepare a plan for changing", "asked for written assurances and prepared a plan for changing supplier", "The preparation is useful, though drivers would still miss pick-ups at the next failure."],
        ["weak", "Wait until the contract ends, since the service has been good", "waited for the contract to end because the service had been good", "Past reliability was trusted after the owner and its interests had changed."],
        ["harmful", "Move everything to another supplier this month", "moved everything to another supplier within the month", "One single point of failure would replace another, in a hurry and without a trial."],
      ],
    },
    {
      skill: DESIGN,
      topic: 1,
      prompt: "The second supplier is chosen. How should the software use the two?",
      when: "deciding how the software should share messages between two suppliers",
      ask: "How do you know that your fallback works today? When was it last used?",
      explanation: "If both carry real messages every day, you know that both work. A supplier kept only for emergencies tends to fail when it is needed.",
      options: [
        ["strongest", "Send some messages through each every day, and shift all of them when one starts to fail", "sent real messages through both every day and shifted all of them when one began to fail", "The spare route is proven daily, so a failure at night needs nobody to be awake."],
        ["acceptable", "Use the first, and switch to the second by hand when an alert comes", "kept the first supplier and planned to switch by hand after an alert", "It works as long as somebody is awake, quick and sure of the steps."],
        ["weak", "Send every message through both, so that at least one arrives", "sent every message through both suppliers", "Drivers would receive everything twice, and the company would pay twice for the confusion."],
        ["harmful", "Keep the second one ready in the code and test it if it is ever needed", "left the second supplier in the code, to be tested when needed", "The first test would happen in the middle of an outage."],
      ],
    },
  ]
);

export const NEW_LANGUAGE = caseStudy(
  "managerial-new-tool",
  "The team wants a new language",
  "Four of your six engineers want to write the next service in a language only they know. They say it would run faster and make hiring more attractive. Today everything is in Python. The service will handle about 50 requests a second, and Python handles 400 in a similar service of yours. Two people share the on-call duty each week.",
  [
    {
      skill: "Technical judgement",
      topic: 1,
      prompt: "What do you decide?",
      when: "with most of the team keen to use a language that only some of them know",
      ask: "Tell us about a technology your team wanted and you turned down. What did you offer in its place?",
      explanation: "The service does not need the speed, and two of the six could not repair it at night. The wish to learn is real, and deserves a place where a mistake costs little.",
      options: [
        ["strongest", "Python for this service, and a small internal tool as a fair trial for the new language", "kept the known language for this service and gave the new one a fair trial on a small internal tool", "The people on call can repair what they run, and the wish to learn is taken seriously."],
        ["acceptable", "Python for this service, with the request numbers and the on-call reason explained to the team", "kept the known language and explained the reasons to the team", "The decision is sound and clearly explained, and the team's wish to learn is still waiting for an answer."],
        ["weak", "A vote in the team, since they are the ones who will work with it", "put it to a vote", "A majority would choose something that two colleagues could not repair at night."],
        ["harmful", "The new language, since saying no might make people leave", "agreed to the new language for fear that people might leave", "A calm week would be bought with a service that part of the team cannot support for years."],
      ],
    },
  ]
);

export const STRUGGLING = caseStudy(
  "managerial-struggling",
  "An engineer who has slowed down",
  "Rohan was one of your most dependable people. For two months his work has been late, and a colleague has twice finished it for him without telling you. In meetings he says that everything is fine. Reviews are in five weeks, and you have to propose a rating.",
  [
    {
      skill: LEAD,
      topic: 3,
      prompt: "What is your next step?",
      when: "with a dependable engineer late for two months and a review approaching",
      ask: "Tell us about a strong performer who slipped. What did you see first, and how soon did you speak?",
      explanation: "You do not know the reason yet. Speaking early, in private and about what you have seen gives him the chance to tell you, and leaves time to help before the review.",
      options: [
        ["strongest", "Talk with him alone this week about what you have seen, and ask what is behind it", "spoke with the engineer alone that week about what had been seen, and asked what lay behind it", "Facts and an open question, weeks before the review, leave time to help."],
        ["acceptable", "Give him smaller tasks for the next few weeks and see whether his work comes back on time", "handed over smaller tasks to see whether the work came back on time", "The load is lighter, but the reason stays unknown and the engineer may read it as a verdict."],
        ["weak", "Wait for the review, where there is time set aside for this", "waited for the review meeting", "Weeks that could have helped would pass, and the rating would come as a shock."],
        ["harmful", "Ask the colleague to keep covering, and lower his rating", "asked the colleague to keep covering and lowered the rating", "A person would be judged without a word being said, and a second one would carry the load in silence."],
      ],
    },
  ]
);

export const DRIVER_DATA = caseStudy(
  "managerial-customer-data",
  "A request from an important customer",
  "Your largest customer asks for a daily file with the names, phone numbers and routes of all drivers who serve them, \"to improve planning\". Most of these drivers work for smaller transport companies and agreed to share their details for deliveries. The account manager wants a yes today, since the renewal is next month.",
  [
    {
      skill: "Trust and the law",
      topic: 2,
      prompt: "What do you answer?",
      when: "asked by the largest customer for the names and phone numbers of drivers",
      ask: "When did you last say no to a customer about data? What did you offer them?",
      explanation: "The drivers agreed to one use and this is another. Planning needs times and capacity, not names and numbers, so there is a way to help without breaking that agreement.",
      options: [
        ["strongest", "Offer routes and capacity without names, and ask what they plan with it before anything more", "offered routes and capacity without names and asked what the customer plans with them", "The planning need is met, and the drivers' trust and the law are both respected."],
        ["acceptable", "Say that it must be checked with the privacy lead first, and give them a date for the full answer", "sent the request to the privacy lead and gave the customer a date for the answer", "This is careful and correct, although the customer hears nothing yet that would help with planning."],
        ["weak", "Say no and point to the privacy rules", "refused and pointed to the privacy rules", "The drivers are protected, but an important customer is left with a closed door just before a renewal."],
        ["harmful", "Send the file, and write the agreement later", "sent the file and left the agreement for later", "Private details of people who never agreed to it would be out, and that cannot be undone."],
      ],
    },
  ]
);

const LATE_POSITIONS = caseStudy(
  "managerial-late-positions",
  "Twenty-five minutes behind",
  "4,000 vans send their position every ten seconds. The messages go through a queue to a Python service, which writes them to PostgreSQL one by one, and customers see them on a map. The same messages record arrivals, which are billed. On Monday a new customer brought 1,300 of these vans. Since then the map is 25 minutes behind at noon and catches up by the evening.",
  [
    {
      skill: QUEUES, topic: 0, prompt: "What do you do at noon today?",
      when: "with a queue of vehicle positions falling behind each day at noon",
      ask: "Tell us about a queue that filled faster than it was emptied. What did you do first?",
      explanation: "An old position is worth nothing once a newer one exists, but an arrival must never be lost. Skipping only the outdated positions, with the work split by van, keeps each van's messages in order.",
      options: [
        ["strongest", "Skip positions that are out of date, keep all arrivals, and split the work by van", "skipped outdated positions, kept every arrival and split the work by van", "The map is current again within minutes, and nothing that is billed gets lost."],
        ["acceptable", "Start three more copies of the service on the same queue", "started more copies of the service on the same queue", "The queue empties sooner, though an older position may now overwrite a newer one."],
        ["weak", "Leave it, since the service catches up every evening by itself", "left it because it catches up in the evening", "Customers would look for their vans in the wrong street at the busiest hour."],
        ["harmful", "Empty the queue, so that the map starts afresh", "emptied the queue to start afresh", "Arrivals that customers are billed for would be thrown away with the old positions."],
      ],
    },
    {
      skill: PYTHON, topic: 1, prompt: "For every message, the Python service opens a connection to the database, writes one row and closes the connection. Which change helps most?",
      when: "reading a Python service that opens a connection for every message",
      ask: "How did you find out where a slow Python service spent its time?",
      explanation: "Nearly all the time goes into opening connections and waiting for single writes. Keeping connections and writing a few hundred rows at once removes both.",
      options: [
        ["strongest", "Keep a few connections open, and write several hundred rows at a time", "kept connections open and wrote rows in groups", "The waiting is removed where it arises, and the service can carry several times the load."],
        ["acceptable", "Open one connection at the start, and go on writing row by row", "kept one connection open and went on writing single rows", "Half of the waiting is gone, which may last until the next large customer."],
        ["weak", "Run the loop in many threads, so that Python can calculate faster", "ran the loop in many threads to calculate faster", "The service hardly calculates at all, and the database would only see more connections."],
        ["harmful", "Ignore any error inside the loop, so that it never has to stop", "ignored every error inside the loop", "Messages would vanish without a trace, arrivals among them."],
      ],
    },
    {
      skill: "Device data", topic: 2, prompt: "About 200 vans report positions in the middle of the ocean, or a time that lies in the future. How do you treat such messages?",
      when: "with devices reporting impossible places and times",
      ask: "What was the strangest thing a device ever sent you, and what did your system do with it?",
      explanation: "Devices lose their signal and their clocks. Checking on arrival and keeping the odd messages apart protects customers and shows which devices need repair.",
      options: [
        ["strongest", "Check place and time on arrival, keep the odd ones apart, and look for what the devices share", "checked place and time on arrival and looked for what the faulty devices share", "Customers see nothing false, and the cause can be repaired in the vans."],
        ["acceptable", "Throw impossible messages away on arrival, and count how many there are", "threw impossible messages away and counted them", "The map is clean, and nothing is left from which the cause could be learned."],
        ["weak", "Hide vans on the map while they appear to be at sea", "hid the vans on the map", "The screen would look right while the wrong data went on into bills and reports."],
        ["harmful", "Replace a wrong time with the time of arrival", "replaced wrong times with the time of arrival", "A position from an hour ago would look current, and nobody could tell the two apart later."],
      ],
    },
    {
      skill: "Clear writing", topic: 3, prompt: "On Friday you write one page about the week, for customers and for your own team. What is it built around?",
      when: "writing one page about a week of delays for customers and the team",
      ask: "What do you write first when you report on something that went wrong?",
      explanation: "Both groups want to know what happened to customers, why, and what will be different. A date for each change is what makes it believable.",
      options: [
        ["strongest", "What customers saw, for how long, why, and what will change by which date", "built it around what customers saw, why, and what will change by when", "One page serves both groups, and anyone can check later whether it was kept."],
        ["acceptable", "A list of what was done on each day from Monday to Friday", "listed what was done on each day", "It is accurate, and readers have to find out for themselves whether the problem is solved."],
        ["weak", "How the queue, the service and the database work together", "explained how the parts of the system work together", "The team knows it, and customers did not ask."],
        ["harmful", "The new customer, named as the reason for the delays", "named the new customer as the reason", "One customer would be blamed before the others for something the team had not planned for."],
      ],
    },
  ]
);

const NOBODYS_SERVICE = caseStudy(
  "managerial-nobodys-service",
  "The service that belongs to nobody",
  "A small service sends customers the hour of their delivery by text message. The person who wrote it has left, and it is on no team's list. It failed twice this month, both times at night. Your engineer on call repaired it each time \"as a favour\". Three other teams use its messages.",
  [
    {
      skill: "Ownership", topic: 3, prompt: "What do you do?",
      when: "with a failing service that is on no team's list",
      ask: "Tell us about something you took on although it was not yours. How did it end?",
      explanation: "Customers depend on it tonight, so someone has to hold it now. Saying so openly, with a date for a lasting answer, keeps a favour from becoming a silent duty.",
      options: [
        ["strongest", "Take it on for now, tell the other teams, and agree within two weeks on who keeps it", "took it on for the moment and set a date for agreeing on an owner", "Customers are covered from today, and the question of who keeps it cannot be forgotten."],
        ["acceptable", "Bring it to the next meeting of the team leads, and ask who will take it", "brought it to the next meeting of team leads", "The right people will talk about it, and until then a third failure would find nobody."],
        ["weak", "Write down how the engineer repaired it, for the next time", "wrote down how it had been repaired", "The next repair will be quicker, and it will still be somebody's favour."],
        ["harmful", "Tell your engineer to leave it alone, since it belongs to nobody in your team", "told the engineer to leave it alone", "Customers would wait at home for a message that never came."],
      ],
    },
  ]
);

export const MANAGERIAL_ENGINEERING = buildPaper("managerial-engineering", "Senior Backend Engineer, Managerial", [
  "A lead engineer sets the limits that other people's work runs into, so sound technical basics matter here even on days without any code to write.",
  "Much of this job is deciding quickly with half the facts, while a team and its customers wait for the answer.",
  "The person in this post spends the company's money and trust, often in rooms where nobody else understands the system.",
  "What this role delivers is delivered by other people, so its results depend on order, on honesty and on how the team is treated.",
], [
  ERROR_BUDGET, AT_LEAST_ONCE, REPORTS_SLOW_ORDERS, SPLIT_SERVICES, HOURLY_COPY, MANAGED_QUEUE, TEAM_HEALTH, FOUR_PROJECTS, UNTRIED_BACKUP, SLOW_PARTNER,
  OUTAGE, PROMISE, TWO_ENGINEERS, LATE_POSITIONS, NOBODYS_SERVICE, NEW_LANGUAGE, STRUGGLING, DRIVER_DATA,
]);
