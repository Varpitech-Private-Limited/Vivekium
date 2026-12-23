// Sales managers and heads of sales. Ten conceptual and twenty case questions
// on finding out what a customer needs, negotiating, and planning an account.
import { DISCOUNT, ELEVEN_PRIORITIES, FOUR_FORECASTS, HANDING_OVER_WORK, HARD_MANAGER, LARGE_CUSTOMER, NEW_STATE, OWN_WEEK, SIX_REQUESTS, SURVEY, TWO_CENTRES, TWO_RESIGN } from "./senior-business";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const DISCOVERY = "Discovery";
const NEGOTIATION = "Negotiation";
const ACCOUNT = "Account planning";

const FIRST_MEETING = concept(
  { skill: DISCOVERY, topic: 0, prompt: "You have 30 minutes with the operations director of a hospital group for the first time. Which opening tells you most about whether you can help?", when: "opening a first meeting with a hospital group", ask: "Which question do you ask in nearly every first meeting, and what has it brought to light?", explanation: "A question about a recent case brings out what really happened, what it cost and who was involved. A presentation brings out politeness." },
  [["\"What happened the last time a delivery to one of your wards was late?\"", "asked about the last time something went wrong", "The customer describes the trouble in real terms, and the offer can start from there."]],
  [
    ["\"Let me show you what we have built for other hospitals.\"", "opened by showing the product", "Half an hour would pass before the customer said a word about the problem."],
    ["\"What is your budget for this year, and when will you decide?\"", "opened with the budget and the date", "Nobody can name a price for a problem that has not been talked about."],
    ["\"Would you say that reliable deliveries are important to you and to your colleagues?\"", "asked something that can only be answered with yes", "The answer would be friendly and teach the seller nothing."],
  ]
);

const WHO_DECIDES = concept(
  { skill: DISCOVERY, topic: 1, prompt: "The head of purchasing likes your offer. What do you still need to know before you call the sale likely?", when: "asked what else to find out when one buyer likes the offer", ask: "Tell us about a sale that was lost because of somebody you had not met.", explanation: "One person's liking is not a decision. Who else must agree, and what happens if nothing is bought, tell you whether there will be one." },
  [
    ["Who else has to agree, and what each of them worries about", "asked who else must agree and what worries them", "A doubt can be answered before it stops the sale."],
    ["What the hospital will do if it buys nothing at all this year", "asked what happens if nothing is bought", "Most sales are lost to doing nothing, and this shows how strong that choice is."],
  ],
  [
    ["Whether the head of purchasing would like a longer presentation", "offered the same person more of the same", "The one who is already convinced would be convinced twice."],
    ["Which colours and logo the hospital uses in its own papers", "asked about the look of the offer", "A handsome paper would go to somebody who cannot decide alone."],
  ]
);

const SOMETHING_IN_RETURN = concept(
  { skill: NEGOTIATION, topic: 2, prompt: "A customer is ready to sign if you add free training worth 3 lakh rupees. You could afford it. How do you answer?", when: "asked for something free just before the signing", ask: "What did you ask for the last time you gave something away?", explanation: "Whatever is given for nothing invites the next request and makes the first price look false. Asking for something of value in return keeps the deal fair." },
  [["Agree, if the contract runs for two years instead of one", "gave the training in return for a longer contract", "Both sides gain, and the customer learns that each wish has its price."]],
  [
    ["Agree at once so that the customer signs today", "agreed at once to close the sale", "The next request would already be on its way."],
    ["Refuse, because the price has been fixed", "refused because the price was fixed", "A deal could be lost over a sum the company could spare."],
    ["Agree, and raise the price of the first delivery by the same amount without mentioning it", "agreed and recovered the cost in secret", "The customer would find it on the first invoice and trust no other."],
  ]
);

const PLAN_FOR_AN_ACCOUNT = concept(
  { skill: ACCOUNT, topic: 3, prompt: "You write a one-page plan for your most important customer. What has to be in it to be of use in six months?", when: "asked what makes a plan for an important customer useful", ask: "Show us the plan for one of your customers. What has changed in it since you wrote it?", explanation: "A plan is useful when it says what the customer wants to achieve and who does what by when. History and totals can be looked up at any time." },
  [
    ["What the customer wants to achieve this year, in the customer's own words", "began with what the customer wants to achieve", "Every offer can be measured against something the customer has said."],
    ["The next steps, each with a name and a date", "gave every next step a name and a date", "Anyone can see in six months what was done and what was not."],
  ],
  [
    ["A history of the company since the day it was founded", "wrote down the customer's history", "The page would be interesting and lead to nothing."],
    ["The total of all invoices of the last five years", "listed the invoices of past years", "The past would be counted, and the coming year would have no plan."],
  ]
);

