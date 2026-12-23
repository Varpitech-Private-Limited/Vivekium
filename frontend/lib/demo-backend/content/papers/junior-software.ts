// Junior, IT, for software roles other than frontend: QA, backend, mobile and
// platform. Fifteen conceptual, thirteen case and two coding questions about
// testing, services, data, and finding out why something failed.
import { GENERATED_CODE_CASE, REVIEW_CASE, SAVE_FAILS } from "./shared";
import { buildPaper, caseStudy, coding, concept } from "./types";

const TEST = "Test automation";
const PLAYWRIGHT = "Playwright";
const API = "API testing";
const DATA = "Databases";
const FAULT = "Diagnosing a fault";
const SAFE = "Security in daily work";
const CODE = "Reading and writing code";

// ── Conceptual ───────────────────────────────────────────────────────────

export const THREE_WEIGHTS = concept(
  {
    skill: TEST,
    prompt: "A parcel of up to 20 kg is \"standard\", and anything above that is \"heavy\". You may test three weights. Which three tell you most?",
    when: "asked for the few weights that best test a limit between standard and heavy parcels",
    ask: "How do you choose what to test when you cannot test everything? Take a rule from your last project.",
    explanation: "Mistakes in a rule like this sit at its edge. Testing just below, exactly at and just above 20 kg shows whether the comparison is right.",
  },
  [["19.9 kg, 20 kg and 20.1 kg", "tested just below, exactly at and just above the limit", "Mistakes in a rule sit at its edge, and that is where these few tests go."]],
  [
    ["1 kg, 10 kg and 19 kg, since most of the parcels weigh less than 20 kg", "chose three ordinary weights well below the limit", "All three tests would pass even if the rule for heavy parcels were wrong."],
    ["5 kg, 50 kg and 500 kg, to cover a wide range", "chose weights spread over a very wide range", "The range looks thorough, and a wrong comparison at the limit would still get through."],
    ["20 kg three times, to be sure that the answer is stable", "repeated the exact limit several times", "One point would be proven again and again while both sides of it stayed untested."],
  ]
);

export const FIXED_WAIT = concept(
  {
    skill: PLAYWRIGHT,
    prompt: "A Playwright test clicks Save, calls `page.waitForTimeout(2000)` and then looks for the message \"Saved\". It fails about one time in five. What fixes the cause?",
    when: "asked to repair an automated check that fails now and then after a fixed pause",
    ask: "Tell us about a test that failed only sometimes. What was the real cause?",
    explanation: "Saving sometimes takes longer than two seconds. Waiting for the message itself, up to a sensible limit, takes as long as needed and no longer.",
  },
  [["Use `await expect(message).toBeVisible()`, which waits for the message up to a limit", "waited for the message itself, up to a sensible limit", "The check takes as long as it needs and no longer, so a failure means something again."]],
  [
    ["Run the check up to five times and count it as passed if it passes once", "repeated the check until it passed once", "Real faults would be hidden together with the false ones."],
    ["Raise the wait from two seconds to ten seconds in this check and in all the others", "made the pause longer in every check", "Every run would be slower, and a busy day would still bring the failures back."],
    ["Remove the check, since the button works by hand", "removed the check because the button works by hand", "The next fault in saving would be found by a customer."],
  ]
);

export const TRUSTED_API_CHECK = concept(
  {
    skill: API,
    prompt: "Which of these make an automated check of an API more trustworthy?",
    when: "asked what makes an automated check of a service worth trusting",
    ask: "How do you keep one automated test from breaking another? Show us with one you wrote.",
    explanation: "A check that brings its own data and looks at what came back fails only for a real reason. One that depends on another check, or on luck, does not.",
  },
  [
    ["It creates the data it needs and removes it afterwards", "had each check create its own data and clear it away afterwards", "One failure then points at one cause, and nobody has to untangle a chain."],
    ["It compares the contents of the answer, not only the status code", "compared the contents of the answer as well as its status", "A wrong answer that looks successful is caught before it reaches a customer."],
  ],
  [
    ["It runs only after another check has created an order", "let the check depend on an order created by another check", "A single failure would look like many, and an hour would go into finding the first."],
    ["It ignores answers that take a long time", "ignored answers that take a long time", "The slow cases are the ones customers complain about, and they would never be seen."],
  ]
);

