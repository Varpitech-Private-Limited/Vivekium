// Chief Financial Officer and other finance leaders. Ten conceptual and twenty
// case questions on raising money, planning for growth, controls that stand up
// to a listing, and what a board needs to decide.
import { BOARD_FIGURE, ONE_PERSON_PAYS, PROFIT_AND_CASH, TENDER } from "./senior-business";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const FUND = "Fundraising and investor relations";
const PLAN = "Financial planning and analysis for a growth company";
const CONTROL = "Controls and audit readiness";
const BOARD = "Board reporting";
const SOFTWARE = "SaaS or technology business";
const TAX = "Indian GST and transfer pricing depth";

export const SHARE_SOLD = concept(
  { skill: FUND, topic: 0, prompt: "Investors value the company at 400 crore rupees before their money, and put in 100 crore. Nothing else changes. What share of the company do they hold afterwards?", when: "asked what share a new investor holds after a round", ask: "How did you explain the cost of your last round to the founders?", explanation: "The company is worth 500 crore once the money is in it, and 100 of those 500 are theirs. Dividing by the value before the money is the usual mistake." },
  [["20 percent", "divided the new money by the value after the round", "Founders hear the true price of the round before they agree to it."]],
  [
    ["25 percent", "divided the new money by the value before the round", "The founders would be told that they give away more than they do."],
    ["16 percent", "arrived at a share that is too small", "The founders would find out at the signing that the round costs them more."],
    ["It depends on how many shares there are", "held that the share depends on the number of shares", "A plain question from the board would be left without an answer that the terms already give."],
  ]
);

export const TERMS_BEYOND_PRICE = concept(
  { skill: FUND, topic: 2, prompt: "Two offers for your Series C carry the same valuation. Which terms can change what founders and staff receive far more than the valuation suggests?", when: "comparing two investment offers with the same valuation", ask: "Which term in an investment agreement did you fight hardest to change, and why?", explanation: "Who is paid first, and out of whose share the option pool comes, decide what is left for the others. The other two change work and cost, not the division." },
  [
    ["A right for the new investors to receive twice their money before anyone else is paid", "saw what it means when new investors are paid twice their money first", "In a modest sale that one line could leave founders and staff with very little."],
    ["A larger option pool that is created out of the present owners' shares", "saw who pays for a larger option pool", "The headline price is lower than it looks, and the board can negotiate on the real one."],
  ],
  [
    ["Fourteen days' notice for each board meeting in place of seven", "worried about the notice period for board meetings", "Attention would go to a habit of the calendar while money was being given away."],
    ["The law firm that writes the final agreement for both sides", "worried about which law firm writes the agreement", "Fees are small beside the terms that divide a sale."],
  ]
);

export const RUNWAY = concept(
  { skill: PLAN, topic: 0, prompt: "The company holds 48 crore rupees and spends 3 crore a month more than it earns. Planned hiring raises this to 4 crore after six months. How long does the money last?", when: "asked how long the money lasts when spending is about to rise", ask: "How do you explain to a board how long the money will last?", explanation: "Six months at 3 crore use 18 and leave 30. At 4 crore a month, that lasts seven and a half months more." },
  [["Between 13 and 14 months", "counted the months before and after the planned hiring", "The next round can be started while there is still time to choose between investors."]],
  [
    ["16 months", "left the planned hiring out of the count", "The search for new money would begin months too late."],
    ["12 months", "used the higher spending from the first day", "It is a safe error, although hiring might be stopped without need."],
    ["It cannot be said before the next round has closed", "held that nothing can be said before the next round", "The board would lose the one figure that tells it when to act."],
  ]
);

