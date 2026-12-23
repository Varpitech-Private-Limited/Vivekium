// Junior people operations: joiners, records and monthly reports. Fifteen
// conceptual and fifteen case questions, with onboarding, Excel and writing first.
import { HOURS_FORMULA, LAST_DAY, MID_MONTH_JOINER, SENT_TO_ALL, STRANGE_COLUMN, WHOLE_FILE, WHY_LESS, WRONG_ACCOUNT } from "./junior-payroll";
import { FRIENDS_REQUEST, HIRED_WELL, NOTICE_PERIOD, NUMBERS, REFUSAL, UNTIL_FRIDAY, WAITING } from "./junior-recruiting";
import { buildPaper, caseStudy, concept } from "./types";

const ONBOARDING = "Onboarding";
const EXCEL = "Excel";

const BEFORE_THE_FIRST_DAY = concept(
  { skill: ONBOARDING, topic: 0, prompt: "A new colleague starts in ten days. What has to be settled before the first morning?", when: "with ten days left before a new colleague starts", ask: "What do you prepare before somebody's first day, and who helps you?", explanation: "Somebody who cannot sign in and is expected by nobody loses the first day and some trust. The other two are pleasant and can follow." },
  [
    ["The laptop and all sign-ins, tried out once", "had the laptop and the sign-ins ready and tried out", "The first morning can go into work and people."],
    ["Who meets the new colleague at nine, and what they do together that day", "settled who meets the new colleague and what they do", "Nobody stands in the hall on the first morning without being expected."],
  ],
  [
    ["The photograph for the company's yearly book", "began with a photograph for the yearly book", "It can be taken in any week of the year."],
    ["The date of the next pay review", "began with the date of the next pay review", "A question for later would take the place of the first day."],
  ]
);

const FIRST_WEEK = concept(
  { skill: ONBOARDING, topic: 3, prompt: "Which first week helps a new colleague most?", when: "asked which first week helps a new colleague most", ask: "Describe the best first week you have organised or had yourself.", explanation: "A small piece of real work shows how things are done and whom to ask. Presentations are forgotten, and being left alone frightens most people." },
  [["A small real task, one person to ask, and a talk on Friday about how it went", "planned a real task, one person to ask and a talk at the end", "The new colleague has done something useful and knows where to turn."]],
  [
    ["Five days of presentations by all departments so that nothing is left out", "planned a week of presentations", "Most of it would be forgotten before it was needed."],
    ["A week to read all the rules in peace", "planned a week of reading rules", "Nobody gets to know colleagues from a folder."],
    ["Full work from the first hour, since the team is short of people", "planned full work from the first hour", "Mistakes would be made that one hour of explaining prevents."],
  ]
);

const PAPERS_OF_A_JOINER = concept(
  { skill: ONBOARDING, topic: 1, prompt: "A joiner has sent everything except the relieving letter of the previous employer, who takes three weeks to write one. The start is on Monday. What do you do?", when: "with one paper missing three days before somebody starts", ask: "Which paper is missing most often when people join, and how do you deal with it?", explanation: "The letter is outside the joiner's control. Proof that the notice was accepted covers the time until it comes, and a date keeps it from being forgotten." },
  [["Take the accepted resignation for now, note the gap, and set a date for the letter", "accepted another proof for now and set a date for the letter", "The start is kept, and the record will be complete."]],
  [
    ["Move the start until the letter has arrived", "moved the start until the letter arrives", "Somebody without a salary would pay for an employer's slowness."],
    ["Mark the letter as received, since it is sure to come", "marked the letter as received", "The record would say something untrue, and nobody would ask for the letter again."],
    ["Ask the previous manager by telephone what kind of person the joiner is", "asked the previous manager about the person", "A question nobody agreed to would be asked, and the paper would still be missing."],
  ]
);

const QUIET_AFTER_TWO_WEEKS = concept(
  { skill: ONBOARDING, topic: 2, prompt: "After two weeks, a new colleague says that everything is \"fine\" and eats lunch alone. What do you do?", when: "with a new colleague who says that all is fine and sits alone", ask: "How do you notice that somebody new is not settling in?", explanation: "Few people complain in their second week. A question about something definite is easier to answer than whether all is well, and it can lead to one useful step." },
  [["Ask what was harder than expected, and bring two colleagues along to lunch", "asked what had been harder than expected and brought colleagues along", "A small thing can be put right while it is still small."]],
  [
    ["Trust the answer, as grown people say what they need", "trusted the answer and left it there", "The first honest word might be the resignation."],
    ["Tell the manager that the new colleague does not fit into the team", "told the manager that the new colleague does not fit", "A shy fortnight would turn into a judgement."],
    ["Send the form with questions for new colleagues a second time", "sent the form a second time", "The same word would be written into it again."],
  ]
);

