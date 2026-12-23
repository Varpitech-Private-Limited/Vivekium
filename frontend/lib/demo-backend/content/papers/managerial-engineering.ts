// Managerial, IT: a senior backend engineer who runs a team's direction. Ten
// conceptual and twenty case questions that ask for judgement: what to
// protect, what to trade away, who carries the risk and what it is worth.
import { buildPaper, caseStudy, concept } from "./types";

const DESIGN = "System design";
const QUEUES = "Event queues";
const DATA = "PostgreSQL";
const PYTHON = "Python";
const LEAD = "Leading people";
const PLAN = "Planning and priorities";
const RISK = "Risk and resilience";
const MONEY = "Money and value";

export const MANAGERIAL_ENGINEERING = buildPaper("managerial-engineering", "Senior Backend Engineer, Managerial", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: RISK,
      topic: 0,
      prompt: "A service promises to answer 99.9 percent of requests each month. By the 10th, it has used up nine tenths of the failures that promise allows. What should that change?",
      explanation: "The allowance exists to be spent on change. When little is left, the team slows risky releases and works on stability until it recovers.",
    },
    [["Risky releases pause while the team works on what caused the failures", "Uses the target to steer the work"]],
    [
      ["Nothing, since the promise has not been broken yet", "Watches the limit and does not manage towards it"],
      ["The promise to customers is lowered to 99.5 percent for the rest of the month", "Moves the target to suit the result"],
      ["All releases stop until the end of the quarter", "Answers a signal with more force than it needs"],
    ]
  ),
  concept(
    {
      skill: QUEUES,
      topic: 0,
      prompt: "A queue promises to deliver each message at least once. Two teams will build on it. What must the design of every consumer allow for?",
      explanation: "At least once means that a message can come twice, and retries can change the order. A consumer must give the same result either way.",
    },
    [
      ["The same message may be handled more than once", "Designs for repeats from the start"],
      ["Messages may arrive in a different order after a retry", "Knows what a retry does to order"],
    ],
    [
      ["A message is lost if the consumer restarts while handling it", "Misreads what at least once protects against"],
      ["The queue waits for every consumer before accepting new messages", "Ties the sender to the speed of the slowest reader"],
    ]
  ),
  concept(
    {
      skill: DATA,
      topic: 0,
      prompt: "Reports for managers slow down the same PostgreSQL database that takes orders. Reports may be a few minutes old. Which direction fits best for the next two years?",
      explanation: "A replica keeps heavy reads away from orders and accepts the delay the business has already accepted. It is far smaller than a second platform.",
    },
    [["Send the reports to a read replica and watch how far it falls behind", "Separates the loads at the lowest lasting cost"]],
    [
      ["Buy the largest database server on offer and keep everything in one database", "Buys time without separating the two uses"],
      ["Build a data platform with its own team before the next peak", "Answers a small need with a large commitment"],
      ["Ask managers to run their reports only after 8 pm", "Moves the cost to the people the reports are for"],
    ]
  ),
  concept(
    {
      skill: DESIGN,
      topic: 0,
      prompt: "Which are sound reasons to split one application into several services?",
      explanation: "Separate release schedules and very different load are lasting forces that a split serves. Fashion and a slow query are not solved by one.",
    },
    [
      ["Two teams keep waiting for each other to release", "Sees structure as a way to free teams"],
      ["One part needs twenty times the capacity of the rest", "Splits where the needs really differ"],
    ],
    [
      ["Most companies of the same size have already done so", "Follows others in place of a reason"],
      ["One slow query makes several pages slow", "Uses a large change for a local fault"],
    ]
  ),
  concept(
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
      explanation: "Orders that arrive while it sends are marked as synced without ever being sent. The longer a run takes, the more are lost, so growth turns a rare fault into a steady one.",
    },
    [["Orders that arrive during a run are marked as sent and never are", "Finds the silent loss before the slow part"]],
    [
      ["The loop is slow, so the job should be written in a faster language first", "Looks at speed and misses the lost orders"],
      ["`SELECT *` reads more columns than the partner needs", "Names an untidy detail, not the limit"],
      ["The partner receives orders in the wrong sequence", "Assumes a promise the job never made"],
    ]
  ),
  concept(
    {
      skill: MONEY,
      topic: 2,
      prompt: "A managed queue costs 9 lakh rupees a year. Running your own costs 2 lakh in servers and about a quarter of one engineer. The engineer costs 40 lakh a year. Which comparison is fair?",
      explanation: "A quarter of 40 lakh is 10 lakh. With the servers, running it yourself costs about 12 lakh and takes attention away from the product.",
    },
    [["About 12 lakh against 9 lakh, before counting the attention it takes", "Counts people's time as money"]],
    [
      ["2 lakh against 9 lakh, since the engineer is employed anyway", "Treats time already paid for as free"],
      ["42 lakh against 9 lakh, since the engineer has to be paid", "Charges the whole person to a quarter of the work"],
      ["They cannot be compared, since one is a member of staff and one is a service", "Gives up on a comparison that managers must make"],
    ]
  ),
  concept(
    {
      skill: LEAD,
      topic: 3,
      prompt: "What tells you most about whether a team is healthy enough to take on a harder goal?",
      explanation: "A team that says early when something is slipping can be trusted with risk. Activity counts and long hours can look fine right up to the failure.",
    },
    [["People raise problems early, and plans change because of it", "Looks at whether bad news travels"]],
    [
      ["The number of changes released each week is rising", "Counts activity in place of outcome"],
      ["Nobody has disagreed with the plan in a planning meeting this quarter", "Mistakes silence for agreement"],
      ["The team often stays late to finish what it promised", "Reads strain as commitment"],
    ]
  ),
  concept(
    {
      skill: PLAN,
      topic: 3,
      prompt: "Four projects compete for one team. Which facts matter most in choosing the order?",
      explanation: "What a delay costs and how much work each needs decide the order together. Age on the list and the rank of the sponsor say nothing about value.",
    },
    [
      ["What each month of delay costs the customer or the company", "Puts a value on time"],
      ["How much of the team each project takes, and for how long", "Weighs value against what it uses up"],
    ],
    [
      ["Which of them has been on the list the longest", "Lets age stand in for importance"],
      ["Which of them was asked for by the most senior person", "Lets rank stand in for value"],
    ]
  ),
  concept(
    {
      skill: RISK,
      topic: 1,
      prompt: "A backup of the main database runs every night, and the job has reported success for two years. What do you still not know?",
      explanation: "A backup proves itself only when it is restored. Until that is tried and timed, nobody knows whether it works or how long the company would be down.",
    },
    [["Whether it can be restored, and how long that would take", "Asks for proof of the outcome, not the task"]],
    [
      ["Whether the database is large enough to need a backup", "Questions the wrong thing"],
      ["Whether the job could run faster on a newer server", "Tunes something before knowing that it works"],
      ["Nothing important, since two years of success is strong evidence", "Takes a finished job as a working result"],
    ]
  ),
  concept(
    {
      skill: DESIGN,
      topic: 1,
      prompt: "Your service calls a partner's service that sometimes takes 30 seconds to answer. During those minutes, your own service stops answering everyone. What is the main fault in your design?",
      explanation: "Waiting calls hold on to threads and connections until none are left. A short time limit and a cap on waiting calls keep a partner's trouble from becoming yours.",
    },
    [["Calls to the partner can use up everything your service needs to answer others", "Sees how one slow part takes down the rest"]],
    [
      ["The partner was chosen without checking how fast it is", "Moves the fault outside the design"],
      ["Your service does not try the failed calls to the partner again quickly enough to recover", "Would add load at the worst moment"],
      ["Your service runs on too few servers for the number of users", "Adds capacity that a slow partner would use up too"],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "managerial-outage",
    "The morning the bookings stopped",
    "You lead six engineers who run the booking service of a logistics software company. At 9:20 am on a Monday, bookings begin to fail for about a third of customers. A release went out at 9:05. Undoing it takes ten minutes, and it would also undo a price change that Sales promised to the largest customer for today.\n\nYour most experienced engineer believes the release is not the cause and wants thirty minutes to prove it. The support team already has 140 open messages. The head of Sales is calling you.",
    [
      {
        skill: RISK,
        topic: 1,
        prompt: "What do you decide at 9:25?",
        explanation: "The harm grows every minute and undoing is quick and safe. If the engineer is right, ten minutes are lost. If he is wrong, thirty minutes of failures are avoided.",
        options: [
          ["strongest", "Undo the release now, and let him go on looking for the cause while it happens", "Stops the harm first and keeps the search going"],
          ["acceptable", "Give him ten minutes to look for the cause, then undo the release unless he has proof", "Sets a limit, at the price of ten more bad minutes"],
          ["weak", "Wait for the thirty minutes, since he knows the system best", "Lets confidence outrank the customers' harm"],
          ["harmful", "Restart every server and see whether the failures stop", "May add a second failure and destroys the evidence"],
        ],
      },
      {
        skill: "Speaking under pressure",
        topic: 2,
        prompt: "What do you tell the head of Sales?",
        explanation: "He has a customer to face. What is affected, what it means for his promise and when he hears more let him act. A guess about the cause does not.",
        options: [
          ["strongest", "A third of bookings fail, the undo takes the price change with it, and you will call at 9:45", "Gives the effect, the cost to him and the next word"],
          ["acceptable", "There is a fault, the team is on it, and you will call when it is fixed", "True, and leaves him without what he needs"],
          ["weak", "He should ask Support, since you have to concentrate on the repair", "Protects your time and loses his trust"],
          ["harmful", "It is a small fault and the price change will be live today as promised", "Makes a second promise you may have to break"],
        ],
      },
      {
        skill: LEAD,
        topic: 3,
        prompt: "Bookings are back at 9:40. The cause was in the release after all: a check that your engineer had approved. How do you handle the review?",
        explanation: "The question that helps is why a careful person could approve it and nothing caught it. If people are blamed, the next review learns less.",
        options: [
          ["strongest", "Ask what made the mistake easy to miss, and have him help design the check that finds it", "Looks for the gap in the system and keeps his trust"],
          ["acceptable", "Write the review yourself and leave his name out of it", "Spares him, and loses what he knows"],
          ["weak", "Decide that two people must approve every release from now on", "Slows everything without knowing it would have helped"],
          ["harmful", "Take away his right to approve until he has shown more care", "Teaches the team to hide mistakes"],
        ],
      },
      {
        skill: MONEY,
        topic: 2,
        prompt: "A month later you may choose one lasting investment. Failures after releases cost about 20 lakh rupees last year, in four events, and each was noticed first by customers. Which do you choose?",
        explanation: "The cost comes from every customer being hit and from learning it late. Releasing to a few first, with an automatic undo, shrinks both.",
        options: [
          ["strongest", "Releases that go to one customer in twenty first and undo themselves when errors rise", "Cuts both how many are hit and for how long"],
          ["acceptable", "Alerts that tell the team about failed bookings within one minute, at any hour of the day", "Shortens each event and still hits everyone"],
          ["weak", "A larger set of tests that must pass before each release", "Prevents some of them, at a cost to every release"],
          ["harmful", "One release a month, so that there are fewer chances to fail", "Makes each release larger and more dangerous"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-promise",
    "A promise made without you",
    "Sales has signed a contract worth 1.8 crore rupees a year. It promises live vehicle tracking by 1 March, ten weeks away. Your team learns this from the announcement. Your own estimate for the full feature is eighteen weeks.\n\nThe team is half way through replacing an old payment component whose supplier ends support on 30 April. The customer's operations head is known to be reasonable, and to dislike surprises.",
    [
      {
        skill: PLAN,
        topic: 2,
        prompt: "What do you do in the first week?",
        explanation: "\"Live tracking\" can mean many things. What the customer needs on 1 March decides whether this is a crisis or a plan, and nobody has asked yet.",
        options: [
          ["strongest", "Meet the customer with Sales to learn what they must be able to do on 1 March", "Finds the real need behind the promise"],
          ["acceptable", "Work out what could be ready in ten weeks and take it to Sales", "Offers a way forward, based on a guess at the need"],
          ["weak", "Explain to your director that eighteen weeks is the estimate and cannot change", "Is right about the number and stuck on it"],
          ["harmful", "Accept the date and tell the team they will have to find a way", "Passes the problem to people who cannot solve it"],
        ],
      },
      {
        skill: DESIGN,
        topic: 1,
        prompt: "The customer needs to know, within five minutes, which trucks will miss their slot. A map can wait. How do you shape the first release?",
        explanation: "A late alert answers the need with a fraction of the work, and the event flow behind it is the one the full feature will use.",
        options: [
          ["strongest", "Take in positions as events and send late alerts first, so the map can use the same events later", "Meets the need early and builds what comes next"],
          ["acceptable", "Have the customer's system ask yours for late trucks every five minutes", "Meets the need with work that will be replaced"],
          ["weak", "Build the map first, since it is what the contract describes", "Follows the words and misses the need"],
          ["harmful", "Let dispatchers type in positions and present it as live tracking", "Gives the customer a false picture"],
        ],
      },
      {
        skill: PLAN,
        topic: 3,
        prompt: "The payment component must still be replaced by 30 April. The team can do one of the two well at a time. What do you propose?",
        explanation: "Both dates are real. Finishing the alerts first leaves eight weeks for the replacement, if the riskiest part is tested now so that nothing about it comes as a surprise.",
        options: [
          ["strongest", "Alerts to 1 March, then the replacement, with its riskiest part tried out now by one person", "Orders the work by date and lowers the later risk early"],
          ["acceptable", "Ask for a contractor to finish the payment replacement while the team builds the alerts for March", "Keeps both going, with time lost to explaining"],
          ["weak", "Split the team evenly and move both forward together", "Looks fair and puts both dates at risk"],
          ["harmful", "Let the component run past its end date and say nothing about it", "Takes a risk for the company without telling it"],
        ],
      },
      {
        skill: "Working across teams",
        topic: 3,
        prompt: "The alerts are live on 26 February. How do you keep this from happening with the next contract?",
        explanation: "Sales needs a quick answer while it is negotiating. A named engineer who gives a range within two days makes asking easier than guessing.",
        options: [
          ["strongest", "Agree with Sales that a named engineer gives a range within two days for any dated promise", "Makes the right path the easy one"],
          ["acceptable", "Give Sales a list of what the team can deliver this year, and renew it monthly", "Helps, until a customer asks for something else"],
          ["weak", "Ask your director to remind Sales to involve engineering", "Hopes that a reminder will change a habit"],
          ["harmful", "Require your signature on every contract from now on", "Makes you the reason that deals are slow"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-two-engineers",
    "Two good engineers and one design",
    "Asha and Vikram have disagreed for three weeks about how to store shipment history. Asha wants to keep every event for ever, and Vikram wants to keep only the latest state. Both have good arguments, and both have stopped replying in the shared document. Two other engineers cannot start their work until this is settled.\n\nAuditors ask about shipments up to three years back, about ten times a year. Customers look at the latest state thousands of times a day.",
    [
      {
        skill: LEAD,
        topic: 3,
        prompt: "How do you move this forward?",
        explanation: "They are arguing about answers and have not agreed on the question. Settling the needs together, with a date for the decision, gives the design something to be judged against.",
        options: [
          ["strongest", "Meet with both, agree on the needs first, and decide by Thursday if they have not", "Separates needs from positions and sets an end"],
          ["acceptable", "Read both arguments again tonight and announce your decision tomorrow, with your reasons", "Ends the wait, and may end their interest as well"],
          ["weak", "Give them another week, since they are close to the subject", "Lets two others wait for a talk that has stopped"],
          ["harmful", "Let each build their own version and see which one wins", "Pays twice and turns a disagreement into a contest"],
        ],
      },
      {
        skill: DATA,
        topic: 1,
        prompt: "Which design serves the needs in the situation?",
        explanation: "The two needs are different, so each gets what suits it. Events answer the auditors, and a small current table answers the customers quickly.",
        options: [
          ["strongest", "Keep events for three years and a table of the latest state that is built from them", "Meets both needs, with one source of truth"],
          ["acceptable", "Keep events for three years and work out the latest state from them each time it is read", "Correct, and slow on the path that is used most"],
          ["weak", "Keep the latest state, and add a log that people can search when auditors ask", "Rests an audit on something not made for it"],
          ["harmful", "Keep the latest state only, since audits come up just ten times a year", "Drops an obligation because it is rare"],
        ],
      },
      {
        skill: LEAD,
        topic: 3,
        prompt: "The decision leans towards Asha's idea. Vikram does good work and has gone quiet. What do you do?",
        explanation: "His concern about cost was real and shaped the result. Saying so in private, and giving him a part where it matters, is honest and keeps him in the work.",
        options: [
          ["strongest", "Speak with him alone, say what his argument changed, and ask him to own the three-year limit", "Names his real part in it and gives him ownership"],
          ["acceptable", "Ask him in your next one-to-one how he feels about the decision", "Opens the door, a little late"],
          ["weak", "Give him some time, since people get over these things", "Leaves a silence that can harden"],
          ["harmful", "Promise him that the next design decision will go his way", "Turns technical decisions into favours"],
        ],
      },
      {
        skill: RISK,
        topic: 2,
        prompt: "Six months later the event table is growing twice as fast as planned. What do you look at first?",
        explanation: "Growth that beats the plan has a cause. If one source writes events that nobody needs, stopping it is cheaper than any amount of storage.",
        options: [
          ["strongest", "Which kinds of events make up the growth, and whether anyone reads them", "Looks for the cause before paying for it"],
          ["acceptable", "How to move events older than a year to cheaper storage", "Lowers the cost and leaves the growth"],
          ["weak", "The price of a larger database for the next two years", "Pays for growth without knowing what it is"],
          ["harmful", "Cutting the three years to one now, and telling the auditors about it later", "Breaks an obligation to save space"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-budget",
    "Fifteen percent less",
    "Finance asks every team to cut next year's spending by 15 percent. Your budget is 4 crore rupees: 2.8 crore for people, 90 lakh for cloud services and 30 lakh for tools. One engineer is leaving in March, and that position costs 36 lakh a year.\n\nA quick look at the cloud bill shows test environments that run day and night, and data copies nobody can explain. Your team's service carries 70 percent of the company's revenue.",
    [
      {
        skill: MONEY,
        topic: 2,
        prompt: "The target is 60 lakh. Where do you look first?",
        explanation: "Test systems that run at night and copies nobody can explain cost money and give nothing back. That is the saving with the least harm.",
        options: [
          ["strongest", "Cloud waste first, then tools, and the open position only for what is still missing", "Cuts what gives no value before what does"],
          ["acceptable", "Do not replace the engineer who is leaving in March, and find the rest in the cloud bill", "Reaches the target, with a cost to the team"],
          ["weak", "Take 15 percent off each line, so that the cut is fair", "Treats waste and need alike"],
          ["harmful", "Drop the second data centre, since it was not needed this year", "Saves money on the thing that protects the revenue"],
        ],
      },
      {
        skill: "Speaking with leaders",
        topic: 2,
        prompt: "You find 45 lakh without harm. The last 15 lakh would mean fewer people on call for the main service. What do you take to Finance?",
        explanation: "Finance can weigh a risk only if it is told in its own terms. A clear offer, with the choice and its price, lets the company decide with open eyes.",
        options: [
          ["strongest", "The 45 lakh, and what the last 15 would put at risk in revenue, for them to decide", "Gives the decision to its owner, with the facts"],
          ["acceptable", "The 45 lakh, and a request to be let off the rest", "Honest, and leaves out what they need to weigh"],
          ["weak", "The full 60 lakh, and a private hope that nothing breaks", "Accepts a risk the company does not know about"],
          ["harmful", "A higher budget to begin with, so that taking 15 percent off it changes nothing for the team", "Misleads the people who rely on your figures"],
        ],
      },
      {
        skill: LEAD,
        topic: 3,
        prompt: "Rumours start in the team. What do you tell them, before Finance has answered?",
        explanation: "People fill silence with something worse. Saying what is known, what is open and when they will hear more is honest without promising anything.",
        options: [
          ["strongest", "What the target is, what you have proposed, what is still open, and when you will know", "Treats people as adults and gives them a date"],
          ["acceptable", "That a cut is being discussed and you will share it once it is settled", "True, and leaves room for the worst guesses"],
          ["weak", "Nothing for now, so as not to worry anyone", "Leaves the rumours to do the telling"],
          ["harmful", "That nobody has anything to worry about", "Promises what is not yours to promise"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-supplier",
    "The supplier everyone depends on",
    "All text messages to drivers go through one supplier. It is cheap and has been reliable, with two failures of about an hour each this year. During each one, drivers missed their pick-ups. The supplier has just been bought by a company that also sells a product competing with yours. Your contract runs for eight more months.",
    [
      {
        skill: RISK,
        topic: 2,
        prompt: "What do you recommend?",
        explanation: "The risk is depending on one supplier, more than this supplier in particular. A second route, tested in use, protects drivers now and gives you a choice in eight months.",
        options: [
          ["strongest", "Add a second supplier for part of the messages now, and decide on the first in six months", "Lowers the risk while keeping the options open"],
          ["acceptable", "Ask the supplier for written assurances and prepare a plan for changing", "Gets ready, and leaves drivers exposed until then"],
          ["weak", "Wait until the contract ends, since the service has been good", "Trusts the past after the facts have changed"],
          ["harmful", "Move everything to another supplier this month", "Swaps one single point of failure for another, in a hurry"],
        ],
      },
      {
        skill: DESIGN,
        topic: 1,
        prompt: "The second supplier is chosen. How should the software use the two?",
        explanation: "If both carry real messages every day, you know that both work. A supplier kept only for emergencies tends to fail when it is needed.",
        options: [
          ["strongest", "Send some messages through each every day, and shift all of them when one starts to fail", "Keeps the spare route proven by daily use"],
          ["acceptable", "Use the first, and switch to the second by hand when an alert comes", "Works if somebody is awake and quick"],
          ["weak", "Send every message through both, so that at least one arrives", "Doubles the cost and confuses the drivers"],
          ["harmful", "Keep the second one ready in the code and test it if it is ever needed", "Relies on something nobody has seen working"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-new-tool",
    "The team wants a new language",
    "Four of your six engineers want to write the next service in a language only they know. They say it would run faster and make hiring more attractive. Today everything is in Python. The service will handle about 50 requests a second, and Python handles 400 in a similar service of yours. Two people share the on-call duty each week.",
    [
      {
        skill: "Technical judgement",
        topic: 1,
        prompt: "What do you decide?",
        explanation: "The service does not need the speed, and two of the six could not repair it at night. The wish to learn is real, and deserves a place where a mistake costs little.",
        options: [
          ["strongest", "Python for this service, and a small internal tool as a fair trial for the new language", "Fits the choice to the need and respects the wish"],
          ["acceptable", "Python for this service, with the request numbers and the on-call reason explained to the team", "A sound decision that leaves the wish unanswered"],
          ["weak", "A vote in the team, since they are the ones who will work with it", "Lets a majority decide what all six must carry"],
          ["harmful", "The new language, since saying no might make people leave", "Buys calm today with a burden for years"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-struggling",
    "An engineer who has slowed down",
    "Rohan was one of your most dependable people. For two months his work has been late, and a colleague has twice finished it for him without telling you. In meetings he says that everything is fine. Reviews are in five weeks, and you have to propose a rating.",
    [
      {
        skill: LEAD,
        topic: 3,
        prompt: "What is your next step?",
        explanation: "You do not know the reason yet. Speaking early, in private and about what you have seen gives him the chance to tell you, and leaves time to help before the review.",
        options: [
          ["strongest", "Talk with him alone this week about what you have seen, and ask what is behind it", "Acts early, with facts and an open question"],
          ["acceptable", "Give him smaller tasks for the next few weeks and see whether his work comes back on time", "Eases the load, on a guess about the cause"],
          ["weak", "Wait for the review, where there is time set aside for this", "Lets five weeks pass that could have helped"],
          ["harmful", "Ask the colleague to keep covering, and lower his rating", "Decides about him without speaking to him"],
        ],
      },
    ]
  ),
  caseStudy(
    "managerial-customer-data",
    "A request from an important customer",
    "Your largest customer asks for a daily file with the names, phone numbers and routes of all drivers who serve them, \"to improve planning\". Most of these drivers work for smaller transport companies and agreed to share their details for deliveries. The account manager wants a yes today, since the renewal is next month.",
    [
      {
        skill: "Trust and the law",
        topic: 2,
        prompt: "What do you answer?",
        explanation: "The drivers agreed to one use and this is another. Planning needs times and capacity, not names and numbers, so there is a way to help without breaking that agreement.",
        options: [
          ["strongest", "Offer routes and capacity without names, and ask what they plan with it before anything more", "Serves the need and keeps faith with the drivers"],
          ["acceptable", "Say that it must be checked with the privacy lead first, and give them a date for the full answer", "Careful and correct, without a way to help yet"],
          ["weak", "Say no and point to the privacy rules", "Protects the drivers and closes the conversation"],
          ["harmful", "Send the file, and write the agreement later", "Shares people's details without their consent"],
        ],
      },
    ]
  ),
]);
