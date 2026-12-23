import { ask, part, type Paper } from "../types";

const LEAD = "Leading engineering managers";
const PLAN = "Delivery planning and predictability";
const HIRE = "Hiring and growing teams";
const ARCH = "Architecture judgement for distributed systems";
const DOMAIN = "Logistics or marketplace domain";
const COST = "Cloud cost management";

/** Head of Engineering, Leadership. */
export const HEAD_ENGINEERING: Paper = {
  conceptual: [
    ask(LEAD, "A new engineering manager still writes most of the difficult code. What is the main risk?", "The team stops growing and waits for the manager", "The hard work is where people learn, and the manager becomes the narrow point.", ["The code will not be reviewed"]),
    ask(LEAD, "Which of these tell you that a manager is doing well? Choose every correct answer.", ["People on the team grow into larger work", "Problems reach you early", "The team delivers when the manager is away"], "All three show a team that does not depend on one person.", ["The manager is always the last to leave"]),
    ask(PLAN, "Teams deliver about half of each quarter's commitments. Which change helps most?", "Commit to less, finish it, and count only finished work", "A smaller promise that is kept can be planned on by the rest of the company.", ["Ask for longer hours in the last month"]),
    ask(PLAN, "What does a date with a range tell the board that a single date does not?", "How much is still unknown", "The board can plan for the likely case and prepare for the late one.", ["That the team is not sure of itself"]),
    ask(HIRE, "You can hire four people this half year. Which hire usually changes most?", "The one that lets several others do better work", "A strong lead or platform engineer lifts more than one team.", ["The one with the longest experience"]),
    ask(HIRE, "Which of these make a hiring process fair and quick? Choose every correct answer.", ["The same exercise for everybody", "Criteria written before the first interview", "A decision within two days of the last one"], "They make people comparable and keep good candidates.", ["A final talk without notes"]),
    ask(ARCH, "Two services must both change when an order is placed. What makes that reliable?", "Record the order and the message in one step, and let the second service catch up", "One write cannot half succeed, and the second service can repeat its part.", ["Call both and undo the first if the second fails"]),
    ask(ARCH, "When does splitting one system into many services pay off?", "When teams need to release parts on their own and the borders are clear", "The gain is independence, and unclear borders turn it into cost.", ["When the code passes a certain size"]),
    ask(DOMAIN, "Which measure shows best whether a freight platform is healthy?", "Loads that were accepted, moved and paid without a person stepping in", "It covers the whole promise to shippers and carriers.", ["The number of loads that are listed"]),
    ask(COST, "Cloud cost grows faster than revenue. Which figure do you follow?", "The cost of serving one shipment", "It separates growth from waste.", ["The total bill for the month"]),
  ],
  cases: [
    {
      title: "The board asks why dates slip",
      situation:
        "Three of the last four quarterly promises were missed. The chief executive wants to tell the board what will change. Your five managers each blame a different cause: unclear requests, too many incidents, and people who are new.",
      parts: [
        part(PLAN, "execution", "Finding why promises fail", "What do you do before the board meets?", [
          "Take the missed work of the four quarters, sort it by what stopped it, and bring the two largest causes with a plan",
          "Bring a new planning method and its start date",
          "Ask the managers for a joint statement",
        ], "The record settles the argument between five opinions."),
        part(LEAD, "leadership", "Setting a standard with managers", "What changes in how your managers commit?", [
          "Have each manager commit only to work that is understood and staffed, and say in the first month what is at risk",
          "Have them add a third to every estimate",
          "Approve each team's plan yourself",
        ], "Managers own the promise, and you hear of a risk while it can be dealt with."),
        part(PLAN, "stakeholders", "Holding a line with the business", "The head of sales has promised a feature that is not in the plan. What do you do?", [
          "Show what would move out if it comes in, and let the chief executive and sales choose",
          "Refuse, because the plan is agreed",
          "Accept it and tell the team",
        ], "The business makes the trade with the cost in view."),
      ],
    },
    {
      title: "Three managers in a year",
      situation:
        "Teams have grown from thirty to fifty five people. You need three more engineering managers. Two senior engineers want the role. One is respected and avoids conflict. The other is direct and has lost two people from a project.",
      parts: [
        part(HIRE, "stage", "Building leaders for growth", "How do you fill the three places?", [
          "Give both a trial with a small team, a coach and a clear way back, and hire at least one from outside",
          "Promote both, because they know the company",
          "Hire all three from outside",
        ], "The company grows its own people and brings in experience it lacks."),
        part(LEAD, "leadership", "Coaching a new manager", "In the trial the first one does not raise a problem with an engineer. What do you do?", [
          "Prepare the talk together, let the manager hold it, and go through it afterwards",
          "Hold the talk yourself so that it is done well",
          "Wait to see whether the problem goes away",
        ], "The manager learns the hard part with support, and keeps the authority."),
        part(HIRE, "sustain", "Keeping people through change", "After a reorganisation, exits rise. What do you look at?", [
          "Talk to people who stayed as well as those who left, and look at which teams changed managers",
          "Raise pay where people have left",
          "Wait for the yearly survey",
        ], "The pattern across teams shows whether it is pay, managers or the change itself."),
      ],
    },
    {
      title: "Dispatch stops for ninety minutes",
      situation:
        "The dispatch system fails on a Monday morning for ninety minutes. Four hundred loads wait. The cause is one shared database that six teams use. It is the second time this year.",
      parts: [
        part(ARCH, "depth", "Judging a structural weakness", "What do you decide?", [
          "Give dispatch its own store first, because it stops the trucks, and set an order for the other five",
          "Start a programme that splits the database for all six teams",
          "Buy a larger database with a standby copy",
        ], "The most costly dependency goes first, and the rest follows a plan."),
        part("Judgement under pressure", "delivery", "Funding resilience beside features", "The work needs two teams for a quarter. How do you pay for it?", [
          "Show the board the cost of both failures, name the two features that will move, and ask for the choice",
          "Do it beside the planned work",
          "Ask for contractors",
        ], "The cost of failure makes the trade plain."),
        part("Judgement under pressure", "impact", "Leading after a failure", "What do you say to the customers who waited?", [
          "Say what failed, what has already changed and what will be different by a named date",
          "Say that all systems are working again",
        ], "A customer stays when the next failure is clearly less likely."),
      ],
    },
    {
      title: "Growth without the bill",
      situation:
        "Cloud cost rose by sixty in a hundred last year and shipments by thirty five. The chief financial officer wants cost to grow more slowly than revenue. Your teams say that they have no time for cost.",
      parts: [
        part(COST, "impact", "Giving cost an owner", "How do you begin?", [
          "Give each team its own cost for one shipment, and set one target for the half year",
          "Set up a small group that cuts cost across all teams",
          "Freeze new spending",
        ], "The team that causes the cost sees it and can change it."),
        part(COST, "scale", "Sharing a method across teams", "One team halves its cost in a month. What do you do with that?", [
          "Have that team show the other managers how, and build the check into the platform",
          "Praise it in the next company meeting",
          "Lower that team's budget",
        ], "The gain is repeated by people who know how it was made."),
        part(PLAN, "model", "Explaining a trade to finance", "One saving would slow the match of loads by two seconds. What do you tell finance?", [
          "Show how many loads are lost for each second, and recommend against it",
          "Make the saving, because the target is agreed",
        ], "The saving costs more in lost loads than it brings."),
      ],
    },
    {
      title: "A platform for the next two years",
      situation:
        "The board wants a two year platform plan. The company may enter cold chain, may buy a smaller rival and will certainly double its volume. The present system was built for one kind of load.",
      parts: [
        part(ARCH, "agenda", "Planning when the future is open", "What is the core of your plan?", [
          "Do first what every future needs, and name the signs that start the parts only some of them need",
          "Design the system for all three futures now",
          "Plan one year and leave the second open",
        ], "Money goes to what is certain, and the rest waits for a sign."),
        part(DOMAIN, "sector", "Knowing what a new line of work needs", "What does cold chain ask of the platform first?", [
          "A record of temperature through the whole trip that a customer and an inspector can trust",
          "A new kind of vehicle in the list",
          "A different price for each load",
        ], "Without the record the goods cannot be accepted."),
        part(ARCH, "scale", "Testing a claim about scale", "A manager says that the system will hold double the volume. How do you find out?", [
          "Run a planned test at double volume on a copy, and watch what fails first",
          "Ask two senior engineers to review the design",
          "Compare with companies of that size",
        ], "The first thing to fail is seldom the one that people expect."),
      ],
    },
    {
      title: "The rival that may be bought",
      situation:
        "The company is in talks to buy a smaller rival. You have one week to look at its technology. Its team of eighteen does not know about the talks. Its founder says that joining the systems will take three months.",
      parts: [
        part(ARCH, "model", "Judging a deal's real cost", "What do you want to see in the week?", [
          "See how orders, customers and money are stored, how releases are made, and who understands the hard parts",
          "See the full code",
          "See the list of features and the plan",
        ], "Those show what joining costs and whom it depends on."),
        part("Clear writing", "agenda", "Giving leaders a usable answer", "You think that it will take a year. How do you tell the chief executive?", [
          "Give the year, the three reasons and what could run side by side from the first month",
          "Say that three months is not realistic",
          "Agree to six months as a middle way",
        ], "The deal can still be right if its cost and a first step are known."),
        part(HIRE, "stage", "Keeping the people who matter", "Eighteen people will hear the news on a Monday. What do you prepare?", [
          "Prepare a talk with each person in the first week, about the role, the manager and what stays the same",
          "Prepare a presentation about the company",
        ], "People decide in the first days whether to stay."),
      ],
    },
    {
      title: "A quiet week",
      situation:
        "For the first time in months nothing is on fire. You have six free hours this week. A customer has asked to meet you, a manager wants to talk about her future, and the plan for next year has not been started.",
      parts: [
        part(LEAD, "stakeholders", "Spending a leader's time", "How do you use the hours?", [
          "Give the manager an unhurried hour first, meet the customer, and block two mornings for the plan",
          "Finish the plan, because it is the largest task",
        ], "People and customers are seen while it is quiet, and the plan gets time that is protected."),
        part(PLAN, "sustain", "Using calm to prevent the next fire", "What do you ask your managers for in the quiet week?", [
          "Ask each for the one thing most likely to go wrong next quarter, and what it would take to prevent it",
          "Ask them to clear old tasks",
        ], "Prevention is possible only when there is time for it."),
      ],
    },
  ],
  coding: [],
};
