// HR business partners and heads of people. Ten conceptual and twenty case
// questions on fair dealing with employees, coaching managers and planning
// how many people the work needs.
import { AFTER_A_HARD_TALK, COACHING_THAT_WORKS } from "./managerial-customer-support";
import { ELEVEN_PRIORITIES, HANDING_OVER_WORK, HARD_MANAGER, NEW_STATE, OWN_WEEK, RISK_LIST, SIX_REQUESTS, TENDER, TWO_CENTRES, TWO_RESIGN } from "./senior-business";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const RELATIONS = "Employee relations";
const COACHING = "Coaching";
const WORKFORCE = "Workforce planning";

const TOLD_IN_CONFIDENCE = concept(
  { skill: RELATIONS, topic: 0, prompt: "An operator tells you that her supervisor has touched her several times against her will. She asks you to tell nobody. What do you say and do?", when: "told in confidence about harassment by a supervisor", ask: "How do you explain to somebody what you can keep to yourself and what you cannot?", explanation: "The law asks the company to act on such a report, through its internal committee. Promising silence would be a promise that cannot be kept, and it would leave others at risk." },
  [
    ["Say honestly that you cannot promise silence, and explain who would have to know", "said honestly what cannot be kept secret", "The person can decide on the next step with a clear view of what follows."],
    ["Tell her about the internal committee, and offer to go there with her", "explained the internal committee and offered to come along", "The matter reaches the people who may look into it, and nobody has to go there alone."],
  ],
  [
    ["Promise to tell nobody, and watch the supervisor from now on", "promised silence and watched the supervisor", "The company would know about the danger and leave others exposed to it."],
    ["Call both of them in at once and let them talk it over", "brought the two together to talk it over", "A frightened person would have to face the supervisor without any protection."],
  ]
);

const BEFORE_A_DISMISSAL = concept(
  { skill: RELATIONS, topic: 1, prompt: "A plant head wants to dismiss a man today because he has been late \"all the time\". Which question do you ask first?", when: "asked to support a dismissal on the same day", ask: "Tell us about a dismissal that you stopped or delayed. What was missing?", explanation: "A dismissal is fair when the person knew what was expected and had a chance to change. If nobody told him and wrote it down, neither is true yet." },
  [["Has he been told, with dates, and given a chance to change?", "asked whether the man had been told and given a chance to change", "The answer shows whether this is a fair step or an angry one."]],
  [
    ["How quickly can we find someone for his place?", "asked how quickly a replacement could be found", "The company would plan for a successor before it knew whether anyone had to go."],
    ["Does he belong to a union that would object?", "asked whether a union would object", "Fairness would depend on who might complain."],
    ["Would he accept two months' pay to leave without any discussion?", "asked whether money would settle it", "The others in the plant would learn that lateness is rewarded."],
  ]
);

const HOW_MANY_TO_HIRE = concept(
  { skill: WORKFORCE, topic: 0, prompt: "A plant has 200 operators. In a normal year 15 percent of them leave. From January the plant needs 220. About how many operators must be hired during this year?", when: "asked how many operators a growing plant must hire in a year", ask: "How do you work out next year's hiring, and how close were you last time?", explanation: "About 30 will leave and have to be replaced, and 20 more are needed for the growth. Counting only the growth is the usual mistake." },
  [["About 50", "counted those who will leave as well as the growth", "The plant will be complete in January, and nobody is surprised by the number."]],
  [
    ["About 20", "counted only the growth", "The plant would begin January with fewer people than it has today."],
    ["About 30", "counted only those who will leave", "The new machines would stand still for want of people."],
    ["About 220, since every post has to be looked at again", "counted every post in the plant", "A figure like that would end the talk with the plant head."],
  ]
);

