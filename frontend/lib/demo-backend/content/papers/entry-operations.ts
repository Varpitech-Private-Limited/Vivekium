// Entry level, not IT: an operations trainee's paper. Fifteen conceptual and
// fifteen case questions about the daily work of the department: numbers that
// must agree, messages that must be clear, and knowing when to ask.
import { DEPOT_TABLE, FIRST_REPORT_CASE, PIVOT_TABLE, SUBJECT_LINE, SWAPPED_DIGITS, TWO_LISTS_CASE } from "./shared";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const SHEETS = "Spreadsheets (Excel or Google Sheets)";
const WRITING = "Written communication";
const DETAIL = "Attention to detail";
const STOCK = "Inventory or logistics exposure";

const LATE_AT_ONE_DEPOT = concept(
  {
    skill: "Basic SQL",
    topic: 1,
    prompt: "The table `parcels` has the columns `depot` and `status`. Which query lists only the late parcels of the depot in Pune?",
    when: "asked for the query that lists the late parcels of one depot",
    ask: "Have you ever looked something up in a database yourself? What did you want to know?",
    explanation: "`WHERE` chooses the rows, and `AND` asks for both conditions at once. With `OR`, every late parcel and every parcel in Pune would appear.",
  },
  [["`SELECT * FROM parcels WHERE depot = 'Pune' AND status = 'late'`", "asked for both conditions at once", "The list holds exactly the parcels that somebody has to look for."]],
  [
    ["`SELECT * FROM parcels WHERE depot = 'Pune' OR status = 'late'`", "accepted rows that meet only one of the conditions", "The few parcels that matter would be lost in a very long list."],
    ["`SELECT depot, status FROM parcels ORDER BY status`", "sorted all parcels and chose none", "Someone would still have to read through every depot by eye."],
    ["`SELECT COUNT(*) FROM parcels WHERE depot = 'Pune'`", "counted the parcels of the depot", "One number would come back, with no parcel to look for."],
  ]
);