const COUNT_JOINERS = concept(
  { skill: EXCEL, topic: 0, prompt: "Column C holds each employee's start date, and the cells G1 and G2 hold the first and the last day of a month. Which formula counts the people who joined in that month?", when: "asked to count the joiners of one month in a sheet", ask: "Which report do you build from the people records, and how do you check it?", explanation: "Both conditions must hold for the same person: on or after the first day, and on or before the last. COUNTIFS counts the rows in which they do." },
  [["`=COUNTIFS(C:C, \">=\"&G1, C:C, \"<=\"&G2)`", "counted the rows between the first and the last day", "The figure is right every month as soon as the two dates are changed."]],
  [
    ["`=COUNTIF(C:C, G1)`", "counted only those who started on the first day", "Most joiners would be missing from the report."],
    ["`=SUM(C:C)`", "added up the dates", "The sheet would show a very large number that means nothing."],
    ["`=COUNTIF(C:C, \">=\"&G1) + COUNTIF(C:C, \"<=\"&G2)`", "added two counts that overlap", "Joiners of that month would be counted twice, along with everybody else."],
  ]
);

const TWELVE_JOINERS = caseStudy(
  "junior-people-twelve-joiners",
  "Twelve people on one Monday",
  "On Monday twelve people start in three places. It is Thursday noon. IT says that only eight laptops will be ready. In Pune the manager is on leave until Wednesday, and nobody has been named in his place. One joiner, Zoya, writes that she uses a wheelchair and asks whether the training room on the second floor can be reached.",
  [
    {
      skill: ONBOARDING, topic: 0, prompt: "Which of these do you take up first?",
      when: "with three gaps to close before twelve people start",
      ask: "Tell us about a first day that nearly went wrong. What did you settle first?",
      explanation: "Zoya could not take part at all, and changing a room may need two days. The laptops and the manager can be settled by a call this afternoon.",
      options: [
        ["strongest", "Zoya's room, since it may need a change of place, then the manager, then the laptops", "settled the room for the joiner in a wheelchair first", "Nobody is shut out on the first day, and the quick matters still fit into the afternoon."],
        ["acceptable", "The laptops, since they concern four people", "began with the missing laptops", "Four people are helped, and a room is hard to change on a Friday evening."],
        ["weak", "A list of everything that is still open for all twelve", "began with a list of everything open", "The list would be complete when the offices close."],
        ["harmful", "None of them: move all twelve starts by a week", "moved all the starts by a week", "Twelve people would lose a week's pay over matters that can be solved today."],
      ],
    },
    {
      skill: ONBOARDING, topic: 1, prompt: "Four people will have no laptop until Wednesday. How do you plan their first days?",
      when: "planning first days for people without a laptop",
      ask: "How did you use the time when something was not ready for a new colleague?",
      explanation: "Much of a first week needs no laptop: meeting people, seeing the place, watching the work. Telling them beforehand keeps it from looking like neglect.",
      options: [
        ["strongest", "Put meetings, the tour and watching the work first, and tell the four beforehand", "put what needs no laptop first and told the four beforehand", "The days are full, and the delay looks planned because it is."],
        ["acceptable", "Borrow four older laptops from other teams for two days", "borrowed older laptops for two days", "They can sign in, and everything has to be set up twice."],
        ["weak", "Ask them to use their own computers until Wednesday", "asked them to use their own computers", "Company data would land on private machines."],
        ["harmful", "Say nothing, and let them find out on Monday", "let them find out on Monday", "The company's first word to them would be that nobody was ready."],
      ],
    },
    {
      skill: "Clear writing", topic: 2, prompt: "You write to all twelve on Friday. What does the message contain?",
      when: "writing to twelve people before their first day",
      ask: "Show us a message you send before somebody's first day. Which question does it save you?",
      explanation: "Before a first day people ask where, when, whom and what to bring. A message that answers these can be read in the bus on Monday morning.",
      options: [
        ["strongest", "Where, when, who meets you, what to bring, and a number to call", "wrote where, when, who meets them, what to bring and whom to call", "Twelve people sleep better, and the telephone stays quiet on Monday."],
        ["acceptable", "The plan for the complete first week as a table", "sent the plan for the week as a table", "It is useful, and the way to the door is missing."],
        ["weak", "The company's history and its values", "wrote about the company's history and values", "Nobody finds the entrance with it."],
        ["harmful", "One message with everyone's private address and telephone number, so they can travel together", "shared private addresses with everybody", "Details given to the company would be handed to eleven strangers."],
      ],
    },
    {
      skill: "Ownership", topic: 3, prompt: "Monday went well. The same gaps had come up in April, though. What do you change?",
      when: "after the same gaps had appeared for a second time",
      ask: "What have you changed after something nearly went wrong?",
      explanation: "The gaps were known too late, not unsolvable. One short check a fortnight ahead, with a name for each line, finds them while there is time.",
      options: [
        ["strongest", "A check of ten points two weeks before each start, with a name beside each point", "set up a short check two weeks before each start, with a name for each point", "The next gap is found while there are still ten days to close it."],
        ["acceptable", "Remind IT and the managers by telephone a week before", "reminded everybody by telephone a week before", "It helps, as long as the same person remembers to call."],
        ["weak", "Write to the HR head that IT is always late", "complained about IT", "Somebody would be blamed, and the next Monday would look the same."],
        ["harmful", "Nothing, since it went well in the end", "changed nothing because it had gone well", "Luck would be the plan for the next twelve people."],
      ],
    },
  ]
);

