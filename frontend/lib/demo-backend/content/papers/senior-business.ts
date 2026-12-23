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
  "A leader at this level signs for money, contracts and people, so reading a margin, a cash balance or a gap in a control correctly comes before everything else.",
  "This role works through managers, and its results depend on what those managers feel free to say and to decide.",
  "The person in this post speaks for the business to its board, its customers and its owners, with figures that others act on.",
  "A department delivers what its leader has chosen to finish, so the choices about order, risk and time carry this part of the job.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: MONEY,
      topic: 0,
      prompt: "A product sells for 10 crore rupees a year and costs 6 crore to make and deliver. It is also charged 5 crore of head office cost, which would stay if the product were closed. What does closing it do to the company's yearly profit?",
      when: "asked what closing a product with a shared head office cost would do to profit",
      ask: "Tell us about a product, a branch or a service that you considered closing. Which costs would have stayed?",
      explanation: "The product brings in 4 crore more than it costs. The head office cost does not go away, so closing the product loses that 4 crore.",
    },
    [["It falls by 4 crore rupees", "separated the costs that would stop from the costs that would stay", "The company is spared the closing of something that still pays part of everybody's rent."]],
    [
      ["It rises by 1 crore rupees, since the product makes a loss after all of its costs", "counted the shared cost as if it would disappear with the product", "A product that earns its keep would be closed, and yearly profit would fall by its whole margin."],
      ["It does not change, since the head office cost moves to other products", "followed the shared cost and forgot the product's own margin", "The board would be told that nothing changes while a real contribution was lost."],
      ["It falls by 10 crore rupees, the whole of its sales", "counted all of the sales as lost and forgot the costs that would stop", "The product would look untouchable, and a fair decision about it could not be made."],
    ]
  ),
  concept(
    {
      skill: MONEY,
      topic: 0,
      prompt: "Profit has grown by 20 percent, and the bank balance has fallen for three quarters in a row. Which causes would explain both?",
      when: "asked why the bank balance can fall while profit grows",
      ask: "When did cash last run tighter than the profit suggested? What did you do in the first month?",
      explanation: "A sale counts as profit before the customer pays, and stock uses cash before it is sold. Both grow with the business and empty the bank.",
    },
    [
      ["Customers are taking longer to pay their invoices", "pointed to customers taking longer to pay", "A sale is not treated as cash until it is paid, which is what keeps salaries safe."],
      ["The company bought stock ahead of a busy season", "pointed to stock bought ahead of a busy season", "Growth is seen as something that has to be financed, early enough to arrange it."],
    ],
    [
      ["The machines bought five years ago lose value faster than planned", "pointed to machines losing value faster than planned", "That lowers profit and uses no cash, so the real drain would go on unseen."],
      ["The yearly audit has not been finished yet", "pointed to the unfinished yearly audit", "An audit moves no money, and the search for the missing cash would start in the wrong place."],
    ]
  ),
  concept(
    {
      skill: DELEGATE,
      topic: 1,
      prompt: "You hand this year's supplier negotiations to one of your managers. What has to be clear on the first day for the work to be truly theirs?",
      when: "asked what a manager needs on the first day of taking over supplier negotiations",
      ask: "What have you handed over completely in the past year? How did you agree on what the person could decide alone?",
      explanation: "People can own a result when they know what is wanted, what they may decide alone and when you will look together. Without limits they must ask about everything.",
    },
    [["The result you want, what they may decide alone and when you will review it", "made the result, the limits of the manager's own authority and the day of review clear", "The decision is handed over with the task, so the manager can really own the outcome."]],
    [
      ["The exact steps you followed last year, in the order in which you took them", "passed on last year's steps in their exact order", "The manager would copy a method, and nobody new would learn to negotiate."],
      ["That they should copy you on every message to a supplier so that you can step in", "asked to be copied on every message to a supplier", "Suppliers would soon see who really decides and go round the manager."],
      ["That you trust them fully and do not need to hear about it", "expressed full trust and asked to hear nothing more", "A manager in difficulty would have nowhere to go until the contracts were signed."],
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
      when: "choosing which sales team's forecast can be planned on",
      ask: "Whose forecasts do you trust today, and whose do you adjust? How did you come to that?",
      explanation: "South lands within about five in a hundred every time. East is just as regular but always far above its forecast, so its figure needs a correction before anyone plans on it.",
    },
    [["South, which lands close to its forecast every quarter", "chose the team that lands close to its forecast in every quarter", "Stock and hiring can be planned on a figure like that, and good luck is not mistaken for accuracy."]],
    [
      ["East, which has sold more than it forecast in every quarter so far", "chose the team that always sells far more than it says", "A forecast that is always too low leaves the company short of stock every quarter."],
      ["West, which came closest to its forecast in the latest quarter", "chose the team that came closest in the latest quarter only", "One good quarter would carry a plan that the two before it do not support."],
      ["North, whose best quarter was well above its forecast", "chose the team with the most impressive single quarter", "The two misses beside it were overlooked, and the plan would share their fate."],
    ]
  ),
  concept(
    {
      skill: PLAN,
      topic: 3,
      prompt: "Your department has eleven priorities for this quarter. It finished two of last quarter's nine. Which change is most likely to improve the result?",
      when: "with far more priorities for the quarter than the department has ever finished",
      ask: "What did you decide not to do this year? Who was disappointed, and what did you tell them?",
      explanation: "The list is longer than the capacity. Choosing few, and saying what waits, is the only change here that gives people enough time to finish something.",
    },
    [["Choose three, and write down what waits and until when", "chose a few and wrote down what waits and until when", "The hard choice is made openly, so people get enough time to finish something."]],
    [
      ["Hold a progress meeting on all eleven of them every Monday morning", "set up a weekly progress meeting on all of them", "Hours would go into reporting on work that already lacks hours."],
      ["Ask each person to give a little more to every priority until the quarter ends", "asked everybody to give a little more to each", "The same effort would be spread more thinly, and as little would be finished as before."],
      ["Mark five of the eleven as urgent", "marked about half of them as urgent", "The list would get new labels and stay as long as it was."],
    ]
  ),
  concept(
    {
      skill: CONTROL,
      topic: 0,
      prompt: "In one department the same person adds new suppliers, approves their invoices and releases the payments. She has done this well for eight years. What is the main weakness?",
      when: "asked about a trusted person who adds suppliers, approves invoices and releases payments alone",
      ask: "Which step in your department could one person do alone without anybody noticing a mistake? What have you done about it?",
      explanation: "Controls do not judge a person. When one pair of hands holds every step, an honest mistake and a false supplier look the same and nobody else sees either.",
    },
    [["Nobody else would notice a false supplier or a wrong payment", "saw that nobody else would notice a false supplier or a wrong payment", "The process is judged and not the person, which protects the company and a loyal colleague alike."]],
    [
      ["Eight years in one post usually makes a person careless, so she should be moved", "concluded that long service makes people careless and wanted a move", "A gap in the process would become a judgement of a person, and the next one would sit in the same gap."],
      ["Payments would go out faster if three people shared the work between them", "wanted the work shared so that payments go out faster", "Speed was offered as the answer to a question about safety."],
      ["There is none, as long as the yearly audit finds no error", "saw no weakness as long as the yearly audit finds nothing", "A false supplier could be paid for a year before anybody looked."],
    ]
  ),
  concept(
    {
      skill: PEOPLE,
      topic: 1,
      prompt: "Two of your strongest people resign in the same month, giving \"a better offer\" as the reason. What is worth finding out before you replace them?",
      when: "after two strong people resigned in one month for a better offer",
      ask: "Tell us about the last strong person who left you. What did you learn, and what did you change?",
      explanation: "An offer explains where people went and seldom why they were looking. What changed for them, and who else feels it, tells you whether there will be a third.",
    },
    [
      ["What changed in their work during the past six months", "asked what had changed in their work over the past months", "The offer explains where they went, and this finds out why they were looking."],
      ["Who else in the team is in the same position", "asked who else in the team is in the same position", "The people who are still here come first, and a third resignation may be prevented."],
    ],
    [
      ["Which company in the city pays the highest salaries", "looked into which company in the city pays most", "The first explanation would be taken as the whole one, and pay would rise without holding anybody."],
      ["How soon last year's advertisement can go out again", "wanted the old advertisement out again as soon as possible", "The posts would be filled before anyone knew why they had emptied."],
    ]
  ),
  concept(
    {
      skill: MONEY,
      topic: 2,
      prompt: "An item sells for 100 rupees and costs 80 to supply. A customer asks for 10 percent off. How much more must the customer buy for you to earn the same amount in total?",
      when: "asked how much more a customer must buy to make up for a discount",
      ask: "Tell us about a discount you refused or changed. What did you offer in its place?",
      explanation: "The margin falls from 20 rupees to 10 on each item. Earning the same total therefore takes twice as many items.",
    },
    [["Twice as much", "read the discount against the margin and not against the price", "Sales talks can be led with the true cost of a concession in mind."]],
    [
      ["10 percent more, to match the discount", "compared the discount with the price alone", "Discounts would be given away that look small and take half of what the item earns."],
      ["About a quarter more, since the cost is 80", "worked from the cost and not from what is left after it", "The volume asked of the customer would be far too low, and the account would earn less than before."],
      ["Half as much again", "saw that a small increase is not enough but stopped too early", "The direction is right, though a deal signed on that figure would still lose money."],
    ]
  ),
  concept(
    {
      skill: RISK,
      topic: 3,
      prompt: "Your department keeps a list of forty risks. All of them are marked \"medium\", and nobody has opened the list since the last audit. What would make it useful?",
      when: "with a long list of risks that all carry the same mark and that nobody opens",
      ask: "What are the top risks in your present department? Who owns each of them?",
      explanation: "A list helps when it says what to do first. Ranking by damage and time to recover, with a named owner for the top few, turns it into decisions.",
    },
    [["Rank them by damage and recovery time, and give the top few an owner", "ranked them by damage and recovery time and gave the top few an owner", "A forgotten record turns into decisions, with a name behind each of them."]],
    [
      ["Add a colour and a longer description to each of the forty so that they are easier to read", "added colours and longer descriptions", "The list would look better, and nobody would act on it any sooner."],
      ["Review all forty of them in the monthly meeting", "reviewed every one of them each month", "Small risks would take the time that the dangerous ones need."],
      ["Delete the list, since nothing on it has happened so far", "deleted the list because nothing on it had happened", "Luck would be taken as proof, and the first serious event would find nobody prepared."],
    ]
  ),
  concept(
    {
      skill: CUSTOMER,
      topic: 2,
      prompt: "Customers rate your service 4.6 out of 5. One in eight answered the survey. In the same year, the share of customers who renewed fell from 91 to 84 percent. What do you take from this?",
      when: "with good survey answers from a few customers and fewer customers renewing",
      ask: "Tell us about a time when a good figure hid a bad one. What made you look further?",
      explanation: "What customers do outweighs what a few of them say. Those who left probably did not answer, so they are the ones to speak to.",
    },
    [["The survey misses unhappy customers, so speak to those who left", "saw that the survey misses unhappy customers and went to those who had left", "What customers do counts for more here than what a few of them say, so the loss can be stopped."]],
    [
      ["Service is good, so the lower renewals must be caused by the price", "put the lower renewals down to price", "Prices might be cut without any evidence, and customers would go on leaving for another reason."],
      ["The two figures measure different things and cannot be read together", "held that the two figures cannot be read together", "The one comparison that shows the problem would be set aside."],
      ["The survey should be sent more often until more of the customers answer it", "wanted the survey sent more often", "Work would go into the survey while the customers it misses kept leaving."],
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
        when: "on finding that the board had approved an investment on a wrong margin",
        ask: "Tell us about a mistake in figures that had already gone to your board or your owners. How soon did they hear, and from whom?",
        explanation: "A decision is about to be signed on a wrong figure. The board must hear it from you before Wednesday, and one careful check first makes sure the second figure is right.",
        options: [
          ["strongest", "Check the new figure today, then tell the chief executive and the chair before the signing", "had the new figure checked the same day and told the chief executive and the chair before the signing", "The board can still decide again, and it hears a figure that will hold."],
          ["acceptable", "Call the chair at once, before the new figure has been checked by a second person", "called the chair at once, before anybody had checked the new figure", "Openness came first, at the risk of having to correct the correction."],
          ["weak", "Prepare a full account of the mistake for next month's board meeting", "prepared a full account for the next month's meeting", "The truth would arrive after the contract had been signed."],
          ["harmful", "Let the contract go ahead, since the line pays for itself in either case, and correct the figure at the year end", "let the contract go ahead and planned to correct the figure at the year end", "A decision that belongs to the board was made for it in silence, which few boards forgive."],
        ],
      },
      {
        skill: REPORT,
        topic: 2,
        prompt: "The chair asks for one paragraph she can send to the board. What does it have to say?",
        when: "asked by the chair for a short correction to send to the board",
        ask: "How do you write to your board when something has gone wrong? What comes in the first sentence?",
        explanation: "The board needs the right figure, what it changes and what you recommend. Reasons and apologies matter less than being able to decide again.",
        options: [
          ["strongest", "The old and the new figure, the effect on the packing line, and whether you still recommend it", "gave both figures, the effect on the investment and a clear recommendation", "Board members have everything they need to decide again in one reading."],
          ["acceptable", "The old and the new figure, and an offer to answer any question before Wednesday", "gave both figures and offered to answer questions", "It is accurate, and the board has to work out for itself what the change means."],
          ["weak", "How the freight invoices are processed and at which step a month can be left out of the total", "explained how freight invoices are processed", "The board would learn how the mistake happened and not what to do about it."],
          ["harmful", "That the margin was \"refined\" after a routine review", "wrote that the margin had been refined after a routine review", "A soft word would cover a mistake, and the next paper would be read with suspicion."],
        ],
      },
      {
        skill: PEOPLE,
        topic: 1,
        prompt: "The month was left out by Farah, who joined in March and found the mistake herself. What do you say to her?",
        when: "with a new colleague owning up to the mistake behind the wrong figure",
        ask: "Who in your team last brought you bad news about their own work? What did you say to them?",
        explanation: "She raised it at some risk to herself. How you treat that decides whether the next mistake reaches you in a day or in a year.",
        options: [
          ["strongest", "Thank her for raising it, and ask her to help design the check that was missing", "thanked the colleague and asked for help in designing the missing check", "Reporting a mistake becomes safe and useful, so the next one will arrive early."],
          ["acceptable", "Tell her that it can happen to anyone and that you will take care of the board yourself", "said that it can happen to anyone and took the board on alone", "It is a kind answer, and it leaves the colleague without a part in the repair."],
          ["weak", "Say nothing to her, as you do not want to make her nervous", "said nothing so as not to make the colleague nervous", "Silence leaves a new person to guess, and people usually guess the worst."],
          ["harmful", "Name her in the note to the board, so that it is clear where the mistake was made", "named the colleague in the note to the board", "The whole team would learn to keep quiet about mistakes."],
        ],
      },
      {
        skill: CONTROL,
        topic: 3,
        prompt: "You can add one lasting check before the next board paper. Which one?",
        when: "choosing one lasting check before the next board paper",
        ask: "Which check on your own figures is made by somebody else? What has it found?",
        explanation: "The gap was a whole month of one cost. Comparing each cost with the month before, by someone who did not prepare the figures, shows a gap of that size in minutes.",
        options: [
          ["strongest", "Someone who did not prepare the figures compares each cost with earlier months", "had somebody who did not prepare the figures compare each cost with earlier months", "The check fits the kind of mistake that was made and shows a missing month in minutes."],
          ["acceptable", "You read every board figure yourself on the evening before it goes out", "planned to read every board figure personally the evening before", "A second look is added, and it depends on one tired reader."],
          ["weak", "The team signs a statement that all of the figures in the paper are complete and correct", "had the team sign that the figures are complete", "A signature would be collected, and a missing cost would still not be seen."],
          ["harmful", "The paper carries a line saying that the figures may still change", "added a line to say that the figures may change", "The risk would be passed to the board, which would stop relying on the papers."],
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
        when: "facing a large customer's demand for a discount under threat of leaving",
        ask: "Before your last hard negotiation, what did you find out, and from whom?",
        explanation: "A purchasing head starts with price. The people who use your service know what a change would cost them, and that tells you how much room you have.",
        options: [
          ["strongest", "What a change of supplier would cost them, from the people who use your service each day", "asked the people who use the service daily what a change of supplier would cost them", "That shows how much room there is, before a single figure is offered."],
          ["acceptable", "What the competitor charges, and what it includes in that price", "asked what the competitor charges and what is included", "The answer is useful, and it covers only one side of the customer's choice."],
          ["weak", "How much discount your own sales manager believes would be enough to keep them", "asked the company's own sales manager how much discount would do", "A guess from inside the company would set the price for a fifth of its sales."],
          ["harmful", "Nothing. Agree now, and find the money by cutting the service they receive", "agreed at once and planned to cut the customer's service to pay for it", "The customer would find out within months and leave with good reason."],
        ],
      },
      {
        skill: MONEY,
        topic: 0,
        prompt: "Twelve percent off would mean a loss on this customer. What do you offer?",
        when: "making an offer to a customer whose urgent orders eat up the margin",
        ask: "Tell us about a customer who cost more than they brought in. How did you change the terms?",
        explanation: "The urgent deliveries are the real cost. A lower price in return for planned orders gives the customer a saving and leaves you a margin.",
        options: [
          ["strongest", "A lower price for orders planned a week ahead, and a separate charge for urgent ones", "offered lower prices for orders planned ahead and charged separately for urgent ones", "The customer saves money, and the cause of the high cost is dealt with."],
          ["acceptable", "A discount of 4 percent for a contract of two years", "offered a smaller discount for a two-year contract", "A margin is kept, and the costly urgent deliveries go on as before."],
          ["weak", "The full 12 percent for six months, in the hope that the price can be raised again afterwards", "gave the full discount for six months in the hope of raising the price later", "No customer accepts that rise without a reason, and the loss would become permanent."],
          ["harmful", "The full 12 percent, without telling the chief executive that the account will lose money", "gave the full discount without telling the chief executive about the loss", "A loss of that size would be hidden from the person who has to answer for it."],
        ],
      },
      {
        skill: PEOPLE,
        topic: 1,
        prompt: "Your sales manager says that your offer will lose the account, and his bonus depends on its sales. How do you deal with that?",
        when: "with a sales manager opposing the offer while his bonus depends on the account",
        ask: "Tell us about a manager whose bonus pulled the wrong way. What did you do about it?",
        explanation: "He may know something about the customer, and his bonus pays him for sales at any price. Both deserve an answer, and both can be dealt with openly.",
        options: [
          ["strongest", "Ask for his evidence, agree on the offer together, and review what the bonus rewards", "asked for the manager's evidence, agreed on the offer together and reviewed what the bonus rewards", "The point is heard on its merits, and the pull behind it is put right."],
          ["acceptable", "Explain why you decided on this offer and ask him to present it to the customer with you", "explained the decision and had the manager present it as well", "The manager stays involved and knows the reasons, though his warning was never tested."],
          ["weak", "Take over the talks yourself until the contract is signed", "took over the talks until the contract was signed", "The customer would see that its own contact no longer decides, and the account would suffer later."],
          ["harmful", "Tell the team that he is thinking of his bonus and not of the company", "told the team that the manager was thinking of his bonus", "A fair question would be turned into an accusation in front of colleagues."],
        ],
      },
      {
        skill: RISK,
        topic: 3,
        prompt: "They sign for two years on your terms. What do you do about depending on one customer for a fifth of your sales?",
        when: "with a signed contract and a fifth of sales still resting on one customer",
        ask: "How much of your present business rests on one customer or one person? What is the plan?",
        explanation: "The contract gives you two years, and the risk is still there at the end of it. A target with an owner and a date uses that time.",
        options: [
          ["strongest", "Set a limit for any one customer, and a two-year plan with an owner to get below it", "set a limit for any one customer and a two-year plan with an owner", "The time that the contract buys is used to remove the danger."],
          ["acceptable", "Keep three months of this customer's margin aside in case they leave", "kept some months of that margin aside", "A loss would hurt less, and the dependence would be the same."],
          ["weak", "Look at it again a few months before the contract comes to an end", "put the question off until shortly before the contract ends", "By then no time would be left to win other customers."],
          ["harmful", "Give them more of the team's time than anyone else, so that they never think of leaving again", "gave that customer more of the team's time than any other", "The company would lean even harder on the one customer it cannot afford to lose."],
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
        when: "with a successful branch manager losing people who speak of being shouted at",
        ask: "Tell us about somebody with excellent results whose behaviour worried you. What was your first step?",
        explanation: "Three people have said the same thing independently, so it needs a proper look. Hearing the current team and Karan himself comes before any judgement.",
        options: [
          ["strongest", "Speak with him about what was said, and hear his present team through someone they trust", "spoke with the manager and heard the present team through somebody they trust", "The matter is taken seriously, and both sides are heard before anyone judges."],
          ["acceptable", "Ask the People department to look into it and to report to you within two weeks", "asked the People department to report within two weeks", "A fair process begins, although the leader who is responsible stays at a distance from it."],
          ["weak", "Send all of the branch managers on a course about giving feedback", "sent every branch manager on a course about feedback", "One person's conduct would be treated as everyone's gap, and nothing would change in that branch."],
          ["harmful", "Leave it, since the branch meets its targets and those who complained have gone", "left it because the branch meets its targets", "Results would be seen to excuse the conduct, and more good people would go."],
        ],
      },
      {
        skill: PEOPLE,
        topic: 3,
        prompt: "It is confirmed. Karan is shaken and says that nobody ever told him. What do you decide about the larger role?",
        when: "deciding on a larger role for a manager whose conduct has been confirmed",
        ask: "Tell us about a promotion you held back. What did you tell the person, and what happened next?",
        explanation: "A larger role would put more people under the same treatment. Saying what must change, and linking the role to it, is fair to him and to them.",
        options: [
          ["strongest", "Not now. Agree on what must change, support him, and look at it again in six months", "held the role back, agreed on what must change and set a date to look again", "The standard is clear, and a capable manager still has a way forward."],
          ["acceptable", "Not now, and tell him that the reason is the way he has treated people", "held the role back and named the treatment of people as the reason", "That is honest, and it stops short of saying how things could change."],
          ["weak", "Give the role to someone else and tell him that the other person had more experience", "gave the role to another person and blamed a lack of experience", "The manager would never hear the real reason, and the conduct would go on."],
          ["harmful", "Give him the role with a coach, since you would not want to lose him now", "gave the role with a coach for fear of a resignation", "More people would work under the same treatment, and everyone would see that it pays."],
        ],
      },
      {
        skill: REPORT,
        topic: 0,
        prompt: "How would you want to notice this earlier in any branch?",
        when: "asked how such trouble in a branch could be seen earlier",
        ask: "What do you look at each quarter besides the results themselves?",
        explanation: "The signs were there: people leaving, and what they said as they left. Reading those beside the sales figures would have shown it a year ago.",
        options: [
          ["strongest", "Look at who leaves, and why, beside each branch's results every quarter", "put who leaves, and why, beside each branch's results every quarter", "The price of good results becomes visible while there is time to act."],
          ["acceptable", "Talk to two or three people in every branch yourself twice a year", "planned to talk to a few people in every branch twice a year", "Things are heard at first hand, provided that people dare to say them."],
          ["weak", "Ask the branch managers to report any problems that they have with their own people", "asked branch managers to report problems with their own people", "The person who may be the problem would be the one who reports on it."],
          ["harmful", "Let the People department keep such interviews to itself, to protect the branches", "let the People department keep such interviews to itself", "The one place where the trouble showed would be closed."],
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
        when: "asked directly by a worried team lead whether her centre will close",
        ask: "Tell us about something you could not yet share with your team. What did you say when they asked?",
        explanation: "You cannot announce it yet and must not deny it. Saying that a decision is coming, and when, keeps the trust you will need for the next four months.",
        options: [
          ["strongest", "\"There is a decision I cannot share today. You will all hear it from me next Tuesday.\"", "said that a decision exists, that it cannot be shared yet and when it will be heard", "It is truthful within its limits, and the date gives people something to hold on to."],
          ["acceptable", "\"I am not able to speak about that at the moment.\"", "said that it could not be discussed at the moment", "Nobody is misled, and the rumour is left to grow for another week."],
          ["weak", "\"Please ask the People department, as they are looking after questions of this kind.\"", "sent the team lead to the People department", "A leader's question would be answered by a stranger, and people would draw their own conclusions."],
          ["harmful", "\"No, there is nothing in it. Please tell your team not to worry.\"", "denied that anything was planned", "A calm week would be paid for with the trust that the next four months need."],
        ],
      },
      {
        skill: PLAN,
        topic: 0,
        prompt: "How do you order the move so that customers notice as little as possible?",
        when: "planning how to join two service centres without customers noticing",
        ask: "Describe the largest move or change you have led. What did you move first, and why?",
        explanation: "Moving one kind of call at a time shows what goes wrong while most of the service still runs as before, and leaves a way back.",
        options: [
          ["strongest", "Move one type of call first, watch the waiting time, and go on only when it holds", "moved one type of call first and went on only when the waiting time held", "Problems show on a small part of the service, with a way back still open."],
          ["acceptable", "Move everything over a quiet weekend in May, with extra people for the first two weeks", "moved everything over one quiet weekend with extra people", "The moment is well chosen, and everything depends on it going right."],
          ["weak", "Let each of the two centres decide for itself when its calls should move", "let each centre decide when its calls should move", "The timing would belong to nobody, and customers would be caught between the two."],
          ["harmful", "Move the people first and the calls later, and accept that some will not be answered", "moved the people first and accepted unanswered calls", "The very harm that the plan was meant to prevent would be part of it."],
        ],
      },
      {
        skill: PEOPLE,
        topic: 2,
        prompt: "In April, nine experienced people in Nagpur have found other work, more than you expected. Waiting time is now four minutes. What do you do?",
        when: "with experienced people leaving early and customers waiting twice as long",
        ask: "Tell us about a change that lost you people faster than planned. What did you do in the first week?",
        explanation: "The knowledge is leaving faster than it is being passed on. A reason to stay until June and a slower move protect the customers and the people who remain.",
        options: [
          ["strongest", "Offer a bonus for staying until June, and hold the next step until waiting time recovers", "offered a bonus for staying to the end and held the next step until waiting times recovered", "The cause is dealt with, and both customers and the remaining staff are protected."],
          ["acceptable", "Bring in temporary staff in Pune and keep to the plan", "brought in temporary staff and kept to the plan", "The seats are filled, though not with the knowledge that has left."],
          ["weak", "Ask those who are left in both centres to work longer hours until the end of June", "asked those who remained to work longer hours", "The load would fall on the people most likely to go next."],
          ["harmful", "Bring the closing date forward to May, before more of them go", "brought the closing date forward", "The thing that drives people away would simply happen sooner."],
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
        when: "with six department heads asking for the two posts that can be paid for",
        ask: "How did you last divide something scarce between your managers? What did you ask each of them?",
        explanation: "The posts belong to the division's goals and not to the loudest request. Asking all six the same two questions makes the choice one that people can follow.",
        options: [
          ["strongest", "Ask each head what the post adds to the two goals and what stops without it, then compare", "asked each head what the post adds to the goals and what stops without it", "Everybody is measured in the same way, so even those who lose can follow the choice."],
          ["acceptable", "Let the six heads discuss it and bring you a joint proposal within a week", "had the heads work out a joint proposal", "The view is shared, and the best negotiator may win over the best case."],
          ["weak", "Give the posts to the two departments with the most people, as they have the most work", "gave the posts to the two largest departments", "Size would stand in for need, and the goals of the year would not come into it."],
          ["harmful", "Give one of them to Leela, so that she does not leave", "gave one post to the head who threatened to resign", "Everybody would learn that a threat works, and the next one would follow soon."],
        ],
      },
      {
        skill: DELEGATE,
        topic: 1,
        prompt: "Four heads will be disappointed. What do you do next with them?",
        when: "with four department heads about to be disappointed",
        ask: "Tell us about a no you had to give to a good manager. What did you offer with it?",
        explanation: "A head without the post still has the work. Telling them why, and agreeing on what may stop, deals with the need behind the request.",
        options: [
          ["strongest", "Tell each one the reason in person, and agree on what their team can stop doing", "told each head the reason in person and agreed on what their team can stop doing", "The choice is open, and the load behind the request becomes lighter."],
          ["acceptable", "Explain the choice and the reasons to all six in one meeting", "explained the choice to all of them in one meeting", "It is fair and clear, and the work that led to the requests is as heavy as before."],
          ["weak", "Promise the four of them that they will be first in line for new posts next year", "promised them the first new posts next year", "A promise was made on a budget that nobody has yet seen."],
          ["harmful", "Let them hear it when the posts are advertised", "let them find out from the advertisements", "Managers would read in a notice what their leader owed them in person."],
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
        when: "on noticing that a bidder belongs to the brother of a colleague on the deciding team",
        ask: "Tell us about a conflict of interest you came across. Whom did you speak to first?",
        explanation: "He may have forgotten or may not know. Asking him directly, and taking him out of the decision, protects the company, the other suppliers and him.",
        options: [
          ["strongest", "Speak to Sameer today, take him off this decision and record why", "spoke to the colleague that day, took him off the decision and recorded why", "The choice stays clean, and the colleague gets a fair chance to explain."],
          ["acceptable", "Report it to the compliance officer and let them speak to him", "reported it to the compliance officer", "The right channel is used, although the leader's own word to a close colleague is missing."],
          ["weak", "Watch how he votes, and step in only if he favours his brother's company", "watched how the colleague would vote before stepping in", "The conflict would run until it had done its harm."],
          ["harmful", "Remove the brother's offer without giving anybody a reason", "removed the brother's offer without giving a reason", "One supplier would be treated unfairly, and the reason would stay hidden from everyone."],
        ],
      },
      {
        skill: CONTROL,
        topic: 2,
        prompt: "Without Sameer, the team finds that his brother's offer is the best by a clear distance. What now?",
        when: "with the best offer coming from a colleague's family member",
        ask: "How would you show an outsider that your last large purchase was a fair choice?",
        explanation: "An offer is not worse because of a name. If someone independent confirms the choice and the link is on record, the company gets the best supplier and can show why.",
        options: [
          ["strongest", "Have someone outside the department confirm the choice, and keep the link on record", "had somebody outside the department confirm the choice and kept the family link on record", "The company gets the best supplier and can show anyone why."],
          ["acceptable", "Take the offer and note the family link in the file", "took the offer and noted the family link in the file", "The link is openly recorded, although no independent person has looked at the choice."],
          ["weak", "Take the second best offer, so that nobody can ask any questions", "took the second best offer to avoid questions", "The company would pay more every year to avoid a question that has a good answer."],
          ["harmful", "Take the offer, and ask the team not to mention the link", "took the offer and asked the team to keep the link quiet", "A fair choice would become a secret, and it would look like a fraud when it came out."],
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
        when: "with a week full of small approvals and next year's plan not yet begun",
        ask: "What did you do yourself last week that one of your managers could have done? Why has that not changed?",
        explanation: "The approvals are the bottleneck, for you and for them. Giving the managers a clear limit frees your week and their work with the same step.",
        options: [
          ["strongest", "Let the managers approve up to a set limit, and keep two mornings a week for the plan", "let the managers approve up to a set limit and kept two mornings a week for the plan", "The managers can move without waiting, and the leader's time goes where nobody else can help."],
          ["acceptable", "Ask for three weeks without meetings until the plan is finished", "asked for three weeks without meetings to finish the plan", "The plan gets written, and the old week returns as soon as it is done."],
          ["weak", "Write the plan at the weekends, and keep the approvals as they are for the time being", "wrote the plan at weekends and kept the approvals", "Private hours would pay for a problem that stays as it is."],
          ["harmful", "Hand the whole plan to a manager on the last day before it is due", "handed the plan to a manager on the last day", "A manager would fail at a task that nobody could have finished in time."],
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
        when: "asked for a quick decision on entering a new state with thin evidence",
        ask: "Tell us about an investment you tested in a small way first. What result would have made you stop?",
        explanation: "The evidence is thin and the sum is large. Serving a few real customers from the nearest branch tests the demand for a small part of the cost, and loses little time.",
        options: [
          ["strongest", "Serve five of the eleven from the nearest branch for a quarter, with agreed tests for going on", "served a few real customers from the nearest branch first, with agreed tests for going on", "Real evidence is bought for a small part of the cost, and little time is lost."],
          ["acceptable", "Visit all eleven companies this month and decide after that", "visited the interested companies before deciding", "The evidence gets better, although what people say in a meeting is not yet an order."],
          ["weak", "Order a second and more detailed study of the market before you give any recommendation", "ordered a second and more detailed study", "More paper would be bought where customers could have given the answer."],
          ["harmful", "Open in full at once, because the competitor is already there", "opened in full because a competitor was already there", "A large sum would follow a rival's decision and not the company's own reasons."],
        ],
      },
    ]
  ),
]);