const HOSPITAL_GROUP = caseStudy(
  "managerial-sales-hospitals",
  "Nine hospitals, one signature",
  "A group of nine hospitals has asked you for an offer for the delivery of medical supplies. The paper they sent asks for \"the lowest price per delivery\". On a visit you see nurses keeping private stores in cupboards, because deliveries come at any hour. The finance director will sign. The head nurse, Leela Example, was not asked for her view. Two competitors are also bidding.",
  [
    {
      skill: DISCOVERY, topic: 0, prompt: "What do you do before you write the offer?",
      when: "asked for the lowest price while the wards show another problem",
      ask: "When did a customer ask you for one thing and need another? How did you find out?",
      explanation: "The cupboards show that the trouble is the hour and not the price. Finding out what they cost turns a question of price into one of value.",
      options: [
        ["strongest", "Ask Leela and the wards what the private stores hold and what gets thrown away", "asked the wards what their private stores hold and what they waste", "The offer can answer a cost that the hospital has never counted."],
        ["acceptable", "Ask the finance director whether fixed delivery hours would be of interest to the hospitals", "asked the finance director about fixed delivery hours", "The right idea reaches the one who signs, without the facts that would support it."],
        ["weak", "Answer the paper as it stands, with your lowest price", "answered the request exactly as it was written", "The sale would go to whoever is cheapest, and the nurses would keep their cupboards."],
        ["harmful", "Tell the finance director that the nurses are hoarding supplies", "reported the nurses to the finance director", "The people who know the problem best would never speak openly again."],
      ],
    },
    {
      skill: DISCOVERY, topic: 1, prompt: "The wards throw away supplies worth 40 lakh rupees a year. How do you use this?",
      when: "on learning how much the wards throw away each year",
      ask: "How have you shown a customer the cost of a problem without blaming anyone?",
      explanation: "The figure belongs to the hospital. When Leela confirms it and presents it with you, it is a finding of theirs and not a claim by a seller.",
      options: [
        ["strongest", "Check the figure with Leela, and show it to the finance director together with her", "checked the figure with the head nurse and presented it together", "The one who signs hears it from one of the hospital's own people and can believe it."],
        ["acceptable", "Put the figure on the first page of your offer, and explain how you found it", "put the figure on the first page of the offer", "It will be noticed, though the hospital may doubt a sum that comes from a seller."],
        ["weak", "Keep it for the last round, in case the price is not enough", "kept the figure for the last round", "The offer might be out of the race before the best argument was heard."],
        ["harmful", "Say 60 lakh, since nobody has ever counted it", "gave a higher figure than the one that was found", "One look at the records would end the talks and the good name with them."],
      ],
    },
    {
      skill: NEGOTIATION, topic: 2, prompt: "The finance director says that a competitor is 8 percent cheaper and asks you to match it. What do you answer?",
      when: "asked to match a cheaper competitor",
      ask: "Tell us about a time when you did not lower the price. What did you offer in its place?",
      explanation: "The cheaper offer keeps the waste. Comparing the full cost keeps the price, and a trial in two hospitals takes away the risk of believing you.",
      options: [
        ["strongest", "Compare the full cost, waste included, and offer a three-month trial in two hospitals", "compared the full cost and offered a trial in two of the hospitals", "The talk moves from price to proof, and the customer risks little by agreeing."],
        ["acceptable", "Offer 4 percent less for a contract of three years", "offered a smaller discount for a longer contract", "Something comes back for the discount, although the waste was the stronger argument."],
        ["weak", "Match the 8 percent, so as not to lose nine hospitals", "matched the competitor's price", "The sale would be won on the one point where anyone can do better tomorrow."],
        ["harmful", "Say that the competitor is well known in the trade for missing its deliveries every few weeks", "spoke badly of the competitor without proof", "The customer would remember the remark and not the offer."],
      ],
    },
    {
      skill: "Clear writing", topic: 3, prompt: "They agree to the trial. What do you write to them the same evening?",
      when: "writing to a customer on the evening of an agreement",
      ask: "What do you write down after a meeting, and who receives it?",
      explanation: "Memory differs within a day. What was agreed, how success is measured and who does what lets both sides correct a misunderstanding before it costs anything.",
      options: [
        ["strongest", "What was agreed, how the trial will be judged, and who does what by when", "wrote down what was agreed, how it will be judged and who does what", "Both sides start from the same page, and nobody has to argue about the result later."],
        ["acceptable", "A short thank-you for the good talks, with the promise of a full plan within a week", "thanked them and promised a plan within a week", "It is polite, and a week is long enough for two memories to drift apart."],
        ["weak", "The general contract with all its terms, for signature", "sent the general contract for signature", "Lawyers would be reading while the wards wait for a first delivery."],
        ["harmful", "That the group has decided for you, copied to all nine hospitals", "announced a decision that had not been made", "A trial would be turned into a promise the customer never gave."],
      ],
    },
  ]
);

