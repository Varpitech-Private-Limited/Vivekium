import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

const SHEETS = "Spreadsheets (Excel or Google Sheets)";
const WRITING = "Written communication";
const DETAIL = "Attention to detail";
const STOCK = "Inventory or logistics exposure";

/** Graduate Trainee, Operations, Entry Level. */
export const TRAINEE: Paper = {
  conceptual: [
    ask(SHEETS, "You need the price of each item from a second sheet. Which function fits?", "A lookup on the item code", "The code is the one value that both sheets share.", ["A sum of the price column"]),
    ask(SHEETS, "A total stays the same when you change a cell inside it. What is the likely cause?", "The cell holds text that looks like a number", "Text is left out of a sum without a warning.", ["The sheet is too large to update"]),
    ask(SHEETS, "You copy a formula down and it should always read the rate in B1. How do you write that cell?", "$B$1", "The dollar signs keep the cell fixed while the formula moves.", ["B1"]),
    ask(SHEETS, "Which of these help to find double entries? Choose every correct answer.", ["Count how often each code appears", "Sort by code and look at neighbours", "Mark repeated values with a colour rule"], "All three bring the repeats together so that they can be checked.", ["Sort by date"]),
    ask(SHEETS, "You want dispatches for each depot and each day in one view. What is quickest?", "A pivot table", "It groups by two things at once and can be updated.", ["A separate sheet for each depot"]),
    ask(WRITING, "Which reply suits a shop that asks where its order is?", "Your order left our Pune depot this morning and should reach you before six today", "It answers the question with a place and a time.", ["Your query has been noted and will be looked into"]),
    ask(WRITING, "You must tell your team lead about a delay. What comes first?", "What is late and by how long", "The lead can act on the first line, and the reasons can follow.", ["The reasons for the delay"]),
    ask(WRITING, "Which of these belong in a note at the end of a shift? Choose every correct answer.", ["What is finished", "What is open, and who has it", "What to watch in the next hours"], "The next person can go on without having to ask.", ["How busy the day was"]),
    ask(WRITING, "A message has made a colleague angry. What do you do next?", "Speak to the colleague and ask how it was understood", "A talk clears up in a minute what a second message may make worse.", ["Send a longer message to explain the first"]),
    ask(DETAIL, "The count on the shelf is 96. The system says 69. What do you suspect first?", "Two digits were swapped when the count was entered", "A swap of neighbouring digits gives exactly this kind of gap.", ["Twenty seven items were stolen"]),
    ask(DETAIL, "You check a list of two hundred rows. Which way finds the most errors?", "Check one column at a time against its source", "The eye stays on one kind of value and notices the odd one.", ["Read each row once from left to right"]),
    ask(DETAIL, "Which of these should you check before sending a sheet? Choose every correct answer.", ["That the totals agree with the source", "That the date in the title is today's", "That no row was lost in a filter"], "Each one is a common way for a correct sheet to go out wrong.", ["That the colours match last week's"]),
    ask("Basic SQL", "What does this query return?", "The number of dispatches for each depot", "GROUP BY makes one row for each depot, and COUNT gives its rows.", ["A list of all dispatches sorted by depot"], {
      language: "sql",
      text: "SELECT depot, COUNT(*)\nFROM dispatches\nGROUP BY depot;",
    }),
    ask("Basic SQL", "Which part of a query limits the rows to one date?", "WHERE", "WHERE keeps only the rows that meet the condition.", ["ORDER BY"]),
    ask(STOCK, "Why is the oldest stock usually sent first?", "So that goods do not pass their date on the shelf", "First in, first out keeps food and medicine saleable.", ["Because it is nearest to the door"]),
  ],
  cases: [
    {
      title: "The tracker does not match the gate",
      situation:
        "You keep the daily dispatch tracker. At four in the afternoon it says that twenty two trucks have left. The gate register says twenty four. The team lead sends the day's report at five.",
      parts: [
        part(DETAIL, "execution", "Finding a difference in time", "What do you do first?", [
          "Compare the truck numbers in both lists to find the two that differ, and tell the lead that you are checking",
          "Ask the guard to count again",
          "Change the tracker to twenty four",
        ], "The two truck numbers show at once what is missing."),
        part(WRITING, "stakeholders", "Saying what you know and do not know", "At ten to five you have explained one truck and not the other. What do you send?", [
          "Send the report with twenty three confirmed and one still open, naming the truck and when you will know",
          "Send the report an hour late with the full answer",
          "Send twenty four, because the gate is probably right",
        ], "The report is on time, and everybody can see what is still open."),
        part(SHEETS, "sustain", "Making the next count easier", "The gate writes on paper. What would you suggest to your lead?", [
          "Have the gate enter each truck in a shared sheet with a drop-down for the truck number, and try it for a week",
          "Collect a photo of the register every hour",
          "Leave it, because it happens only now and then",
        ], "One entry at the gate removes the second list."),
      ],
    },
    {
      title: "Stock that keeps disappearing",
      situation:
        "Every week the count of one biscuit pack is short by ten to fifteen. The warehouse staff think that it is theft. You notice that the shortage is always close to twelve, and that the pack is also sold in boxes of twelve.",
      parts: [
        part(STOCK, "depth", "Reading a pattern", "What do you think happened?", [
          "Check whether a box is being entered as one pack somewhere, because the gap is close to one box",
          "Agree with the staff and report theft",
          "Count the pack twice a week from now on",
        ], "The size of the gap points to a unit and not to a person."),
        part(DETAIL, "impact", "Proving a cause", "How do you show that you are right?", [
          "Follow one box from the delivery to the shelf, and note how it is entered at each step",
          "Tell the lead about the idea and wait",
          "Correct the count every week",
        ], "One followed example shows the exact step."),
        part(WRITING, "leadership", "Correcting without blaming", "The error is made by an experienced colleague. How do you raise it?", [
          "Show the colleague the example first and ask whether the unit on the screen could be clearer",
          "Tell the team lead and let the lead deal with it",
          "Correct the entries yourself without a word",
        ], "The colleague keeps face, and the screen gets better."),
      ],
    },
    {
      title: "Thirty order queries before lunch",
      situation:
        "Thirty shops have written about their orders. Your target is an answer within one working day. Some are simple questions about time. Five say that goods arrived damaged. One is from a large customer and is marked urgent.",
      parts: [
        part("Reliability", "delivery", "Working through a queue", "How do you order the work?", [
          "Sort them in five minutes, answer the simple ones in a batch, and pass on the damaged goods at once",
          "Answer them in the order in which they came",
          "Begin with the large customer and see how far you get",
        ], "Most shops get an answer quickly, and damaged goods reach the people who can act."),
        part(STOCK, "sector", "Knowing what matters in the trade", "Why do the damaged goods go first to the warehouse?", [
          "Say that the claim needs the goods and a photo before they are thrown away or sold",
          "Say that the warehouse has more time",
        ], "Without the goods the company cannot recover the cost."),
        part(SHEETS, "scale", "Seeing a pattern in many messages", "Eleven of the thirty are about one route. What do you do with that?", [
          "Tell the team lead with the numbers by route, and suggest one message to the shops on it",
          "Answer the eleven with care",
          "Note it for the weekly summary",
        ], "One cause deserves one action, and the lead can take it today."),
      ],
    },
    {
      title: "Your first weekly summary",
      situation:
        "Your lead asks you to write the weekly operations summary alone for the first time. It goes to the head of operations, who reads it on the phone between meetings. You have eleven measures and one hour.",
      parts: [
        part(WRITING, "agenda", "Choosing what a leader needs", "What goes at the top?", [
          "Put the two or three things that changed this week, with what the team is doing about them",
          "Put all eleven measures in a table",
          "Put a short thank you to the team",
        ], "A reader with one minute sees what needs attention."),
        part("Asks for help early", "stage", "Asking for help at the right time", "One measure looks wrong and you do not know the query behind it. What do you do?", [
          "Ask the analyst now, and say which figure looks wrong and why",
          "Leave the measure out and explain it next week",
          "Try to repair the query yourself",
        ], "A precise question early in the hour still leaves time to correct the figure."),
        part(DETAIL, "model", "Checking figures against the business", "Dispatches rose by half in a week. What do you check before you send it?", [
          "Ask whether something real explains it, such as a new customer, and check the source if nothing does",
          "Send it, because the formula has not changed",
        ], "A large change is either news or an error, and the head will ask which."),
      ],
    },
    ...earlyCareer(DETAIL, WRITING, { owns: "Reliability" }),
  ],
  coding: [],
};
