// Cases the question bank gives to more than one job at the same level.
import { part, type CaseStudy } from "../types";

/** Leading engineering work, for the Managerial papers. */
export const engineeringLead = (main: string, second: string, owns = second, writes = main): CaseStudy[] => [
  {
    title: "Two teams need the same engineer",
    situation:
      "The finance team needs a report changed before the quarter closes on Friday. The operations team needs a fault fixed that makes night staff re-enter data by hand. Only one engineer on your team knows both systems, and she is already at the end of a long week.",
    parts: [
      part(main, "execution", "Setting priorities under pressure", "What do you do first?", [
        "Compare what each delay costs, agree the order with both teams today and tell each one when its work will be done",
        "Do the operations fault first because staff are affected every night, then tell finance it will be late",
        "Ask her to split each day between both pieces of work so that neither team waits",
        "Promise both teams a Friday finish and ask her to work the weekend",
      ], "The order should rest on what each delay costs, and both teams can plan only if they are told."),
      part(owns, "leadership", "Removing a single point of knowledge", "The work is done. How do you stop this happening again?", [
        "Pair a second engineer with her on both systems and have him do the next change himself while she reviews",
        "Ask her to write a guide to both systems when she has time",
        "Keep her free of other work so that she is available when either team calls",
        "Leave it as it is, because it does not happen often",
      ], "Knowledge moves when a second person does the work, not when it is only described."),
    ],
  },
  {
    title: "A capable engineer misses three dates",
    situation:
      "One of your stronger engineers has missed three agreed dates in two months. The work is good when it arrives. In the team meeting he says that everything is under control, and two colleagues have started checking with you instead of with him.",
    parts: [
      part(main, "leadership", "Handling a performance concern", "How do you open the conversation?", [
        "Meet him alone, name the three dates and what each one caused, and ask what is getting in the way",
        "Remind the whole team that dates matter and offer help to anyone who needs it",
        "Give his next piece of work to somebody else until things settle",
        "Raise it in the next team meeting so that everybody hears the same message",
      ], "A private talk about facts gives him the chance to explain and to change."),
      part(owns, "delivery", "Making late work visible early", "He says he hides delays because he expects to catch up. What do you change?", [
        "Agree smaller steps with him, each shown to the person who needs it, and a rule that a slip is said the same day",
        "Ask him for a written status every evening for the next month",
        "Add a week to every date he gives you without telling him",
        "Tell him that the next missed date goes on his record",
      ], "Small visible steps show a slip while there is still time to act."),
    ],
  },
  {
    title: "The plan for the next quarter",
    situation:
      "You have room for about two thirds of what has been asked for next quarter. The list holds a feature the sales team has promised to a customer, a clean-up your team has asked for twice, and a request from the chief executive that nobody has described in detail.",
    parts: [
      part(main, "agenda", "Turning company goals into a plan", "How do you decide what goes in?", [
        "Tie each item to what the company is trying to do this year, show what will not fit and settle it with the people who asked",
        "Take the customer promise and the chief executive's request, and move the clean-up to the following quarter",
        "Start all three and see which one moves fastest",
        "Accept the full list and add the missing people to the plan as an assumption",
      ], "A plan is a choice against a goal, made openly with the people it affects."),
      part(owns, "sustain", "Making room for upkeep", "The clean-up keeps being pushed out. How do you treat it?", [
        "Show what it costs each month in faults and slow changes, and keep a fixed share of every quarter for upkeep",
        "Do it a little at a time inside other work, without a plan",
        "Wait until a fault makes the case for it",
        "Tell the team that upkeep is done outside planned hours",
      ], "Upkeep is funded when its cost is visible and its share is agreed in advance."),
    ],
  },
  {
    title: "A decision you did not agree with",
    situation:
      "The head of the department chose a supplier's product where your team had wanted to build. The contract is signed. Two of your engineers are openly against it, and the first delivery is due in six weeks.",
    parts: [
      part(writes, "stakeholders", "Carrying a decision to the team", "What do you tell your team?", [
        "Explain the reasons as they were given to you, say that you argued for the other choice, and ask what would make this one work",
        "Tell them that the decision is final and ask them to begin",
        "Say that you agree with them and will do as little as the contract allows",
        "Let the two engineers go on building the alternative on the side",
      ], "A team can commit to a choice it disliked when it hears the reasons and is asked to make it work."),
      part(second, "impact", "Knowing whether the choice paid off", "How will you know in six months whether it was right?", [
        "Write down now what it should save and when, and compare that with what happened",
        "Ask the team for its opinion after six months",
        "Look at whether the supplier delivered on time",
        "Treat it as settled, because it cannot be undone",
      ], "A result can be judged only against what was expected at the start."),
    ],
  },
];

/** Working with colleagues, for the Entry Level and Junior papers. */
export const earlyCareer = (main: string, second: string, { owns, writes }: { owns?: string; writes?: string } = {}): CaseStudy[] => [
  {
    title: "A mistake nobody has noticed",
    situation:
      "On Monday you find that a figure you sent to two teams on Friday was wrong. Nobody has mentioned it. One of the teams meets this afternoon and will use the figure to decide how many people to call in.",
    parts: [
      part(owns ?? main, "impact", "Owning a mistake early", "What do you do?", [
        "Tell both teams now what was wrong and what the right figure is, then find out how it happened",
        "Correct the file and mention it at the next weekly meeting",
        "Ask your manager to decide whether the teams need to know",
        "Correct the file and say nothing unless somebody asks",
      ], "The teams can still change the decision if they hear before the meeting."),
      part(owns ?? second, "sustain", "Preventing a repeat", "How do you stop it happening again?", [
        "Find the step that let it through and add a check there that somebody else can run",
        "Read everything twice before sending from now on",
        "Ask a colleague to look over your work each Friday",
        "Send the figures later in the day so that there is less rush",
      ], "A check in the process lasts longer than a promise to be careful."),
    ],
  },
  {
    title: "Two instructions that do not agree",
    situation:
      "Your team lead asked for the work in one form. A senior person from another department stops at your desk and asks for it in a different form, by the same afternoon. Your team lead is in a meeting for two hours.",
    parts: [
      part(writes ?? main, "stakeholders", "Handling two instructions", "What do you do?", [
        "Tell the senior person what was already agreed, send your team lead a short note with both requests, and go on with the parts that suit both",
        "Wait for the team lead to come back before doing anything",
        "Do it the way the senior person asked, because of their position",
        "Do both versions without telling either of them",
      ], "Both people learn of the conflict early and no time is lost."),
    ],
  },
];