const PLAN_FOR_PEOPLE = concept(
  { skill: WORKFORCE, topic: 3, prompt: "What has to be known before a plan for next year's people is worth writing?", when: "asked what a plan for next year's people has to rest on", ask: "What did your last plan for a department get wrong, and why?", explanation: "The plan follows from the work that is coming and from who can do it and will still be there. Last year's list and other companies' numbers describe something else." },
  [
    ["Which work will grow, shrink or be new next year", "asked which work will grow, shrink or be new", "People are planned for what is coming and not for what has been."],
    ["Who is likely to retire or leave, and who could take over", "asked who may leave and who could take over", "Gaps can be filled by people who are already being prepared."],
  ],
  [
    ["How many people were employed in the same month last year", "began from last year's number", "The old plan would be copied with its old mistakes."],
    ["How many people a competitor of the same size employs", "began from a competitor's number", "Another company's work would decide about this one's people."],
  ]
);

const PLANT_HEAD = caseStudy(
  "managerial-people-plant-head",
  "\"I have no time for talks\"",
  "Suresh has led a plant with 180 people for two years. He is a good engineer and solves every problem himself, often until nine in the evening. In the last survey, his six shift leads wrote that they never know what he expects. One of them, Lakshmi, has asked for a transfer. Suresh asks you, \"Give me better shift leads, then I will have time for talks.\"",
  [
    {
      skill: COACHING, topic: 1, prompt: "How do you begin with Suresh?",
      when: "with a plant head who solves everything alone and blames the shift leads",
      ask: "How do you coach somebody who believes that others are the problem?",
      explanation: "He sees the leads as the cause. Looking at one week of his own evenings lets him discover that he does their work, which no lecture would show him.",
      options: [
        ["strongest", "Go through his last week with him, and ask which problems a lead could have solved", "went through the plant head's last week and asked what a shift lead could have solved", "What a manager discovers alone about long evenings is far more likely to change them."],
        ["acceptable", "Show him the results of the survey, and explain to him what the six shift leads expect", "showed the plant head the survey and explained what it means", "The facts are on the table, and the hour may go into defending against them."],
        ["weak", "Register him for a course on leading people that begins next quarter", "sent him on a course in the next quarter", "The course may be good, and the plant goes on as before until then."],
        ["harmful", "Begin to look for new shift leads, as he has asked", "began to look for new shift leads", "Six people would pay for something that would happen again with the next six."],
      ],
    },
    {
      skill: COACHING, topic: 3, prompt: "He sees it now. \"But if I let them decide, things will go wrong.\" What do you suggest?",
      when: "with a plant head afraid to let others decide",
      ask: "How did you help a manager to let go of something?",
      explanation: "Trust grows from small steps with a known limit. One kind of decision, handed over with a talk each week, shows both sides what happens.",
      options: [
        ["strongest", "Hand over one kind of decision for a month, with a limit, and talk it over every week", "suggested handing over one kind of decision with a limit and a weekly talk", "What goes wrong stays small, and both sides learn from it."],
        ["acceptable", "Let the shift leads propose a solution to him each time, while he still makes every decision", "let the shift leads propose while the plant head went on deciding", "The leads begin to think along, and every decision still waits for one person."],
        ["weak", "Let him decide for himself when he feels ready", "left it to the plant head to choose the moment", "That moment had not come in two years, and nothing would bring it closer."],
        ["harmful", "Hand over all decisions at once, so that they learn quickly", "suggested handing over everything at once", "The first serious mistake would confirm the plant head's fear and end the attempt."],
      ],
    },
    {
      skill: RELATIONS, topic: 2, prompt: "Lakshmi still wants the transfer. What do you do?",
      when: "with a shift lead asking for a transfer away from the plant head",
      ask: "How do you deal with a person who wants to leave a manager and not the company?",
      explanation: "Her reasons matter for her and for the plant. Hearing them first, and promising nothing that depends on others, treats her request as seriously as she meant it.",
      options: [
        ["strongest", "Hear her reasons alone, tell her what is changing, and leave the transfer open to her", "heard the shift lead's reasons in private and left the transfer open", "The choice is made with full knowledge, and nobody is talked out of anything."],
        ["acceptable", "Start the transfer at once, as she has asked", "started the transfer without a talk", "The wish is respected, and nobody has learned the reason behind it."],
        ["weak", "Ask Suresh to talk her into staying", "asked the plant head to talk the shift lead into staying", "The request would have to be explained to the very person who caused it."],
        ["harmful", "Tell her that a request for a transfer at this moment would look bad in her personal file", "warned that a transfer would look bad in the file", "A fair request would be answered with a threat, and all six would hear of it."],
      ],
    },
    {
      skill: "Clear writing", topic: 0, prompt: "Suresh wants to tell his leads what he expects from now on. He shows you a draft of three pages. What do you advise?",
      when: "asked for advice on three pages of expectations",
      ask: "How have you helped a manager to say something in fewer words?",
      explanation: "The leads wrote that they never know what he expects. Three decisions that are theirs and three that are his can be remembered on the shop floor.",
      options: [
        ["strongest", "Cut it to one page: what they decide, what he decides, and when they meet", "advised one page on who decides what and when they meet", "Six people can remember it at five in the morning."],
        ["acceptable", "Keep all three pages as they are, with a short summary of five lines at the top", "advised adding a summary to the three pages", "The summary will be read, and the rest will be quoted when something goes wrong."],
        ["weak", "Read the three pages aloud at the next meeting", "advised reading the pages aloud", "Few listeners would remember the second page by the end of the third."],
        ["harmful", "Have each lead sign the three pages", "advised having the pages signed", "An offer of trust would arrive looking like a warning."],
      ],
    },
  ]
);