const QUIET_ACCOUNT = caseStudy(
  "managerial-sales-quiet-account",
  "The customer who never complains",
  "Your second largest customer pays 9 crore rupees a year and has not complained for eighteen months. Orders have gone down a little each quarter. Your contact there, who chose you four years ago, retires in three months. The seller in charge writes in the plan: \"Relationship excellent, no action needed.\"",
  [
    {
      skill: ACCOUNT, topic: 1, prompt: "What do you make of this plan?",
      when: "reading that a quiet customer with falling orders needs no action",
      ask: "Which of your customers worries you although nothing is wrong yet?",
      explanation: "Falling orders and a leaving friend are two warnings. Silence is not content; it can also mean that the customer has stopped expecting anything.",
      options: [
        ["strongest", "Meet the customer this month, with the contact's successor and the falling orders on the list", "arranged a meeting about the falling orders and the contact's successor", "The next years are talked about while the person who trusts the company can still help."],
        ["acceptable", "Ask the seller to find out why the orders are going down", "asked the seller to find out why orders were falling", "One of the two warnings is followed, and the change of contact stays in the shadow."],
        ["weak", "Look at the account again at the end of the quarter, when the next figures for its orders are in", "waited for the next quarter's figures", "The one friend in the company would be nearly gone by then."],
        ["harmful", "Offer a discount now, to be safe", "offered a discount without knowing the reason", "Money would be given away for a problem that nobody has understood."],
      ],
    },
    {
      skill: ACCOUNT, topic: 3, prompt: "You learn that two of their plants are testing another supplier. How do you plan the next six months?",
      when: "on learning that a customer is testing another supplier",
      ask: "How did you win back a customer who had begun to look elsewhere?",
      explanation: "The plants decide with their orders. Learning what the test is about, repairing it and meeting several people there makes the account depend on more than one friendship.",
      options: [
        ["strongest", "Find out from the two plants what is missing, repair that first, and get to know three people there", "learned from the plants what was missing and built ties with several people", "The cause is dealt with, and the account no longer hangs on one person."],
        ["acceptable", "Present your newest services to the management before the contact retires", "presented new services to the management", "The top is reminded of the company, while the plants keep their reasons for testing."],
        ["weak", "Remind them of the four good years and of the contract's end date", "reminded the customer of the past and of the contract", "Neither of these answers the question the plants are asking."],
        ["harmful", "Tell the plants that their contract does not allow a second supplier", "warned the plants off with the contract", "They would obey until the contract ends, and then leave together."],
      ],
    },
  ]
);

export const MANAGERIAL_SALES = buildPaper("managerial-sales", "Sales management, Managerial and above", [
  "Large customers buy from people who have understood their work, so finding out what is needed and what it is worth comes before any offer.",
  "A sales manager succeeds through sellers, buyers and colleagues in delivery, who each need something different and all need a straight answer.",
  "What is promised in a negotiation has to be kept by the whole company afterwards, at a price that leaves something over.",
  "Steady sales come from accounts that are planned a year ahead, with fewer surprises in the last week of each quarter.",
], [
  FIRST_MEETING, WHO_DECIDES, DISCOUNT, SOMETHING_IN_RETURN, PLAN_FOR_AN_ACCOUNT, FOUR_FORECASTS, SURVEY, HANDING_OVER_WORK, TWO_RESIGN, ELEVEN_PRIORITIES,
  HOSPITAL_GROUP, QUIET_ACCOUNT, tagged(LARGE_CUSTOMER, DISCOVERY, NEGOTIATION), HARD_MANAGER, TWO_CENTRES, SIX_REQUESTS, OWN_WEEK, NEW_STATE,
]);