export const MISSING_POSTCODE = concept(
  {
    skill: API,
    prompt: "A client sends an order without a postcode, which is required. What should the API answer?",
    when: "asked how a service should answer an order that lacks a required postcode",
    ask: "What does a good error message from a service contain? Show us one that you wrote or improved.",
    explanation: "The mistake is in the request, so the status belongs in the 400 range. Naming the field lets the client put it right without asking anybody.",
  },
  [["A 400-range status and a message that names the missing field", "reported a mistake in the request and named the missing field", "The other side can correct it without calling anybody, which saves both teams a day."]],
  [
    ["A 500 status, since the order could not be processed by the server", "reported it as a failure of the server", "Our own team would be woken for a mistake that the client could have corrected."],
    ["A 200 status with an empty body", "answered that all was well with an empty reply", "The client would believe the order was placed, and the parcel would never be sent."],
    ["A 200 status, and the order is saved with \"unknown\" in place of the postcode", "saved the order with an unknown postcode", "Bad data would enter quietly and come back later as a parcel nobody can deliver."],
  ]
);

export const PAID_TWICE = concept(
  {
    skill: API,
    prompt: "A phone app sends a payment, gets no answer for 30 seconds and sends it again. The first one had gone through. What stops the customer from being charged twice?",
    when: "asked how to keep a repeated payment from charging a customer twice",
    ask: "Where in your work could the same request arrive twice? What happens when it does?",
    explanation: "The app cannot know whether the first attempt worked. A key that stays the same for both attempts lets the server recognise the second one.",
  },
  [["The app sends the same key with both attempts, and the server acts on it once", "gave both attempts the same key and let the server act on it once", "A repeat becomes harmless at the one place that sees every attempt."]],
  [
    ["The app waits 60 seconds instead of 30 before it sends the payment a second time", "let the app wait longer before the second attempt", "Double charges would become rarer and would still happen on slow days."],
    ["The app never sends a payment twice", "forbade the app to try a second time", "Customers whose network drops would be unable to pay at all."],
    ["The server compares the names of the two customers and refuses the second payment if they match", "refused a second payment under the same customer name", "A person paying for two real orders would be turned away."],
  ]
);

export const PAGE_COUNT = concept(
  {
    skill: CODE,
    prompt: "The function below tells a screen how many pages a list of parcels has. There are 25 parcels, and 10 fit on a page. What does the user notice?",
    code: {
      language: "python",
      text: `def page_count(total, per_page):
    return total // per_page`,
    },
    when: "reading a short function that counts the pages of a list",
    ask: "Take us through a small piece of code you read recently that did something other than it seemed to.",
    explanation: "`//` drops the remainder, so 25 divided by 10 gives 2. The third page, with the last five parcels, is never offered.",
  },
  [["The last five parcels cannot be reached", "followed the numbers and found that the last parcels cannot be reached", "Quiet errors like this one never raise an alarm, and careful reading is how they are found."]],
  [
    ["The screen shows an error, since 25 cannot be divided evenly by 10", "expected an error on the screen", "The code gives a wrong result without any error, so the fault would be looked for in the wrong place."],
    ["The third page is there, and it is empty", "expected an extra empty page at the end", "The rounding was read the wrong way, and parcels would go missing from the list unnoticed."],
    ["Nothing, since the remainder is added on the last page by the screen", "trusted another part of the screen to make up for the remainder", "Relying on code that has not been checked leaves customers unable to see their parcels."],
  ]
);

export const MISSING_CUSTOMERS = concept(
  {
    skill: DATA,
    prompt: "A report should list every customer with the number of their orders. Customers who have never ordered are missing from it. The query joins `customers` to `orders`. What is the fix?",
    when: "asked why customers without orders are missing from a report",
    ask: "Tell us about a report that left out rows it should have shown. How did you notice?",
    explanation: "An inner join keeps only rows that have a partner on both sides. A left join keeps every customer and counts no orders as zero.",
  },
  [["Use a left join from `customers` to `orders` and count the order ids", "used a join that keeps every customer and counts the missing orders as none", "The report shows the customers Sales most needs to call, the ones who have never ordered."]],
  [
    ["Add `DISTINCT`, so that each customer is listed only once in the report", "removed duplicates from the list", "Rows are missing and not doubled, so the report would stay wrong."],
    ["Sort the report by the number of orders so that the zeros come last", "sorted the report by the number of orders", "The missing customers would still be missing, only in a different order."],
    ["Add an empty order for each new customer", "created an empty order for each new customer", "False orders would enter the records and every later count would be wrong."],
  ]
);