export const CONTROLS_THAT_HOLD = concept(
  { skill: CONTROL, topic: 1, prompt: "A listing is eighteen months away. Which signs show that the company's controls will stand up to it?", when: "asked what shows that controls are ready for a listing", ask: "Which control in your company would you show an auditor first? Which one would you rather not show?", explanation: "Auditors test whether a control works every month and can be proved. A manual describes an intention, and a clean opinion says little about what was never tested." },
  [
    ["Each control leaves a record that somebody else can check", "looked for controls that leave a record others can check", "What can be proved each month will not surprise anyone in the year of the listing."],
    ["The books close within eight days, with few corrections afterwards", "looked at how soon the books close and how often they are corrected", "A quick close that holds shows that the figures are right at the first attempt."],
  ],
  [
    ["The manual of procedures was rewritten last year and runs to 200 pages", "trusted a long manual of procedures", "Paper of that kind says what should happen, and an audit asks what did."],
    ["The auditors have never raised a question", "took the auditors' silence as proof", "Nobody may have looked at the places where the trouble is."],
  ]
);

export const LONG_BOARD_PACK = concept(
  { skill: BOARD, topic: 2, prompt: "Your board receives 64 pages. At its last meeting it spent an hour on page 9, about travel costs, and ten minutes on the plan for the year. What do you change first?", when: "with a board that spends its time on details in a long report", ask: "What is on the first page of your board report, and who decided that?", explanation: "A board talks about what it is shown first. Two pages with the changes, the reasons and the decisions needed steer the meeting to what only the board can do." },
  [["Open with two pages: what changed, why, and which decisions are needed", "put the changes, the reasons and the needed decisions at the front", "The meeting is spent on what only a board can decide."]],
  [
    ["Cut each section to half of its present length and leave their order as it is", "cut every section to half its length", "The report would be shorter, and travel costs would still come before the plan."],
    ["Send all of it two days earlier so that every member can read each page", "sent the same report earlier", "More time to read would bring more questions about details."],
    ["Go through the report page by page at the meeting so that nothing is missed", "went through the report page by page", "The time would be gone before the plan for the year was reached."],
  ]
);

export const PAID_FOR_A_YEAR = concept(
  { skill: SOFTWARE, topic: 0, prompt: "On 1 January a customer pays 12 lakh rupees for a year's use of your software. How much of it is revenue for the quarter that ends on 31 March?", when: "asked how much of a yearly payment counts as revenue in one quarter", ask: "How do you explain to a sales team that cash received is not yet revenue?", explanation: "Revenue follows the service. A quarter of the year has been delivered by the end of March, and the remaining 9 lakh are still owed to the customer as service." },
  [["3 lakh rupees", "counted only the months that had been delivered", "Revenue shows what was earned, and investors can rely on the growth they see."]],
  [
    ["12 lakh rupees", "counted the full payment at once", "Growth would look strong in one quarter and vanish in the next."],
    ["Nothing until the year is over", "counted nothing before the year is over", "Work that was delivered and paid for would be missing from the figures."],
    ["1 lakh rupees", "counted a single month", "The quarter would be reported far below what was earned."],
  ]
);

export const SAME_CUSTOMERS_LATER = concept(
  { skill: SOFTWARE, topic: 1, prompt: "A year ago, all your customers together paid 10 crore rupees a year. Those same customers pay 10.8 crore today, after some have left. New customers add another 3 crore. What do these figures tell you?", when: "reading what the same customers pay a year later", ask: "Which figure about your customers do you look at first each month?", explanation: "The first two figures leave new customers out. They show that what the remaining customers added is more than what was lost with those who left." },
  [["Present customers grow by themselves, even after those who left", "saw that the present customers grow by themselves", "Part of the growth comes without the cost of finding anybody new, which investors value highly."]],
  [
    ["No customer has left during the year", "concluded that nobody had left", "The customers who did leave would go unnoticed, along with their reasons."],
    ["Growth comes from new customers only", "gave all the credit to new customers", "Money would go into finding customers and away from those who already pay more each year."],
    ["The two figures should be added and reported as one, since both are growth", "added the two figures into one", "Nobody could see any longer which part of the growth lasts by itself."],
  ]
);