export const ENTRY_OPERATIONS = buildPaper("entry-operations", "Operations, Entry Level", [
  "An operations trainee keeps the sheets and counts that others book vans and staff on, so small slips become real costs within hours.",
  "Goods, people and vehicles move all day, and the trainee is often the first to see that something is missing, unsafe or late.",
  "Customers and depots know the company through short messages and careful records, which this role writes every day.",
  "Nobody expects a beginner to know everything, but the team relies on tasks being ordered well and doubts being raised early.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: SHEETS,
      topic: 0,
      prompt: "Column B holds the depot and column C the parcels sent. Which formula gives the total parcels sent from Pune?",
      when: "asked for the formula that totals the parcels of a single depot",
      ask: "Which formula do you use most often, and what did it save you from doing by hand?",
      explanation: "`SUMIF` adds the values in one column where another column matches. `COUNTIF` only counts the rows.",
    },
    [["`=SUMIF(B:B, \"Pune\", C:C)`", "used the formula that adds only the rows of that depot", "A daily depot total takes seconds and does not depend on sorting the sheet."]],
    [
      ["`=COUNTIF(B:B, \"Pune\")`", "used a formula that counts rows and not parcels", "A depot sending many parcels in few rows would look almost idle."],
      ["`=SUM(C:C, \"Pune\")`", "gave a condition to a plain sum, which cannot take one", "The sheet would show an error or a wrong total just when it is needed."],
      ["`=IF(B:B = \"Pune\", SUM(C:C))`", "tested the depot and then added up every parcel", "One depot would be credited with the work of all the others."],
    ]
  ),
  concept(
    {
      skill: SHEETS,
      topic: 0,
      prompt: "You write `=C2*F1` to multiply each row by the rate in F1, then copy it down. From the second row on, the results are wrong. What do you change?",
      when: "asked why a copied formula goes wrong from the second row on",
      ask: "Tell us about a sheet that gave wrong results after copying. How did you find the reason?",
      explanation: "Copying down moves F1 to F2, F3 and so on. The dollar signs keep the reference on the rate.",
    },
    [["Write `=C2*$F$1` so the rate stays fixed when the formula is copied", "fixed the reference to the rate before copying the formula", "One change of the rate then updates every row correctly."]],
    [
      ["Type the rate into every row in place of F1", "typed the rate into every single row", "The next change of rate would have to be made by hand, and one row would be missed."],
      ["Format column F as a number and copy the formula again", "changed the number format and copied again", "The format was never at fault, so the wrong amounts would remain."],
      ["Copy the formula one row at a time instead of copying it down all at once", "copied the same formula one row at a time", "The same error would be produced again, only more slowly."],
    ]
  ),
  concept(
    {
      skill: SHEETS,
      topic: 0,
      prompt: "A lookup finds nothing for order `A1042`, although you can see it in the list. What are likely reasons?",
      when: "asked why a lookup misses an order that is plainly in the list",
      ask: "What do you check when two lists should match and do not?",
      explanation: "A space at the end or a number stored as text makes two cells look alike and compare as different. Colour and column width change nothing about the value.",
    },
    [
      ["One of the two cells has a space after the number", "thought of an unseen space beside the order number", "Hidden characters are a common cause, and finding them saves an hour of searching."],
      ["The lookup range stops above the row that holds the order", "checked whether the lookup range reaches the order's row", "A list that grew overnight is quickly covered again."],
    ],
    [
      ["The two cells have different background colours", "suspected the background colours of the cells", "Colour has no effect on a match, so the order would still be missing."],
      ["The column is too narrow to show the whole number", "suspected that the column was too narrow", "Widening it changes the view, and the order would stay unmatched."],
    ]
  ),
  PIVOT_TABLE,
  SWAPPED_DIGITS,
  LATE_AT_ONE_DEPOT,
  SUBJECT_LINE,
  concept(
    {
      skill: WRITING,
      topic: 0,
      prompt: "Which version tells a customer about a delay best?",
      when: "asked which message explains a late order to a customer best",
      ask: "Tell us about a message to an unhappy customer. What did you say first?",
      explanation: "It says what happened, what happens next and what the customer can do, without excuses and without a promise that may not hold.",
    },
    [["Your order is a day late because of flooding near Chennai. It will reach you on Friday. If Friday does not suit you, reply and we will change it.", "chose the one with a reason, a new date and an alternative", "The customer can plan the day and has no need to call."]],
    [
      ["We sincerely apologise for any inconvenience caused. Your order is delayed due to unforeseen circumstances. Please bear with us.", "chose a polite apology without a date", "Good manners would not tell the customer when to be at home."],
      ["Your order is late. This is the courier's fault and we have complained to them about it already. It should arrive at some point soon, so please be patient.", "chose the one that blames the courier", "The customer bought from this company and would see it dodge the matter."],
      ["Your order will certainly arrive tomorrow. Please ignore the tracking page, which is showing the wrong information at the moment.", "chose the one that promises tomorrow for certain", "A second broken promise would cost more trust than the delay itself."],
    ]
  ),
  concept(
    {
      skill: STOCK,
      topic: 1,
      prompt: "A warehouse always sends out the oldest stock of a product first. For which goods does this matter most?",
      when: "asked for which goods the oldest stock must leave first",
      ask: "How would you explain to a new colleague which box to take from the shelf first?",
      explanation: "Goods that expire lose their value with age, so the oldest must leave first. Steel shelves and cables do not change on the shelf.",
    },
    [["Packed food with an expiry date", "picked the packed food that expires", "Less food is thrown away and no customer receives a pack past its date."]],
    [
      ["Steel shelves in several sizes", "picked steel shelves that do not age", "Effort would go into turning stock that stays the same for years."],
      ["Phone cables of one type", "picked phone cables of an ordinary type", "Cables keep well, so the care would be missing where goods spoil."],
      ["Uniforms made to order for one customer", "picked uniforms made for one customer", "They can only go to that customer, whatever their age."],
    ]
  ),
  concept(
    {
      skill: STOCK,
      topic: 1,
      prompt: "A depot uses 40 rolls of tape a day. A new order takes 5 days to arrive, and the depot keeps 60 rolls as a reserve. At what level should it order again?",
      when: "asked at what stock level a depot should order tape again",
      ask: "Tell us about something that ran out at work or at home. How would you plan for it now?",
      explanation: "While waiting it uses 40 rolls for 5 days, which is 200, and the reserve of 60 must still be there. That makes 260.",
    },
    [["260 rolls", "covered the use during the wait and kept the reserve on top", "Packing goes on even when a delivery is a day late."]],
    [
      ["200 rolls", "covered the waiting time and forgot the reserve", "The first late delivery would stop the packing tables."],
      ["60 rolls", "waited until only the reserve was left", "The reserve lasts little more than a day, and the new tape takes most of a week."],
      ["100 rolls", "added a single day's use to the reserve", "The shelf would be empty for days before the lorry came."],
    ]
  ),
  concept(
    {
      skill: "Working safely",
      topic: 1,
      prompt: "You see a colleague carry a box past a wet patch on the warehouse floor. What do you do first?",
      when: "asked what comes first when a warehouse floor is wet",
      ask: "Describe a danger you noticed at work or elsewhere. What did you do in the first minute?",
      explanation: "The danger is there now, for everyone. Warning people and marking the spot comes before reporting or cleaning.",
    },
    [["Warn people and mark the spot, then have it cleaned", "warned people and marked the spot before having it cleaned", "Nobody else walks into it while the cleaning is arranged."]],
    [
      ["Fill in a report about the leak at the end of the shift", "wrote a report at the end of the shift", "A full shift of colleagues would pass the same wet floor."],
      ["Ask your supervisor in tomorrow's meeting who should clean it", "left the question of cleaning for the next day's meeting", "Somebody could be hurt long before the meeting begins."],
      ["Walk round it, since the colleague managed without trouble", "walked round it because nothing had happened yet", "The next person with a heavy box may not be so lucky."],
    ]
  ),
  concept(
    {
      skill: "Handling information",
      topic: 2,
      prompt: "A person calls and says she is a customer's sister. She asks for the delivery address on an order so that she can be there. What is right?",
      when: "asked for a customer's address by a caller claiming to be family",
      ask: "What would you do if a caller insisted on information you may not give?",
      explanation: "An address is personal information. A caller who cannot be checked does not receive it, and there is still a helpful way forward.",
    },
    [["Say you cannot share it, and offer to pass a message to the customer", "kept the address private and offered to pass on a message", "The customer decides who learns the address, and the caller is still helped."]],
    [
      ["Give the address, since she knows the customer's name", "gave the address because the caller knew the customer's name", "Anybody who has read a name on a parcel could obtain an address that way."],
      ["Give only the street and the city, and leave out the number of the house", "gave the street and city without the house number", "A caller with bad intentions would already have most of what was wanted."],
      ["End the call at once, without giving a reason", "ended the call without any explanation", "The address stays safe, but an honest relative would feel treated like a thief."],
    ]
  ),
  concept(
    {
      skill: "Planning the day",
      topic: 3,
      prompt: "It is 9 am. Which tasks should come before the rest?",
      when: "asked to choose what comes first on a busy morning",
      ask: "How did you decide what to do first on your last busy day?",
      explanation: "The van list has a fixed time and people waiting. The damaged goods stop a customer's order. The others can move without harm to anyone.",
    },
    [
      ["The loading list for a van that leaves at 10", "put the loading list for the next van near the top", "The van leaves on time with the right goods in it."],
      ["A message that part of today's order arrived damaged", "put the news of damaged goods near the top", "A replacement can still be found while the customer's order is open."],
    ],
    [
      ["Tidying last month's folder of delivery notes", "began by tidying last month's folder", "The folder can wait for weeks, and the van cannot wait an hour."],
      ["A template for a report that starts next month", "began with a template for next month's report", "Useful work would be done at the one hour when it helps nobody."],
    ]
  ),
  DEPOT_TABLE,
  concept(
    {
      skill: "Learning the job",
      topic: 3,
      prompt: "You are not sure how to record a parcel that was returned. Your supervisor is on the phone. Which is the best next step?",
      when: "asked how to handle a returned parcel while the supervisor is busy",
      ask: "Tell us about something you did not know how to do. How long did you try before you asked?",
      explanation: "Looking in the guide costs a minute, and a precise question after that respects the supervisor's time. A guess in the record can cost somebody else an hour.",
    },
    [["Check the written guide, then ask one clear question when she is free", "looked in the guide and saved one clear question for later", "Most answers are found alone, and the supervisor is disturbed only once."]],
    [
      ["Record it the way that seems most sensible to you, and move on to the next parcel", "recorded the parcel in whatever way seemed sensible", "A guess in the record would cost a colleague far more time than a question."],
      ["Leave it on the desk and hope that somebody else picks it up", "left the parcel on the desk for somebody else", "The customer's refund would wait on a parcel nobody is looking after."],
      ["Interrupt the call, since mistakes in the record are serious", "broke into the call to ask", "The care is right, but a customer's call would suffer for a small matter."],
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
        when: "with a tracker short of the gate's count just before vans are booked",
        ask: "Tell us how you found a difference between two lists. What did you compare?",
        explanation: "Comparing the two lists by parcel number shows exactly which thirteen are missing. It is quick, and it says where to look.",
        options: [
          ["strongest", "Compare the tracker with the gate's list by parcel number to find the missing ones", "matched both lists by parcel number to find the missing ones", "The missing parcels are named, not guessed at, while there is still time to act."],
          ["acceptable", "Ask the two people who typed today whether they left anything out", "asked the people who had typed that day", "A quick answer is possible, though a tired memory may leave some parcels out."],
          ["weak", "Count all the rows in the tracker again to be sure of 318", "counted the tracker rows once more", "The same total would come out and most of the time would be gone."],
          ["harmful", "Add 13 to the total so that both figures agree", "raised the tracker's total to equal the gate's", "Real parcels would stay untracked while the sheet looked perfect."],
        ],
      },
      {
        skill: "Asks for help early",
        topic: 3,
        prompt: "At 6:25 pm you have found nine of the thirteen. Meera is about to book. What do you tell her?",
        when: "with most of the gap explained and the booking about to be made",
        ask: "When did you have to give an answer before you were fully sure? How did you put it?",
        explanation: "She needs a usable figure now and an honest account of what is not settled. The gate's count is the safer one to book on, since a van too few leaves parcels behind.",
        options: [
          ["strongest", "\"Book for 331, the gate's count. Nine are explained and I am checking the last four.\"", "gave the safer figure to book on and said what was still open", "Enough vans are booked, and the open point is known to the person deciding."],
          ["acceptable", "\"The figures still differ. The gate says 331 and the tracker 327. I am still checking it.\"", "gave both figures and said the check was still going on", "It is truthful, but the lead must choose a figure with minutes to go."],
          ["weak", "Ask her to wait until you have found the last four", "asked for the booking to wait", "The van company's deadline would pass because of a few parcels."],
          ["harmful", "\"327.\" You mention the other four tomorrow, if anyone asks", "gave the lower figure and kept the open parcels quiet", "Parcels could be left behind without anybody having been warned."],
        ],
      },
      {
        skill: DETAIL,
        topic: 0,
        prompt: "All thirteen came from one page of delivery notes that was never typed in. What do you do about today's record?",
        when: "with a page of delivery notes found that had never been typed",
        ask: "How do you correct a record so that others can see what was changed?",
        explanation: "The record has to be right and it has to be possible to see that it changed. A note with the date does both.",
        options: [
          ["strongest", "Add the thirteen rows and note when and why they were added late", "added the rows with a note on when and why", "Anybody who checks the day later understands it without asking."],
          ["acceptable", "Add the thirteen rows so that the tracker is complete before anybody looks", "added the rows and left no remark", "The parcels can be traced again, but the late change will puzzle the next reader."],
          ["weak", "Write 331 at the bottom and leave the rows as they are", "corrected only the total at the bottom", "A customer asking about one of those parcels would get no answer."],
          ["harmful", "Leave it, since the vans are booked and the day is over", "left the record as it was because the day was over", "A whole page of parcels would travel without a trace."],
        ],
      },
      {
        skill: "Improving the work",
        topic: 3,
        prompt: "Meera asks how to stop this happening again. What do you suggest?",
        when: "with the lead asking how such a gap can be avoided in future",
        ask: "Describe a small change you made so that a mistake could not happen again.",
        explanation: "The page was lost between two people. A quick check of the count when a page is handed over finds a gap the same hour, whoever is typing.",
        options: [
          ["strongest", "Compare the tracker with the gate's count at noon and at 4 pm, and tick each typed page", "proposed comparing counts during the day and ticking off typed pages", "A lost page is noticed within hours, when it still lies on a desk."],
          ["acceptable", "Have one person type all the rows, so that it is clear who does it", "proposed that one person types everything", "Nothing is lost in a handover, but the work stops when that person is ill."],
          ["weak", "Ask everybody to be more careful with the pages", "proposed that everybody take more care", "Good intentions fade within a week, and pages would go missing again."],
          ["harmful", "Have the new colleague stop typing until he is trusted", "proposed keeping the new colleague away from the tracker", "A beginner would carry the blame for a step that nobody had checked."],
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
        when: "with a battery count that rose although nothing was delivered",
        ask: "Tell us about a count that would not come out right. What was behind it?",
        explanation: "A count that goes up without a delivery means batteries are moving in and out without a record. The charging table is the known place where they go.",
        options: [
          ["strongest", "Batteries go to the charging table and come back without being recorded", "thought first of batteries moving to and from the charging table", "A rising count points to unrecorded movement, and that is where the answer lies."],
          ["acceptable", "One of your own two counts was wrong, so you count again with a colleague", "counted again together with a colleague", "Doubting one's own count is fair, though a new count would not explain the movement."],
          ["weak", "The system lost some entries during an update", "suspected that the system had lost entries", "Days could go into that search while the batteries lie at the end of the hall."],
          ["harmful", "Someone is taking batteries home, and you name who you think it is", "accused a person of taking batteries home", "An innocent colleague would be harmed and the batteries would still be unexplained."],
        ],
      },
      {
        skill: DETAIL,
        topic: 0,
        prompt: "Five batteries are on the charging table, so you now have 96 in all. How do you record this?",
        when: "with all batteries found in two different places",
        ask: "What do you write down when you finish a count?",
        explanation: "The total is right and the places were not. Recording both places lets the next person find the same 96.",
        options: [
          ["strongest", "Record 91 on the shelf and 5 on the charging table, with the date and your name", "recorded both places with a date and a name", "The next person to count finds the same batteries at the first attempt."],
          ["acceptable", "Record 96 and write that some of them are being charged", "recorded the full total and mentioned charging", "The number is right, but a colleague would still have to search for the rest."],
          ["weak", "Change nothing, since the system already says 96", "left the system untouched because its total was right", "The same puzzle would return with the next count."],
          ["harmful", "Record 91 and remove 5 from the system as lost", "wrote off the ones on the charging table", "The company would buy replacements for goods it still owns."],
        ],
      },
      {
        skill: "Honest reporting",
        topic: 2,
        prompt: "On Thursday a colleague suggests changing the older counts to 96 \"so the auditors do not ask questions\". What do you do?",
        when: "with a colleague wanting older counts changed before an audit",
        ask: "Has somebody asked you to change a record? How did you answer?",
        explanation: "An audit relies on records that show what happened. A difference with an explanation is normal, and a changed record is a serious matter.",
        options: [
          ["strongest", "Leave the counts, add a note that explains them, and tell your lead about the suggestion", "kept the counts, explained them in a note and informed the lead", "The auditors find an honest record, and the lead is not taken by surprise."],
          ["acceptable", "Say no, and leave the counts as they are", "refused and left the counts alone", "The record stays true, while the lead does not know what was suggested."],
          ["weak", "Say that it is not your decision and let him do as he likes", "left the decision to the colleague", "A false record would be made with the full knowledge of two people."],
          ["harmful", "Change them, since the total was correct in the end", "changed the counts because the total had been right", "One altered figure would make the auditors doubt all the others."],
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
        when: "with a customer's boxes on a van to the wrong town",
        ask: "Tell us about a mistake of yours that others had to act on. What did you do first?",
        explanation: "There is still time to have the boxes there by noon tomorrow, if the van is reached now. The question of who misunderstood can wait.",
        options: [
          ["strongest", "Call the depot now to find the van and ask what could still reach the customer by noon", "called the depot at once to find a way to meet the deadline", "The boxes can still arrive in time because the first hour was not wasted."],
          ["acceptable", "Tell your lead what happened, show her the message and ask how to get the 20 boxes back", "informed the lead and asked for help with the return", "Experience is brought in early, although the van drives further in the meantime."],
          ["weak", "Write to the depot to explain what your message meant", "explained to the depot what the message had meant", "The depot would learn some grammar while the boxes moved further away."],
          ["harmful", "Wait to see whether the customer notices", "waited for the customer to notice", "By the time a complaint came, no van could repair it."],
        ],
      },
      {
        skill: WRITING,
        topic: 0,
        prompt: "A return van can bring the boxes back tonight. Which message do you send to the depot?",
        when: "with a return van available that same night",
        ask: "What do you always include when you ask another team to do something?",
        explanation: "It names the goods, the van, the time and what to confirm. Nobody has to guess what is meant.",
        options: [
          ["strongest", "\"Rao Traders, 20 boxes, order 5518: load on van 7 tonight at 8 pm. Please reply once loaded.\"", "named the goods, the order, the van and the time, and asked for confirmation", "The depot can act without a question, and silence is noticed in time."],
          ["acceptable", "\"Please put the 20 Rao Traders boxes on tonight's return van. They are needed tomorrow.\"", "asked for the boxes to be put on the evening van", "The request is clear, but nobody would know if it had been missed."],
          ["weak", "\"As I said yesterday, the boxes should not have gone. Please correct this as soon as possible.\"", "reminded the depot that it had made a mistake", "The depot would read a complaint and find no instruction in it."],
          ["harmful", "\"Send them back.\"", "sent three words without goods or van", "Another vague message would invite another wrong delivery."],
        ],
      },
      {
        skill: WRITING,
        topic: 2,
        prompt: "The boxes should arrive by 11 am tomorrow. What do you tell the customer today?",
        when: "with the boxes expected back shortly before the customer needs them",
        ask: "How do you tell a customer about a risk without causing alarm?",
        explanation: "The customer can plan with an honest time and a way to reach you. Promising certainty, or keeping silent, takes that away.",
        options: [
          ["strongest", "They were sent the wrong way by our mistake, are due by 11 am, and you will confirm at 9", "admitted the mistake, gave the time and promised a morning update", "The customer can prepare for either case and knows when news will come."],
          ["acceptable", "Their boxes are due tomorrow at 11 am", "gave the expected time and nothing more", "The time is useful, but a new delay would hit the customer unprepared."],
          ["weak", "There may be a delay and you will be in touch in due course", "spoke of a possible delay without any time", "The customer would worry all evening and be unable to plan."],
          ["harmful", "Everything is on schedule", "said that all was going to plan", "If the van were late, the customer would know the company had not been honest."],
        ],
      },
    ]
  ),
  tagged(TWO_LISTS_CASE, SHEETS, "Reliability"),
  caseStudy(
    "entry-operations-shift",
    "Two requests at once",
    "At 2 pm the warehouse lead asks you to help unload a truck, which takes about an hour. At 2:05 pm your own lead asks for the late parcel figures by 3 pm for a call with a customer. The figures take 40 minutes. Neither knows about the other's request.",
    [
      {
        skill: "Planning the day",
        topic: 3,
        prompt: "What do you do?",
        when: "with two people asking for help in the same hour",
        ask: "Two people needed you at once. How did you decide, and what did you tell them?",
        explanation: "Both people can plan if they know. The call at 3 pm cannot move, and the truck can start with others or wait a little.",
        options: [
          ["strongest", "Tell both, do the figures first for the 3 pm call, and join the truck at 2:45", "told both, finished the figures for the fixed call and joined the truck after", "The call goes ahead with figures, and the warehouse can plan its hour."],
          ["acceptable", "Tell your own lead about the truck and ask her which of the two should come first today", "asked the lead which of the two should come first", "The lead can settle it, though a sensible order could have been proposed as well."],
          ["weak", "Help with the truck, since that request came first", "helped with the truck because that request came earlier", "The lead would sit in a customer call without a single figure."],
          ["harmful", "Say yes to both and see how far you get", "agreed to both without mentioning the clash", "One of the two would find out too late that no help was coming."],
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
        when: "with an experienced colleague ticking returns as checked without opening them",
        ask: "Have you been shown a shortcut you did not feel right about? What did you do?",
        explanation: "Eight wrong parcels a day would go back on the shelf marked as good. Doing the check, and raising the time it takes, deals with the reason the shortcut exists.",
        options: [
          ["strongest", "Open and check each one, and ask your lead whether the check could be made faster", "checked every return and asked whether it could be done faster", "Faulty goods stay off the shelf, and the reason for the shortcut gets attention."],
          ["acceptable", "Open and check each one yourself, and say nothing to him or to your lead about his way", "checked every return received and kept quiet about the shortcut", "Part of the returns are safe, while the others still go back unopened."],
          ["weak", "Open every fifth box, as a fair middle way", "opened only some of the boxes as a compromise", "Most ticks on the sheet would still stand for a check nobody made."],
          ["harmful", "Do as he does, since he has much more experience", "followed the colleague's way because of the experience behind it", "Broken goods would be sold again under a trainee's own tick."],
        ],
      },
    ]
  ),
  FIRST_REPORT_CASE,
]);