export const LAST_SLOT = concept(
  {
    skill: DATA,
    prompt: "Two dispatchers book the last free slot of a van at the same moment, and both succeed. Which changes prevent that?",
    when: "asked how to stop two people from booking the same last slot",
    ask: "Tell us about two people changing the same thing at once in a system you worked on. What went wrong?",
    explanation: "Only the database sees both bookings. A rule it enforces, or a check and a booking in one locked step, leaves no gap between looking and writing.",
  },
  [
    ["A unique rule in the database for each van and slot", "put a rule in the database that allows each slot only once", "The rule sits where both requests meet, so no screen can get round it."],
    ["Check and book in one transaction that locks the slot", "checked and booked in one locked step", "No gap is left between looking and writing, which is where double bookings begin."],
  ],
  [
    ["Switch off the Book button after the first click", "switched the button off after the first click", "One person's double click is stopped, and the second dispatcher still gets through."],
    ["Check that the slot is free just before saving, in the application", "checked in the application just before saving", "The gap is smaller and still there, so a busy morning would bring the fault back."],
  ]
);

export const MANY_CHANGES = concept(
  {
    skill: FAULT,
    prompt: "An export worked two weeks ago and fails today. There were 140 changes in between, and you have a check that shows the fault in one minute. What finds the cause fastest?",
    when: "asked to find which of many recent changes broke an export",
    ask: "How did you find the change that broke something? How many attempts did it take?",
    explanation: "Each test of the middle change halves what is left. Eight tests or fewer are enough for 140 changes.",
  },
  [["Test the change in the middle, then the middle of the half that is left, and so on", "tested the change in the middle and went on with the half that was left", "Each test removes half of the suspects, so the cause is found within the hour."]],
  [
    ["Read all of the 140 changes from the newest to the oldest, and look for the word \"export\"", "read every change from the newest to the oldest", "A day would go into reading, and the change may never mention the export."],
    ["Undo the last ten changes and see if it helps", "undid the latest few changes to see whether it helped", "Success would depend on luck, and other people's work would be undone for nothing."],
    ["Ask everyone who made a change in those two weeks whether they touched the export", "asked everybody who had made a change", "Colleagues would be interrupted for something a quick check could settle."],
  ]
);

export const READ_THE_LOG = concept(
  {
    skill: FAULT,
    prompt: "A customer's order failed. What do these lines tell you?",
    code: {
      language: "plaintext",
      text: `09:14:02 INFO  order 5518 accepted
09:14:02 INFO  asking the rates service for a price
09:14:32 WARN  no answer from the rates service after 30 s
09:14:32 ERROR order 5518 failed: price is missing`,
    },
    when: "reading the log of a customer's order that failed",
    ask: "Walk us through the last log you read to find a fault. Which line told you the most?",
    explanation: "The last line is the effect. The line before it is the cause: no answer came, and the code went on as if it had a price.",
  },
  [["The rates service did not answer, and the code went on without a price", "read back to the service that never answered and saw that the code went on without a price", "The cause is told apart from the effect, so the repair goes to the right place."]],
  [
    ["The customer left out the price when they placed the order", "took the missing price for the customer's own mistake", "Support would blame the customer for a fault in our system."],
    ["The order was accepted twice within the same second", "read two entries with one time as two orders", "A second problem that does not exist would be chased while the real one stayed."],
    ["The rates service answered with an empty price after waiting for thirty seconds", "took silence from the service for an empty answer", "The repair would handle an empty price and fail again the next time nothing came back."],
  ]
);

export const UNSAFE_QUERY = concept(
  {
    skill: SAFE,
    prompt: "A search builds its query like this: `\"SELECT * FROM parcels WHERE name = '\" + text + \"'\"`. What is the right repair?",
    when: "asked to repair a search that puts a user's text straight into a database command",
    ask: "Where does text from users enter your present system? How do you know that it is safe?",
    explanation: "Text from a user must reach the database as a value and never as part of the command. A parameter does that for every input.",
  },
  [["Pass the text to the query as a parameter", "passed the text to the database as a value, apart from the command", "Every kind of input is made safe with one change, and customer data stays closed."]],
  [
    ["Remove every quote mark from the text before it is put into the query", "removed quote marks from the text", "One trick is blocked, others remain, and customers with an apostrophe in their name cannot be found."],
    ["Limit the search field on the page to 20 characters", "limited the length of the field on the page", "An attacker does not use the page, so the door would stay open."],
    ["Allow the search only for people who have signed in to the application", "allowed the search only to signed-in users", "Anybody with an account could still read the whole database."],
  ]
);

