// Junior, IT, for software roles other than frontend: QA, backend, mobile and
// platform. Fifteen conceptual, thirteen case and two coding questions about
// testing, services, data, and finding out why something failed.
import { GENERATED_CODE_CASE, REVIEW_CASE, SAVE_FAILS } from "./shared";
import { buildPaper, caseStudy, coding, concept } from "./types";

const TEST = "Test automation";
const API = "API testing";
const DATA = "Databases";
const FAULT = "Diagnosing a fault";
const SAFE = "Security in daily work";
const CODE = "Reading and writing code";

export const JUNIOR_SOFTWARE = buildPaper("junior-software", "Software Engineer, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: TEST,
      topic: 0,
      prompt: "A parcel of up to 20 kg is \"standard\", and anything above that is \"heavy\". You may test three weights. Which three tell you most?",
      explanation: "Mistakes in a rule like this sit at its edge. Testing just below, exactly at and just above 20 kg shows whether the comparison is right.",
    },
    [["19.9 kg, 20 kg and 20.1 kg", "Tests where the rule changes"]],
    [
      ["1 kg, 10 kg and 19 kg, since most of the parcels weigh less than 20 kg", "Tests one side of the rule three times"],
      ["5 kg, 50 kg and 500 kg, to cover a wide range", "Covers the range and misses the edge"],
      ["20 kg three times, to be sure that the answer is stable", "Checks one point and nothing around it"],
    ]
  ),
  concept(
    {
      skill: TEST,
      topic: 1,
      prompt: "An automated check clicks Save, waits two seconds and then looks for the message \"Saved\". It fails about one time in five. What fixes the cause?",
      explanation: "Saving sometimes takes longer than two seconds. Waiting for the message itself, up to a sensible limit, takes as long as needed and no longer.",
    },
    [["Wait for the message to appear, up to a limit, instead of a fixed time", "Waits for the event and not for the clock"]],
    [
      ["Run the check up to five times and count it as passed if it passes once", "Hides real failures together with the false ones"],
      ["Raise the wait from two seconds to ten seconds in this check and in all the others", "Slows everything and still guesses"],
      ["Remove the check, since the button works by hand", "Gives up the protection"],
    ]
  ),
  concept(
    {
      skill: API,
      topic: 1,
      prompt: "Which of these make an automated check of an API more trustworthy?",
      explanation: "A check that brings its own data and looks at what came back fails only for a real reason. One that depends on another check, or on luck, does not.",
    },
    [
      ["It creates the data it needs and removes it afterwards", "Keeps checks independent of each other"],
      ["It compares the contents of the answer, not only the status code", "Knows that a 200 can carry a wrong answer"],
    ],
    [
      ["It runs only after another check has created an order", "Makes one failure look like many"],
      ["It ignores answers that take a long time", "Skips the cases most worth knowing about"],
    ]
  ),
  concept(
    {
      skill: API,
      topic: 0,
      prompt: "A client sends an order without a postcode, which is required. What should the API answer?",
      explanation: "The mistake is in the request, so the status belongs in the 400 range. Naming the field lets the client put it right without asking anybody.",
    },
    [["A 400-range status and a message that names the missing field", "Tells the caller whose mistake it is and how to fix it"]],
    [
      ["A 500 status, since the order could not be processed by the server", "Reports the client's mistake as the server's"],
      ["A 200 status with an empty body", "Says that all is well when nothing was saved"],
      ["A 200 status, and the order is saved with \"unknown\" in place of the postcode", "Lets bad data in and tells nobody"],
    ]
  ),
  concept(
    {
      skill: API,
      topic: 1,
      prompt: "A phone app sends a payment, gets no answer for 30 seconds and sends it again. The first one had gone through. What stops the customer from being charged twice?",
      explanation: "The app cannot know whether the first attempt worked. A key that stays the same for both attempts lets the server recognise the second one.",
    },
    [["The app sends the same key with both attempts, and the server acts on it once", "Makes a repeat harmless where it is received"]],
    [
      ["The app waits 60 seconds instead of 30 before it sends the payment a second time", "Makes the problem rarer and leaves it there"],
      ["The app never sends a payment twice", "Leaves the customer unable to pay when the network drops"],
      ["The server compares the names of the two customers and refuses the second payment if they match", "Would refuse two real payments from one person"],
    ]
  ),
  concept(
    {
      skill: CODE,
      topic: 0,
      prompt: "The function below tells a screen how many pages a list of parcels has. There are 25 parcels, and 10 fit on a page. What does the user notice?",
      code: {
        language: "python",
        text: `def page_count(total, per_page):
    return total // per_page`,
      },
      explanation: "`//` drops the remainder, so 25 divided by 10 gives 2. The third page, with the last five parcels, is never offered.",
    },
    [["The last five parcels cannot be reached", "Follows the numbers through the code"]],
    [
      ["The screen shows an error, since 25 cannot be divided evenly by 10", "Expects a failure where the result is quietly wrong"],
      ["The third page is there, and it is empty", "Rounds the wrong way"],
      ["Nothing, since the remainder is added on the last page by the screen", "Assumes that another part makes up for it"],
    ]
  ),
  concept(
    {
      skill: DATA,
      topic: 0,
      prompt: "A report should list every customer with the number of their orders. Customers who have never ordered are missing from it. The query joins `customers` to `orders`. What is the fix?",
      explanation: "An inner join keeps only rows that have a partner on both sides. A left join keeps every customer and counts no orders as zero.",
    },
    [["Use a left join from `customers` to `orders` and count the order ids", "Knows which rows a join drops"]],
    [
      ["Add `DISTINCT`, so that each customer is listed only once in the report", "Removes doubles when rows are missing"],
      ["Sort the report by the number of orders so that the zeros come last", "Sorts rows that are not there"],
      ["Add an empty order for each new customer", "Puts false data in to suit a report"],
    ]
  ),
  concept(
    {
      skill: DATA,
      topic: 1,
      prompt: "Two dispatchers book the last free slot of a van at the same moment, and both succeed. Which changes prevent that?",
      explanation: "Only the database sees both bookings. A rule it enforces, or a check and a booking in one locked step, leaves no gap between looking and writing.",
    },
    [
      ["A unique rule in the database for each van and slot", "Puts the rule where both requests meet"],
      ["Check and book in one transaction that locks the slot", "Closes the gap between the check and the write"],
    ],
    [
      ["Switch off the Book button after the first click", "Stops one person's double click and not a second person"],
      ["Check that the slot is free just before saving, in the application", "Leaves the same gap, only smaller"],
    ]
  ),
  concept(
    {
      skill: FAULT,
      topic: 3,
      prompt: "An export worked two weeks ago and fails today. There were 140 changes in between, and you have a check that shows the fault in one minute. What finds the cause fastest?",
      explanation: "Each test of the middle change halves what is left. Eight tests or fewer are enough for 140 changes.",
    },
    [["Test the change in the middle, then the middle of the half that is left, and so on", "Lets each test remove half of the work"]],
    [
      ["Read all of the 140 changes from the newest to the oldest, and look for the word \"export\"", "Depends on the cause being named"],
      ["Undo the last ten changes and see if it helps", "Tries a small part at random"],
      ["Ask everyone who made a change in those two weeks whether they touched the export", "Asks people for what a check can tell you"],
    ]
  ),
  concept(
    {
      skill: FAULT,
      topic: 1,
      prompt: "A customer's order failed. What do these lines tell you?",
      code: {
        language: "plaintext",
        text: `09:14:02 INFO  order 5518 accepted
09:14:02 INFO  asking the rates service for a price
09:14:32 WARN  no answer from the rates service after 30 s
09:14:32 ERROR order 5518 failed: price is missing`,
      },
      explanation: "The last line is the effect. The line before it is the cause: no answer came, and the code went on as if it had a price.",
    },
    [["The rates service did not answer, and the code went on without a price", "Reads back from the error to its cause"]],
    [
      ["The customer left out the price when they placed the order", "Stops at the last line"],
      ["The order was accepted twice within the same second", "Reads two lines with one time as two orders"],
      ["The rates service answered with an empty price after waiting for thirty seconds", "Mixes up no answer with an empty one"],
    ]
  ),
  concept(
    {
      skill: SAFE,
      topic: 2,
      prompt: "A search builds its query like this: `\"SELECT * FROM parcels WHERE name = '\" + text + \"'\"`. What is the right repair?",
      explanation: "Text from a user must reach the database as a value and never as part of the command. A parameter does that for every input.",
    },
    [["Pass the text to the query as a parameter", "Separates the command from the value"]],
    [
      ["Remove every quote mark from the text before it is put into the query", "Blocks one trick and breaks names such as O'Neil"],
      ["Limit the search field on the page to 20 characters", "Relies on a page that anyone can bypass"],
      ["Allow the search only for people who have signed in to the application", "Trusts everybody who has an account"],
    ]
  ),
  concept(
    {
      skill: SAFE,
      topic: 2,
      prompt: "You see a working access key in a change that a colleague shared with the whole team yesterday. What is needed?",
      explanation: "The key stays in the history even after the line is deleted. Only a new key makes the old one worthless, and the team has to know in order to check whether it was used.",
    },
    [
      ["Replace the key, so that the old one stops working", "Treats a shared key as a lost key"],
      ["Tell your lead and your colleague straight away", "Brings in those who can act and check"],
    ],
    [
      ["Delete the line in a new change, which removes the key", "Forgets that the history keeps it"],
      ["Wait and see whether anybody uses it", "Leaves the door open to learn if someone walks in"],
    ]
  ),
  concept(
    {
      skill: DATA,
      topic: 1,
      prompt: "A page lists 200 orders with the name of each customer. Opening it runs 201 queries and takes four seconds. What do you change?",
      explanation: "One query fetches the orders and then one more runs for each row. Asking for all the customers at once turns 201 queries into two.",
    },
    [["Fetch the customers of all 200 orders in one query", "Sees one query for each row as the cause"]],
    [
      ["Show a progress bar, so that people know that the page is still loading", "Makes the wait nicer and no shorter"],
      ["Run the 201 queries on a faster database server", "Pays to repeat the same unneeded work"],
      ["Show 20 orders on each page and leave the queries as they are", "Makes it smaller and keeps the fault"],
    ]
  ),
  concept(
    {
      skill: "Planning your work",
      topic: 3,
      prompt: "You are halfway through a task that you said would take three days. You now see that it will take six. When and how do you say so?",
      explanation: "The earlier others know, the more they can still change. Coming with what you found and a smaller version gives them something to decide.",
    },
    [["Now, with what you found and a smaller version that fits three days", "Warns early and brings a choice"]],
    [
      ["On the third day, when it is certain that it will not be finished", "Waits until nobody can plan around it"],
      ["Only if somebody asks, since estimates are never exact", "Leaves others to find out alone"],
      ["Never. Work in the evenings until it is done, so that nobody has to change any plans", "Hides the problem and the cost"],
    ]
  ),
  SAVE_FAILS,

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-software-unstable-checks",
    "The checks nobody trusts",
    "Your team runs 240 automated checks before each release. Ten to fifteen of them fail for no clear reason each time, so people run them again until everything is green. Last Thursday a real fault went out this way: addresses with an apostrophe were cut off, and 70 parcels went to the wrong street. The check for it had failed twice and passed the third time.\n\nYour lead asks you, the newest member of the team, to look into it for a week.",
    [
      {
        skill: TEST,
        topic: 1,
        prompt: "What do you do on the first day?",
        explanation: "\"Ten to fifteen fail\" is not yet a problem you can fix. Sorting the failures shows whether there are fifteen causes or two.",
        options: [
          ["strongest", "List the failures of the last two weeks by check and by reason, and look for groups", "Finds the pattern before touching anything"],
          ["acceptable", "Start with the address check, since that one did the damage, and find out why it is unstable", "Begins where it hurt and sees one case only"],
          ["weak", "Run all 240 of the checks a hundred times over the night to see which ones fail most often", "Gathers numbers that the history already holds"],
          ["harmful", "Remove the checks that fail most often, so that the results are green", "Removes the alarm and keeps the fire"],
        ],
      },
      {
        skill: TEST,
        topic: 0,
        prompt: "Nine of the unstable checks use the same test customer and change her address while the others run. What is the right repair?",
        explanation: "The checks disturb each other through shared data. When each creates its own customer, the order and the timing no longer matter.",
        options: [
          ["strongest", "Let each check create its own customer", "Removes what the checks share"],
          ["acceptable", "Run those nine one after the other, apart from the rest", "Stops the clash and makes each run slower"],
          ["weak", "Put the address back at the end of each of the nine checks", "Fails again when a check stops halfway"],
          ["harmful", "Change the nine checks so that they no longer look at the address of the customer at all", "Makes them pass by not looking"],
        ],
      },
      {
        skill: "Releasing safely",
        topic: 2,
        prompt: "It is release day. Everything is green except two checks that you know are unstable. People look at you. What do you say?",
        explanation: "An unstable check can still be right, as last Thursday showed. Looking by hand at what the two cover takes minutes and gives an honest answer.",
        options: [
          ["strongest", "\"Give me 20 minutes to try by hand what these two cover, then I can say.\"", "Replaces a guess with a quick look"],
          ["acceptable", "\"Those two are unstable. I would wait until they have been repaired.\"", "Is careful, and stops everybody's work for longer than needed"],
          ["weak", "\"Run them again. They usually pass the second time.\"", "Repeats what let the fault out"],
          ["harmful", "\"They are green on my computer\", which you have not checked", "States something that you do not know"],
        ],
      },
      {
        skill: TEST,
        topic: 3,
        prompt: "At the end of the week, three checks still fail at random. What rule do you suggest to the team?",
        explanation: "A check that cries wolf teaches people to ignore all of them. Taking it out at once, with an owner and a date, protects trust without forgetting the gap.",
        options: [
          ["strongest", "Take an unstable check out the same day, with a named owner and a date to bring it back", "Protects trust in the rest and keeps the gap visible"],
          ["acceptable", "Repair every unstable check before anyone may work on something new", "Shows that it matters, and may block the team for days"],
          ["weak", "Allow three runs for each check and write down how often it was needed", "Records the problem and lives with it"],
          ["harmful", "Let the person who is releasing decide which failures matter", "Brings back the habit that caused the damage"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-software-charged-twice",
    "Charged twice",
    "Six customers were charged twice this month. In the records, both charges for each order arrived within 40 seconds. Your phone app sends a payment again if it gets no answer within 30 seconds. At the end of the month, the payment service often takes 35 seconds to answer.\n\nCustomer support has asked what they should tell the six.",
    [
      {
        skill: FAULT,
        topic: 1,
        prompt: "You believe that the app's second attempt is the cause. How do you make sure?",
        explanation: "An explanation that fits is not yet proof. Making the service slow on purpose, in a test system, either shows the double charge or shows that you were wrong.",
        options: [
          ["strongest", "Make a test payment service answer after 35 seconds and see whether two charges appear", "Tests the explanation in a way that could prove it wrong"],
          ["acceptable", "Compare the times of the six cases with the times at which the service was slow", "Supports the explanation without proving it"],
          ["weak", "Ask the six customers whether they pressed the Pay button twice", "Relies on what people remember of a moment weeks ago"],
          ["harmful", "Place a few real payments with a customer's saved card at the end of the month", "Tests with somebody else's money"],
        ],
      },
      {
        skill: API,
        topic: 0,
        prompt: "The test shows two charges. Where should the lasting repair be?",
        explanation: "Networks will always make some client send twice, and old versions of the app stay on phones for months. The server is the one place that sees every attempt.",
        options: [
          ["strongest", "In the server: it recognises a repeated order and returns the first result", "Repairs it once for every app and every version"],
          ["acceptable", "In the app: it asks whether the first payment went through before sending another", "Helps those who update, and leaves a small gap"],
          ["weak", "In the app: it waits for 60 seconds instead of 30 before it sends the payment again", "Moves the limit to a number that will be reached too"],
          ["harmful", "In the accounts: somebody looks for double charges each month and pays them back", "Accepts that customers are charged twice"],
        ],
      },
      {
        skill: "Working with others",
        topic: 2,
        prompt: "What do you give to customer support today?",
        explanation: "Support has six people waiting. What happened in plain words, what they will get back and what is not yet settled is enough for an honest call.",
        options: [
          ["strongest", "The six orders, what happened in plain words, and who confirms the refunds and when", "Gives support what a customer will ask"],
          ["acceptable", "The six order numbers, and a note that the fault has been found", "Is correct, and leaves the customer's first question open"],
          ["weak", "A link to the technical notes with the full timeline of the requests", "Gives information that support cannot use"],
          ["harmful", "The advice to say that the customers must have pressed the button twice", "Blames the people who were harmed"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-software-export-report",
    "\"The export does not work\"",
    "Support sends you one sentence from a customer: \"The export does not work.\" The export has four formats and is used by about 300 customers a day. It works when you try it.",
    [
      {
        skill: FAULT,
        topic: 0,
        prompt: "What do you ask for first?",
        explanation: "The customer knows what they did and what they saw. The steps, the format and the message narrow four formats and 300 customers down to one case.",
        options: [
          ["strongest", "What they chose, what they expected and what they saw, with the time it happened", "Asks for what lets you repeat it"],
          ["acceptable", "A video call, in which the customer shares the screen and shows you the export", "Will show it, at a higher cost for the customer"],
          ["weak", "Which version of the browser, of the operating system and of the network driver they use", "Asks for details before knowing what happened"],
          ["harmful", "Nothing. Close it with \"works for me\" and wait for a second complaint", "Turns away the only person who can help you find it"],
        ],
      },
      {
        skill: "Clear writing",
        topic: 3,
        prompt: "You find that exports of more than 10,000 rows stop without any message. How do you write it down for the colleague who will repair it?",
        explanation: "Someone who was not there should be able to see the fault in two minutes. The steps, the result and the limit you found do that.",
        options: [
          ["strongest", "The steps, a test account with 10,001 rows, what happens and what should happen", "Lets a colleague see it without asking you"],
          ["acceptable", "\"Exports of more than 10,000 rows stop without any message. See the customer's report.\"", "Names the limit and leaves the steps to be worked out"],
          ["weak", "\"Export broken for large customers, please look at this one urgently\"", "Asks for speed and says little"],
          ["harmful", "The customer's real file with all of its names and addresses, attached for everyone", "Spreads personal data that nobody needed"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-software-is-it-tested",
    "\"Is it tested?\"",
    "In the release meeting your lead asks whether the new address import has been tested. You tested files from two of the three partners, and they work. The third partner's test file never arrived. The release is planned for 5 pm today, and all three partners are waiting for it.",
    [
      {
        skill: "Honest reporting",
        topic: 2,
        prompt: "What do you answer?",
        explanation: "The others are about to decide on your word. Saying exactly what was tested, and offering a way to release the tested part, lets them decide well.",
        options: [
          ["strongest", "\"Two of the three, yes. We could release for those two today and add the third later.\"", "Is exact about the gap and offers a way forward"],
          ["acceptable", "\"Not fully. The third partner's file is missing, so I cannot say yes.\"", "Is honest and stops there"],
          ["weak", "\"Mostly. The third one should work, as the three files are very much alike.\"", "Presents a guess as nearly a fact"],
          ["harmful", "\"Yes.\" You will test the third one when the file arrives", "Lets others decide on something untrue"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-software-untidy-module",
    "While you are in there",
    "You are repairing a small fault in a module that calculates delivery fees. The repair is four lines. The module is eight years old, 900 lines long, hard to read, and has no tests. Three teams use it. You have a day, and you can see at least ten things that you would write differently.",
    [
      {
        skill: CODE,
        topic: 3,
        prompt: "What do you do with the day?",
        explanation: "Nobody knows what the old code promises to three teams. A test for the part you touch makes the repair safe, and the rest deserves its own decision.",
        options: [
          ["strongest", "Write tests for the part you change, make the repair, and note the rest for the team", "Keeps the change small and leaves the place safer"],
          ["acceptable", "Make the four-line repair, try it by hand and hand it over by noon", "Solves the task and leaves the next person where you began"],
          ["weak", "Spend the day on reading all 900 lines before you change anything", "Learns a lot and repairs nothing today"],
          ["harmful", "Repair it and rewrite the ten things as well, in the same change", "Risks three teams' fees without a test to warn you"],
        ],
      },
    ]
  ),
  REVIEW_CASE,
  GENERATED_CODE_CASE,

  // ── Coding ───────────────────────────────────────────────────────────────
  coding({
    skill: CODE,
    topic: 0,
    language: "python",
    languages: ["python"],
    prompt: "Write `double_charges`. It takes a list of charges and returns the ids of the orders that were charged more than once within 60 seconds.\n\nThe charges arrive in no particular order. List each order id once, in alphabetical order.",
    constraints: "Each charge is a dictionary with `order_id` (text) and `at` (whole seconds since midnight).\nTwo charges exactly 60 seconds apart count.\nAn empty list gives an empty result.",
    starter: `def double_charges(charges: list[dict]) -> list[str]:
    # Your code here
    pass
`,
    explanation: "A clear answer groups the times by order, sorts each group and compares neighbours, so that three charges and unsorted input are both handled.",
    looksFor: [
      "Compares each charge with the next one in time, not only the first with the second",
      "Includes a gap of exactly 60 seconds",
      "Does not depend on the order in which the charges arrive",
      "Returns each order once",
    ],
  }),
  coding({
    skill: TEST,
    topic: 1,
    language: "typescript",
    languages: ["typescript", "javascript"],
    prompt: "Write `waitFor`. It calls `check` again and again until it returns `true`, so that an automated test can wait for something to happen without a fixed pause.\n\nIt resolves as soon as `check` returns `true`, and rejects with a clear message when `timeoutMs` has passed.",
    constraints: "Call `check` at once, and then every `intervalMs`.\n`check` may throw while the page is not ready. Treat that as \"not yet\".\nThe message on a timeout should help the person who reads a failed test.",
    starter: `export async function waitFor(
  check: () => boolean | Promise<boolean>,
  timeoutMs = 5000,
  intervalMs = 100,
): Promise<void> {
  // Your code here
}
`,
    explanation: "A strong answer checks before it waits, keeps the last error for the message and never waits much beyond the limit.",
    looksFor: [
      "Calls `check` before the first pause",
      "Handles both a plain and a promised result",
      "Reports the time limit and the last error on a timeout",
      "Leaves no timer running once it has finished",
    ],
  }),
]);
