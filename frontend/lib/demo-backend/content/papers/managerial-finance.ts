// Finance managers and controllers. Ten conceptual and twenty case questions
// on closing the books, standing up to an audit and advising other departments.
import { CONTROLS_THAT_HOLD, LISTING } from "./leadership-finance";
import { BOARD_FIGURE, CLOSING_A_PRODUCT, DISCOUNT, FOUR_FORECASTS, HANDING_OVER_WORK, LARGE_CUSTOMER, NEW_STATE, ONE_PERSON_PAYS, OWN_WEEK, PROFIT_AND_CASH, SIX_REQUESTS, TENDER } from "./senior-business";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const CONTROL = "Financial control";
const AUDIT = "Audit";
const ADVICE = "Stakeholder advice";

const LATE_INVOICE = concept(
  { skill: CONTROL, topic: 0, prompt: "The books for March are being closed. A transport firm moved goods for you in March and will send its invoice of about 6 lakh rupees in April. What belongs in the March figures?", when: "closing a month with an invoice still to come", ask: "Which costs do you estimate at the end of each month, and how close are you?", explanation: "The cost belongs to the month in which the work was done. An estimate now, replaced by the invoice later, keeps both months right." },
  [["An estimate of about 6 lakh, replaced when the invoice arrives", "booked an estimate until the invoice arrives", "Each month carries its own costs, so managers can compare them."]],
  [
    ["Nothing, since a cost exists only once there is an invoice for it", "left the cost out until there is an invoice", "March would look better than it was, and April worse."],
    ["Half of it, so that the two months share the cost", "split the cost between two months", "Both months would be wrong, and nobody could explain why."],
    ["The full amount of the whole year's transport, to be on the safe side", "booked far more than the month had cost", "Money would be hidden in the books, which an auditor treats as seriously as a gap."],
  ]
);

const OPEN_ITEMS = concept(
  { skill: CONTROL, topic: 1, prompt: "An account for unexplained payments has grown from 2 to 31 lakh rupees in a year. The team says that the entries cancel each other out in the end. What do you ask for?", when: "with an account for unexplained payments growing all year", ask: "Which account in your books do you trust least, and what have you done about it?", explanation: "Such an account is a waiting room. A list by age, with a person and a date for each entry, shows what is only late and what may be lost." },
  [["A list of all entries by age, with a person and a date for each of them", "asked for every entry by age, with a person and a date", "Old entries are cleared while someone still remembers them, and a loss cannot hide."]],
  [
    ["A note that explains why the account exists", "asked for a note about the account", "The reason for the account is known, and its contents would stay unknown."],
    ["A transfer of the balance to other costs at the end of the year", "asked for the balance to be moved to other costs", "Whatever is wrong would be buried where nobody looks for it."],
    ["A check at the end of the next year, since entries do tend to cancel out", "agreed to look again a year later", "By then few people could say where the oldest entries came from."],
  ]
);

const AUDITOR_ASKS = concept(
  { skill: AUDIT, topic: 0, prompt: "An auditor picks 25 payments and asks for proof of each. Which papers show that a payment was right?", when: "asked for proof of payments picked by an auditor", ask: "What did your auditors ask for last year that you could not find at once?", explanation: "The order shows that someone was allowed to buy, and the delivery note that the goods came. The bank line and the ledger only show that money left." },
  [
    ["The approved order", "named the approved order", "It proves that somebody with the right to decide wanted the purchase."],
    ["The signed note of delivery", "named the signed note of delivery", "It proves that the company received what it paid for."],
  ],
  [
    ["The line in the bank statement", "relied on the bank statement", "It proves that money left, and says nothing about whether it should have."],
    ["A list of all payments, printed from the accounting system", "relied on a list from the accounting system", "The auditor would be checking the books against themselves."],
  ]
);