export const LEAKED_KEY = concept(
  {
    skill: SAFE,
    prompt: "You see a working access key in a change that a colleague shared with the whole team yesterday. What is needed?",
    when: "on finding a working access key in a colleague's shared change",
    ask: "What would you do in your first ten minutes if you had shared a password by mistake?",
    explanation: "The key stays in the history even after the line is deleted. Only a new key makes the old one worthless, and the team has to know in order to check whether it was used.",
  },
  [
    ["Replace the key, so that the old one stops working", "had the key replaced so that the old one stops working", "A key that others have seen is treated as lost, which is the only safe view."],
    ["Tell your lead and your colleague straight away", "told the lead and the colleague straight away", "The people who can check for misuse hear of it while it still helps."],
  ],
  [
    ["Delete the line in a new change, which removes the key", "deleted the line in a new change", "The key would still be in the history for anyone who looks."],
    ["Wait and see whether anybody uses it", "waited to see whether anybody used it", "The first sign would be the damage itself."],
  ]
);

export const MANY_QUERIES = concept(
  {
    skill: DATA,
    prompt: "A page lists 200 orders with the name of each customer. Opening it runs 201 queries and takes four seconds. What do you change?",
    when: "asked to speed up a page that asks the database once for every row",
    ask: "Tell us about a slow page that you made faster. What did you measure before you changed it?",
    explanation: "One query fetches the orders and then one more runs for each row. Asking for all the customers at once turns 201 queries into two.",
  },
  [["Fetch the customers of all 200 orders in one query", "fetched all the customers in one query", "The cause is removed, and the page stays quick as the list grows."]],
  [
    ["Show a progress bar, so that people know that the page is still loading", "showed a progress bar during the wait", "The wait would look nicer and last exactly as long."],
    ["Run the 201 queries on a faster database server", "moved the same queries to a faster server", "Money would be spent on repeating work that nobody needs."],
    ["Show 20 orders on each page and leave the queries as they are", "showed fewer orders on each page", "The page feels better for now, and the fault stays for the next list that uses it."],
  ]
);

export const TWICE_THE_TIME = concept(
  {
    skill: "Ownership",
    prompt: "You are halfway through a task that you said would take three days. You now see that it will take six. When and how do you say so?",
    when: "halfway through a task that turns out to need twice the time",
    ask: "Tell us about an estimate you got wrong. When did you say so, and what did you offer?",
    explanation: "The earlier others know, the more they can still change. Coming with what you found and a smaller version gives them something to decide.",
  },
  [["Now, with what you found and a smaller version that fits three days", "said so at once, with what was found and a smaller version that fits the time", "The team can still change its plan, and it has something real to decide on."]],
  [
    ["On the third day, when it is certain that it will not be finished", "waited until the last day to be certain", "By then nobody could plan around it, and a promise to a customer might be broken."],
    ["Only if somebody asks, since estimates are never exact", "planned to mention it only if somebody asked", "Others would find out alone, usually at the worst moment."],
    ["Never. Work in the evenings until it is done, so that nobody has to change any plans", "worked through the evenings and said nothing", "The delay and its cost would be hidden, and the next estimate would be just as wrong."],
  ]
);

// ── Case studies ─────────────────────────────────────────────────────────