const NIGHT_SHIFT = caseStudy(
  "managerial-people-night-shift",
  "The new night shift",
  "A plant needs a night shift from 1 July to serve a new customer. It takes 36 operators. The plant has 150, all on day shifts, and hiring takes about ten weeks. It is 20 April. The plant head wants to \"simply move 36 of them\". Many operators have small children, and the last change of shifts led to a strike of two days.",
  [
    {
      skill: WORKFORCE, topic: 0, prompt: "How do you plan the 36?",
      when: "planning a new night shift within ten weeks",
      ask: "How did you fill a shift that nobody wanted at first?",
      explanation: "Ten weeks are just enough to hire. Asking for volunteers first shows how many must be hired, and advertisements can start now for the likely gap.",
      options: [
        ["strongest", "Ask for volunteers with a night allowance this week, and start hiring for the rest now", "asked for volunteers with an allowance and began hiring for the rest", "Those who want the nights get them, and the first of July stays within reach."],
        ["acceptable", "Hire all 36 as new people, so that nobody in the plant has to change from days to nights", "planned to hire everybody from outside", "Peace is kept, and a whole shift would begin without one experienced person."],
        ["weak", "Wait for the customer's final figures before doing anything", "waited for the customer's final figures", "By then the ten weeks for hiring would be gone."],
        ["harmful", "Move the 36 who joined last, since they are least likely to object", "moved those who joined last", "The people with the weakest voice would carry it all, and the others would remember the strike."],
      ],
    },
    {
      skill: RELATIONS, topic: 2, prompt: "The workers' committee hears a rumour and asks for a meeting. The plan is not finished. What do you do?",
      when: "asked for a meeting by the workers' committee before the plan was ready",
      ask: "When did you last talk with employees' representatives before you had all the answers?",
      explanation: "The last strike began with a surprise. Meeting early, with what is fixed and what is open, gives the committee something to shape and not something to fight.",
      options: [
        ["strongest", "Meet this week, say what is fixed and what is open, and ask for their proposals", "met them early and said what was fixed and what was open", "The committee can help to shape the plan and has less reason to fight it."],
        ["acceptable", "Meet them as soon as the plan is ready and approved, and tell them the date of the meeting today", "gave them a date for a meeting once the plan was ready", "They know when they will be heard, though most of it will have been decided by then."],
        ["weak", "Answer that there is nothing to report yet", "answered that there was nothing to report", "The rumour would do the reporting."],
        ["harmful", "Tell them that the rumour is untrue", "called a true rumour untrue", "Nothing the company says about shifts would be believed for years."],
      ],
    },
    {
      skill: WORKFORCE, topic: 3, prompt: "The night shift has been running for three months. Eight of the 36 have left it. What do you look at?",
      when: "with people leaving a new night shift within three months",
      ask: "Which figures do you watch after a change, and for how long?",
      explanation: "Eight out of 36 is far more than usual. Who left, when and why shows whether it is the hours, the transport or one supervisor, and each needs something different.",
      options: [
        ["strongest", "Who left, after how long and why, and what the 28 who stayed say", "looked at who left and why, and asked those who stayed", "The repair can fit the cause, and the next eight may stay."],
        ["acceptable", "How to keep a reserve of trained people for the nights", "planned a reserve of trained people", "The shift will be full, and people will go on leaving it."],
        ["weak", "Whether other plants lose as many people from their night shifts", "compared the figure with other plants", "A comparison may comfort, and it brings nobody back."],
        ["harmful", "Whether the allowance can be paid only to those who stay for a year", "held the allowance back from those who might leave", "People would lose pay for work they had already done."],
      ],
    },
  ]
);

