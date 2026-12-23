import { ask, part, type Paper } from "../types";
import { engineeringLead } from "./shared";

const PY = "Python";
const PG = "PostgreSQL";
const SD = "System design";
const EQ = "Event queues";

/** Senior Backend Engineer, Managerial. */
export const BACKEND: Paper = {
  conceptual: [
    ask(PY, "What does this function return on its second call?", "The list still holds the first call's item, so it returns both items", "A default list is created once, when the function is defined, and is shared by every call.", ["A new list that holds only the second item", "An error, because a list cannot be a default value"], {
      language: "python",
      text: "def add(item, items=[]):\n    items.append(item)\n    return items\n\nadd(\"a\")\nadd(\"b\")",
    }),
    ask(PY, "A worker reads a file of several gigabytes and runs out of memory. Which change helps most?", "Read and process the file line by line with a generator", "A generator holds one line at a time, whatever the size of the file.", ["Run the same code in four threads", "Raise the memory limit of the worker and keep the code"]),
    ask(PY, "Which of these belong in the test of a function that calls a payment provider? Choose every correct answer.", ["A stand-in for the provider, so that no real call is made", "A case where the provider times out", "A case where the provider answers twice for one request"], "The test has to cover how the code behaves when the provider is slow or repeats itself, without calling it.", ["A live call to the provider with a small amount"]),
    ask(PG, "A query filters on customer and sorts by date, newest first. Which index serves it best?", "One index on customer, then date in descending order", "The index finds the customer's rows and hands them over already sorted.", ["Two separate indexes, one on each column", "An index on date alone"]),
    ask(PG, "Two transactions wait for each other's rows and one is ended by the database. What prevents it?", "Every transaction takes the rows in the same order", "A fixed order means that neither can hold what the other needs next.", ["Raising the time a transaction may wait", "Running each statement in its own transaction"]),
    ask(PG, "Which of these make a large table change safe on a live system? Choose every correct answer.", ["Add the new column without a default that rewrites the table", "Fill old rows in small batches", "Build the index without locking writes"], "Each step avoids holding a lock that stops the people using the system.", ["Run the whole change in one transaction at midday"]),
    ask(SD, "A payment request may arrive twice. What makes the second one harmless?", "A key sent with the request that the server stores and checks before it acts", "The stored key lets the server answer the repeat with the first result.", ["A short wait before each payment is taken", "A check that the amount is not the same as the last one"]),
    ask(SD, "A page needs data from three services and one of them is slow. What keeps the page useful?", "Show what has arrived, with a clear note for the missing part, and set a limit on the wait", "People can go on working, and one slow service does not hold the whole page.", ["Wait for all three so that the page is always complete", "Retry the slow service until it answers"]),
    ask(EQ, "A message is handled, but the worker stops before it confirms. What happens in most queues?", "The message is delivered again, so the handler must be safe to run twice", "Most queues promise at least one delivery, not exactly one.", ["The message is lost and must be sent again by hand", "The queue marks it as done because it was read"]),
    ask(EQ, "Messages for one order must be handled in order, while different orders may run side by side. How?", "Send every message of one order to the same partition or group", "Order is kept inside the group and the groups run in parallel.", ["Use a single worker for everything", "Add a timestamp and let each worker decide"]),
  ],
  cases: [
    {
      title: "Settlement stops at midnight",
      situation:
        "Drivers are paid by a nightly settlement run. At ten past midnight it stops after about half of the payments. The bank file has been sent once. The next run is planned for one in the morning, and nobody knows yet why it stopped.",
      parts: [
        part(PY, "execution", "First response to a failed run", "What is your first step?", [
          "Stop the next run, find out which payments reached the bank, and only then decide how to continue",
          "Restart the run from where it stopped while you read the logs",
          "Wait for the one o'clock run and see whether it completes",
          "Send the full bank file again so that no driver is missed",
        ], "Until it is known what was paid, any repeat can pay a driver twice."),
        part(SD, "depth", "Making a run safe to repeat", "How do you change the design so that a run can be repeated?", [
          "Give each payment its own record and state, so that a repeat skips what is already paid",
          "Save the position of the run every hundred payments",
          "Split the run into two smaller ones",
          "Add a second check by a person before every run",
        ], "A state on each payment makes the repeat safe wherever the run stopped."),
        part(EQ, "sustain", "Fixing the cause for good", "The cause was a message handled twice. Which fix lasts?", [
          "Make the handler ignore a message it has already recorded, and add a test that sends one twice",
          "Reduce the number of workers to one",
          "Clear the queue before each run",
          "Tell the on-call engineer to watch the queue at midnight",
        ], "The handler has to be right whatever the queue delivers."),
      ],
    },
    {
      title: "The search that slows every Monday",
      situation:
        "Depot staff search for shipments all day. On Monday mornings the search takes eight seconds and the depots start calling. The table has grown fourfold in a year. A colleague proposes a separate search product, which would take about two months.",
      parts: [
        part(PG, "depth", "Finding the cause before choosing a cure", "Where do you start?", [
          "Take the slowest Monday queries and read how the database runs them",
          "Add an index on every column that the search uses",
          "Move the database to a larger machine this week",
          "Approve the search product, because the table will go on growing",
        ], "The plan of the slow query shows what is wrong before money or time is spent."),
        part(PG, "impact", "Showing that the change worked", "You add one index and the search is fast in testing. What next?", [
          "Release it to one region, compare Monday's times with last week's, and then release it to the rest",
          "Release it everywhere and wait to see whether the calls stop",
          "Close the ticket, because it was fast in testing",
          "Announce that search is fixed before Monday",
        ], "The result that matters is the one the depots see on a Monday."),
        part(SD, "scale", "Planning for growth", "The table will double again next year. What do you propose?", [
          "Set the size at which the present design stops working, and plan the split of old shipments before then",
          "Start the two month search project now",
          "Delete shipments older than a year",
          "Look at it again when it becomes slow",
        ], "A stated limit lets the team act before the depots feel it."),
      ],
    },
    {
      title: "A design review that goes nowhere",
      situation:
        "Your team is to write a pricing service that four other teams will call. The design review has met three times. Two senior engineers want events, one wants a plain request, and the work was meant to start last week.",
      parts: [
        part(SD, "leadership", "Closing a technical argument", "How do you bring it to a decision?", [
          "Write down what the four callers need, compare both designs against it, decide, and record why",
          "Choose the design that most people in the room prefer",
          "Hold a fourth meeting with the head of engineering present",
          "Let each engineer build a version and choose later",
        ], "A decision against written needs can be explained to people who disagreed."),
        part("Clear writing", "stakeholders", "Agreeing a contract with other teams", "What do the four calling teams need from you before you begin?", [
          "A written contract with examples and the rule for changing it, which they agree to",
          "An invitation to the next review",
          "A date on which the service will be ready",
          "Access to your repository so that they can read the code",
        ], "The contract lets the teams build against something that will not move under them."),
        part(PY, "delivery", "Releasing in small steps", "How do you put the new service into use?", [
          "Run it beside the old prices without using the answers, compare the two, and then move one caller at a time",
          "Move the smallest caller first and watch it for a day",
          "Move all four callers on one evening with everyone present",
          "Replace the old prices and keep a copy in case",
        ], "Comparing in the open finds wrong prices before a customer does."),
      ],
    },
    {
      title: "A customer larger than all the others",
      situation:
        "Northwind is about to sign a retailer that ships as much as all of today's customers together. The retailer's systems send orders in one burst at six every evening. The contract starts in ten weeks.",
      parts: [
        part(EQ, "stage", "Absorbing a sudden rise in volume", "How do you take in the evening burst?", [
          "Accept the orders into a queue at once, confirm receipt, and work through them at a steady rate",
          "Ask the retailer to spread its orders over the evening",
          "Add enough machines all day to meet the peak",
          "Refuse orders above the present limit and let the retailer retry",
        ], "Receiving and processing are separated, so a burst becomes a longer line and not a failure."),
        part(PG, "model", "Reading what the business needs", "Which question do you ask the commercial team first?", [
          "What was promised about how soon an order is confirmed, and what a late one costs",
          "How many orders the retailer sends in a year",
          "Whether the contract can start later",
          "Which technology the retailer uses",
        ], "The promise in the contract decides what the system has to hold."),
      ],
    },
    {
      title: "New rules for goods in transit",
      situation:
        "A new rule asks every carrier to keep a signed record of each handover of goods for five years, and to show it on request. It takes effect in three months. The operations team says that drivers have no time for more steps.",
      parts: [
        part(PG, "sector", "Working inside the industry's rules", "What do you settle first?", [
          "Ask the compliance lead exactly what must be kept and shown, and map it to what drivers already record",
          "Add a signature step to the driver app straight away",
          "Store every event the system produces for five years",
          "Wait for the first request and collect the records then",
        ], "Most of what the rule needs may already exist, and the gap is small once it is known."),
      ],
    },
    ...engineeringLead(SD, PY, "Ownership", "Clear writing"),
  ],
  coding: [],
};