export const UNSTABLE_CHECKS = caseStudy(
  "junior-software-unstable-checks",
  "The checks nobody trusts",
  "Your team runs 240 automated checks in Playwright before each release. Ten to fifteen of them fail for no clear reason each time, so people run them again until everything is green. Last Thursday a real fault went out this way: addresses with an apostrophe were cut off, and 70 parcels went to the wrong street. The check for it had failed twice and passed the third time.\n\nYour lead asks you, the newest member of the team, to look into it for a week.",
  [
    {
      skill: TEST,
      prompt: "What do you do on the first day?",
      when: "given a week to look into automated checks that fail without a clear reason",
      ask: "Describe a problem that looked like many problems. How did you find out how many there really were?",
      explanation: "\"Ten to fifteen fail\" is not yet a problem you can fix. Sorting the failures shows whether there are fifteen causes or two.",
      options: [
        ["strongest", "List the failures of the last two weeks by check and by reason, and look for groups", "listed the recent failures by check and by reason and looked for groups", "Many failures often have few causes, and this finds them before anything is touched."],
        ["acceptable", "Start with the address check, since that one did the damage, and find out why it is unstable", "started with the address check that had let the fault through", "It begins where the damage was done, though the other failures stay unexplained."],
        ["weak", "Run all 240 of the checks a hundred times over the night to see which ones fail most often", "ran every check a hundred times overnight", "A night would go into numbers that the team's own history already holds."],
        ["harmful", "Remove the checks that fail most often, so that the results are green", "removed the checks that failed most often", "The results would turn green while the next wrong address went out to customers."],
      ],
    },
    {
      skill: PLAYWRIGHT,
      prompt: "Playwright runs the checks in parallel. Nine of the unstable ones use the same test customer and change her address while the others run. What is the right repair?",
      when: "on finding several checks that disturb each other through one shared customer",
      ask: "How do your tests get the data they need? What happens when two of them run together?",
      explanation: "The checks disturb each other through shared data. When each creates its own customer, the order and the timing no longer matter.",
      options: [
        ["strongest", "Let each check create its own customer", "had each check create its own customer", "Nothing is shared any more, so order and timing cannot break the results."],
        ["acceptable", "Run those nine one after the other, apart from the rest", "ran those checks one after the other", "The clash stops, and every release now waits longer for its results."],
        ["weak", "Put the address back at the end of each of the nine checks", "put the address back at the end of each check", "A check that stops halfway would leave the wrong address for all the others."],
        ["harmful", "Change the nine checks so that they no longer look at the address of the customer at all", "made the checks ignore the address", "They would pass because they no longer look, and the next address fault would go out."],
      ],
    },
    {
      skill: "Releasing safely",
      prompt: "It is release day. Everything is green except two checks that you know are unstable. People look at you. What do you say?",
      when: "asked on release day about two checks that are known to be unstable",
      ask: "Tell us about a moment when people waited for your yes. What did you do before you answered?",
      explanation: "An unstable check can still be right, as last Thursday showed. Looking by hand at what the two cover takes minutes and gives an honest answer.",
      options: [
        ["strongest", "\"Give me 20 minutes to try by hand what these two cover, then I can say.\"", "asked for a few minutes to try by hand what the two checks cover", "A guess is replaced by a quick look, and the team gets an answer it can rely on."],
        ["acceptable", "\"Those two are unstable. I would wait until they have been repaired.\"", "advised waiting until both checks had been repaired", "It is careful, though everybody's work would stand still for longer than the risk deserves."],
        ["weak", "\"Run them again. They usually pass the second time.\"", "advised running them again until they pass", "That is exactly how the last fault reached customers."],
        ["harmful", "\"They are green on my computer\", which you have not checked", "said that they passed on another computer without having looked", "The team would release on the strength of something untrue."],
      ],
    },
    {
      skill: TEST,
      prompt: "At the end of the week, three checks still fail at random. What rule do you suggest to the team?",
      when: "asked for a team rule about checks that still fail at random",
      ask: "Which rule in your team would you change, and how would you get others to follow the new one?",
      explanation: "A check that cries wolf teaches people to ignore all of them. Taking it out at once, with an owner and a date, protects trust without forgetting the gap.",
      options: [
        ["strongest", "Take an unstable check out the same day, with a named owner and a date to bring it back", "took an unstable check out the same day, with an owner and a date for its return", "Trust in the other checks is kept, and the gap stays visible until it is closed."],
        ["acceptable", "Repair every unstable check before anyone may work on something new", "wanted every unstable check repaired before any new work", "The rule shows that quality matters, and it could stop the team for days."],
        ["weak", "Allow three runs for each check and write down how often it was needed", "allowed several runs and wrote down how often they were needed", "The problem would be recorded with care and never solved."],
        ["harmful", "Let the person who is releasing decide which failures matter", "left it to whoever releases to decide which failures matter", "The habit that sent parcels to the wrong street would become the rule."],
      ],
    },
  ]
);