export const SERVICES_AT_COST = concept(
  { skill: TAX, topic: 1, prompt: "Your Indian company writes software for its own subsidiary in Singapore and charges exactly what the work costs. What is the main tax concern?", when: "with work for a foreign subsidiary charged at cost", ask: "How have you set prices between companies of the same group, and what did you keep as proof?", explanation: "Companies of one group must deal with each other as strangers would. A stranger would charge a profit, so the tax office may add one and tax it." },
  [["An unrelated company would charge a profit, so the tax office may add one", "saw that a stranger would have charged a profit", "The price can be corrected and documented before the tax office sets one."]],
  [
    ["There is none, since a company that makes no profit on work owes no tax", "saw no concern because no profit was made", "The missing profit is exactly what the tax office would ask about."],
    ["Software may not be billed to companies abroad", "believed that such work may not be billed abroad", "The company would worry about a rule that does not exist and miss the one that does."],
    ["The subsidiary has to register for Indian GST before it can receive the work", "looked for the problem in the subsidiary's registration", "The question of the price between the two companies would stay open."],
  ]
);

const SERIES_C = caseStudy(
  "leadership-finance-series-c",
  "Six weeks to the signing",
  "You are raising 150 crore rupees. The main terms are agreed, and the signing is six weeks away. The new investor's team finds that the 62 crore of yearly recurring revenue in your presentation includes 5 crore of setup fees, which each customer pays once. Your chief executive says, \"Everybody counts it like that.\" The company's money lasts for seven more months.",
  [
    {
      skill: FUND, topic: 2, prompt: "What do you do about the figure?",
      when: "on finding one-time fees in the recurring revenue shown to investors",
      ask: "Tell us about a figure in an investor presentation that you had to correct. How did you do it?",
      explanation: "Fees paid once do not recur. Correcting it for everyone, with the way it is counted, costs a little now and protects every later figure.",
      options: [
        ["strongest", "Correct it to 57 crore for every investor, and show how it is counted", "corrected the figure for every investor and showed how it is counted", "Investors who see a finance chief correct a figure unasked will believe the next one."],
        ["acceptable", "Correct it for the investor who found it, and check the other slides for the same fault", "corrected it for the investor who asked and checked the other slides", "The question is answered honestly, while the other investors still hold the old figure."],
        ["weak", "Keep the figure and explain that new customers bring new setup fees every year", "kept the figure and argued that new customers bring new fees", "The argument is known to every investor, and it would cost trust that is needed for the signing."],
        ["harmful", "Say that the 5 crore belongs to contracts which are about to be renewed", "gave an untrue reason for the difference", "A false statement during a round can end it, and follow the company for years."],
      ],
    },
    {
      skill: FUND, topic: 0, prompt: "The investor now offers a choice: the old valuation, with the right to twice their money first, or a valuation 12 percent lower with the usual right to their money once. What do you advise the board?",
      when: "advising the board on a high price with hard terms or a lower one with usual terms",
      ask: "How have you shown a board what the terms of an offer would mean in a sale?",
      explanation: "The high price is paid back by the hard term unless the company sells for a great deal. Showing the result at several sale prices makes that visible.",
      options: [
        ["strongest", "The lower valuation, shown with what each owner would receive at three sale prices", "advised the lower price with usual terms and showed the result at several sale prices", "The board decides on what owners would really receive and not on a headline."],
        ["acceptable", "A week's delay, so that a second investor can be asked for an offer on the usual terms", "asked for a week to find a second offer on usual terms", "Another offer would help, although the board still has no advice on this one."],
        ["weak", "The old valuation, since the next round will be measured against it", "advised the higher price because later rounds are measured against it", "Pride in the price would be paid for by founders and staff in any ordinary sale."],
        ["harmful", "The old valuation, with a note on the terms at the end of the papers", "advised the higher price and left the hard term to a note at the end", "The board would sign something it had not been helped to see."],
      ],
    },
    {
      skill: PLAN, topic: 3, prompt: "The signing slips by two months. What do you change in the plan?",
      when: "with the signing delayed and seven months of money left",
      ask: "What did you hold back when money came later than planned?",
      explanation: "Two months out of seven are gone. Holding what brings in no revenue buys time, and a date for the loan means the decision is not left to the last week.",
      options: [
        ["strongest", "Hold the hires that bring in no revenue, and set a date for deciding on a short loan", "held the hires that bring in no revenue and set a date for deciding on a loan", "The company keeps growing where it earns, and it never has to negotiate in its last weeks."],
        ["acceptable", "Stop all hiring until the money is in the bank", "stopped all hiring until the money arrived", "Cash is protected, and the sales that investors want to see slow down as well."],
        ["weak", "Nothing for now, because seven months are longer than the delay", "changed nothing because the money outlasts the delay", "A second delay would leave the company asking for terms and not setting them."],
        ["harmful", "Pay suppliers two months later and let them find out by themselves", "let suppliers find out that they would be paid late", "Word of late payments reaches investors faster than any presentation."],
      ],
    },
    {
      skill: "Clear writing", topic: 2, prompt: "The money has arrived. What do you put in your first monthly letter to the investors?",
      when: "writing the first monthly letter to new investors",
      ask: "Show us how you begin a letter to investors in a month that went badly.",
      explanation: "Investors can help when they see the same figures each month, know what went wrong and are told what is needed. News of awards helps nobody decide.",
      options: [
        ["strongest", "Cash, growth and spending against the plan, what went wrong, and where you need help", "wrote about cash, growth and spending against the plan, and where help is needed", "Investors can help early, because the letter tells them where."],
        ["acceptable", "A table with the same six figures every month, and a line on each that has moved", "sent the same table of figures each month with a line on each change", "It is honest and easy to compare, though the reader has to guess what would help."],
        ["weak", "New customers, press articles and awards, with the figures to follow each quarter", "wrote about new customers and awards", "Pleasant reading of that kind makes the first bad quarter a shock."],
        ["harmful", "The full figures in good months, and a short greeting in the others", "sent figures only in good months", "Investors would soon read every short letter as bad news that is being hidden."],
      ],
    },
  ]
);

