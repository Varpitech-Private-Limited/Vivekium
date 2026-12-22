// Entry level, not IT: an operations trainee's paper. Fifteen conceptual and
// fifteen case questions about the daily work of the department: numbers that
// must agree, messages that must be clear, and knowing when to ask.
import { buildPaper, caseStudy, concept } from "./types";

const SHEETS = "Spreadsheets (Excel or Google Sheets)";
const WRITING = "Written communication";
const DETAIL = "Attention to detail";
const STOCK = "Inventory or logistics exposure";

export const ENTRY_OPERATIONS = buildPaper("entry-operations", "Operations, Entry Level", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: SHEETS,
      topic: 0,
      prompt: "Column B holds the depot and column C the parcels sent. Which formula gives the total parcels sent from Pune?",
      explanation: "`SUMIF` adds the values in one column where another column matches. `COUNTIF` only counts the rows.",
    },
    [["`=SUMIF(B:B, \"Pune\", C:C)`", "Can total one group without sorting or copying"]],
    [
      ["`=COUNTIF(B:B, \"Pune\")`", "Counts the rows instead of adding the parcels"],
      ["`=SUM(C:C, \"Pune\")`", "Expects a sum to accept a condition"],
      ["`=IF(B:B = \"Pune\", SUM(C:C))`", "Tests one cell and then totals everything"],
    ]
  ),
  concept(
    {
      skill: SHEETS,
      topic: 0,
      prompt: "You write `=C2*F1` to multiply each row by the rate in F1, then copy it down. From the second row on, the results are wrong. What do you change?",
      explanation: "Copying down moves F1 to F2, F3 and so on. The dollar signs keep the reference on the rate.",
    },
    [["Write `=C2*$F$1` so the rate stays fixed when the formula is copied", "Understands fixed and moving references"]],
    [
      ["Type the rate into every row in place of F1", "Makes the next change of rate a job for every row"],
      ["Format column F as a number and copy the formula again", "Looks at the format when the reference is at fault"],
      ["Copy the formula one row at a time instead of copying it down all at once", "Repeats the same mistake more slowly"],
    ]
  ),
  concept(
    {
      skill: SHEETS,
      topic: 0,
      prompt: "A lookup finds nothing for order `A1042`, although you can see it in the list. What are likely reasons?",
      explanation: "A space at the end or a number stored as text makes two cells look alike and compare as different. Colour and column width change nothing about the value.",
    },
    [
      ["One of the two cells has a space after the number", "Knows that what looks the same can differ"],
      ["The lookup range stops above the row that holds the order", "Checks the range before blaming the data"],
    ],
    [
      ["The two cells have different background colours", "Thinks the look of a cell affects its value"],
      ["The column is too narrow to show the whole number", "Mixes up what is shown with what is stored"],
    ]
  ),
  concept(
    {
      skill: SHEETS,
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
  ),
  concept(
    {
      skill: DETAIL,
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
  ),
  concept(
    {
      skill: DETAIL,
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
  ),
  concept(
    {
      skill: WRITING,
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
  ),
  concept(
    {
      skill: WRITING,
      topic: 0,
      prompt: "Which version tells a customer about a delay best?",
      explanation: "It says what happened, what happens next and what the customer can do, without excuses and without a promise that may not hold.",
    },
    [["Your order is a day late because of flooding near Chennai. It will reach you on Friday. If Friday does not suit you, reply and we will change it.", "Gives the reason, the new date and a choice"]],
    [
      ["We sincerely apologise for any inconvenience caused. Your order is delayed due to unforeseen circumstances. Please bear with us.", "Sounds polite and says nothing the customer can use"],
      ["Your order is late. This is the courier's fault and we have complained to them about it already. It should arrive at some point soon, so please be patient.", "Moves the blame and leaves the date open"],
      ["Your order will certainly arrive tomorrow. Please ignore the tracking page, which is showing the wrong information at the moment.", "Promises what is not known"],
    ]
  ),
  concept(
    {
      skill: STOCK,
      topic: 1,
      prompt: "A warehouse always sends out the oldest stock of a product first. For which goods does this matter most?",
      explanation: "Goods that expire lose their value with age, so the oldest must leave first. Steel shelves and cables do not change on the shelf.",
    },
    [["Packed food with an expiry date", "Links the rule to the reason for it"]],
    [
      ["Steel shelves in several sizes", "Applies the rule where age changes nothing"],
      ["Phone cables of one type", "Applies the rule where it matters little"],
      ["Uniforms made to order for one customer", "Overlooks that this stock has only one destination"],
    ]
  ),
  concept(
    {
      skill: STOCK,
      topic: 1,
      prompt: "A depot uses 40 rolls of tape a day. A new order takes 5 days to arrive, and the depot keeps 60 rolls as a reserve. At what level should it order again?",
      explanation: "While waiting it uses 40 rolls for 5 days, which is 200, and the reserve of 60 must still be there. That makes 260.",
    },
    [["260 rolls", "Counts what is used while waiting and keeps the reserve"]],
    [
      ["200 rolls", "Forgets the reserve, so any delay empties the shelf"],
      ["60 rolls", "Waits until only the reserve is left"],
      ["100 rolls", "Adds one day's use to the reserve and forgets the other four"],
    ]
  ),
  concept(
    {
      skill: "Working safely",
      topic: 1,
      prompt: "You see a colleague carry a box past a wet patch on the warehouse floor. What do you do first?",
      explanation: "The danger is there now, for everyone. Warning people and marking the spot comes before reporting or cleaning.",
    },
    [["Warn people and mark the spot, then have it cleaned", "Deals with the danger before the paperwork"]],
    [
      ["Fill in a report about the leak at the end of the shift", "Leaves the danger in place for hours"],
      ["Ask your supervisor in tomorrow's meeting who should clean it", "Turns a danger into an item for a meeting"],
      ["Walk round it, since the colleague managed without trouble", "Treats luck as proof that it is safe"],
    ]
  ),
  concept(
    {
      skill: "Handling information",
      topic: 2,
      prompt: "A person calls and says she is a customer's sister. She asks for the delivery address on an order so that she can be there. What is right?",
      explanation: "An address is personal information. A caller who cannot be checked does not receive it, and there is still a helpful way forward.",
    },
    [["Say you cannot share it, and offer to pass a message to the customer", "Protects the customer and stays helpful"]],
    [
      ["Give the address, since she knows the customer's name", "Accepts a name as proof"],
      ["Give only the street and the city, and leave out the number of the house", "Shares part of what should not be shared"],
      ["End the call at once, without giving a reason", "Is safe and needlessly unkind"],
    ]
  ),
  concept(
    {
      skill: "Planning the day",
      topic: 3,
      prompt: "It is 9 am. Which tasks should come before the rest?",
      explanation: "The van list has a fixed time and people waiting. The damaged goods stop a customer's order. The others can move without harm to anyone.",
    },
    [
      ["The loading list for a van that leaves at 10", "Puts fixed times first"],
      ["A message that part of today's order arrived damaged", "Sees that somebody is waiting for a decision"],
    ],
    [
      ["Tidying last month's folder of delivery notes", "Picks what is easy over what is due"],
      ["A template for a report that starts next month", "Works ahead while today waits"],
    ]
  ),
  concept(
    {
      skill: DETAIL,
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
  ),
  concept(
    {
      skill: "Learning the job",
      topic: 3,
      prompt: "You are not sure how to record a parcel that was returned. Your supervisor is on the phone. Which is the best next step?",
      explanation: "Looking in the guide costs a minute, and a precise question after that respects the supervisor's time. A guess in the record can cost somebody else an hour.",
    },
    [["Check the written guide, then ask one clear question when she is free", "Tries first and asks before guessing"]],
    [
      ["Record it the way that seems most sensible to you, and move on to the next parcel", "Puts a guess into a record others rely on"],
      ["Leave it on the desk and hope that somebody else picks it up", "Lets the parcel drop out of sight"],
      ["Interrupt the call, since mistakes in the record are serious", "Has the right worry and the wrong moment"],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "entry-operations-tracker",
    "The dispatch tracker does not agree",
    "You keep the dispatch tracker, a sheet with one row for each parcel. Every evening you send the total to your team lead, Meera, who uses it to book vans for the next day.\n\nTonight the tracker shows 318 parcels. The scanner at the gate counted 331. It is 6:10 pm, Meera books the vans at 6:30 pm, and one van holds about 60 parcels. Two people typed rows into the tracker today, and one of them started this week.",
    [
      {
        skill: DETAIL,
        topic: 1,
        prompt: "You have twenty minutes. What do you do first?",
        explanation: "Comparing the two lists by parcel number shows exactly which thirteen are missing. It is quick, and it says where to look.",
        options: [
          ["strongest", "Compare the tracker with the gate's list by parcel number to find the missing ones", "Goes straight to the difference itself"],
          ["acceptable", "Ask the two people who typed today whether they left anything out", "May find it quickly, but rests on memory"],
          ["weak", "Count all the rows in the tracker again to be sure of 318", "Repeats a figure that was not in doubt"],
          ["harmful", "Add 13 to the total so that both figures agree", "Makes the difference invisible"],
        ],
      },
      {
        skill: "Asking early",
        topic: 3,
        prompt: "At 6:25 pm you have found nine of the thirteen. Meera is about to book. What do you tell her?",
        explanation: "She needs a usable figure now and an honest account of what is not settled. The gate's count is the safer one to book on, since a van too few leaves parcels behind.",
        options: [
          ["strongest", "\"Book for 331, the gate's count. Nine are explained and I am checking the last four.\"", "Gives a decision, the reason and what is open"],
          ["acceptable", "\"The figures still differ. The gate says 331 and the tracker 327. I am still checking it.\"", "Honest, and leaves her to work out what to do"],
          ["weak", "Ask her to wait until you have found the last four", "Puts your task before her deadline"],
          ["harmful", "\"327.\" You mention the other four tomorrow, if anyone asks", "Hides an open question from the person deciding"],
        ],
      },
      {
        skill: DETAIL,
        topic: 0,
        prompt: "All thirteen came from one page of delivery notes that was never typed in. What do you do about today's record?",
        explanation: "The record has to be right and it has to be possible to see that it changed. A note with the date does both.",
        options: [
          ["strongest", "Add the thirteen rows and note when and why they were added late", "Corrects the record and leaves a trail"],
          ["acceptable", "Add the thirteen rows so that the tracker is complete before anybody looks", "Corrects it, though nobody can see what happened"],
          ["weak", "Write 331 at the bottom and leave the rows as they are", "The total is right and the parcels are still missing"],
          ["harmful", "Leave it, since the vans are booked and the day is over", "Lets thirteen customers' parcels go untracked"],
        ],
      },
      {
        skill: "Improving the work",
        topic: 3,
        prompt: "Meera asks how to stop this happening again. What do you suggest?",
        explanation: "The page was lost between two people. A quick check of the count when a page is handed over finds a gap the same hour, whoever is typing.",
        options: [
          ["strongest", "Compare the tracker with the gate's count at noon and at 4 pm, and tick each typed page", "Finds a gap while there is time to close it"],
          ["acceptable", "Have one person type all the rows, so that it is clear who does it", "Removes the handover and leaves one person to depend on"],
          ["weak", "Ask everybody to be more careful with the pages", "Asks for care without changing anything"],
          ["harmful", "Have the new colleague stop typing until he is trusted", "Blames a person for a gap in the process"],
        ],
      },
    ]
  ),
  caseStudy(
    "entry-operations-count",
    "A stock count that keeps changing",
    "A shelf holds one type of scanner battery. The system says 96. You count 88 on Monday and 91 on Tuesday. Nobody recorded a delivery or a withdrawal between the two counts.\n\nThe batteries are small, and some have been left on a charging table at the other end of the hall. The yearly audit starts on Friday.",
    [
      {
        skill: STOCK,
        topic: 1,
        prompt: "Which explanation do you check first?",
        explanation: "A count that goes up without a delivery means batteries are moving in and out without a record. The charging table is the known place where they go.",
        options: [
          ["strongest", "Batteries go to the charging table and come back without being recorded", "Reads what a rising count is saying"],
          ["acceptable", "One of your own two counts was wrong, so you count again with a colleague", "Checks your own work, and may miss the movement"],
          ["weak", "The system lost some entries during an update", "Suspects the thing that is hardest to check"],
          ["harmful", "Someone is taking batteries home, and you name who you think it is", "Accuses a person without any evidence"],
        ],
      },
      {
        skill: DETAIL,
        topic: 0,
        prompt: "Five batteries are on the charging table, so you now have 96 in all. How do you record this?",
        explanation: "The total is right and the places were not. Recording both places lets the next person find the same 96.",
        options: [
          ["strongest", "Record 91 on the shelf and 5 on the charging table, with the date and your name", "Records what is true, where it is and who counted"],
          ["acceptable", "Record 96 and write that some of them are being charged", "Right in total and vague about the rest"],
          ["weak", "Change nothing, since the system already says 96", "Lets the same confusion return next week"],
          ["harmful", "Record 91 and remove 5 from the system as lost", "Writes off goods you have just found"],
        ],
      },
      {
        skill: "Honest reporting",
        topic: 2,
        prompt: "On Thursday a colleague suggests changing the older counts to 96 \"so the auditors do not ask questions\". What do you do?",
        explanation: "An audit relies on records that show what happened. A difference with an explanation is normal, and a changed record is a serious matter.",
        options: [
          ["strongest", "Leave the counts, add a note that explains them, and tell your lead about the suggestion", "Keeps the record honest and does not carry it alone"],
          ["acceptable", "Say no, and leave the counts as they are", "Holds the line and leaves the lead unaware"],
          ["weak", "Say that it is not your decision and let him do as he likes", "Steps aside from something you know is wrong"],
          ["harmful", "Change them, since the total was correct in the end", "Alters a record to avoid a question"],
        ],
      },
    ]
  ),
  caseStudy(
    "entry-operations-message",
    "A message that caused a wrong delivery",
    "Yesterday you wrote to a depot: \"Please send the 20 boxes for Rao Traders with the others, not today but the next one.\" The depot put them on this morning's van to a different town. The customer needs them tomorrow by noon, and they are now 160 km away.",
    [
      {
        skill: "Putting things right",
        topic: 2,
        prompt: "What do you do first?",
        explanation: "There is still time to have the boxes there by noon tomorrow, if the van is reached now. The question of who misunderstood can wait.",
        options: [
          ["strongest", "Call the depot now to find the van and ask what could still reach the customer by noon", "Uses the time that is left"],
          ["acceptable", "Tell your lead what happened, show her the message and ask how to get the 20 boxes back", "Brings in help, with a small delay"],
          ["weak", "Write to the depot to explain what your message meant", "Argues about words while the van drives on"],
          ["harmful", "Wait to see whether the customer notices", "Lets a problem grow that you know about"],
        ],
      },
      {
        skill: WRITING,
        topic: 0,
        prompt: "A return van can bring the boxes back tonight. Which message do you send to the depot?",
        explanation: "It names the goods, the van, the time and what to confirm. Nobody has to guess what is meant.",
        options: [
          ["strongest", "\"Rao Traders, 20 boxes, order 5518: load on van 7 tonight at 8 pm. Please reply once loaded.\"", "Says what, which, when and what to confirm"],
          ["acceptable", "\"Please put the 20 Rao Traders boxes on tonight's return van. They are needed tomorrow.\"", "Clear enough, with no order number and no check"],
          ["weak", "\"As I said yesterday, the boxes should not have gone. Please correct this as soon as possible.\"", "Gives blame in place of instructions"],
          ["harmful", "\"Send them back.\"", "Repeats the kind of message that caused the problem"],
        ],
      },
      {
        skill: WRITING,
        topic: 2,
        prompt: "The boxes should arrive by 11 am tomorrow. What do you tell the customer today?",
        explanation: "The customer can plan with an honest time and a way to reach you. Promising certainty, or keeping silent, takes that away.",
        options: [
          ["strongest", "They were sent the wrong way by our mistake, are due by 11 am, and you will confirm at 9", "Is honest, gives a time and keeps in touch"],
          ["acceptable", "Their boxes are due tomorrow at 11 am", "Useful and leaves out that there is a risk"],
          ["weak", "There may be a delay and you will be in touch in due course", "Worries the customer without helping"],
          ["harmful", "Everything is on schedule", "Says something you know is not so"],
        ],
      },
    ]
  ),
  caseStudy(
    "entry-operations-lists",
    "Two lists, one customer",
    "You are asked to join two customer lists into one before noon: 1,150 names from the old system and 940 from the new one. Many people appear in both, and some are spelled differently, such as \"S. Iyer\" and \"Subha Iyer\". The joined list will be used to post invoices.",
    [
      {
        skill: SHEETS,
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
  ),
  caseStudy(
    "entry-operations-shift",
    "Two requests at once",
    "At 2 pm the warehouse lead asks you to help unload a truck, which takes about an hour. At 2:05 pm your own lead asks for the late parcel figures by 3 pm for a call with a customer. The figures take 40 minutes. Neither knows about the other's request.",
    [
      {
        skill: "Planning the day",
        topic: 3,
        prompt: "What do you do?",
        explanation: "Both people can plan if they know. The call at 3 pm cannot move, and the truck can start with others or wait a little.",
        options: [
          ["strongest", "Tell both, do the figures first for the 3 pm call, and join the truck at 2:45", "Puts the fixed time first and lets everyone plan"],
          ["acceptable", "Tell your own lead about the truck and ask her which of the two should come first today", "Brings the clash into the open and lets her choose"],
          ["weak", "Help with the truck, since that request came first", "Uses the order of asking and not the need"],
          ["harmful", "Say yes to both and see how far you get", "Two people rely on a promise you cannot keep"],
        ],
      },
    ]
  ),
  caseStudy(
    "entry-operations-shortcut",
    "The quick way",
    "Every returned parcel must be opened and checked against its note, which takes four minutes. An experienced colleague shows you how he does it: he ticks \"checked\" without opening the box when it looks undamaged. \"Nine out of ten are fine,\" he says. The two of you handle about 80 returns a day.",
    [
      {
        skill: DETAIL,
        topic: 2,
        prompt: "What do you do?",
        explanation: "Eight wrong parcels a day would go back on the shelf marked as good. Doing the check, and raising the time it takes, deals with the reason the shortcut exists.",
        options: [
          ["strongest", "Open and check each one, and ask your lead whether the check could be made faster", "Keeps the standard and works on the real difficulty"],
          ["acceptable", "Open and check each one yourself, and say nothing to him or to your lead about his way", "Does your own part right and leaves the gap"],
          ["weak", "Open every fifth box, as a fair middle way", "Ticks four boxes as checked that were not"],
          ["harmful", "Do as he does, since he has much more experience", "Signs for something that was not done"],
        ],
      },
    ]
  ),
  caseStudy(
    "entry-operations-feedback",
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
  ),
]);