export const CHARGED_TWICE = caseStudy(
  "junior-software-charged-twice",
  "Charged twice",
  "Six customers were charged twice this month. In the records, both charges for each order arrived within 40 seconds. Your phone app sends a payment again if it gets no answer within 30 seconds. At the end of the month, the payment service often takes 35 seconds to answer.\n\nCustomer support has asked what they should tell the six.",
  [
    {
      skill: FAULT,
      prompt: "You believe that the app's second attempt is the cause. How do you make sure?",
      when: "checking a suspected cause of customers being charged twice",
      ask: "Tell us about an explanation of a fault that turned out to be wrong. What test showed it?",
      explanation: "An explanation that fits is not yet proof. Making the service slow on purpose, in a test system, either shows the double charge or shows that you were wrong.",
      options: [
        ["strongest", "Make a test payment service answer after 35 seconds and see whether two charges appear", "made a test payment service answer slowly and watched for two charges", "The explanation is put to a test that could prove it wrong, so the repair rests on fact."],
        ["acceptable", "Compare the times of the six cases with the times at which the service was slow", "compared the times of the double charges with the service's slow periods", "The match makes the explanation likely, and it is not yet proof."],
        ["weak", "Ask the six customers whether they pressed the Pay button twice", "asked the customers whether they had pressed the button twice", "Nobody remembers that weeks later, and customers would feel blamed."],
        ["harmful", "Place a few real payments with a customer's saved card at the end of the month", "made real payments with a customer's saved card", "Somebody else's money would be used for a test, which could end in a formal complaint."],
      ],
    },
    {
      skill: API,
      prompt: "The test shows two charges. Where should the lasting repair be?",
      when: "deciding where the lasting repair for double charges belongs",
      ask: "Describe a repair you made in one place that protected many. How did you choose the place?",
      explanation: "Networks will always make some client send twice, and old versions of the app stay on phones for months. The server is the one place that sees every attempt.",
      options: [
        ["strongest", "In the server: it recognises a repeated order and returns the first result", "placed it in the server, which recognises a repeated order and returns the first result", "Every app and every old version is protected at once."],
        ["acceptable", "In the app: it asks whether the first payment went through before sending another", "had the app ask whether the first payment went through", "Customers who update are helped, and older versions go on charging twice."],
        ["weak", "In the app: it waits for 60 seconds instead of 30 before it sends the payment again", "let the app wait longer before it tries again", "The limit moves to a number that a bad day will reach as well."],
        ["harmful", "In the accounts: somebody looks for double charges each month and pays them back", "had the accounts team find and refund double charges each month", "Customers would go on losing money first and getting it back later."],
      ],
    },
    {
      skill: "Working with others",
      prompt: "What do you give to customer support today?",
      when: "with customer support waiting to call the people who were charged twice",
      ask: "How would you explain a technical fault to a customer who has lost money by it?",
      explanation: "Support has six people waiting. What happened in plain words, what they will get back and what is not yet settled is enough for an honest call.",
      options: [
        ["strongest", "The six orders, what happened in plain words, and who confirms the refunds and when", "gave the orders, a plain account of what happened and who confirms the refunds and when", "Support can answer the questions a customer really asks."],
        ["acceptable", "The six order numbers, and a note that the fault has been found", "gave the order numbers and said that the fault had been found", "That is correct, and the first question, about the money, still has no answer."],
        ["weak", "A link to the technical notes with the full timeline of the requests", "sent a link to the full technical notes", "Support could not use them, and the customers would go on waiting."],
        ["harmful", "The advice to say that the customers must have pressed the button twice", "advised support to say that the customers had pressed the button twice", "People who were harmed would be blamed for it, and some would leave."],
      ],
    },
  ]
);

export const EXPORT_STOPS = caseStudy(
  "junior-software-export-report",
  "\"The export does not work\"",
  "Support sends you one sentence from a customer: \"The export does not work.\" The export has four formats and is used by about 300 customers a day. It works when you try it.",
  [
    {
      skill: FAULT,
      prompt: "What do you ask for first?",
      when: "with a one-line complaint from a customer that an export does not work",
      ask: "What do you ask a colleague who tells you that something does not work?",
      explanation: "The customer knows what they did and what they saw. The steps, the format and the message narrow four formats and 300 customers down to one case.",
      options: [
        ["strongest", "What they chose, what they expected and what they saw, with the time it happened", "asked what the customer chose, expected and saw, and when", "Those few facts turn a complaint into something that can be repeated and repaired."],
        ["acceptable", "A video call, in which the customer shares the screen and shows you the export", "asked for a video call to watch the export fail", "It will show the fault, at the price of the customer's time."],
        ["weak", "Which version of the browser, of the operating system and of the network driver they use", "asked for versions of the browser, the system and the network driver", "The customer would be sent to look for details before anyone knows what happened."],
        ["harmful", "Nothing. Close it with \"works for me\" and wait for a second complaint", "closed the complaint because the export works here", "The one person who could show the fault would be turned away."],
      ],
    },
    {
      skill: "Clear writing",
      prompt: "You find that exports of more than 10,000 rows stop without any message. How do you write it down for the colleague who will repair it?",
      when: "writing down a fault for the colleague who will repair it",
      ask: "Show us how you would write down a fault so that somebody who was not there can see it.",
      explanation: "Someone who was not there should be able to see the fault in two minutes. The steps, the result and the limit you found do that.",
      options: [
        ["strongest", "The steps, a test account with 10,001 rows, what happens and what should happen", "gave the steps, a safe test account, what happens and what should happen", "A colleague can see the fault in minutes and start on the repair."],
        ["acceptable", "\"Exports of more than 10,000 rows stop without any message. See the customer's report.\"", "named the limit and pointed to the customer's report", "The main fact is there, and the colleague still has to work out the steps."],
        ["weak", "\"Export broken for large customers, please look at this one urgently\"", "marked it as urgent for large customers and said little else", "It asks for speed without giving anyone a place to begin."],
        ["harmful", "The customer's real file with all of its names and addresses, attached for everyone", "attached the customer's real file for everyone", "Names and addresses would be spread through the company for no reason."],
      ],
    },
  ]
);

