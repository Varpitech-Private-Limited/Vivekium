import type { Dossier } from "../types";

export const FARHAN: Dossier = {
  marks: { conceptual: "RRRRRPRWRR", cases: "SSSSSASSAAASSSKASSSA" },
  grades: { overall: "H", job: "M", functional: "H", business: "H", outcomes: "M" },
  narrative:
    "Farhan leads through other leaders. Before he spoke to the board about missed promises he sorted a year of missed work by what had stopped it, and brought the two largest causes. His managers commit only to work that is understood and staffed, and tell him in the first month what is at risk. He lets a new manager hold the hard conversation and goes through it with her afterwards.\n\nHe treats strategy in the same manner. A platform plan begins with what every possible future needs, and names the signs that would start the rest. He told a chief executive that joining two systems takes a year, gave three reasons and said what could run side by side from the first month.\n\nThe open points are smaller. He would test a claim about scale by comparing with other companies, and cost programmes were left to a central group. The final round can deal with ambition, pay and his ties to Corbel.",
  strengths: ["Builds managers and does not replace them", "Brings a board the causes and the choice, and no excuses", "Plans for an open future without paying for all of it"],
  gaps: ["Tests of capacity rest on comparison and not on a trial", "Cost is managed by a group and not by the teams that cause it"],
  focus: ["The present employer's likely counter-offer", "How he would share the first year between people, plan and incidents"],
  skills: {
    "Leading engineering managers": ["H", "Coaches a manager before and after a hard talk and leaves the authority with her.", "Leads the engineering managers behind route planning, pricing and dispatch at Corbel Freight Tech."],
    "Delivery planning and predictability": ["H", "Commits to less, counts only finished work and shows what moves out when something comes in.", "Reports that quarterly commitments became predictable under him."],
    "Hiring and growing teams": ["M", "Gives internal candidates a trial with a way back and hires one leader from outside. He left out a part of what makes hiring quick and fair.", "Grew from one team to three at Quillon Payments."],
    "Architecture judgement for distributed systems": ["M", "Takes the most costly dependency first. He tied the split of a system to its size and not to the need for independent releases.", "Built and led backend services before he managed teams."],
    "Logistics or marketplace domain": ["H", "Measures a freight platform by loads that are moved and paid without a person stepping in.", "In logistics technology since 2021."],
    "Cloud cost management": ["M", "Follows the cost of one shipment. Would give the work to a small central group.", "Ran a cloud cost programme in 2022."],
    "Clear writing": ["H", "Gives the answer, the reasons and the first step.", undefined],
    "Judgement under pressure": ["H", "Starts with the failure that stops the trucks and puts the trade openly before the board.", undefined],
  },
  job: {
    remarks:
      "Farhan meets all four must-have requirements, and in leading managers and in delivery he exceeds them. His view of delivery is that a smaller promise which is kept gives the rest of the company something to plan on. In architecture his judgement is commercial: he separated dispatch first because it stops the trucks, and gave the other five teams an order. He linked the splitting of systems to their size, which is a common belief and a costly one. For this role it matters that he asks good questions and has strong engineers around him, and both seem likely. His experience in freight shortens the start.",
    aligned: ["Developing managers through their own work", "Delivery that others can plan on", "Knowledge of freight"],
    partial: ["When to split a system", "Speed and fairness in hiring"],
    gaps: [],
    probes: [
      "Which of your managers has grown most, and what was your part in it?",
      "When did splitting a system turn out to be a mistake?",
      "How long does it take you to hire a manager, and where is the time lost?",
    ],
    groups: {
      must: ["H", "Leadership and delivery are outstanding. Hiring and architecture are good."],
      nice: ["H", "Knows freight well and has run a cost programme."],
      capabilities: ["H", "Clear, calm and open about trade-offs."],
    },
  },
  functional: {
    remarks:
      "Farhan's leadership has a steady logic. He finds out what stopped the work, sets a standard his managers can own and accepts that he will hear bad news early. When sales had promised a feature outside the plan he showed what would move, and left the choice to the people who run the business. In a quiet week he gave the first unhurried hour to a manager who wanted to talk about her future. After a reorganisation he would raise pay where people had left, before asking those who stayed. That was his only quick answer in this area, and it touched the subject he usually handles best.",
    aligned: ["Clear standards for commitments", "Coaching before, during and after a hard moment", "Leaves business choices with the business"],
    partial: ["Finding out why people leave"],
    gaps: [],
    probes: [
      "Tell me about a manager you had to remove from the role.",
      "What would your present managers say you should stop doing?",
      "How do you say no to a chief executive?",
    ],
    groups: {
      depth: ["H", "Chooses the first repair by what a failure costs."],
      leadership: ["H", "Raises leaders and keeps their authority whole."],
      execution: ["H", "Settles an argument between five opinions with the record of a year."],
      stakeholders: ["H", "Makes the trade visible and lets the right people choose."],
    },
  },
  business: {
    remarks:
      "Farhan thinks as a member of the company's leadership and not as its engineer. He refused a saving that would slow the matching of loads, and showed how many loads each second costs. He knew that cold chain first needs a temperature record that a customer and an inspector can trust. With a rival that may be bought he asked to see the whole code, more than anybody can read in a week, where the way money and customers are stored would tell more. His message to the chief executive afterwards was exact, usable and free of drama. The board can work with a person who speaks like this.",
    aligned: ["Weighs a saving against lost business", "Plans in stages when the future is open", "Speaks to leaders in decisions"],
    partial: ["Choosing what to examine in a purchase"],
    gaps: [],
    probes: [
      "Which strategic decision at Corbel did you change, and how?",
      "What would you want to know first about a company we may buy?",
      "Where should this company not build its own technology?",
    ],
    groups: {
      sector: ["H", "Knows what a new line of freight asks of the platform."],
      model: ["H", "Turns seconds into loads and loads into money."],
      stage: ["H", "Combines leaders from within with experience from outside."],
      agenda: ["H", "Pays for what is certain and waits for a sign on the rest."],
    },
  },
  outcomes: {
    remarks:
      "Farhan reports that he made commitments predictable, cut incidents that reach customers and slowed the growth of cloud cost, three of the five results this job is judged on. The assessment supports the first most clearly. On incidents he wins the time for repair by showing the board its cost, and then told customers only that the systems were working again, where a date for lasting change would have rebuilt trust. On cost he relied on a central group and on praise. His figures have not been confirmed by anybody outside his resume, and references from Corbel would add a great deal.",
    aligned: ["Predictable commitments", "Funding repair with the board's agreement"],
    partial: ["Making teams responsible for their own cost", "Telling customers what will be different"],
    gaps: ["Testing capacity before it is needed"],
    assumptions: ["The results at Corbel are his own account and have not been checked."],
    probes: [
      "What share of quarterly commitments did Corbel keep before you came, and what share now?",
      "Which team lowered its cost by itself, and what made it do so?",
      "How would you test whether our platform holds twice the volume?",
    ],
    groups: {
      impact: ["M", "Good results on cost and incidents, more from the centre than from the teams."],
      delivery: ["H", "Pays for resilience by moving two named features."],
      scale: ["M", "Shares success through praise, and trusts comparison where a trial would tell."],
      sustain: ["M", "Uses quiet weeks for tidying up, and could use them to prevent the next failure."],
    },
    results: [
      ["H", "Commits to less, finishes it and hears of risks in the first month."],
      ["M", "Removes the most costly dependency first. Has done similar work at Corbel."],
      ["M", "Trials for two people from within and one leader from outside. Settling them needs care."],
      ["M", "Knows the right measure. Teams would need their own targets."],
      ["H", "Showed how such a plan is built while the future is still open."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Farhan may join, and his present employer is likely to try to keep him.",
    rationale: "He lives in Bengaluru, and his notice of ninety days fits the joining window exactly. A buy-out is possible, though he wants at least sixty days to hand over his teams. His expected pay is inside the range. Corbel may offer him a wider role, and he says openly that he would weigh it.",
    unknowns: ["What Corbel will offer", "How he sees equity"],
    probes: ["What could Corbel offer that would make you stay?", "What do you need from the chief executive before you sign?"],
  },
  stay: {
    likelihood: "High",
    statement: "Farhan is likely to stay for several years if the scope is real.",
    rationale: "He has stayed about five years with each of his employers. He wants to build the engineering organisation with the chief executive and learn to work with a board. The role offers both. It would lose him if the decisions were taken elsewhere.",
    unknowns: ["How much of the platform plan he would decide himself"],
    probes: ["Which decisions must be yours in this role?", "What would make you leave after one year?"],
  },
};

export const RADHIKA: Dossier = {
  marks: { conceptual: "RPRRRRRRWR", cases: "SAKSKASSAAAKKAKKKKAA" },
  grades: { overall: "P", job: "H", functional: "M", business: "P", outcomes: "P" },
  narrative:
    "Radhika is a finance leader of real substance. She read two investment offers by what each would pay in a good, a middling and a poor sale. She closed a control gap in the first week, had the past two years reviewed by somebody independent and told the audit committee, although the chief executive had asked her to wait. She offered to go through the message with him first. That is integrity with manners.\n\nThe company she would join is younger and faster than the ones she knows. She would keep eleven months of cash without a trigger for action, would wait with a new product until the round is closed and advised against a listing where the board had asked for a path to one. These are the answers of a careful finance director in an established business. The question for the chief executive is whether he needs that care, or somebody who has already lived with risk at this stage. An open conversation about it should come before any offer.",
  strengths: ["Firm and courteous on matters of control", "Reads the terms of an investment and not only its price", "Trusted experience in audit, debt and working capital"],
  gaps: ["Cautious where the company has to move", "Has not raised equity from venture investors", "Software and subscription business is new to her"],
  focus: ["Her view of risk in a growing company", "What she would do in the first ninety days about cash"],
  skills: {
    "Fundraising and investor relations": ["M", "Explained what a preference pays and compared two offers in three cases. She did not name everything that weakens a company in a round.", "Negotiated a term loan and prepared a sale to a strategic buyer. No venture round is described."],
    "Financial planning and analysis for a growth company": ["M", "Knows why cash falls while revenue grows. For the runway she set no level at which spending would be cut.", "Finance lead at Ostrava Logistics while its revenue more than doubled."],
    "Controls and audit readiness": ["H", "Separates duties, has the past reviewed and informs the committee within the week.", "Nine years in audit and work on an IPO in 2011."],
    "Board reporting": ["H", "Brings bad news early and puts the decision on the first page.", "Reports to the regional board at Marlow Consumer Goods."],
    "SaaS or technology business": ["N", "Would watch the number of new customers, where the growth of existing ones says more.", undefined],
    "Indian GST and transfer pricing depth": ["M", "Knows how a price between related companies is supported. She would disclose forty agreements without clearing them first.", "Lists GST and transfer pricing among her skills."],
    Integrity: ["H", "Informed the committee against the chief executive's wish, and told him so first.", undefined],
    "Clear writing": ["M", "Precise and brief. She treats every topic with the same weight.", undefined],
  },
  job: {
    remarks:
      "On the requirements of the post Radhika is a very good match. Controls and board reporting are at the level of a listed company. She knows what makes a weakness material, and she acted on one in the right order. In planning she understands how a logistics business uses up cash as it grows, because she has lived through it at Ostrava. Fundraising needs a closer look. Her knowledge of terms is sound, and her experience is in debt and in a sale and not in a venture round. Technology business is new to her, which the job lists as useful and not as essential.",
    aligned: ["Controls that stand up to an audit", "Early and honest board reporting", "Cash in a growing logistics business"],
    partial: ["What weakens a company in negotiations"],
    gaps: ["Measures of a subscription business"],
    probes: [
      "Which investor have you turned down, and why?",
      "What did cash look like in the hardest month at Ostrava?",
      "How would you prepare for your first venture round?",
    ],
    groups: {
      must: ["H", "Controls and board reporting are excellent, fundraising and planning are good."],
      nice: ["P", "Tax between related companies is familiar. Software business is not."],
      capabilities: ["H", "Integrity was shown in the most difficult situation of the assessment."],
    },
  },
  functional: {
    remarks:
      "Radhika commands her field and stands by her duty. She began the faster close with a map of what waits for what, and moved the depots to a fixed cut-off with estimates for the rest. It is a practical answer from somebody who has done it. With an investor whose terms were too hard, she asked for simpler ones and mentioned the other offer. Saying which two terms stop the deal, and what she could give in exchange, would have moved more. For the team she would hire a person for investor relations first, although the work ahead rests on the accounts.",
    aligned: ["Acts on a control gap within a week", "A realistic way to a faster close", "Loyal to the committee and fair to the chief executive"],
    partial: ["Negotiating with a reason and an exchange", "The order in which to build a team"],
    gaps: [],
    probes: [
      "Tell me about a time when a chief executive wanted you to keep something back.",
      "Which two terms in an investment would you never accept?",
      "Whom would you hire first here, and what would you stop doing yourself?",
    ],
    groups: {
      depth: ["H", "Reads an offer through the cases in which it matters."],
      leadership: ["M", "Decisive on control. Would fill a visible post before the necessary one."],
      execution: ["H", "Knows where the days of a slow close are lost."],
      stakeholders: ["M", "Clear and correct, with room to bargain better."],
    },
  },
  business: {
    remarks:
      "This part separates Radhika's past from the role ahead. With the largest customer losing money, she brought the total loss and a new price. The three causes behind the loss, and above all the hours spent waiting at that customer's gates, would have opened a better talk. When sales called finance an enemy of growth she left it to the chief executive. She advised the board against a listing where it had asked how to become ready. For the software product she wanted a list of competitors before a talk with ten carriers. She protects value reliably. The company also needs somebody who helps to create it.",
    aligned: ["Understands how freight uses up cash"],
    partial: ["Finding the causes behind an unprofitable customer", "Pricing in freight"],
    gaps: ["Building a shared goal with sales", "Taking measured risk on a new product", "A path to a listing"],
    probes: [
      "The board wants to list in three years. Which three gaps do you close first?",
      "How would you and the head of sales agree on one measure of success?",
      "Which risk did you take in your career that paid off?",
    ],
    groups: {
      sector: ["P", "Raises prices for all, where waiting time at the gates is the cause."],
      model: ["P", "Sees the loss clearly and its causes too late."],
      stage: ["P", "Prefers to wait where the company has to learn quickly."],
      agenda: ["P", "Leaves the conflict between growth and margin to the chief executive."],
    },
  },
  outcomes: {
    remarks:
      "Radhika's record is strong in results of another kind. She released a large amount of working capital at Marlow and arranged a term loan at Ostrava. For the results named here the picture is mixed. A close in seven days and an audit without a material weakness are within her reach, and she showed how she would get there, although she would first ask the board to accept a later date. The round and the runway are less certain. She would carry on as planned with eleven months of cash, and with a round that may take five of them that leaves little room if something slips.",
    aligned: ["Audit readiness with proof"],
    partial: ["A faster close in steps the board can follow", "Being open about a missed quarter"],
    gaps: ["A cash level that triggers action", "Judging a subscription by the customers who stay"],
    assumptions: ["The working capital and revenue figures are taken from her resume and have not been checked."],
    probes: [
      "At which cash level would you cut spending, and who would know that beforehand?",
      "How was the working capital at Marlow released, and what did suppliers say?",
      "What would you tell an investor about a missed quarter?",
    ],
    groups: {
      impact: ["P", "Hands auditors a policy, and follows early revenue where lasting use would say more."],
      delivery: ["P", "Asks the board for a later date instead of offering steps."],
      scale: ["P", "Keeps to the plan without a point at which it changes."],
      sustain: ["M", "Limits estimates by size. Comparing them with the final figures would teach more."],
    },
    results: [
      ["P", "Reads terms very well. A venture round would be her first."],
      ["M", "Knows where the days are lost and has a workable first step."],
      ["H", "Closes the gap, has the past checked and informs the committee."],
      ["P", "Set no level of cash at which the company would act."],
      ["P", "Has worked on an IPO as an auditor. Building the team for one is new."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Radhika may join, with two other paths open to her.",
    rationale: "Her notice is three months without a buy-out, which uses the whole joining window. She is willing to move from Mumbai. She is in the second round with a listed company in Mumbai, with an answer due in about six weeks, and Marlow may offer her a post in Singapore. Her expected pay is inside the range.",
    unknowns: ["How she ranks the three possibilities", "What her family thinks of a move"],
    probes: ["What does this role give you that a listed company does not?", "What would Marlow have to offer to keep you?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "Radhika may stay if she and the chief executive agree on risk.",
    rationale: "She has stayed six years or more with every employer, which speaks for commitment. She wants to own the finance function and lead a company towards a listing. She also needs a chief executive who treats finance as a partner. If pace and caution collide in the first year, that condition will not hold.",
    unknowns: ["How the two would settle a disagreement"],
    probes: ["Describe the best working relationship you have had with a chief executive.", "How would you tell him that he is taking too much risk?"],
  },
};