const LEAVE_RULE = caseStudy(
  "managerial-people-leave-rule",
  "A rule in one paragraph",
  "The company changes its rule for sick leave. From next month, a doctor's note is needed from the third day and no longer from the first. Pay stays the same. The lawyer's text is a page and a half long. About 400 people in the plants read messages on their phones between two tasks.",
  [
    {
      skill: "Clear writing", topic: 2, prompt: "What do you send to their phones?",
      when: "telling plant workers about a new rule for sick leave",
      ask: "Show us a rule you had to explain to many people. What did you leave out?",
      explanation: "They need what changes, from when, and that their pay is safe. The full text belongs behind a link for the few who need it.",
      options: [
        ["strongest", "\"From 1 June, a doctor's note is needed only from day three. Your pay stays the same.\"", "gave the change, the date and the word on pay in two sentences", "Everyone has understood it before the next task begins."],
        ["acceptable", "A picture of the lawyer's text with the changed lines marked in yellow", "sent the full text with the changes marked", "It is complete and correct, and few will read it on a small screen."],
        ["weak", "\"The rule for sick leave has been updated. Please ask your supervisor.\"", "sent people to their supervisors", "Forty supervisors would explain it in forty ways."],
        ["harmful", "\"Doctor's notes are no longer needed.\"", "shortened the rule until it was wrong", "People would lose pay because they had believed the message."],
      ],
    },
  ]
);

export const MANAGERIAL_PEOPLE = buildPaper("managerial-people", "People and HR leadership, Managerial and above", [
  "Rules about dismissal, harassment and leave protect real people, so whoever advises a plant head has to know what fairness demands before the first angry phone call.",
  "This work is done through managers who did not ask for advice, and it succeeds when they begin to see for themselves what their teams need.",
  "Employees bring to this post what they tell nobody else, and the company stands or falls by how honestly each of those talks is handled.",
  "A plant runs when the right number of trained people is there on the right day, and that is decided many months before.",
], [
  TOLD_IN_CONFIDENCE, BEFORE_A_DISMISSAL, HOW_MANY_TO_HIRE, PLAN_FOR_PEOPLE, TWO_RESIGN, AFTER_A_HARD_TALK, COACHING_THAT_WORKS, HANDING_OVER_WORK, ELEVEN_PRIORITIES, RISK_LIST,
  PLANT_HEAD, NIGHT_SHIFT, LEAVE_RULE, tagged(HARD_MANAGER, RELATIONS, RELATIONS), tagged(TWO_CENTRES, RELATIONS, WORKFORCE, WORKFORCE), tagged(SIX_REQUESTS, WORKFORCE), tagged(TENDER, "Integrity", "Controls and integrity"), OWN_WEEK, NEW_STATE,
]);