export const IS_IT_TESTED = caseStudy(
  "junior-software-is-it-tested",
  "\"Is it tested?\"",
  "In the release meeting your lead asks whether the new address import has been tested. You tested files from two of the three partners, and they work. The third partner's test file never arrived. The release is planned for 5 pm today, and all three partners are waiting for it.",
  [
    {
      skill: "Honest reporting",
      prompt: "What do you answer?",
      when: "asked in a release meeting about an import that was only partly tested",
      ask: "Tell us about a time when the honest answer was not the one people hoped for. What did you say?",
      explanation: "The others are about to decide on your word. Saying exactly what was tested, and offering a way to release the tested part, lets them decide well.",
      options: [
        ["strongest", "\"Two of the three, yes. We could release for those two today and add the third later.\"", "said which partners' files were tested and offered to release for those first", "The others can decide well, because the gap is named and there is a way forward."],
        ["acceptable", "\"Not fully. The third partner's file is missing, so I cannot say yes.\"", "said that it was not fully tested because one file was missing", "The team gets the truth, and it is left to find its own way forward."],
        ["weak", "\"Mostly. The third one should work, as the three files are very much alike.\"", "said that it was mostly tested and the rest should work", "A guess would be heard as a fact by people about to decide on it."],
        ["harmful", "\"Yes.\" You will test the third one when the file arrives", "said yes and planned to test the last file later", "The release would go out on a statement that was not true."],
      ],
    },
  ]
);

export const UNTIDY_MODULE = caseStudy(
  "junior-software-untidy-module",
  "While you are in there",
  "You are repairing a small fault in a module that calculates delivery fees. The repair is four lines. The module is eight years old, 900 lines long, hard to read, and has no tests. Three teams use it. You have a day, and you can see at least ten things that you would write differently.",
  [
    {
      skill: CODE,
      prompt: "What do you do with the day?",
      when: "repairing a small fault in an old, untested part of the system that several teams use",
      ask: "Tell us about old code you had to change. How did you make sure that nothing else broke?",
      explanation: "Nobody knows what the old code promises to three teams. A test for the part you touch makes the repair safe, and the rest deserves its own decision.",
      options: [
        ["strongest", "Write tests for the part you change, make the repair, and note the rest for the team", "wrote tests for the part to be changed, made the repair and noted the rest for the team", "The change stays small, and the next person finds the place safer than before."],
        ["acceptable", "Make the four-line repair, try it by hand and hand it over by noon", "made the small repair and tried it by hand", "The task is done, and the next person starts with the same lack of tests."],
        ["weak", "Spend the day on reading all 900 lines before you change anything", "spent the day reading the whole module", "A lot would be learned, and customers would still see the wrong fee tomorrow."],
        ["harmful", "Repair it and rewrite the ten things as well, in the same change", "rewrote everything untidy in the same change", "The fees of several teams would be at risk without a test to give warning."],
      ],
    },
  ]
);

// ── Coding ───────────────────────────────────────────────────────────────