const STAKEHOLDER_CASE = caseStudy(
  "managerial-finance-advice",
  "The machine that pays for itself",
  "Ravi runs a plant and wants a packing machine for 2.4 crore rupees. His paper says that it pays for itself in two years, because it saves the work of 14 people. You see that 6 of the 14 would be needed elsewhere, that the plant runs at 60 percent of its capacity, and that the repairs are not mentioned. Ravi presents to the management team on Thursday.",
  [
    {
      skill: ADVICE, topic: 0, prompt: "What do you do before Thursday?",
      when: "on finding gaps in a plant manager's request for a machine",
      ask: "Tell us about a request for money that you helped to improve. What did you change in it?",
      explanation: "Ravi knows the plant, and you know the figures. Working through them together before the meeting gives a paper that is right and still his own.",
      options: [
        ["strongest", "Sit down with Ravi, work through the three gaps and correct the paper together", "worked through the gaps with the plant manager before the meeting", "The management team sees figures that hold, and the plant keeps an ally in finance."],
        ["acceptable", "Send Ravi your three points in writing, and ask him to correct his paper by Wednesday", "sent the points in writing and asked for a correction", "The facts arrive in time, and the plant manager is left alone with what they mean."],
        ["weak", "Raise the three points at the meeting on Thursday", "raised the points only at the meeting", "The points are right, and a colleague would be embarrassed by something that could have been said earlier."],
        ["harmful", "Say nothing to anybody, since the paper is his responsibility", "said nothing about the gaps", "A large sum would be decided on figures that finance knew to be wrong."],
      ],
    },
    {
      skill: ADVICE, topic: 2, prompt: "With the corrected figures, the machine pays for itself in five years and not in two. Ravi asks what you would do. What do you advise?",
      when: "asked for advice once the machine needs five years to pay for itself",
      ask: "When did you last advise against something a colleague badly wanted?",
      explanation: "A plant at 60 percent does not need more capacity. A rented or used machine answers the real difficulty and leaves the larger choice open until the plant is fuller.",
      options: [
        ["strongest", "Rent a smaller machine for the busy months, and look again when the plant is fuller", "advised renting a smaller machine and looking again when the plant is fuller", "The plant gets help where it hurts, and the money stays free until it is needed."],
        ["acceptable", "Present the five years openly, and let the management team decide", "advised showing the longer period openly", "The decision will be an honest one, though Ravi asked for advice and got a procedure."],
        ["weak", "Wait for next year's budget, when there may be more money", "advised waiting for the next budget", "The same question would come back in a year, with nothing learned."],
        ["harmful", "Mention the two years in the text and the five years in a table at the end", "advised hiding the longer period in a table", "A trick of that kind costs finance its good name with everybody in the room."],
      ],
    },
    {
      skill: "Ownership", topic: 3, prompt: "This was the third request this year with the same gaps. What do you do?",
      when: "after the third request for money with the same gaps",
      ask: "What have you changed so that colleagues need you less?",
      explanation: "Three papers with the same gaps point to the form and not to the people. One page with the usual questions, and an early talk, repairs it where it starts.",
      options: [
        ["strongest", "Make a one-page form with the usual questions, and offer an hour's help with each request", "made a short form with the usual questions and offered early help", "Requests arrive in better shape, and nobody has to wait for finance to find the faults."],
        ["acceptable", "Check each request yourself before it goes to the management team", "took on the checking of every request", "The faults will be found, and they will go on being made."],
        ["weak", "Remind the plant managers to include repairs and staff in their papers", "reminded the managers of what is missing", "A reminder is forgotten by the time the next request is written."],
        ["harmful", "Refuse any request that has a gap in it, without giving the reason", "refused incomplete requests without a reason", "Managers would learn to go round finance, and the gaps would remain."],
      ],
    },
  ]
);

export const MANAGERIAL_FINANCE = buildPaper("managerial-finance", "Finance management, Managerial", [
  "A controller answers for every figure the company publishes, so knowing what belongs in a month, and what proves a payment, has to come without looking it up.",
  "The work is done by a team and by people in other departments who never planned to think about finance, and they have to be won over again every month.",
  "Other leaders come to this post for advice before they spend money, and they return only if the answer was honest and of use.",
  "Good finance work shows in what no longer goes wrong: fewer corrections, calmer audits and requests that arrive complete.",
], [
  LATE_INVOICE, OPEN_ITEMS, tagged(ONE_PERSON_PAYS, CONTROL), AUDITOR_ASKS, tagged(CONTROLS_THAT_HOLD, AUDIT), PROFIT_AND_CASH, CLOSING_A_PRODUCT, DISCOUNT, FOUR_FORECASTS, HANDING_OVER_WORK,
  tagged(BOARD_FIGURE, CONTROL, "Clear writing", "Leading people", CONTROL), STAKEHOLDER_CASE, tagged(LISTING, AUDIT, "Integrity", AUDIT), LARGE_CUSTOMER, tagged(TENDER, "Integrity", CONTROL), SIX_REQUESTS, OWN_WEEK, tagged(NEW_STATE, ADVICE),
]);
