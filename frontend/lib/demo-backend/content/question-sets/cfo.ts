import { ask, part, type Paper } from "../types";

const RAISE = "Fundraising and investor relations";
const FPA = "Financial planning and analysis for a growth company";
const CONTROL = "Controls and audit readiness";
const BOARD = "Board reporting";
const SAAS = "SaaS or technology business";
const TAX = "Indian GST and transfer pricing depth";

/** Chief Financial Officer, CXO. */
export const CFO: Paper = {
  conceptual: [
    ask(RAISE, "What does a one times non-participating preference give an investor in a sale?", "Either the money put in or the share of the sale, whichever is more", "The investor chooses the better of the two and does not take both.", ["The money put in, and then a share of the rest"]),
    ask(RAISE, "Which of these weaken a company's position in a round? Choose every correct answer.", ["Less than six months of cash", "A single interested investor", "Figures that change between meetings"], "Each one gives the other side time or doubt to use.", ["A long list of customers"]),
    ask(FPA, "Revenue grows and cash falls. What is a common reason in a growing logistics firm?", "Customers pay later than carriers have to be paid", "Each new order ties up cash until the customer pays.", ["Prices are too high"]),
    ask(FPA, "Which plan helps most when growth is uncertain?", "One with a base case, a low case and the actions that each one triggers", "The company knows in advance what it will do.", ["One exact plan that is updated each year"]),
    ask(CONTROL, "What makes a weakness material for an auditor?", "A real chance that a large error would not be prevented or found in time", "The test is the possible error and not the one that happened.", ["Any error found during the audit"]),
    ask(CONTROL, "Which of these separate duties in payments? Choose every correct answer.", ["One person enters and another approves", "The person who approves cannot change bank details", "A third person reconciles the bank"], "No single person can then move money and hide it.", ["The same person enters and reconciles, with a log"]),
    ask(BOARD, "What belongs on the first page for the board?", "What has changed, what it means and what the board must decide", "The board's time goes to decisions.", ["The full accounts of the month"]),
    ask(BOARD, "A target will be missed. When does the board hear of it?", "As soon as it is likely, with the plan to respond", "Trust is lost by surprise and not by bad news.", ["At the next planned meeting, once it is certain"]),
    ask(SAAS, "Which measure shows best whether existing customers grow with the company?", "Net revenue retained from the customers of a year ago", "It takes in those who left, those who shrank and those who grew.", ["The number of new customers"]),
    ask(TAX, "The Indian company provides services to its parent abroad. What must support the price?", "A study that compares it with what unrelated companies charge", "The price between related companies must be what others would have agreed.", ["An agreement signed by both companies"]),
  ],
  cases: [
    {
      title: "Two offers for the Series C",
      situation:
        "Northwind has eleven months of cash. One investor offers a higher price and asks for a say over budgets and a double preference. Another offers a price lower by a fifth on simple terms. The chief executive prefers the higher price.",
      parts: [
        part(RAISE, "depth", "Reading terms beyond the price", "What do you put in front of the chief executive?", [
          "Show what each offer pays the founders and staff in a good, a middling and a poor sale",
          "Recommend the simple terms, because terms matter more than price",
          "Recommend the higher price and accept the terms",
        ], "The three cases show when the higher price is worth less."),
        part(RAISE, "stakeholders", "Negotiating from a sound position", "How do you go back to the first investor?", [
          "Say which two terms stop the deal, why, and what you can offer in their place",
          "Ask for simpler terms and say that there is another offer",
          "Ask for a still higher price",
        ], "A clear reason and an exchange move a term further than pressure."),
        part(FPA, "scale", "Planning the runway", "The round may take five months. What do you do today?", [
          "Set the date and the cash level at which spending is cut, and agree both with the chief executive now",
          "Cut hiring until the round closes",
          "Go on as planned, because eleven months is enough",
        ], "The decision is made while there is still a choice."),
      ],
    },
    {
      title: "Accounts that arrive on the nineteenth",
      situation:
        "Monthly accounts are ready on the nineteenth working day. The board wants them on the seventh. The finance team of nine works late every month end. Two systems do not speak to each other, and depots send their costs by email.",
      parts: [
        part(CONTROL, "execution", "Shortening the close", "What do you change first?", [
          "Map what waits for what, and move the depot costs to a fixed cut-off with estimates for the rest",
          "Buy a new finance system",
          "Add two people for month end",
        ], "Most of the days are waiting, and an estimate removes it."),
        part(BOARD, "delivery", "Agreeing steps the board can follow", "What do you tell the board?", [
          "Promise the twelfth day in two months and the seventh in six, and say what each step depends on",
          "Promise the seventh day from next month",
          "Ask the board to accept a later date",
        ], "Two steps can be checked, and the reasons are open."),
        part(CONTROL, "sustain", "Improving speed and safety together", "An early close uses more estimates. How do you keep it reliable?", [
          "Compare each estimate with the final figure every month, and report the difference",
          "Allow estimates only below a small limit",
        ], "The team learns where it is wrong, and the board sees how far."),
      ],
    },
    {
      title: "A weakness before the audit",
      situation:
        "Eight weeks before the audit you find that one manager could both approve suppliers and release payments for two years. There is no sign of loss. The manager has been there from the start and is trusted by the chief executive.",
      parts: [
        part(CONTROL, "leadership", "Acting on a control failure", "What do you do in the first week?", [
          "Separate the two rights now, have somebody independent review the payments, and tell the audit committee",
          "Separate the rights quietly and note it for the auditors",
          "Ask the manager for a written statement",
        ], "The gap is closed, the past is checked and nobody hears of it from the auditor."),
        part("Integrity", "stakeholders", "Telling people who will object", "The chief executive asks you not to tell the committee yet. What do you say?", [
          "Say that the committee has to hear it this week, and offer to go through the message together first",
          "Agree to wait until the review is finished",
          "Tell the committee without telling the chief executive",
        ], "The duty to the committee is kept, and the chief executive is not surprised."),
        part(CONTROL, "impact", "Building confidence with proof", "How do you show by the audit that it is solved?", [
          "Give the auditors the review, the date of the change and two months of payments under the new rule",
          "Give them the new policy",
        ], "Proof that the rule works is worth more than the rule."),
      ],
    },
    {
      title: "Growth that loses money",
      situation:
        "The largest customer brings a quarter of revenue. When all costs are counted, its loads lose money. Sales wants to renew at the same price, because the name attracts others. The renewal is in six weeks.",
      parts: [
        part(FPA, "model", "Showing where money is made", "What do you bring to the table?", [
          "Bring the result for each load with the three causes of the loss, and what changes if each is dealt with",
          "Bring the total loss and a new price",
          "Bring a proposal to end the contract",
        ], "The causes may be solved without raising the price for everything."),
        part(FPA, "sector", "Knowing the levers of freight", "Which lever do you try first?", [
          "Charge for waiting time at the customer's own gates, which causes most of the loss",
          "Raise all prices by the same share",
          "Pay carriers less",
        ], "The price follows the cost, and the customer can lower it."),
        part(BOARD, "agenda", "Keeping growth and value together", "Sales says that finance is against growth. How do you answer?", [
          "Agree one measure with sales that counts growth and margin together, and use it for the bonus",
          "Explain the figures again",
          "Leave it to the chief executive",
        ], "Both teams then work for the same result."),
      ],
    },
    {
      title: "The road to a listing",
      situation:
        "The board would like to be ready for a listing in three years. The company has forty legal agreements with related parties, finance runs on spreadsheets and there is no internal audit. Bankers say that it can be done in eighteen months.",
      parts: [
        part(CONTROL, "stage", "Preparing a company to be public", "What do you tell the board?", [
          "Show the three gaps that take longest, begin with those, and set the date when the first is closed",
          "Agree to eighteen months and start with the bankers",
          "Advise against a listing",
        ], "The slowest gap sets the date, and not the wish."),
        part(BOARD, "leadership", "Building the team it needs", "Which person do you hire first?", [
          "Hire a controller who has taken a company through this, so that you are not the only one who knows how",
          "Hire an investor relations lead",
          "Promote the strongest analyst",
        ], "The work rests on the accounts long before it rests on the story."),
        part(TAX, "sector", "Clearing related party matters", "What do you do with the forty agreements?", [
          "List them by size and risk, end those without a purpose, and bring the rest to market terms with support",
          "Have a law firm review all forty",
          "Disclose them as they are",
        ], "Fewer and supported agreements are what a regulator will look for."),
      ],
    },
    {
      title: "A product nobody has priced",
      situation:
        "The company wants to sell its dispatch software to other carriers as a subscription. The head of product expects a hundred customers in the first year. There is no price, no plan for support and no experience of selling software.",
      parts: [
        part(SAAS, "model", "Valuing a new line of business", "What do you ask for before you put money in?", [
          "Ask for ten carriers who would pay, what they pay now, and the cost of serving one of them",
          "Ask for a five year plan",
          "Ask for a list of competitors",
        ], "Ten real conversations say more than a long plan."),
        part(SAAS, "stage", "Releasing money in steps", "How do you fund it?", [
          "Release a first amount for six months, with the results that release the next",
          "Fund the full first year",
          "Wait until the round has closed",
        ], "The company learns at a price it can afford."),
        part(FPA, "impact", "Measuring a subscription business", "Which figure do you follow first?", [
          "Follow whether the first customers still use and pay for it after six months",
          "Follow the number of customers signed",
          "Follow the revenue of the first quarter",
        ], "In a subscription the value comes from those who stay."),
      ],
    },
    {
      title: "Twenty minutes with the board",
      situation:
        "The board has given finance twenty minutes. You have a missed quarter, a strong cash result, the audit finding and the Series C to cover. Two members are new.",
      parts: [
        part(BOARD, "agenda", "Choosing what the board discusses", "How do you use the time?", [
          "Send the figures ahead, take three minutes on them, and spend the rest on the round and the finding",
          "Go through all four topics evenly",
        ], "The time goes to the two matters on which the board can act."),
        part("Clear writing", "delivery", "Being straight about a miss", "A new member asks whether the missed quarter will hurt the round. What do you say?", [
          "Say yes, how much you think, and what the investors have already been told",
          "Say that the cash result makes up for it",
        ], "The answer is useful, and it agrees with what the investors know."),
      ],
    },
  ],
  coding: [],
};
