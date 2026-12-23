// Heads and directors of engineering. Ten conceptual and twenty case questions
// on leading managers, dates that can be believed, hiring, and the judgement
// behind an architecture and its cost.
import { AT_LEAST_ONCE, BUDGET, ERROR_BUDGET, FOUR_PROJECTS, MANAGED_QUEUE, NEW_LANGUAGE, OUTAGE, PROMISE, SLOW_PARTNER, SPLIT_SERVICES, STRUGGLING, SUPPLIER, UNTRIED_BACKUP } from "./managerial-engineering";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const MANAGERS = "Leading engineering managers";
const DELIVERY = "Delivery planning and predictability";
const HIRING = "Hiring and growing teams";
const ARCHITECTURE = "Architecture judgement for distributed systems";
const LOGISTICS = "Logistics or marketplace domain";
const CLOUD_COST = "Cloud cost management";
const PRESSURE = "Judgement under pressure";

const TWO_MANAGERS = concept(
  { skill: MANAGERS, topic: 1, prompt: "You lead four engineering managers. One team always delivers on time, and its manager writes a third of the code himself. What do you want to find out?", when: "with a manager who writes a third of the team's code", ask: "How do you find out whether a manager is leading a team or carrying it?", explanation: "The team may be fast because of one person. Whether it works without him, and whether its people grow, shows if there is a team behind the results." },
  [
    ["How the team does in the weeks when he is away", "asked how the team does without its manager", "A team that stops when one person rests is a risk that good results hide."],
    ["Which of his people have taken on larger work this year", "asked which of the people had taken on larger work", "Growth in the team is what a manager is there for."],
  ],
  [
    ["Whether the other three managers could write as much code as he does", "wanted the other managers to write as much code", "Four teams would then depend on one person each."],
    ["How many lines of code each of his engineers writes in a month", "looked at the amount of code each engineer writes", "The number would be high or low and say nothing about who leads."],
  ]
);

const SAME_INTERVIEW = concept(
  { skill: HIRING, topic: 0, prompt: "Five interviewers meet a candidate for a senior post. Three of them ask about the same database, and nobody asks about working with others. What do you change?", when: "with interviewers who all ask about the same subject", ask: "How is an interview day planned in your teams, and who decides at the end?", explanation: "Five talks should bring five kinds of evidence. Giving each interviewer one subject, with notes written before the discussion, does that without adding time." },
  [["Give each interviewer one subject, and collect their notes before they talk to each other", "gave each interviewer one subject and collected notes first", "The decision rests on the whole person and on more than the loudest opinion."]],
  [
    ["Add a sixth interview about working with others to the end of the day, after the other five", "added a sixth interview", "The day would be longer, and three talks would still cover the same ground."],
    ["Let the most experienced interviewer decide", "left the decision to the most experienced interviewer", "One view would count, and four people's time would be wasted."],
    ["Replace the interviews with a test that everybody takes at home over the weekend", "replaced the interviews with a test at home", "Candidates with families would drop out, and nobody would know how they work with others."],
  ]
);

const EMPTY_WAY_BACK = concept(
  { skill: LOGISTICS, topic: 2, prompt: "Your software plans trucks for transport firms. Trucks come back empty from 40 percent of their trips. Which feature would be worth most to the firms?", when: "asked which feature is worth most to transport firms", ask: "What do your customers earn money with, and which part of your product helps them do it?", explanation: "An empty trip costs nearly as much as a full one and earns nothing. Finding a load for the way back adds income without adding a truck." },
  [["Suggesting loads for the way back that lie near the truck's route", "chose to find loads for the way back", "It earns the customer money on trips that are paid for already."]],
  [
    ["Showing all trucks on a map that is renewed every second", "chose a map that is renewed every second", "The empty trucks would be easy to see and just as empty."],
    ["Printing each delivery note in the colours and with the logo of the transport firm", "chose printed notes in the firm's colours", "It pleases for a day and earns nothing."],
    ["Sending drivers a message when they drive too slowly", "chose messages to slow drivers", "Drivers would be annoyed, and the way back would still bring no income."],
  ]
);