const PLAN_TOO_FAST = caseStudy(
  "leadership-finance-plan",
  "The second half will bring it back",
  "The plan for this year takes revenue from 80 to 130 crore rupees. After four months, revenue is 9 percent below the plan. Costs are exactly on plan, because all 45 planned people have been hired. The head of Sales says that the second half always brings it back. In the past two years, the second half brought 54 percent of the year's revenue. The plan needs 61 percent.",
  [
    {
      skill: PLAN, topic: 0, prompt: "What do you do with the forecast?",
      when: "with revenue behind plan and a second half that is expected to make up for it",
      ask: "Tell us about a plan you had to change during the year. What made you sure?",
      explanation: "The hope rests on a second half that has not happened in two years. Orders and past seasons give three cases that people can plan on.",
      options: [
        ["strongest", "Build it again from orders and past seasons, with a low, a middle and a high case", "built it again from orders and past seasons, with three cases", "Leaders can prepare for more than one future and see which one is arriving."],
        ["acceptable", "Take 9 percent off the rest of the year and leave the costs as they are for now", "took the same percentage off the rest of the year", "That is nearer to the truth, and nobody knows yet whether the gap is growing."],
        ["weak", "Leave it until the figures for the half year are complete", "waited for the half-year figures", "Two more months of spending would follow a plan that no longer holds."],
        ["harmful", "Keep the total and move the missing revenue into the second half", "moved the missing revenue into the second half", "The gap would grow out of sight until it could not be closed any more."],
      ],
    },
    {
      skill: BOARD, topic: 2, prompt: "Your middle case is now 118 crore. The board meets in nine days. How does it hear about this?",
      when: "with a lower forecast to bring to the board within days",
      ask: "How did your board last learn that a year would miss its plan?",
      explanation: "Boards forgive a missed plan sooner than a surprise. A call first and a paper with choices let the members arrive ready to decide.",
      options: [
        ["strongest", "Call the chair now, then send the members the new case with the choices they have", "called the chair at once and sent the members the new case with their choices", "The meeting starts with a decision, because the surprise is already over."],
        ["acceptable", "Put the new case on the first page of the papers, which go out five days before", "put the new case on the first page of the papers", "Everyone is told in time, though the chair learns of it together with all the others."],
        ["weak", "Present it at the meeting, after the news about three large new customers", "presented it at the meeting after some good news", "Members would spend the meeting on their surprise and decide nothing."],
        ["harmful", "Show the old plan at the meeting, and tell the chair in private afterwards", "showed the old plan and told only the chair", "The board would be deciding on figures that its finance chief no longer believes."],
      ],
    },
    {
      skill: PLAN, topic: 3, prompt: "Costs now have to follow. Where do you begin?",
      when: "asked where to begin when costs must follow lower revenue",
      ask: "Which costs did you cut first the last time, and which did you protect?",
      explanation: "Open posts and campaigns that have not paid back were planned for growth that is not there. Holding them saves money without breaking what works.",
      options: [
        ["strongest", "With open posts and campaigns that have not earned back their cost", "began with open posts and campaigns that had not paid back", "Spending comes down where the growth did not arrive, and what earns money is left alone."],
        ["acceptable", "With the same percentage for every department, decided by each head", "asked every department for the same percentage", "It is quick and looks fair, and it cuts what works as deeply as what does not."],
        ["weak", "With travel and office costs, since nobody will object to those", "began with travel and office costs", "The savings would be too small to matter, and the real choice would still be waiting."],
        ["harmful", "With the two people who check payments every month", "gave up the people who check payments", "A saving of two salaries would open the door to losses that nobody sees."],
      ],
    },
    {
      skill: "Leading people", topic: 1, prompt: "The head of Sales says that your forecast makes him look like a failure. What do you answer?",
      when: "with the head of Sales feeling accused by the new forecast",
      ask: "Tell us about a colleague who took your figures personally. How did you go on working together?",
      explanation: "He knows the orders better than anyone. Going through them together makes the forecast better, and it becomes his as well.",
      options: [
        ["strongest", "Go through the orders with him, and change whatever he can show to be wrong", "went through the orders together and changed what was shown to be wrong", "The forecast improves, and the person who has to deliver it stands behind it."],
        ["acceptable", "Explain that the forecast describes the year and does not judge him or his team", "explained that the forecast judges nobody", "It is kind and true, and what Sales knows about the orders stays unused."],
        ["weak", "Ask the chief executive to explain the forecast to him", "left the explanation to the chief executive", "Two leaders who must work together would speak through a third."],
        ["harmful", "Raise the forecast a little, so that he will support it before the board", "raised the forecast a little to win support", "Everyone would learn that the figures can be negotiated."],
      ],
    },
  ]
);

