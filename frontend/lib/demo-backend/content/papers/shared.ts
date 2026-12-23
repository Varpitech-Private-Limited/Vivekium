// Questions that suit more than one paper. Each is written once here and
// placed by the papers that use it.
import { caseStudy, concept } from "./types";

export const SAVE_FAILS = concept(
  {
    skill: "Working with an API",
    topic: 1,
    prompt: "Saving a form fails because the network drops. Which behaviour serves the user best?",
    explanation: "The person's work is the thing to protect. Keeping it, saying plainly that it was not saved and offering another try does that without risking a double save.",
  },
  [["Keep what was typed, say it was not saved, and offer to try again", "Protects the user's work and tells the truth"]],
  [
    ["Show that it was saved and send it again quietly later", "Claims something that has not happened"],
    ["Reload the page so the form starts from a clean state", "Throws the user's work away"],
    ["Log the error to the console for the team and leave the form as it is for the user", "Leaves the user believing it worked"],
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
      explanation: "She may know something you do not. Asking for the reason and setting out the trade lets the better argument win, and keeps the work moving.",
      options: [
        ["strongest", "Reply with your reasons and the library's cost, and ask what case she has in mind", "Engages with the point and stays open to being wrong"],
        ["acceptable", "Add the library as she asked and note in the change that the size of the page grows a little", "Keeps things moving and misses a useful conversation"],
        ["weak", "Wait for her to come out of her meetings before you do anything", "Loses the day without moving the question on"],
        ["harmful", "Ask a different reviewer to approve the change as it is", "Goes round a colleague's concern"],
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
      explanation: "The examples cover the easy cases and the harm sits in the others. You are answerable for the code, so you test what could go wrong and say how it was made.",
      options: [
        ["strongest", "Test it with real formats from all eleven countries and tell the reviewer how it was written", "Checks where the harm is and is open about it"],
        ["acceptable", "Read it line by line until you could explain every part of it yourself", "Takes ownership, and may still miss a format"],
        ["weak", "Ask the assistant whether the function handles every country", "Asks the author to mark its own work"],
        ["harmful", "Send it for review as it is, since the examples in the ticket pass", "Lets a known privacy risk through unspoken"],
      ],
    },
  ]
);

export const PIVOT_TABLE = concept(
  {
    skill: "Spreadsheets (Excel or Google Sheets)",
    topic: 1,
    prompt: "You need parcels by depot and by week from a sheet of 8,000 rows, and the rows change daily. What is the most suitable way?",
    explanation: "A pivot table groups by both at once and can be refreshed when the rows change. The others must be done again by hand every day.",
  },
  [["A pivot table with depot as rows and week as columns", "Picks the tool made for the question"]],
  [
    ["A filter for each depot, with the totals copied into a new sheet", "Works once and has to be repeated each day"],
    ["Sorting by depot and adding a subtotal under each group by hand", "Leaves totals that break when rows are added"],
    ["A line chart of all 8,000 rows with one colour for each depot", "Draws the data without answering the question"],
  ]
);

export const SWAPPED_DIGITS = concept(
  {
    skill: "Attention to detail",
    topic: 0,
    prompt: "The dispatch sheet shows 412 parcels and the driver's list shows 421. What is the first thing to suspect?",
    explanation: "Two figures with the same digits in a different order usually mean someone typed one of them wrongly. The difference divides by nine, which is the usual sign.",
  },
  [["Two digits were swapped when one of the figures was typed", "Notices the pattern in a difference"]],
  [
    ["Nine parcels were stolen between the warehouse and the van", "Jumps to blame before checking the record"],
    ["The van was too small and nine parcels were left behind", "Builds a story the figures do not support"],
    ["The two lists cover different days and cannot be compared", "Possible, but there is a simpler sign in the numbers"],
  ]
);

export const CHECK_A_REPORT = concept(
  {
    skill: "Attention to detail",
    topic: 1,
    prompt: "Which checks would catch a mistake in a weekly report before it is sent?",
    explanation: "A second route to the same total and a comparison with last week both find wrong figures. The other two change how the report looks.",
  },
  [
    ["Add up the depots and compare the result with the overall total", "Uses two routes to one figure"],
    ["Compare each figure with last week and look into large changes", "Knows what a normal week looks like"],
  ],
  [
    ["Change the font so the report is easier to read", "Improves the look and leaves the errors"],
    ["Send the report early so that there is time to correct it later", "Leaves the reader to find the mistake"],
  ]
);

export const SUBJECT_LINE = concept(
  {
    skill: "Written communication",
    topic: 0,
    prompt: "Which subject line helps a busy depot manager most?",
    explanation: "It says what is needed, about what and by when, so the manager can act before opening the message.",
  },
  [["Please confirm Thursday's stock count by 3 pm today", "Puts the request and the time first"]],
  [
    ["Important message regarding an operational matter this week", "Asks for attention without saying why"],
    ["Stock", "Leaves the reader to open the message to learn anything"],
    ["Following up on our earlier conversation", "Depends on the reader's memory"],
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
    explanation: "Chennai's late parcels rose from 6 to 27, and that is nine in every hundred. The other depots run at two in every hundred and hardly changed.",
  },
  [["Chennai, because its share of late parcels is the highest and rose sharply", "Compares shares and changes, not only totals"]],
  [
    ["Mumbai, because it has the largest number of late parcels", "Reads the biggest number without its size"],
    ["Pune, because its late parcels went up since last week", "Treats a very small change as news"],
    ["Jaipur, because its late parcels went down since last week and nobody has said why", "Looks into the depot that is improving slightly"],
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
      explanation: "A phone number or a tax number belongs to one customer and a name does not. Rows where only the name agrees need a person to look.",
      options: [
        ["strongest", "Match on phone or tax number, and list the rows where only the names agree for a check", "Trusts what identifies a customer and shows the doubtful ones"],
        ["acceptable", "Match on the email address, and leave every row without the same address as a separate customer", "Safe against wrong joins and leaves many doubles"],
        ["weak", "Remove every row whose name appears twice", "Would drop different people who share a name"],
        ["harmful", "Join similar names by eye, and mention it only if someone finds a mistake", "Sends invoices to the wrong people and hides why"],
      ],
    },
    {
      skill: "Asking early",
      topic: 3,
      prompt: "At 11:30 am, 60 doubtful rows are left. What do you do?",
      explanation: "Most of the list is ready and useful now. Handing it over with the doubtful rows kept apart lets the invoices start without risking the sixty.",
      options: [
        ["strongest", "Hand over the finished list on time with the 60 rows separate, and say when they will be done", "Delivers what is sure and is open about the rest"],
        ["acceptable", "Ask now for one more hour to finish all of them", "Warns in time and holds up the part that is ready"],
        ["weak", "Keep working and hand it over whenever it is finished", "Misses the time without a word"],
        ["harmful", "Join the 60 quickly on your best guess to be done by noon", "Trades a visible delay for invisible mistakes"],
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
      explanation: "Wrong figures do the most harm, so they come first. Finding out how they happened is what makes the second report better than the first.",
      options: [
        ["strongest", "Correct the figures first and find out how they went wrong, then the wording, then ask about the chart", "Puts the serious things first and learns from them"],
        ["acceptable", "Work through the eleven comments from top to bottom and send it back", "Gets it done without asking which matter most"],
        ["weak", "Write a reply to each comment to explain why you did it that way", "Defends the work where it could improve it"],
        ["harmful", "Correct the wording and leave the figures, since there is little time", "Sends managers numbers you know are wrong"],
      ],
    },
  ]
);