const FOUR_MANAGERS = caseStudy(
  "leadership-engineering-managers",
  "Four managers, one surprise after another",
  "You took over an engineering department of 45 people three months ago. Four managers report to you. In the last quarter, five of eleven promised projects were late, and each time you heard about it in the final week. Nadia, the youngest manager, warned her team early and told you late: \"I did not want to look as if I could not cope.\" You also have to hire twelve engineers this year. So far, two have signed.",
  [
    {
      skill: MANAGERS, topic: 1, prompt: "What do you do about the late warnings?",
      when: "with managers who report delays only in the final week",
      ask: "How did you get your managers to bring you bad news early?",
      explanation: "They hide delays because delays look like failure. When a warning brings help and a surprise brings questions, the news begins to come early.",
      options: [
        ["strongest", "Ask all four each week what might be late, and answer each warning with help", "asked every week what might be late and met warnings with help", "Bad news becomes ordinary and arrives while it can still be changed."],
        ["acceptable", "Have every project marked green, yellow or red by its manager in a list each Friday", "asked for a list with the state of every project", "Something will be seen earlier, although a frightened manager can write green."],
        ["weak", "Speak with Nadia about the importance of openness", "spoke with one manager about openness", "Four people had the same habit, and one of them would feel singled out."],
        ["harmful", "Announce that late projects will count in the yearly reviews", "tied late projects to the yearly reviews", "The next delays would be hidden more carefully."],
      ],
    },
    {
      skill: DELIVERY, topic: 3, prompt: "The chief executive wants dates for next quarter that the company can plan on. How do you arrive at them?",
      when: "asked for dates that the whole company can plan on",
      ask: "How often did your teams meet their dates last year, and how did you improve it?",
      explanation: "Past work shows how long such projects take here. Fewer projects at once, and dates given as a range that narrows, make a promise that can be kept.",
      options: [
        ["strongest", "Look at how long the last twenty projects took, start fewer at once, and give ranges", "worked from how long past projects took, and started fewer at once", "The company gets dates that rest on experience and hold more often than not."],
        ["acceptable", "Have the teams estimate each project, and add a third to be safe", "added a third to the teams' estimates", "More dates will hold, and nobody knows whether a third is right."],
        ["weak", "Take the dates that Sales needs, and work back from them", "worked back from the dates that Sales needs", "The plan would show what is wanted and not what can be done."],
        ["harmful", "Promise all eleven, since a strong goal brings out the best in people", "promised everything as a strong goal", "Half of it would be late again, and this time in front of the whole company."],
      ],
    },
    {
      skill: HIRING, topic: 0, prompt: "Two of twelve have signed, and it is June. Of 60 people who were interviewed, nine got an offer and seven said no. What do you look at first?",
      when: "with most candidates turning the offer down",
      ask: "Why did people turn down your offers last year? How do you know?",
      explanation: "Seven out of nine said no at the very end. More candidates would meet the same end, so the reasons for the refusals come first.",
      options: [
        ["strongest", "Why seven said no: ask them, and look at the time between interview and offer", "asked those who had said no for their reasons", "The leak is at the end, and repairing it doubles the effect of every interview."],
        ["acceptable", "Whether the salaries still fit the market in the city", "compared the salaries with the market", "It is a likely reason, and it is only one of several."],
        ["weak", "How to interview 60 more people before September", "planned to interview many more people", "The managers would spend their summer filling a bucket with a hole in it."],
        ["harmful", "Whether the bar can be lowered, so that more people get an offer", "lowered the bar to make more offers", "The posts would fill with people the teams have to carry for years."],
      ],
    },
    {
      skill: HIRING, topic: 3, prompt: "By December ten new engineers have joined. How do you make sure that they stay and grow?",
      when: "with ten new engineers joining within half a year",
      ask: "What happens in the first ninety days of a new engineer in your department?",
      explanation: "People decide early whether they are in the right place. A first piece of real work, one person to ask, and a talk about the next step answer that question.",
      options: [
        ["strongest", "Real work in the first week, one person to ask, and a talk on growth after 90 days", "gave them real work, one person to ask and an early talk on growth", "New people become useful soon and see a way forward for themselves."],
        ["acceptable", "Two weeks of training on all the systems before they join their teams", "trained them on all systems before they joined a team", "They will know a lot, and will have met few of the people they work with."],
        ["weak", "Leave it to each of the managers, who know their teams best", "left it to each manager", "Ten people would have four different beginnings, and some would have none."],
        ["harmful", "Put all ten into one new team so that they do not slow down the others", "put all the newcomers into one team", "A team would start in which nobody knows the system."],
      ],
    },
  ]
);

const ONE_PAGE = caseStudy(
  "leadership-engineering-one-page",
  "One page for the board",
  "The board has twelve minutes for engineering. You want approval to move the booking service away from a database whose support ends in fourteen months. It will cost 1.6 crore rupees and delay one feature by a quarter. Nobody on the board has an engineering background.",
  [
    {
      skill: "Clear writing", topic: 2, prompt: "How does your page begin?",
      when: "asking a board without engineers to pay for a technical change",
      ask: "How did you last explain a technical decision to somebody who pays for it?",
      explanation: "The board decides about risk and money. What is asked for, what happens without it, and what it costs belong first. The technology can follow for those who ask.",
      options: [
        ["strongest", "With the decision you need, what happens to bookings without it, and its price", "began with the decision, the risk of not acting and the price", "People without technical knowledge can decide well in a few minutes."],
        ["acceptable", "With the date on which support for the database ends and what that means for the company", "began with the end of support and what it means", "The reason is clear, and the reader still has to look for the request."],
        ["weak", "With a drawing of the system today and of the one you want", "began with drawings of the two systems", "The twelve minutes would go into explaining boxes and arrows."],
        ["harmful", "With the feature that is delayed, and the change of database in a footnote", "put the main request into a footnote", "The board would approve something it had not noticed, and would say so later."],
      ],
    },
  ]
);

export const LEADERSHIP_ENGINEERING = buildPaper("leadership-engineering", "Engineering leadership, Leadership and CXO", [
  "Somebody who leads several teams still has to judge a design, a bill and a hiring decision, because nobody else in the company can tell when an answer is too easy.",
  "The work of this post is done by managers, and a head of engineering is as good as what those managers dare to say and to decide.",
  "To the board and to customers, this person is engineering, on the good days and even more on the day when everything stands still.",
  "The company plans its year on the dates that come from here, so results depend on promises that are few, honest and kept.",
], [
  tagged(SPLIT_SERVICES, ARCHITECTURE), tagged(AT_LEAST_ONCE, ARCHITECTURE), tagged(SLOW_PARTNER, ARCHITECTURE), TWO_MANAGERS, SAME_INTERVIEW, tagged(FOUR_PROJECTS, DELIVERY), tagged(MANAGED_QUEUE, CLOUD_COST), EMPTY_WAY_BACK, ERROR_BUDGET, UNTRIED_BACKUP,
  tagged(OUTAGE, PRESSURE, "Speaking under pressure"), FOUR_MANAGERS, tagged(PROMISE, DELIVERY, "Understanding the need", DELIVERY), tagged(BUDGET, CLOUD_COST), tagged(SUPPLIER, "Risk and resilience", ARCHITECTURE), STRUGGLING, NEW_LANGUAGE, ONE_PAGE,
]);