const TWO_COUNTS = caseStudy(
  "junior-people-two-counts",
  "412 or 405",
  "The monthly report says that the company has 412 employees. Payroll paid 405 people. Your list has a row for each person with a start date, an end date if there is one, and a department. The HR head presents the figure tomorrow at 10 am.",
  [
    {
      skill: EXCEL, topic: 1, prompt: "How do you find the seven?",
      when: "with two counts of employees that differ by seven",
      ask: "How do you compare two lists that should agree?",
      explanation: "Matching both lists by employee number shows exactly who is on one and not on the other. Names can be spelled in two ways, and a count says nothing about who.",
      options: [
        ["strongest", "Match both lists by employee number, and look at who appears on only one of them", "matched both lists by employee number and looked at the differences", "Seven names lie on the table within minutes, each with its own reason."],
        ["acceptable", "Compare the counts for each department, and search where they differ", "compared the counts for each department", "The search gets smaller, unless two mistakes hide each other in one department."],
        ["weak", "Read both lists side by side", "read both lists side by side", "Four hundred rows are more than any eye can follow on an evening."],
        ["harmful", "Write 405 into the report, since payroll must be right", "copied the figure from payroll", "If payroll has left out seven people, nobody would notice."],
      ],
    },
    {
      skill: "Honest reporting", topic: 2, prompt: "Five of the seven left last month and have no end date in your list. Two you cannot explain by the evening. What do you give the HR head?",
      when: "with two differences still unexplained on the evening before a presentation",
      ask: "How do you hand over a figure that is not quite certain?",
      explanation: "407 is right as far as anyone knows, and two are open. Saying so lets the HR head choose the words, and nobody is surprised by a question.",
      options: [
        ["strongest", "407, with a line that says two are being checked and when you will know", "gave the best figure and said that two were still being checked", "The figure can be presented with confidence, because its edges are known."],
        ["acceptable", "407, and you tell the HR head about the two if somebody asks", "gave the best figure and mentioned the open points only on request", "The figure is good, and the HR head might be caught by a question."],
        ["weak", "Both figures, 412 and 405", "handed over both figures", "The HR head would have to do the work on the way to the meeting."],
        ["harmful", "412, as in the first report, so that nothing has to be explained", "kept the first figure to avoid explaining", "A number that is known to be wrong would be presented as true."],
      ],
    },
  ]
);

export const JUNIOR_PEOPLE_OPERATIONS = buildPaper("junior-people-operations", "People operations, Junior", [
  "Every joiner, leaver and transfer passes through this desk, so records have to be right and the first day has to work without anybody noticing the effort.",
  "Most of the work means getting IT, managers and new colleagues to do small things on time, which takes foresight and friendly persistence.",
  "People records hold what employees tell nobody else, and a new colleague judges the company by the first message and the first morning.",
  "Good results here are quiet ones: starts without gaps, reports that agree with payroll and questions that need not be asked twice.",
], [
  BEFORE_THE_FIRST_DAY, FIRST_WEEK, PAPERS_OF_A_JOINER, QUIET_AFTER_TWO_WEEKS, COUNT_JOINERS, HOURS_FORMULA, WRONG_ACCOUNT, NOTICE_PERIOD, MID_MONTH_JOINER, FRIENDS_REQUEST, WHOLE_FILE, WHY_LESS, REFUSAL, LAST_DAY, HIRED_WELL,
  TWELVE_JOINERS, TWO_COUNTS, UNTIL_FRIDAY, SENT_TO_ALL, NUMBERS, WAITING, STRANGE_COLUMN,
]);