export const LISTING = caseStudy(
  "leadership-finance-listing",
  "What the auditors will find",
  "Your company wants to list its shares in eighteen months. You find three gaps. In two of five warehouses the stock differs from the books by 4 percent. Many sales contracts exist only in people's mailboxes. And the company rents an office from the founder's wife, well above the market price, which the accounts do not mention.",
  [
    {
      skill: CONTROL, topic: 0, prompt: "In which order do you deal with the three?",
      when: "with three gaps to close before a listing",
      ask: "Which gap in your controls did you close first when you took over, and why that one?",
      explanation: "The rent is hidden from the owners and can be disclosed this week. The stock changes the profit. The contracts take longest and harm least while they wait.",
      options: [
        ["strongest", "Disclose the rent now, then the stock counts, then the contracts", "disclosed the rent first, then turned to the stock and the contracts", "What owners must know comes first, and what changes the profit comes next."],
        ["acceptable", "The stock counts first, since they change the profit, then the rent and the contracts", "began with the stock because it changes the profit", "Real money is dealt with, while something that owners should know stays hidden for longer."],
        ["weak", "The contracts first, since they can be finished without any argument", "began with the contracts because nobody would argue", "Months would go into the gap that matters least."],
        ["harmful", "All three, once the date of the listing has been fixed", "put off all three until the date was fixed", "The auditors would find them first, and the date would move."],
      ],
    },
    {
      skill: "Integrity", topic: 2, prompt: "The founder asks you to leave the rent out. \"It is a small sum, and it will look bad.\" What do you say?",
      when: "asked by the founder to keep a payment to the family out of the accounts",
      ask: "Has an owner ever asked you to leave something out of the accounts? What did you say?",
      explanation: "It has to be disclosed whatever its size. Offering a way to put it right, a market rent that the board approves, gives the founder something better than silence.",
      options: [
        ["strongest", "That it must be disclosed, and that a market rent approved by the board will look far better", "insisted on disclosing it and offered a way to put it right", "The rule is kept, and the founder is helped to stand on firm ground."],
        ["acceptable", "That it must be disclosed, and that you will ask the auditors about the wording", "insisted on disclosing it and turned to the auditors for the wording", "The accounts will be right, though the rent itself stays too high."],
        ["weak", "That there is time to think about it, since the accounts are not due yet", "put the question off because the accounts were not due", "The founder would hear a yes, and the next talk would be harder."],
        ["harmful", "That you will book it with the general office costs, where nobody asks", "agreed to hide it among the general office costs", "A small sum that is hidden becomes a large question about everything else in the books."],
      ],
    },
    {
      skill: CONTROL, topic: 3, prompt: "Three months later, the stock agrees with the books. What makes sure that it still does in a year?",
      when: "with the stock put right and a year to go before the listing",
      ask: "How do you find out whether a control is still being done when nobody asks about it?",
      explanation: "A control lasts when the people on the spot do it as part of their work, leave a record, and know that someone else repeats some of it.",
      options: [
        ["strongest", "Each warehouse records its counts, and another team repeats a few of them", "had warehouses record their counts and another team repeat a few", "The habit stays where the goods are, and somebody would notice if it stopped."],
        ["acceptable", "The finance team takes over the counts in all five of the warehouses", "gave all the counting to the finance team", "The counts will be done, at a cost, and the warehouses no longer feel responsible."],
        ["weak", "The managers confirm in writing every quarter that their counts are right", "asked managers to confirm the counts in writing", "Signatures would arrive on time whether or not anybody had counted."],
        ["harmful", "The extra counts stop, and start again a month before the audit", "stopped the counts until shortly before the audit", "The difference would come back unseen, and the last month would not be enough to explain it."],
      ],
    },
  ]
);

