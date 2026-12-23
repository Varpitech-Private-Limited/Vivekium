// Questions that suit more than one paper. Each is written once here and
// placed by the papers that use it.
import { caseStudy, concept } from "./types";

export const SAVE_FAILS = concept(
  {
    skill: "Working with an API",
    topic: 1,
    prompt: "Saving a form fails because the network drops. Which behaviour serves the user best?",
    when: "asked what a form should do when the network drops during a save",
    ask: "Tell us about a time when users lost work in something you had built. How did you find out, and what did you change?",
    explanation: "The person's work is the thing to protect. Keeping it, saying plainly that it was not saved and offering another try does that without risking a double save.",
  },
  [["Keep what was typed, say it was not saved, and offer to try again", "kept what was typed, said that it was not saved and offered another try", "People's work is protected and they are told the truth, so they go on trusting the screen."]],
  [
    ["Show that it was saved and send it again quietly later", "showed the form as saved and sent it again quietly later", "The user would leave believing in a save that may never happen."],
    ["Reload the page so the form starts from a clean state", "reloaded the page for a clean start", "Everything the person had typed would be gone, at the moment they needed it kept."],
    ["Log the error to the console for the team and leave the form as it is for the user", "logged the error for the team and left the screen as it was", "The team would learn of the failure while the user went on believing that it had worked."],
  ]
);

export const REVIEW_CASE = caseStudy(
  "shared-review",
  "A review comment you disagree with",
  "A senior engineer reviews your change and asks you to replace your 12-line sorting function with a library the project does not use yet. Your function has tests and handles the two cases the screen needs. The change is due today, and she is in meetings until 5 pm.",
  [
    {
      skill: "Giving and taking review",
      topic: 3,
      prompt: "How do you respond?",
      when: "with a senior reviewer asking for a library that the change does not seem to need",
      ask: "Tell us about a review comment you did not agree with. What did you write back, and how did it end?",
      explanation: "She may know something you do not. Asking for the reason and setting out the trade lets the better argument win, and keeps the work moving.",
      options: [
        ["strongest", "Reply with your reasons and the library's cost, and ask what case she has in mind", "replied with reasons and costs, and asked which case the reviewer had in mind", "The better argument can win, and a colleague's experience is treated as something to learn from."],
        ["acceptable", "Add the library as she asked and note in the change that the size of the page grows a little", "added the library as asked and noted that the page grows a little", "The work moved on politely, though a useful conversation about the reasons never took place."],
        ["weak", "Wait for her to come out of her meetings before you do anything", "waited for the reviewer to come out of her meetings", "The day would be lost and the question would be no nearer to an answer."],
        ["harmful", "Ask a different reviewer to approve the change as it is", "asked a different reviewer to approve the change as it was", "Going round a colleague saves an hour and costs the trust that every later review needs."],
      ],
    },
  ]
);

export const GENERATED_CODE_CASE = caseStudy(
  "shared-generated-code",
  "Help from an AI tool",
  "You used an AI coding assistant to write a function that masks phone numbers before they are shown to drivers. It looks right, and it passes the three examples in the ticket. Customers' numbers come from eleven countries, and a number shown in full by mistake would have to be reported as a privacy incident.",
  [
    {
      skill: "Judging generated work",
      topic: 2,
      prompt: "What do you do before you ask for a review?",
      when: "with a function from an AI tool that hides customers' phone numbers",
      ask: "How do you check code that an AI tool has written for you? Give us a recent example.",
      explanation: "The examples cover the easy cases and the harm sits in the others. You are answerable for the code, so you test what could go wrong and say how it was made.",
      options: [
        ["strongest", "Test it with real formats from all eleven countries and tell the reviewer how it was written", "tested it with real formats from every country and told the reviewer how it had been written", "The check goes where a privacy incident would come from, and nothing about the code is hidden."],
        ["acceptable", "Read it line by line until you could explain every part of it yourself", "read it line by line until every part could be explained", "Ownership of the code is real, although a phone format nobody thought of could still slip through."],
        ["weak", "Ask the assistant whether the function handles every country", "asked the AI tool whether its own function was complete", "The author would be marking its own work, with customers' privacy depending on the answer."],
        ["harmful", "Send it for review as it is, since the examples in the ticket pass", "sent it for review because the examples in the ticket passed", "A known privacy risk would reach the reviewer without a word of warning."],
      ],
    },
  ]
);