export const DOUBLE_CHARGES = coding({
  skill: CODE,
  prompt: "Write `doubleCharges`. It takes a list of charges and returns the ids of the orders that were charged more than once within 60 seconds.\n\nThe charges arrive in no particular order. List each order id once, in alphabetical order.",
  constraints: "Each charge has an `order_id` (text) and an `at` (whole seconds since midnight).\nTwo charges exactly 60 seconds apart count.\nAn empty list gives an empty result.",
  when: "asked to write a function that finds orders charged more than once",
  ask: "Talk us through a function you wrote lately. Which unusual inputs did you try?",
  full: ["wrote a full solution to the task", "A complete attempt shows somebody who can turn a rule about payments into working code."],
  started: ["began the function and left most of it unwritten", "There is too little code to show how a rule about payments would be handled at work."],
  explanation: "A clear answer groups the times by order, sorts each group and compares neighbours, so that three charges and unsorted input are both handled.",
  looksFor: [
    { does: "compares each charge with the next one in time", signs: ["sort|order_?by", String.raw`[\[(]\s*\w+\s*[+-]\s*1\s*[\])]|\bzip\b|\b(prev|last|next|earlier|later)\w*|pairwise`] },
    { does: "keeps the charges of different orders apart", signs: [String.raw`order_?id`, String.raw`\bmap\b|dict|dictionary|hashmap|group|\{\}|order_?id\S*\s*(===?|\.equals)`] },
    { does: "counts a gap that is exactly at the limit", signs: [String.raw`<=\s*60|60\s*>=|>\s*60|60\s*<|<\s*61`] },
    { does: "returns each order once", signs: [String.raw`\bset\b|set[<({]|hashset|treeset|distinct|unique|\bmap\b|dict|contains|includes|\.has\(|not in|break`] },
  ],
});

export const UNSTABLE_NAMES = coding({
  skill: TEST,
  prompt: "Write `unstableChecks`. It takes the results of many automated runs and returns the names of the checks that cannot be trusted: those that both passed and failed on the same version of the software.\n\nName every such check only one time and put the names in the order of the alphabet.",
  constraints: "Each result has a `check` (a name), a `version` (text) and `passed` (true or false).\nA check that failed on one version and passed on a later one was repaired. It is not unstable.\nThe results can stand in any order.",
  when: "asked to write a function that finds the automated checks nobody can trust",
  ask: "How do you find out that an automated check fails at random? What do you do with it then?",
  full: ["wrote a complete function that finds the unstable checks", "Somebody who can write this can keep a team's automated checks worth listening to."],
  started: ["started the function for unstable checks and did not finish it", "Checks that fail at random cost a team its trust in them, so this is worth seeing done in person."],
  explanation: "A strong answer gathers the results of each check and version together and names a check only when one such group holds both a pass and a failure.",
  looksFor: [
    { does: "looks at the results of one check on one version together", signs: ["version", String.raw`\bmap\b|dict|dictionary|hashmap|group|\bset\b|\{\}`] },
    { does: "asks for both a pass and a failure before it names a check", signs: ["passed", String.raw`\band\b|&&|&|(len\([^\n]*\)|size\(\)|count|length)\s*(>|===?)|not in|\.has\(|contains`] },
    { does: "names each check once", signs: [String.raw`\bset\b|set[<({]|hashset|treeset|distinct|unique|contains|includes|not in|\.has\(`] },
    { does: "puts the names in alphabetical order", signs: ["sort|order_?by|treeset|treemap"] },
  ],
});

export const JUNIOR_SOFTWARE = buildPaper("junior-software", "Software Engineer, Junior", [
  "At this level the daily work is reading, testing and repairing code that other people depend on, so a firm grasp of the basics saves a senior colleague's time.",
  "A junior engineer is trusted step by step, and what earns that trust is a careful way of finding out why something fails.",
  "Faults in this work reach customers as wrong charges, lost parcels or exposed data, so it matters that the effect is seen and not only the code.",
  "Others plan around what this person says is done, which makes early and exact words part of the job.",
], [
  THREE_WEIGHTS, FIXED_WAIT, TRUSTED_API_CHECK, MISSING_POSTCODE, PAID_TWICE, PAGE_COUNT, MISSING_CUSTOMERS, LAST_SLOT, MANY_CHANGES, READ_THE_LOG, UNSAFE_QUERY, LEAKED_KEY, MANY_QUERIES, TWICE_THE_TIME, SAVE_FAILS,
  UNSTABLE_CHECKS, CHARGED_TWICE, EXPORT_STOPS, IS_IT_TESTED, UNTIDY_MODULE, REVIEW_CASE, GENERATED_CODE_CASE,
  DOUBLE_CHARGES, UNSTABLE_NAMES,
]);