const TAX_LETTER = caseStudy(
  "leadership-finance-tax",
  "A letter from the tax office",
  "Your company pays its subsidiary in Dubai 6 crore rupees a year. The contract says only \"marketing support\". The tax office asks why this price is right and gives you 30 days. In the same week, your tax manager finds that 40 lakh of GST credit was claimed on invoices from a supplier who never paid that tax to the government.",
  [
    {
      skill: TAX, topic: 0, prompt: "What do you do first about the letter?",
      when: "asked by the tax office to justify payments to a foreign subsidiary",
      ask: "How did you prepare the last time a tax office questioned a price inside your group?",
      explanation: "The answer is in the facts: what was done, by whom, and what a stranger would have charged. Without them, no adviser can write a reply that holds.",
      options: [
        ["strongest", "Collect what was done, by whom, and what unrelated firms charge for it", "collected what was done, by whom, and what others charge for it", "The reply rests on facts that can be checked, whichever way the answer turns out."],
        ["acceptable", "Send the letter and the contract to your tax adviser, and ask for a draft reply", "passed the letter and the contract to an adviser", "An expert is needed here, and will soon ask for the facts that nobody has collected."],
        ["weak", "Ask for more time, and wait with the rest until it has been granted", "asked for more time and waited", "Days would be lost that may not be given back."],
        ["harmful", "Have a detailed contract written and dated to the start of the year", "had a contract written with an earlier date", "A question about a price would become a question about forged papers."],
      ],
    },
    {
      skill: TAX, topic: 3, prompt: "What do you do about the 40 lakh of credit?",
      when: "with tax credit claimed on invoices whose tax was never paid",
      ask: "How do you make sure that your suppliers have paid the tax you claim back?",
      explanation: "The credit depends on the supplier having paid. Giving it back with interest limits the cost, and checking other suppliers finds the next case before the tax office does.",
      options: [
        ["strongest", "Return it with interest, press the supplier to pay, and check the other suppliers", "returned the credit, pressed the supplier and checked the others", "The cost is limited to one case, and the next one is found inside the company."],
        ["acceptable", "Return it with interest and stop buying from this supplier from today", "returned the credit and dropped the supplier", "The company is in order again, although the same gap may exist with others."],
        ["weak", "Write to the supplier, and leave the credit as it is until he replies", "waited for the supplier's reply before acting", "Interest would grow every month while the answer is awaited."],
        ["harmful", "Leave it, since the goods and the invoices were real", "left the credit in place because the invoices were real", "A mistake that is known and kept is treated far more severely than one that is corrected."],
      ],
    },
  ]
);