export const PIVOT_TABLE = concept(
  {
    skill: "Spreadsheets (Excel or Google Sheets)",
    topic: 1,
    prompt: "You need parcels by depot and by week from a sheet of 8,000 rows, and the rows change daily. What is the most suitable way?",
    when: "asked for a summary by depot and week from a long sheet that changes daily",
    ask: "Show us a summary you prepare again and again. How do you keep it from being done by hand each time?",
    explanation: "A pivot table groups by both at once and can be refreshed when the rows change. The others must be done again by hand every day.",
  },
  [["A pivot table with depot as rows and week as columns", "built a pivot table with depots as rows and weeks as columns", "The summary renews itself when the rows change, which saves the same work every morning."]],
  [
    ["A filter for each depot, with the totals copied into a new sheet", "filtered each depot and copied the totals into a new sheet", "It gives the right answer once, and the whole job starts again the next day."],
    ["Sorting by depot and adding a subtotal under each group by hand", "sorted by depot and added subtotals by hand", "Totals made this way break as soon as a row is added, and nobody is warned."],
    ["A line chart of all 8,000 rows with one colour for each depot", "drew one line chart of every row", "The picture would be crowded, and the question about depots and weeks would stay open."],
  ]
);

export const SWAPPED_DIGITS = concept(
  {
    skill: "Attention to detail",
    topic: 0,
    prompt: "The dispatch sheet shows 412 parcels and the driver's list shows 421. What is the first thing to suspect?",
    when: "with a dispatch sheet and a driver's list showing the same digits in a different order",
    ask: "Tell us about two figures that should have agreed and did not. What did you check first?",
    explanation: "Two figures with the same digits in a different order usually mean someone typed one of them wrongly. The difference divides by nine, which is the usual sign.",
  },
  [["Two digits were swapped when one of the figures was typed", "suspected at once that two digits had been swapped in typing", "An eye for the pattern in a difference finds the ordinary cause before anybody is blamed."]],
  [
    ["Nine parcels were stolen between the warehouse and the van", "suspected theft between the warehouse and the van", "An accusation would come before anyone had looked at the record."],
    ["The van was too small and nine parcels were left behind", "supposed that parcels had been left behind for lack of space", "The figures do not support that story, and time would go into checking the wrong van."],
    ["The two lists cover different days and cannot be compared", "supposed that the lists covered different days", "It is possible, but the digits held a simpler answer that was passed over."],
  ]
);

export const CHECK_A_REPORT = concept(
  {
    skill: "Attention to detail",
    topic: 1,
    prompt: "Which checks would catch a mistake in a weekly report before it is sent?",
    when: "asked how to catch mistakes in a weekly report before it goes out",
    ask: "Which check do you make on your own figures before you send them? When did it last find something?",
    explanation: "A second route to the same total and a comparison with last week both find wrong figures. The other two change how the report looks.",
  },
  [
    ["Add up the depots and compare the result with the overall total", "added up the depots and compared the result with the overall total", "Reaching one figure by two routes finds errors that reading never would."],
    ["Compare each figure with last week and look into large changes", "compared each figure with last week and looked into the large changes", "Knowing what a normal week looks like makes a wrong figure stand out."],
  ],
  [
    ["Change the font so the report is easier to read", "changed the font to make the report easier to read", "The report would look better and carry the same mistakes."],
    ["Send the report early so that there is time to correct it later", "sent the report early to leave time for corrections", "The managers who read it would become the ones who find the errors."],
  ]
);

export const SUBJECT_LINE = concept(
  {
    skill: "Written communication",
    topic: 0,
    prompt: "Which subject line helps a busy depot manager most?",
    when: "asked for a subject line that a busy depot manager can act on",
    ask: "Show us, in your own words, how you would ask a busy manager for something you need today.",
    explanation: "It says what is needed, about what and by when, so the manager can act before opening the message.",
  },
  [["Please confirm Thursday's stock count by 3 pm today", "put the request and the time it is needed in the subject line", "The manager can act before opening the message, so answers come back sooner."]],
  [
    ["Important message regarding an operational matter this week", "called the message important without saying what it was about", "A busy reader would leave it for later, and the request would wait with it."],
    ["Stock", "used a single word as the subject", "The manager would have to open the message to learn anything at all."],
    ["Following up on our earlier conversation", "referred to an earlier conversation", "It works only if a busy reader remembers which conversation was meant."],
  ]
);

export const DEPOT_TABLE = concept(
  {
    skill: "Attention to detail",
    topic: 2,
    prompt: "The table shows one week at four depots. Which depot most needs a closer look, and why?",
    code: {
      language: "plaintext",
      text: `Depot      Parcels   Late   Late last week
Pune         2,400     48               46
Chennai        300     27                6
Mumbai       5,100    102              110
Jaipur         900     18               20`,
    },
    when: "reading a table to decide which depot needs a closer look",
    ask: "Tell us about a figure that looked small and turned out to matter. How did you notice it?",
    explanation: "Chennai's late parcels rose from 6 to 27, and that is nine in every hundred. The other depots run at two in every hundred and hardly changed.",
  },
  [["Chennai, because its share of late parcels is the highest and rose sharply", "chose the depot whose share of late parcels was highest and had risen sharply", "Size, share and change were read together, which is how a small depot's trouble is seen in time."]],
  [
    ["Mumbai, because it has the largest number of late parcels", "chose the depot with the largest number of late parcels", "The biggest depot will always have the most, so the one in real trouble would be left alone."],
    ["Pune, because its late parcels went up since last week", "chose a depot whose figure had moved very slightly", "An ordinary change would be treated as news while a real problem grew elsewhere."],
    ["Jaipur, because its late parcels went down since last week and nobody has said why", "chose a depot that was improving slightly", "Attention would go to a good sign while the worst figure in the table went unread."],
  ]
);

