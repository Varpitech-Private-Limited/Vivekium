import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

/** Talent Partner, Junior. */
export const TALENT: Paper = {
  conceptual: [
    ask("Sourcing", "A role has had no suitable applicants for three weeks. What do you look at first?", "Whether the description asks for more than the work needs", "An over-long list of demands keeps suitable people away.", ["Whether the advert can be placed on more sites"]),
    ask("Sourcing", "What makes a first message to a passive candidate worth answering?", "It says why this person and what the work is", "People answer when the message is clearly about them.", ["It lists everything the company offers"]),
    ask("Sourcing", "Which search finds people with the skill under other names?", "One that uses the skill, its older names and the tools that go with it", "People describe the same work in different words.", ["One that uses the exact title of the job"]),
    ask("Sourcing", "Which of these show whether a source is good? Choose every correct answer.", ["How many of its people reach the final round", "How many of them stay a year", "What each hire from it costs"], "The three together show quality, staying and price.", ["How many profiles it returns"]),
    ask("Sourcing", "Why keep in touch with people who came second?", "They are already known to be suitable, and a similar role may open", "The next search can start from people who have been met.", ["The law requires it"]),
    ask("Interviewing", "Why ask every candidate the same main questions?", "The answers can be compared with each other", "Different questions make differences that are not about the people.", ["It makes the interview shorter"]),
    ask("Interviewing", "Which question tells you most about what a person did?", "Tell me about a time when this happened, and what your own part was", "Past behaviour with a named part is easier to test than a plan.", ["What would you do if this happened?"]),
    ask("Interviewing", "Which of these must not be asked in an interview? Choose every correct answer.", ["Whether the person plans to have children", "The person's religion", "Whether the person is married"], "None of them is about the work, and each can lead to unfair treatment.", ["Whether the person can travel twice a month"]),
    ask("Interviewing", "When should interviewers write their notes?", "Straight after the interview, before they talk to each other", "Their own view stays their own.", ["At the end of the week, when all candidates have been seen"]),
    ask("Interviewing", "A candidate is very nervous. What helps?", "Say what will happen, begin with an easy question and allow time to think", "The interview should show the work and not the nerves.", ["Go on quickly so that it is over sooner"]),
    ask("Stakeholder updates", "What does a hiring manager need in a weekly update?", "Who is at which stage, what is stuck and what you need from them", "The manager can act on it in a minute.", ["The number of calls you made"]),
    ask("Stakeholder updates", "A manager has not given feedback for five days. What do you do?", "Offer two short times today, and say which candidate may be lost", "It is easy to say yes, and the cost of waiting is plain.", ["Send the same reminder again"]),
    ask("Stakeholder updates", "Which of these belong in the first meeting about a role? Choose every correct answer.", ["What the person must achieve in the first year", "Which demands can be given up", "Who takes part in the decision"], "These three prevent most of the later delays.", ["The candidate's starting date"]),
    ask("Stakeholder updates", "An offer is declined. What do you tell the manager first?", "The reason the candidate gave, and what it means for the next offer", "The next offer can be better if the reason is known.", ["That the search starts again"]),
    ask("Stakeholder updates", "What do you write to a person who was not chosen?", "A clear no, a true reason in one line and thanks", "People remember how they were told.", ["That the application is still being considered"]),
  ],
  cases: [
    {
      title: "Six weeks without a planner",
      situation:
        "The planning team has been one person short for six weeks. The manager has turned down eleven people and says that he will know the right one when he sees them. Two planners have told you that they are close to leaving.",
      parts: [
        part("Stakeholder updates", "execution", "Resetting a search", "What do you do?", [
          "Go through the eleven refusals with the manager, and agree on three things that decide",
          "Send more people so that the choice is wider",
          "Ask the head of planning to push the manager",
        ], "The refusals show what the manager is really looking for."),
        part("Sourcing", "depth", "Widening a search with sense", "Where do you look next?", [
          "Look at people who plan similar work in other trades, and at two in the company who have asked to move",
          "Look at the same sites with a wider area",
          "Look for people with the exact title at competitors",
        ], "The skill exists outside the title, and inside the company."),
        part("Stakeholder updates", "stakeholders", "Speaking up about a risk", "What do you do about the two planners?", [
          "Tell the manager today that the gap is costing him people, without giving names, and ask what can be lifted from them now",
          "Leave it, because it was said in confidence",
          "Tell the manager who they are",
        ], "The manager learns of the risk and the confidence is kept."),
      ],
    },
    {
      title: "Two interviewers, two views",
      situation:
        "One interviewer wants to hire a candidate and the other does not. The first writes that she was very pleasant. The second writes that something was missing. The candidate has another offer that ends on Friday.",
      parts: [
        part("Interviewing", "leadership", "Bringing people back to evidence", "How do you run the talk between them?", [
          "Ask each for what the candidate said or did on the points agreed at the start, and compare those",
          "Ask both to give marks and take the average",
          "Let the more senior one decide",
        ], "Impressions become comparable only through examples."),
        part("Interviewing", "delivery", "Closing a gap before a deadline", "One point was not covered by either. What do you do before Friday?", [
          "Set up a short call on that point alone, and tell the candidate why",
          "Decide with what there is",
          "Ask the candidate for more time",
        ], "A short call settles the one open point in time."),
        part("Interviewing", "sustain", "Improving the next interview", "What do you change afterwards?", [
          "Give each interviewer a topic and two questions before the next round",
          "Ask interviewers to write longer notes",
        ], "Each topic is then covered by somebody."),
      ],
    },
    {
      title: "Twelve drivers before the festival",
      situation:
        "Operations needs twelve drivers in five weeks. Last year eight were hired and three left within a month. They said that the hours were not what they had been told.",
      parts: [
        part("Sourcing", "sector", "Knowing the people you are hiring", "How do you change the advert?", [
          "State the real hours, the pay for nights and the routes, and have a present driver read it first",
          "Raise the pay shown in the advert",
          "Describe the company in more detail",
        ], "People who know the hours before they start are more likely to stay."),
        part("Sourcing", "scale", "Hiring many people well", "How do you see enough people in five weeks?", [
          "Hold two open mornings at the depot, with a short drive and a talk with a present driver",
          "Interview by phone all day for two weeks",
          "Use an agency for all twelve",
        ], "Many people are seen, and they see the work."),
        part("Interviewing", "impact", "Judging the result", "How do you know in three months whether it went well?", [
          "Compare how many are still there and why others left, with last year",
          "Check whether all twelve places were filled",
        ], "A place that is empty again after a month was not filled."),
      ],
    },
    {
      title: "Hiring next year",
      situation:
        "The company plans to grow by a third next year. The head of HR asks for your view on where hiring will be hardest. You have the list of planned roles and the figures of the last two years.",
      parts: [
        part("Sourcing", "stage", "Preparing for growth", "Where do you start?", [
          "Find the roles that took longest or were lost most often, and compare them with next year's list",
          "Sort the list by the number of people needed",
          "Ask each manager what worries them",
        ], "Past difficulty shows where to begin early."),
        part("Stakeholder updates", "agenda", "Putting it to a leader", "You have ten minutes with the head of HR. What do you bring?", [
          "Bring the three hardest roles, what each delay would hold up, and one thing to decide now",
          "Bring the full list with a comment for each role",
        ], "A leader can decide on three things in ten minutes."),
        part("Stakeholder updates", "model", "Explaining the cost of waiting", "Finance asks why hiring should begin before the budget is final. What do you say?", [
          "Show what a planner who arrives two months late costs in overtime and late trucks",
          "Say that good people are hard to find",
        ], "Finance can weigh one cost against another."),
      ],
    },
    ...earlyCareer("Stakeholder updates", "Interviewing", { owns: "Ownership", writes: "Clear writing" }),
  ],
  coding: [],
};