const SALARY_FREEZE = caseStudy(
  "leadership-finance-freeze",
  "A message to 600 people",
  "The board has decided that salaries will not rise this year. Hiring goes on in two departments. The managers heard about it an hour ago, and the message to all 600 people goes out this evening under your name.",
  [
    {
      skill: "Clear writing", topic: 3, prompt: "What does the first paragraph say?",
      when: "writing to everybody that salaries will not rise this year",
      ask: "How did you last tell people something they did not want to read? What was your first sentence?",
      explanation: "People look for one thing: what happens to my pay. The decision, the reason and the date of the next look answer that before rumours do.",
      options: [
        ["strongest", "That salaries stay as they are, why, and when this will be looked at again", "gave the decision, the reason and the date of the next look at once", "People may be unhappy, and they know where they stand."],
        ["acceptable", "That the company has to save, and that each manager will explain the details", "named the need to save and left the details to managers", "The managers will be asked at once, each will answer a little differently."],
        ["weak", "How the market has changed, and what the company has reached in spite of it", "began with the market and the company's successes", "Readers would search for the news and trust the rest of the text less for having to."],
        ["harmful", "That the yearly salary review has been moved, without a new date", "called it a review that was moved", "The truth would come out within a day, and the next message would not be believed."],
      ],
    },
  ]
);

export const LEADERSHIP_FINANCE = buildPaper("leadership-finance", "Finance leadership, Leadership and CXO", [
  "The person who holds this post signs for the money of owners and lenders, so the arithmetic of a round, a forecast and a tax claim has to be sure before any opinion counts.",
  "A finance chief works through the figures and the people behind them, and has to win over founders, sales heads and auditors who all want something different.",
  "Investors and the board know the company mostly through this person's reports, which makes openness about bad news part of the job itself.",
  "What a finance leader leaves behind is a plan that holds, controls that work without being watched, and money that arrives before it is needed.",
], [
  SHARE_SOLD, TERMS_BEYOND_PRICE, RUNWAY, tagged(PROFIT_AND_CASH, PLAN), tagged(ONE_PERSON_PAYS, CONTROL), CONTROLS_THAT_HOLD, LONG_BOARD_PACK, PAID_FOR_A_YEAR, SAME_CUSTOMERS_LATER, SERVICES_AT_COST,
  SERIES_C, PLAN_TOO_FAST, tagged(BOARD_FIGURE, CONTROL, BOARD, "Leading people", CONTROL), LISTING, TAX_LETTER, tagged(TENDER, "Integrity", CONTROL), SALARY_FREEZE,
]);