export const TWO_LISTS_CASE = caseStudy(
  "shared-two-lists",
  "Two lists, one customer",
  "You are asked to join two customer lists into one before noon: 1,150 names from the old system and 940 from the new one. Many people appear in both, and some are spelled differently, such as \"S. Iyer\" and \"Subha Iyer\". The joined list will be used to post invoices.",
  [
    {
      skill: "Spreadsheets (Excel or Google Sheets)",
      topic: 0,
      prompt: "How do you decide which rows are the same customer?",
      when: "joining two customer lists in which names are spelled differently",
      ask: "How have you dealt with the same customer appearing twice in your records? What did you match on?",
      explanation: "A phone number or a tax number belongs to one customer and a name does not. Rows where only the name agrees need a person to look.",
      options: [
        ["strongest", "Match on phone or tax number, and list the rows where only the names agree for a check", "matched on phone or tax number and set the doubtful names aside for a check", "Invoices go to the right customers, and the unclear ones are seen by a person first."],
        ["acceptable", "Match on the email address, and leave every row without the same address as a separate customer", "matched on the email address and kept all other rows apart", "No two customers are joined by mistake, although many would still receive two invoices."],
        ["weak", "Remove every row whose name appears twice", "removed every row whose name appeared twice", "Different customers who share a name would disappear from the list and never be billed."],
        ["harmful", "Join similar names by eye, and mention it only if someone finds a mistake", "joined similar names by eye and planned to mention it only if a mistake was found", "Invoices would reach the wrong people, and nobody would know why."],
      ],
    },
    {
      skill: "Asking early",
      topic: 3,
      prompt: "At 11:30 am, 60 doubtful rows are left. What do you do?",
      when: "with doubtful rows still left shortly before a list is due",
      ask: "Tell us about a time you could not finish everything by the deadline. What did you hand over, and what did you say?",
      explanation: "Most of the list is ready and useful now. Handing it over with the doubtful rows kept apart lets the invoices start without risking the sixty.",
      options: [
        ["strongest", "Hand over the finished list on time with the 60 rows separate, and say when they will be done", "handed over the finished part on time, kept the doubtful rows apart and said when they would follow", "The work that depends on the list can start, and nobody is surprised by what is missing."],
        ["acceptable", "Ask now for one more hour to finish all of them", "asked for one more hour to finish all of it", "The warning came in time, though the part that was ready had to wait as well."],
        ["weak", "Keep working and hand it over whenever it is finished", "kept working and planned to hand it over whenever it was finished", "The deadline would pass without a word, and others would find out by waiting."],
        ["harmful", "Join the 60 quickly on your best guess to be done by noon", "guessed at the remaining rows to be done on time", "A visible delay would be exchanged for mistakes that nobody can see."],
      ],
    },
  ]
);

export const FIRST_REPORT_CASE = caseStudy(
  "shared-first-report",
  "Your first report comes back",
  "You worked for two days on your first weekly report. Your lead returns it with eleven comments. Some are about wrong figures, some about wording, and one says \"Not sure this chart helps\". The report goes to the depot managers tomorrow at 10 am.",
  [
    {
      skill: "Learning the job",
      topic: 3,
      prompt: "How do you go about it?",
      when: "with a first report returned full of comments a day before it is due",
      ask: "Tell us about work of yours that came back with many corrections. Where did you begin?",
      explanation: "Wrong figures do the most harm, so they come first. Finding out how they happened is what makes the second report better than the first.",
      options: [
        ["strongest", "Correct the figures first and find out how they went wrong, then the wording, then ask about the chart", "corrected the figures first, found out how they went wrong, then turned to the wording and the chart", "The serious faults go first, and the next report starts from what was learned."],
        ["acceptable", "Work through the eleven comments from top to bottom and send it back", "worked through the comments from top to bottom", "Everything gets done, although nobody asked which of the comments mattered most."],
        ["weak", "Write a reply to each comment to explain why you did it that way", "wrote a reply to each comment to explain the first version", "Time that could improve the report would go into defending it."],
        ["harmful", "Correct the wording and leave the figures, since there is little time", "corrected the wording and left the figures as they were", "Managers would receive figures that were already known to be wrong."],
      ],
    },
  ]
);
