// Managerial, Leadership and CXO, not IT: finance, sales, people, support and
// operations heads. Ten conceptual and twenty case questions on what these
// roles share: money, people, customers, controls and what to put first.
import { buildPaper, caseStudy, concept } from "./types";

const MONEY = "Money and value";
const CONTROL = "Controls and integrity";
const PEOPLE = "Leading people";
const DELEGATE = "Delegation";
const PLAN = "Planning and priorities";
const CUSTOMER = "Customers and commitments";
const REPORT = "Reporting and decisions";
const RISK = "Risk and resilience";

export const SENIOR_BUSINESS = buildPaper("senior-business", "Business leadership, Managerial and above", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: MONEY,
      topic: 0,
      prompt: "A product sells for 10 crore rupees a year and costs 6 crore to make and deliver. It is also charged 5 crore of head office cost, which would stay if the product were closed. What does closing it do to the company's yearly profit?",
      explanation: "The product brings in 4 crore more than it costs. The head office cost does not go away, so closing the product loses that 4 crore.",
    },
    [["It falls by 4 crore rupees", "Separates costs that would stop from costs that would stay"]],
    [
      ["It rises by 1 crore rupees, since the product makes a loss after all of its costs", "Counts a shared cost as if it would disappear"],
      ["It does not change, since the head office cost moves to other products", "Follows the shared cost and forgets the product's own margin"],
      ["It falls by 10 crore rupees, the whole of its sales", "Counts the sales and leaves out the costs that stop"],
    ]
  ),
  concept(
    {
      skill: MONEY,
      topic: 0,
      prompt: "Profit has grown by 20 percent, and the bank balance has fallen for three quarters in a row. Which causes would explain both?",
      explanation: "A sale counts as profit before the customer pays, and stock uses cash before it is sold. Both grow with the business and empty the bank.",
    },
    [
      ["Customers are taking longer to pay their invoices", "Knows that a sale is not yet cash"],
      ["The company bought stock ahead of a busy season", "Sees where growth ties up money"],
    ],
    [
      ["The machines bought five years ago lose value faster than planned", "Names a cost that lowers profit and uses no cash"],
      ["The yearly audit has not been finished yet", "Links the balance to an event that does not move money"],
    ]
  ),
  concept(
    {
      skill: DELEGATE,
      topic: 1,
      prompt: "You hand this year's supplier negotiations to one of your managers. What has to be clear on the first day for the work to be truly theirs?",
      explanation: "People can own a result when they know what is wanted, what they may decide alone and when you will look together. Without limits they must ask about everything.",
    },
    [["The result you want, what they may decide alone and when you will review it", "Hands over the decision and not only the task"]],
    [
      ["The exact steps you followed last year, in the order in which you took them", "Hands over a method and keeps the thinking"],
      ["That they should copy you on every message to a supplier so that you can step in", "Keeps the decisions while giving away the work"],
      ["That you trust them fully and do not need to hear about it", "Mistakes absence for trust"],
    ]
  ),
  concept(
    {
      skill: REPORT,
      topic: 2,
      prompt: "The table shows what four sales teams forecast and what they sold, quarter by quarter. Which team's next forecast can you plan on without changing it?",
      code: {
        language: "plaintext",
        text: `Team     Forecast            Sold
North    100   110   120      82   131    97
South    100   104   108      96   100   103
West     100   120   140     101    88   139
East     100   105   110     120   126   133`,
      },
      explanation: "South lands within about five in a hundred every time. East is just as regular but always far above its forecast, so its figure needs a correction before anyone plans on it.",
    },
    [["South, which lands close to its forecast every quarter", "Judges a forecast by how near it comes"]],
    [
      ["East, which has sold more than it forecast in every quarter so far", "Rewards a forecast that is always too low"],
      ["West, which came closest to its forecast in the latest quarter", "Judges on one quarter out of three"],
      ["North, whose best quarter was well above its forecast", "Remembers the good quarter and not the two misses"],
    ]
  ),
  concept(
    {
      skill: PLAN,
      topic: 3,
      prompt: "Your department has eleven priorities for this quarter. It finished two of last quarter's nine. Which change is most likely to improve the result?",
      explanation: "The list is longer than the capacity. Choosing few, and saying what waits, is the only change here that gives people enough time to finish something.",
    },
    [["Choose three, and write down what waits and until when", "Makes the choice that a long list avoids"]],
    [
      ["Hold a progress meeting on all eleven of them every Monday morning", "Adds reporting to a shortage of time"],
      ["Ask each person to give a little more to every priority until the quarter ends", "Spreads the same hours more thinly"],
      ["Mark five of the eleven as urgent", "Renames the list without shortening it"],
    ]
  ),
  concept(
    {
      skill: CONTROL,
      topic: 0,
      prompt: "In one department the same person adds new suppliers, approves their invoices and releases the payments. She has done this well for eight years. What is the main weakness?",
      explanation: "Controls do not judge a person. When one pair of hands holds every step, an honest mistake and a false supplier look the same and nobody else sees either.",
    },
    [["Nobody else would notice a false supplier or a wrong payment", "Looks at the process and not at the person"]],
    [
      ["Eight years in one post usually makes a person careless, so she should be moved", "Turns a gap in the process into a judgement of a person"],
      ["Payments would go out faster if three people shared the work between them", "Sees speed where the question is safety"],
      ["There is none, as long as the yearly audit finds no error", "Relies on a check that comes a year late"],
    ]
  ),
  concept(
    {
      skill: PEOPLE,
      topic: 1,
      prompt: "Two of your strongest people resign in the same month, giving \"a better offer\" as the reason. What is worth finding out before you replace them?",
      explanation: "An offer explains where people went and seldom why they were looking. What changed for them, and who else feels it, tells you whether there will be a third.",
    },
    [
      ["What changed in their work during the past six months", "Looks for the reason behind the reason"],
      ["Who else in the team is in the same position", "Thinks of the people who are still here"],
    ],
    [
      ["Which company in the city pays the highest salaries", "Accepts the first explanation as the whole one"],
      ["How soon last year's advertisement can go out again", "Fills the seats before knowing why they emptied"],
    ]
  ),
  concept(
    {
      skill: MONEY,
      topic: 2,
      prompt: "An item sells for 100 rupees and costs 80 to supply. A customer asks for 10 percent off. How much more must the customer buy for you to earn the same amount in total?",
      explanation: "The margin falls from 20 rupees to 10 on each item. Earning the same total therefore takes twice as many items.",
    },
    [["Twice as much", "Reads a discount against the margin, not the price"]],
    [
      ["10 percent more, to match the discount", "Compares the discount with the price"],
      ["About a quarter more, since the cost is 80", "Uses the cost and not what is left after it"],
      ["Half as much again", "Sees that it is more than 10 percent and stops too early"],
    ]
  ),
  concept(
    {
      skill: RISK,
      topic: 3,
      prompt: "Your department keeps a list of forty risks. All of them are marked \"medium\", and nobody has opened the list since the last audit. What would make it useful?",
      explanation: "A list helps when it says what to do first. Ranking by damage and time to recover, with a named owner for the top few, turns it into decisions.",
    },
    [["Rank them by damage and recovery time, and give the top few an owner", "Turns a record into a decision"]],
    [
      ["Add a colour and a longer description to each of the forty so that they are easier to read", "Improves the look of a list nobody uses"],
      ["Review all forty of them in the monthly meeting", "Gives small and large risks the same time"],
      ["Delete the list, since nothing on it has happened so far", "Takes luck as evidence"],
    ]
  ),
  concept(
    {
      skill: CUSTOMER,
      topic: 2,
      prompt: "Customers rate your service 4.6 out of 5. One in eight answered the survey. In the same year, the share of customers who renewed fell from 91 to 84 percent. What do you take from this?",
      explanation: "What customers do outweighs what a few of them say. Those who left probably did not answer, so they are the ones to speak to.",
    },
    [["The survey misses unhappy customers, so speak to those who left", "Trusts what people do and asks who is missing"]],
    [
      ["Service is good, so the lower renewals must be caused by the price", "Picks a cause without any evidence for it"],
      ["The two figures measure different things and cannot be read together", "Sets aside the one comparison that matters"],
      ["The survey should be sent more often until more of the customers answer it", "Works on the survey and not on the loss"],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "senior-business-board-figure",
    "The figure the board has already seen",
    "On Thursday you showed the board a yearly margin of 9.4 crore rupees. On Monday a member of your team finds that one month of freight cost was left out, and the true figure is 7.8 crore. Nobody outside your department knows.\n\nThe board used your paper to approve a new packing line for 12 crore. The contract with the supplier is to be signed on Wednesday. The line still pays for itself at the lower margin, in about five years instead of four.",
    [
      {
        skill: CONTROL,
        topic: 0,
        prompt: "What do you do on Monday?",
        explanation: "A decision is about to be signed on a wrong figure. The board must hear it from you before Wednesday, and one careful check first makes sure the second figure is right.",
        options: [
          ["strongest", "Check the new figure today, then tell the chief executive and the chair before the signing", "Acts before the decision and brings a figure that holds"],
          ["acceptable", "Call the chair at once, before the new figure has been checked by a second person", "Open and quick, with the risk of a second correction"],
          ["weak", "Prepare a full account of the mistake for next month's board meeting", "Is honest after the moment has passed"],
          ["harmful", "Let the contract go ahead, since the line pays for itself in either case, and correct the figure at the year end", "Decides for the board what it does not need to know"],
        ],
      },
      {
        skill: REPORT,
        topic: 2,
        prompt: "The chair asks for one paragraph she can send to the board. What does it have to say?",
        explanation: "The board needs the right figure, what it changes and what you recommend. Reasons and apologies matter less than being able to decide again.",
        options: [
          ["strongest", "The old and the new figure, the effect on the packing line, and whether you still recommend it", "Gives the board what it needs to decide again"],
          ["acceptable", "The old and the new figure, and an offer to answer any question before Wednesday", "Is accurate, and leaves the board to work out the effect"],
          ["weak", "How the freight invoices are processed and at which step a month can be left out of the total", "Explains the machinery and not the decision"],
          ["harmful", "That the margin was \"refined\" after a routine review", "Uses a soft word to hide a mistake"],
        ],
      },
      {
        skill: PEOPLE,
        topic: 1,
        prompt: "The month was left out by Farah, who joined in March and found the mistake herself. What do you say to her?",
        explanation: "She raised it at some risk to herself. How you treat that decides whether the next mistake reaches you in a day or in a year.",
        options: [
          ["strongest", "Thank her for raising it, and ask her to help design the check that was missing", "Makes it safe and useful to report a mistake"],
          ["acceptable", "Tell her that it can happen to anyone and that you will take care of the board yourself", "Is kind, and leaves her out of the repair"],
          ["weak", "Say nothing to her, as you do not want to make her nervous", "Leaves her to guess what you think"],
          ["harmful", "Name her in the note to the board, so that it is clear where the mistake was made", "Teaches the team to keep quiet"],
        ],
      },
      {
        skill: CONTROL,
        topic: 3,
        prompt: "You can add one lasting check before the next board paper. Which one?",
        explanation: "The gap was a whole month of one cost. Comparing each cost with the month before, by someone who did not prepare the figures, shows a gap of that size in minutes.",
        options: [
          ["strongest", "Someone who did not prepare the figures compares each cost with earlier months", "Fits the check to the kind of mistake"],
          ["acceptable", "You read every board figure yourself on the evening before it goes out", "Adds a second look and makes you the only guard"],
          ["weak", "The team signs a statement that all of the figures in the paper are complete and correct", "Adds a signature and no way to see a gap"],
          ["harmful", "The paper carries a line saying that the figures may still change", "Passes the risk to the reader"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-large-customer",
    "The customer who is a fifth of your sales",
    "One customer brings in 24 crore rupees a year, a fifth of your sales. Their new head of purchasing asks for 12 percent off, or they will move to a competitor in 90 days. After every cost of serving them, including urgent deliveries they often ask for, you keep about 9 percent.\n\nYour sales manager wants to accept. Your operations head says that the urgent deliveries, about 40 a month, are what makes the customer costly.",
    [
      {
        skill: CUSTOMER,
        topic: 2,
        prompt: "What do you find out before you answer them?",
        explanation: "A purchasing head starts with price. The people who use your service know what a change would cost them, and that tells you how much room you have.",
        options: [
          ["strongest", "What a change of supplier would cost them, from the people who use your service each day", "Looks for what the customer values besides price"],
          ["acceptable", "What the competitor charges, and what it includes in that price", "Useful, and only one side of the choice"],
          ["weak", "How much discount your own sales manager believes would be enough to keep them", "Asks inside the company what only the customer knows"],
          ["harmful", "Nothing. Agree now, and find the money by cutting the service they receive", "Promises one thing while planning another"],
        ],
      },
      {
        skill: MONEY,
        topic: 0,
        prompt: "Twelve percent off would mean a loss on this customer. What do you offer?",
        explanation: "The urgent deliveries are the real cost. A lower price in return for planned orders gives the customer a saving and leaves you a margin.",
        options: [
          ["strongest", "A lower price for orders planned a week ahead, and a separate charge for urgent ones", "Trades price for what makes the customer costly"],
          ["acceptable", "A discount of 4 percent for a contract of two years", "Keeps a margin and leaves the cause of the cost alone"],
          ["weak", "The full 12 percent for six months, in the hope that the price can be raised again afterwards", "Buys time and gives no reason why it would go up"],
          ["harmful", "The full 12 percent, without telling the chief executive that the account will lose money", "Hides a loss from those who answer for it"],
        ],
      },
      {
        skill: PEOPLE,
        topic: 1,
        prompt: "Your sales manager says that your offer will lose the account, and his bonus depends on its sales. How do you deal with that?",
        explanation: "He may know something about the customer, and his bonus pays him for sales at any price. Both deserve an answer, and both can be dealt with openly.",
        options: [
          ["strongest", "Ask for his evidence, agree on the offer together, and review what the bonus rewards", "Hears the point and sees the pull behind it"],
          ["acceptable", "Explain why you decided on this offer and ask him to present it to the customer with you", "Is clear and keeps him involved, but does not test his view"],
          ["weak", "Take over the talks yourself until the contract is signed", "Solves today's talks and weakens the person who must keep the account"],
          ["harmful", "Tell the team that he is thinking of his bonus and not of the company", "Turns a fair question into an accusation"],
        ],
      },
      {
        skill: RISK,
        topic: 3,
        prompt: "They sign for two years on your terms. What do you do about depending on one customer for a fifth of your sales?",
        explanation: "The contract gives you two years, and the risk is still there at the end of it. A target with an owner and a date uses that time.",
        options: [
          ["strongest", "Set a limit for any one customer, and a two-year plan with an owner to get below it", "Uses the time that the contract buys"],
          ["acceptable", "Keep three months of this customer's margin aside in case they leave", "Softens the blow and leaves the risk where it is"],
          ["weak", "Look at it again a few months before the contract comes to an end", "Waits until there is no time to act"],
          ["harmful", "Give them more of the team's time than anyone else, so that they never think of leaving again", "Deepens the dependence"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-hard-manager",
    "The manager who delivers",
    "Karan runs your most profitable branch. He has met every target for three years. In the past twelve months, five of his nine people have left, against one or two in the other branches. In their last interviews, three of them spoke of being shouted at in front of customers. Karan says that they \"could not keep up\".\n\nHe is the first choice for a larger role that opens in two months.",
    [
      {
        skill: PEOPLE,
        topic: 1,
        prompt: "What is your first step?",
        explanation: "Three people have said the same thing independently, so it needs a proper look. Hearing the current team and Karan himself comes before any judgement.",
        options: [
          ["strongest", "Speak with him about what was said, and hear his present team through someone they trust", "Takes it seriously and hears both sides"],
          ["acceptable", "Ask the People department to look into it and to report to you within two weeks", "Starts a fair process and stays at a distance from it"],
          ["weak", "Send all of the branch managers on a course about giving feedback", "Treats one person's conduct as everyone's gap"],
          ["harmful", "Leave it, since the branch meets its targets and those who complained have gone", "Decides that results excuse conduct"],
        ],
      },
      {
        skill: PEOPLE,
        topic: 3,
        prompt: "It is confirmed. Karan is shaken and says that nobody ever told him. What do you decide about the larger role?",
        explanation: "A larger role would put more people under the same treatment. Saying what must change, and linking the role to it, is fair to him and to them.",
        options: [
          ["strongest", "Not now. Agree on what must change, support him, and look at it again in six months", "Sets a standard and leaves him a way forward"],
          ["acceptable", "Not now, and tell him that the reason is the way he has treated people", "Is honest, without saying how he can change it"],
          ["weak", "Give the role to someone else and tell him that the other person had more experience", "Avoids the conversation he needs"],
          ["harmful", "Give him the role with a coach, since you would not want to lose him now", "Rewards the conduct and hopes for the best"],
        ],
      },
      {
        skill: REPORT,
        topic: 0,
        prompt: "How would you want to notice this earlier in any branch?",
        explanation: "The signs were there: people leaving, and what they said as they left. Reading those beside the sales figures would have shown it a year ago.",
        options: [
          ["strongest", "Look at who leaves, and why, beside each branch's results every quarter", "Puts the cost of the results next to the results"],
          ["acceptable", "Talk to two or three people in every branch yourself twice a year", "Hears it directly, if people dare to say it"],
          ["weak", "Ask the branch managers to report any problems that they have with their own people", "Asks the person who may be the problem"],
          ["harmful", "Let the People department keep such interviews to itself, to protect the branches", "Closes the one place where it was visible"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-two-centres",
    "Two service centres become one",
    "The company has decided to join its two customer service centres, in Pune and in Nagpur, by the end of June. It is now February. Together they have 64 people, and the new centre in Pune needs 52. You lead the change. The decision will not be announced for another week, and rumours have started in Nagpur.\n\nCalls are answered in about two minutes on average. A failed move in another company took it to eleven minutes for three months.",
    [
      {
        skill: PEOPLE,
        topic: 1,
        prompt: "A team lead in Nagpur asks you directly whether her centre will close. What do you tell her?",
        explanation: "You cannot announce it yet and must not deny it. Saying that a decision is coming, and when, keeps the trust you will need for the next four months.",
        options: [
          ["strongest", "\"There is a decision I cannot share today. You will all hear it from me next Tuesday.\"", "Is truthful within the limits and gives a date"],
          ["acceptable", "\"I am not able to speak about that at the moment.\"", "Does not mislead, and leaves her with the rumour"],
          ["weak", "\"Please ask the People department, as they are looking after questions of this kind.\"", "Sends her away with the question"],
          ["harmful", "\"No, there is nothing in it. Please tell your team not to worry.\"", "Buys a week of calm with the trust of four months"],
        ],
      },
      {
        skill: PLAN,
        topic: 0,
        prompt: "How do you order the move so that customers notice as little as possible?",
        explanation: "Moving one kind of call at a time shows what goes wrong while most of the service still runs as before, and leaves a way back.",
        options: [
          ["strongest", "Move one type of call first, watch the waiting time, and go on only when it holds", "Learns on a small part and keeps a way back"],
          ["acceptable", "Move everything over a quiet weekend in May, with extra people for the first two weeks", "Picks a good moment and stakes everything on it"],
          ["weak", "Let each of the two centres decide for itself when its calls should move", "Leaves the timing without an owner"],
          ["harmful", "Move the people first and the calls later, and accept that some will not be answered", "Plans for the harm it was meant to avoid"],
        ],
      },
      {
        skill: PEOPLE,
        topic: 2,
        prompt: "In April, nine experienced people in Nagpur have found other work, more than you expected. Waiting time is now four minutes. What do you do?",
        explanation: "The knowledge is leaving faster than it is being passed on. A reason to stay until June and a slower move protect the customers and the people who remain.",
        options: [
          ["strongest", "Offer a bonus for staying until June, and hold the next step until waiting time recovers", "Acts on the cause and protects the service"],
          ["acceptable", "Bring in temporary staff in Pune and keep to the plan", "Fills the seats, though not with the same knowledge"],
          ["weak", "Ask those who are left in both centres to work longer hours until the end of June", "Leans on the people most likely to leave next"],
          ["harmful", "Bring the closing date forward to May, before more of them go", "Speeds up what is causing the damage"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-six-requests",
    "Six requests, two posts",
    "The company will pay for only two new posts in your division this year. Your six department heads have each asked for one, and each calls it urgent. One of them, Leela, has threatened to resign if she does not get hers. The division has two goals for the year: keep 90 percent of customers, and open in one new state.",
    [
      {
        skill: PLAN,
        topic: 3,
        prompt: "How do you choose the two?",
        explanation: "The posts belong to the division's goals and not to the loudest request. Asking all six the same two questions makes the choice one that people can follow.",
        options: [
          ["strongest", "Ask each head what the post adds to the two goals and what stops without it, then compare", "Uses one measure for everybody"],
          ["acceptable", "Let the six heads discuss it and bring you a joint proposal within a week", "Shares the view, and may end with the best negotiator"],
          ["weak", "Give the posts to the two departments with the most people, as they have the most work", "Uses size in place of need"],
          ["harmful", "Give one of them to Leela, so that she does not leave", "Shows everybody that a threat works"],
        ],
      },
      {
        skill: DELEGATE,
        topic: 1,
        prompt: "Four heads will be disappointed. What do you do next with them?",
        explanation: "A head without the post still has the work. Telling them why, and agreeing on what may stop, deals with the need behind the request.",
        options: [
          ["strongest", "Tell each one the reason in person, and agree on what their team can stop doing", "Is open about the choice and eases the load"],
          ["acceptable", "Explain the choice and the reasons to all six in one meeting", "Is fair and clear, and leaves the load as it was"],
          ["weak", "Promise the four of them that they will be first in line for new posts next year", "Pays with something you may not have"],
          ["harmful", "Let them hear it when the posts are advertised", "Lets people learn from a notice what you owed them in person"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-tender",
    "An offer from someone you know",
    "Your department is choosing a supplier for a contract of 3 crore rupees a year. Three offers arrived in time. The second cheapest is from a company owned by the brother of your deputy, Sameer, who is on the team that decides. Sameer has not mentioned it. You recognised the name by chance.",
    [
      {
        skill: CONTROL,
        topic: 0,
        prompt: "What do you do first?",
        explanation: "He may have forgotten or may not know. Asking him directly, and taking him out of the decision, protects the company, the other suppliers and him.",
        options: [
          ["strongest", "Speak to Sameer today, take him off this decision and record why", "Is fair to him and keeps the choice clean"],
          ["acceptable", "Report it to the compliance officer and let them speak to him", "Uses the right channel and skips a conversation you owe him"],
          ["weak", "Watch how he votes, and step in only if he favours his brother's company", "Lets the conflict run until it has done its work"],
          ["harmful", "Remove the brother's offer without giving anybody a reason", "Treats one supplier unfairly and hides the problem"],
        ],
      },
      {
        skill: CONTROL,
        topic: 2,
        prompt: "Without Sameer, the team finds that his brother's offer is the best by a clear distance. What now?",
        explanation: "An offer is not worse because of a name. If someone independent confirms the choice and the link is on record, the company gets the best supplier and can show why.",
        options: [
          ["strongest", "Have someone outside the department confirm the choice, and keep the link on record", "Judges the offer on its merits and can show it"],
          ["acceptable", "Take the offer and note the family link in the file", "Is open about it, without a second pair of eyes"],
          ["weak", "Take the second best offer, so that nobody can ask any questions", "Pays more to avoid a question that has an answer"],
          ["harmful", "Take the offer, and ask the team not to mention the link", "Turns a fair choice into a secret"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-own-week",
    "Where your own week goes",
    "You have led the department for five months. Last week you approved 61 requests, most of them under 20,000 rupees, sat in 23 meetings and answered messages until ten each night. The plan for next year, which only you can write, has not been started and is due in three weeks. Your four managers say that they wait for you \"for almost everything\".",
    [
      {
        skill: DELEGATE,
        topic: 3,
        prompt: "What do you change?",
        explanation: "The approvals are the bottleneck, for you and for them. Giving the managers a clear limit frees your week and their work with the same step.",
        options: [
          ["strongest", "Let the managers approve up to a set limit, and keep two mornings a week for the plan", "Removes the cause and protects the work only you can do"],
          ["acceptable", "Ask for three weeks without meetings until the plan is finished", "Gets the plan written and returns to the same week"],
          ["weak", "Write the plan at the weekends, and keep the approvals as they are for the time being", "Pays for the problem with your own hours"],
          ["harmful", "Hand the whole plan to a manager on the last day before it is due", "Passes on a task without the time to do it"],
        ],
      },
    ]
  ),
  caseStudy(
    "senior-business-new-state",
    "Opening in a new state",
    "The company wants to enter Gujarat. A full opening costs 5 crore rupees and takes nine months. You have two pieces of evidence: a study that calls the market \"highly attractive\", and eleven enquiries from companies there in the past year. A competitor opened there in the spring. Your chief executive would like a decision this month.",
    [
      {
        skill: MONEY,
        topic: 2,
        prompt: "What do you recommend?",
        explanation: "The evidence is thin and the sum is large. Serving a few real customers from the nearest branch tests the demand for a small part of the cost, and loses little time.",
        options: [
          ["strongest", "Serve five of the eleven from the nearest branch for a quarter, with agreed tests for going on", "Buys real evidence for a small sum"],
          ["acceptable", "Visit all eleven companies this month and decide after that", "Improves the evidence, though words are not yet orders"],
          ["weak", "Order a second and more detailed study of the market before you give any recommendation", "Adds paper where customers could answer"],
          ["harmful", "Open in full at once, because the competitor is already there", "Lets a rival's choice stand in for your own reasons"],
        ],
      },
    ]
  ),
]);
