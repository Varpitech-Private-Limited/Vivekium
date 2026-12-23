// Entry and Junior, a data analyst's questions: SQL, dashboards, and saying
// what a number does and does not show, with two small programs over records.
import { CHECK_A_REPORT, DEPOT_TABLE, FIRST_REPORT_CASE, PIVOT_TABLE, SUBJECT_LINE, TWO_LISTS_CASE } from "./shared";
import { buildPaper, caseStudy, coding, concept } from "./types";

const SQL = "SQL";
const DASH = "Dashboards";
const WRITING = "Clear writing";
const SENSE = "Reading numbers";

const AVERAGE_IN_PYTHON = concept(
  {
    skill: "Python",
    prompt: "The list holds the hours each parcel took, with `None` for parcels that have not arrived. What happens when this runs?",
    code: { language: "python", text: `hours = [30, 26, None, 40]
average = sum(hours) / len(hours)
print(average)` },
    when: "reading a short piece of Python that averages delivery times with a gap in them",
    ask: "How do you deal with missing values before you work out an average?",
    explanation: "`sum` cannot add `None` to a number, so Python stops with a TypeError. Leaving out parcels that have not arrived, in the sum and in the count, gives a true average.",
  },
  [["It stops with an error, because `None` cannot be added", "saw that the missing value stops the program", "Gaps are dealt with before the sum, so the average covers only parcels that have arrived."]],
  [
    ["It prints 24.0, because `None` counts as zero", "expected a missing value to count as zero", "Parcels still on the road would make deliveries look faster than they are."],
    ["It prints 32.0, because `None` is left out of the sum and the count", "expected Python to leave the gap out by itself", "The gap would be trusted to a tool that does not look after it."],
    ["It prints `None`, because one of the values is missing", "expected an empty result", "Time would be spent looking for an empty result that never appears."],
  ]
);

export const JUNIOR_DATA = buildPaper("junior-data", "Data Analyst, Junior", [
  "A junior analyst is asked for figures that others act on the same morning, so knowing exactly what a query counts comes before speed.",
  "Most of the work is finding out why a number looks odd, and a wrong guess at that stage travels into every report built on it.",
  "Planners, sales and investors decide on these figures without seeing the data, which makes a fair picture as important as a correct one.",
  "A figure is useful only once somebody understands it and uses it, so definitions, checks and plain messages are part of the job.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: SQL,
      prompt: "In the table `parcels`, the column `delivered_at` is empty until a parcel arrives. What does `SELECT COUNT(delivered_at) FROM parcels` return?",
      when: "asked what a count of a partly empty delivery column returns",
      ask: "Tell us about a time when empty values changed a result you were working on. How did you notice?",
      explanation: "`COUNT` of a column leaves out the rows where that column is empty. `COUNT(*)` would count every row.",
    },
    [["The number of parcels that have arrived", "answered that it counts only the parcels that have arrived", "Reports on open and finished deliveries come out right when empty values are understood."]],
    [
      ["The number of all parcels in the table, whether or not they have arrived", "answered that it counts every parcel in the table", "Parcels still on the road would be reported as delivered."],
      ["The number of different delivery times", "answered that it counts the different delivery times", "Two parcels delivered in the same minute would be reported as one."],
      ["An error, because a column with empty values cannot be counted", "expected the database to refuse a column with gaps", "Time would go into repairing data that was never broken."],
    ]
  ),
  concept(
    {
      skill: SQL,
      prompt: "You want the depots that had more than 500 late parcels in a month. The query groups by depot. Where does the limit of 500 go?",
      when: "asked where a limit on monthly totals belongs in a grouped query",
      ask: "Walk us through a query in which you grouped rows and then kept only some of the groups.",
      explanation: "`WHERE` picks rows before they are grouped, when no total exists yet. `HAVING` picks groups after they are counted.",
    },
    [["In `HAVING COUNT(*) > 500`, after the grouping", "placed the limit after the grouping, on the counted totals", "The list then holds exactly the depots that need attention."]],
    [
      ["In `WHERE COUNT(*) > 500`, before the grouping", "placed the limit before any total had been worked out", "The query would fail, and the list of depots would not be ready."],
      ["In `ORDER BY COUNT(*) > 500`, at the end", "put the limit into the sorting at the end", "Every depot would stay in the list, including those with hardly any late parcels."],
      ["In `LIMIT 500`, so that no depot can go above that number of rows", "limited the number of rows that are shown", "The size of the output would change and the choice of depots would not."],
    ]
  ),
  concept(
    {
      skill: SQL,
      prompt: "You join `orders` to `parcels` and add up `orders.value`. The total is almost twice what Finance reports. What is the most likely reason?",
      when: "asked why a joined total comes out at almost twice the figure from Finance",
      ask: "Describe a total of yours that did not match somebody else's. What turned out to be the reason?",
      explanation: "The join gives one row for each parcel. An order with three parcels appears three times, and its value is added three times.",
    },
    [["Orders with several parcels are counted once for each parcel", "saw that an order with several parcels had its value added several times", "Spotting repeated rows early keeps an inflated figure away from Finance."]],
    [
      ["Finance leaves out the tax, and your total includes it", "blamed the tax for a total nearly twice as large", "Tax is far too small to explain it, so the real fault would stay in the report."],
      ["The join drops the orders that have no parcels yet", "pointed to orders without parcels being dropped", "That would lower the total, and here it is too high."],
      ["The value column is stored as text, so the database adds the digits one after the other", "suspected that the values were stored as text", "The search would begin in the storage while the join went on repeating rows."],
    ]
  ),
  concept(
    {
      skill: SQL,
      prompt: "You run the same query for \"last month's deliveries\" on Monday and again on Thursday. Thursday's number is higher. Which reasons are likely?",
      when: "asked why one query gave a higher answer three days later",
      ask: "When has a figure of yours changed after you had already reported it? How did you explain it?",
      explanation: "Records that arrive late and a period that moves with today's date both change the answer. Sorting and other people's queries do not.",
    },
    [
      ["Some drivers' updates for last month arrived after Monday", "considered that some drivers' updates had come in late", "Knowing that records trickle in helps to choose the right day for a final figure."],
      ["The query counts back 30 days from today instead of using the calendar month", "checked whether the period itself had moved with the date", "A period that slides every day is found before two reports contradict each other."],
    ],
    [
      ["A colleague ran another query at the same time", "blamed a colleague's query that ran at the same moment", "Reading data does not change it, so the search would lead nowhere."],
      ["The result was sorted in a different order", "blamed the order in which the rows were sorted", "Sorting moves rows about and leaves the total as it was."],
    ]
  ),
  concept(
    {
      skill: SENSE,
      prompt: "The table shows the average delivery time for each depot. A colleague adds the three averages, divides by three and reports 30 hours for the company. What is wrong?",
      code: {
        language: "plaintext",
        text: `Depot      Parcels   Average hours
Mumbai       9,000              20
Pune           900              30
Jaipur         100              40`,
      },
      when: "asked to judge an average made from three depots of very different size",
      ask: "Tell us about an average that misled somebody. What did you show instead?",
      explanation: "Nine out of ten parcels go through Mumbai at 20 hours. Weighted by parcels, the average is about 21 hours, and not 30.",
    },
    [["Each depot counts the same, although Mumbai handles most parcels", "noticed that the busiest depot should carry far more weight", "The company figure then describes the typical parcel and not the typical building."]],
    [
      ["Jaipur should be left out, since it only handles a hundred of the parcels", "wanted to leave the smallest depot out altogether", "Its customers would vanish from the figure, and the weighting would still be wrong."],
      ["The middle value should be used, which is 30 as well", "replaced the average with the middle value", "Another method would give the same misleading answer with more confidence."],
      ["Nothing. An average of averages is the correct way to combine depots", "accepted an average of averages as correct", "Leadership would hear that deliveries are much slower than they are."],
    ]
  ),
  concept(
    {
      skill: DASH,
      prompt: "You want to show how the share of late parcels moved at four depots over 52 weeks. Which chart suits it best?",
      when: "asked to pick a chart for a year of weekly changes at several depots",
      ask: "Which chart have you replaced with a better one, and what did readers see afterwards?",
      explanation: "The question is about change over time. Four lines on one time axis show both the movement and the difference between depots.",
    },
    [["A line chart with weeks along the bottom and one line for each depot", "drew one line for each depot along the weeks", "Both the movement and the gap between depots can be seen at a glance."]],
    [
      ["A pie chart for every week, 52 in all, with a slice for each depot", "drew a separate pie for every week of the year", "Nobody can compare that many circles, so the trend would go unseen."],
      ["One bar for each depot with the average of the year", "drew one bar for each depot with its yearly average", "A depot that got steadily worse would look the same as a stable one."],
      ["A table with 208 figures, coloured from green to red", "filled a coloured table with every weekly figure", "Readers would have to hunt for a pattern that the analyst should have shown."],
    ]
  ),
  concept(
    {
      skill: DASH,
      prompt: "Planners look at a dashboard for two minutes before their morning meeting. Which features help them most?",
      when: "asked what helps planners who have two minutes with a dashboard",
      ask: "How did you find out what the users of a report of yours really needed from it?",
      explanation: "In two minutes, a reader needs to see what is unusual and whether the data is fresh. More figures and more colours make both harder to find.",
    },
    [
      ["Today's figure next to what is normal for that weekday", "set each figure beside what is usual for that weekday", "An unusual morning stands out before the first driver is called."],
      ["The time at which the data was last updated", "showed the time of the last update", "Planners can tell a quiet day from a report that has stopped loading."],
    ],
    [
      ["Every figure the database holds, so that nothing is missing", "put every available figure on the screen", "The one figure that matters today would be lost in the crowd."],
      ["A different bright colour for each of the numbers", "gave every number its own bright colour", "With everything shouting, a real warning would look like decoration."],
    ]
  ),
  concept(
    {
      skill: DASH,
      prompt: "A bar chart compares two depots: 96 and 98 percent on time. Its axis starts at 95, so one bar is three times as high as the other. What is the problem?",
      when: "asked about a bar chart whose axis starts just below the values",
      ask: "Have you ever changed a chart because it gave a false impression? What did you change?",
      explanation: "The length of a bar stands for its value, so an axis that starts at 95 makes a small difference look very large.",
    },
    [["The bars make a small difference look like a very large one", "saw that a small gap was made to look enormous", "Managers are spared a costly reaction to a difference that hardly exists."]],
    [
      ["None. The numbers written on the axis are correct", "found no fault because the printed numbers were right", "Most readers look at the bars and would leave with the wrong idea."],
      ["A bar chart cannot be used for percentages, only for whole numbers", "ruled out bars for percentages in general", "A sound type of chart would be given up while the misleading scale stayed."],
      ["The chart needs a third depot before anybody can compare the two of them", "asked for another depot before comparing anything", "More data on the same scale would mislead in the same way."],
    ]
  ),
  concept(
    {
      skill: SENSE,
      prompt: "Depots that give more hours of training have fewer late parcels. Your manager wants to write that training reduces delays. What would make the claim stronger?",
      when: "asked how to strengthen a claim that training reduces delays",
      ask: "When did two things move together in your data without one causing the other? How did you find out?",
      explanation: "Depots that find time for training may be calmer or better staffed. Comparing the same depot before and after training removes much of that difference.",
    },
    [["Compare the same depots before and after they increased their training", "compared the same depots before and after more training", "Differences between depots fall away, so money for training rests on firmer ground."]],
    [
      ["Show the same figures in a larger chart with a line through the points", "enlarged the chart and drew a line through the points", "The claim would look stronger while the proof stayed exactly as weak."],
      ["Add more depots from the same month, until the pattern is easy to see", "added further depots from the same month", "More points of the same kind would repeat the doubt and not settle it."],
      ["Ask the depot managers whether they believe in training", "asked depot managers whether training works", "Belief in training would be reported as if it were a result."],
    ]
  ),
  concept(
    {
      skill: "Handling information",
      prompt: "A partner asks for data to draw a map of deliveries by city. Your table has names, phone numbers, addresses and cities. What do you send?",
      when: "asked by a partner for data to draw a map of deliveries",
      ask: "What do you check before you send data to somebody outside the company?",
      explanation: "The map needs a count for each city. Everything else is personal information that the partner has no use for and that you would have to answer for.",
    },
    [["The number of deliveries for each city", "sent only a count of deliveries for each city", "The partner can draw the map and no customer's details leave the company."]],
    [
      ["The whole table, with a note that asks them to use only the city", "sent the whole table and asked for only one column to be used", "Names and addresses would be out of the company's hands for good."],
      ["The table without the names, since a phone number alone does not identify a person", "removed the names and left phone numbers and addresses in", "Each customer could still be found with a single call."],
      ["Nothing, as no data may ever leave the company", "refused to send any data at all", "Customers would be safe, and a reasonable partner would leave with nothing."],
    ]
  ),
  PIVOT_TABLE,
  AVERAGE_IN_PYTHON,
  CHECK_A_REPORT,
  SUBJECT_LINE,
  DEPOT_TABLE,

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-data-morning-report",
    "The morning report looks wrong",
    "Every day at 8 am a report shows how many parcels each depot will receive. Planners use it at 8:30 am to call drivers. At 8:05 am you see that Chennai shows 212 parcels. A normal Tuesday is about 1,400. The other five depots look as usual.\n\nThe report is built at 6 am from files that each depot sends during the night. You have been in the job for six weeks, and your lead is on a flight until noon.",
    [
      {
        skill: SENSE,
        prompt: "What do you check first?",
        when: "with one depot far below its normal volume shortly before planners start calling",
        ask: "Tell us about a figure that looked wrong to you. Where did you look first, and why there?",
        explanation: "Only one depot is off, and each depot sends its own file. Looking at Chennai's file tests the likeliest cause within a minute.",
        options: [
          ["strongest", "Whether Chennai's file for last night arrived and whether it is complete", "looked at whether that depot's nightly file had arrived whole", "The likeliest cause is tested in a minute, which leaves time to warn the planners."],
          ["acceptable", "Whether Chennai had an unusual day, by calling the depot", "called the depot to ask about an unusual day", "The depot may well know the answer, though the call uses up minutes that planners need."],
          ["weak", "Whether the formula in the report has been changed since yesterday by anyone in the team", "looked for a changed formula in the shared report", "All other depots use the same formula and look normal, so the minutes would be lost."],
          ["harmful", "Nothing. Correct the figure to 1,400, since that is the normal value", "typed in the usual figure without finding the cause", "Drivers would be called for parcels that nobody had counted."],
        ],
      },
      {
        skill: WRITING,
        prompt: "The file stopped halfway. A new one will take until 9 am. What do you send to the planners at 8:15?",
        when: "with an incomplete depot file and planners waiting to call drivers",
        ask: "How have you told others that a figure of yours could not be trusted? What did you write?",
        explanation: "They need to know which figure not to trust, what they can use meanwhile and when the right one comes. All of that fits into three short sentences.",
        options: [
          ["strongest", "\"Do not use Chennai's 212: the file is incomplete. Plan on last Tuesday's 1,380. New figure at 9.\"", "named the wrong figure, gave a stand-in and said when the right one comes", "Planners can start on time and know how long to rely on the stand-in."],
          ["acceptable", "\"Chennai's figure is wrong today. I will send you the correct one at 9 am.\"", "told planners that the figure was wrong and promised a correction", "The warning is honest, but planning for that depot stops until the new figure arrives."],
          ["weak", "\"There are some data quality issues in this morning's report. We are looking into them.\"", "wrote in general terms about problems with data quality", "Planners would doubt the healthy depots too and still not know what to do."],
          ["harmful", "Nothing yet, so that you can send one message when it is solved", "kept silent until the matter was solved", "Too few drivers would be booked while the fault was already known."],
        ],
      },
      {
        skill: SQL,
        prompt: "You want the report to notice an incomplete file by itself. Which check would have caught today's?",
        when: "with a half-delivered file that no existing check had noticed",
        ask: "Describe a check you added after something went wrong. Has it caught anything since?",
        explanation: "The file was there, and it had rows, only far too few. Comparing the count with recent days of the same weekday catches that and allows for normal ups and downs.",
        options: [
          ["strongest", "Compare each depot's row count with the average of its last four same weekdays", "compared each depot's rows with its own recent days of that kind", "Half a file is noticed in the night, and a small depot does not raise false alarms."],
          ["acceptable", "Warn if any depot has fewer than 500 rows", "set one fixed minimum for all depots", "A failure like today's is caught, though small depots would raise the alarm every day."],
          ["weak", "Warn if a depot's file has not arrived by 6 am", "checked only whether the file had arrived in time", "The broken file did arrive, so the same gap would open again."],
          ["harmful", "Fill a low figure with the average of the other depots, so that the report is always complete", "filled low figures with the average of other depots", "The report would look healthy on exactly the mornings when it is not."],
        ],
      },
      {
        skill: "Working with others",
        prompt: "Your lead lands at noon. What do you tell her?",
        when: "with the fault repaired and the lead unaware of the morning",
        ask: "What do you tell your manager about a problem that is already solved?",
        explanation: "She needs to know what happened, what you did and what you want from her. The check is a change to her report, so it is hers to approve.",
        options: [
          ["strongest", "What happened, what the planners used, and the check you propose to add, if she agrees", "reported the event, the stand-in figure and a proposed check for approval", "The lead hears it once, complete, and only has to decide."],
          ["acceptable", "That Chennai's file was incomplete and has been solved", "reported that the file had been incomplete and was now repaired", "The lead is informed, but not told that nothing prevents a repeat."],
          ["weak", "Nothing, since it was solved before nine and no driver was affected", "said nothing because no driver had been affected", "The weakness would stay unknown to the person who owns the report."],
          ["harmful", "That Chennai sent a bad file again and that somebody should speak to them", "blamed the depot for sending bad files", "A working relationship would suffer for a cause nobody has checked."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-data-on-time",
    "What does \"on time\" mean?",
    "The head of Planning asks for \"the share of parcels delivered on time last quarter\". Operations reports 94 percent. Customer support says that it is closer to 80.\n\nYou find that Operations counts a parcel as on time when it arrives by the date in the system. That date is moved forward whenever a depot reports a delay. Support compares with the date the customer was first promised.",
    [
      {
        skill: SENSE,
        prompt: "What do you tell the head of Planning first?",
        when: "with two teams reporting different shares of deliveries on time",
        ask: "Tell us about a request where you first had to find out what was really being asked.",
        explanation: "Both figures are correct answers to different questions. She can only choose if she knows that there are two and what each one measures.",
        options: [
          ["strongest", "That the two teams measure different things, and ask which decision the figure is for", "explained that two things were being measured and asked about the decision behind it", "Planning gets the figure that fits its decision and not simply the first one found."],
          ["acceptable", "Both figures, with one line that explains each of them", "gave both figures with a line about each", "Nothing is hidden, although Planning is left to work out which one applies."],
          ["weak", "87 percent, which is halfway between what the two teams report", "offered a figure halfway between the two reports", "Nobody could say what such a number measures or defend it in a meeting."],
          ["harmful", "94 percent, since Operations is the team that is responsible for deliveries", "passed on the figure of the team in charge of deliveries", "Planning would never learn that customers see it quite differently."],
        ],
      },
      {
        skill: SQL,
        prompt: "She wants to know how often customers get what they were promised. The table has `first_promised`, `current_date` and `delivered_at`. What do you compare?",
        when: "with a delivery date that moves whenever a depot reports a delay",
        ask: "How do you treat records that are not finished yet when you work out a rate?",
        explanation: "The promise to the customer is the first date. A parcel that has not arrived and is past that date is late too, so it must stay in the count.",
        options: [
          ["strongest", "`delivered_at` with `first_promised`, and count parcels that are overdue as late", "measured against the first promise and counted overdue parcels as late", "The result shows what customers lived through, including those still waiting."],
          ["acceptable", "`delivered_at` with `first_promised`, for all of the parcels that have been delivered", "measured delivered parcels against the first promise", "The right date is used, while the parcels in most trouble are missing from the result."],
          ["weak", "`delivered_at` with `current_date`, and mention that the date may have moved", "measured against the moved date and mentioned the weakness", "A warning in small print would not turn it into an answer about promises."],
          ["harmful", "`current_date` with `first_promised`, and leave out the parcels where they differ", "left out every parcel whose date had been moved", "The late parcels would be the very ones removed, and service would look perfect."],
        ],
      },
      {
        skill: DASH,
        prompt: "The result is 81 percent. Operations is unhappy that \"their\" 94 is gone from the dashboard. What do you suggest?",
        when: "with Operations unhappy that its own figure had left the dashboard",
        ask: "Describe a disagreement about a figure between two teams. How did you help to settle it?",
        explanation: "Operations uses its figure to run the day, and that is a fair use. Names that say what each one measures let both stand without confusion.",
        options: [
          ["strongest", "Show both, named \"Kept the first promise\" and \"Met the latest date\"", "showed both figures under names that say what each measures", "Operations can run its day and leadership can see the promise, without a quarrel."],
          ["acceptable", "Show the 81 percent and explain in a note how Operations' figure is calculated", "kept the new figure and explained the old one in a note", "The dashboard is accurate, but Operations loses a figure it works with daily."],
          ["weak", "Let the two teams agree between themselves on what the dashboard should show", "asked the two teams to settle it between themselves", "The one person who understands both figures would be missing from the talk."],
          ["harmful", "Show 94 percent again, so that nobody is unhappy", "put the old figure back to keep the peace", "Broken promises to customers would drop out of sight again."],
        ],
      },
      {
        skill: "Ownership",
        prompt: "How do you keep this question from coming back next quarter?",
        when: "with one phrase used by two teams for two different measures",
        ask: "Where do you write down what a figure means, so that others can find it later?",
        explanation: "The two teams used one phrase for two things. A short written definition that both have agreed on, kept beside the figure, ends that.",
        options: [
          ["strongest", "Write down both definitions with the two teams, and link them from the dashboard", "wrote both definitions with the teams and linked them to the dashboard", "The next reader finds the meaning at the moment the question comes up."],
          ["acceptable", "Send both of the teams an email that explains the difference between the two figures", "explained the difference to both teams by email", "It helps those who read it today, and new colleagues will never find it."],
          ["weak", "Keep your query so that you can explain it when someone asks", "kept the query to explain it on request", "Every quarter would depend on one person being in the office."],
          ["harmful", "Remove \"on time\" from every report, as the term causes trouble", "removed the phrase from all reports", "Leadership would lose sight of whether deliveries arrive when promised."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-data-drop",
    "A fall that nobody expected",
    "Orders from the website fell by 18 percent last week. The head of Sales has seen the chart and wants to start a discount on Friday. You have until Thursday evening to say what happened.\n\nYou know three things so far. Orders by phone did not change. The fall began on Wednesday at about 11 am. A new version of the website went live on Wednesday morning.",
    [
      {
        skill: SENSE,
        prompt: "Which comparison tells you most?",
        when: "with website orders falling from a certain hour on one day",
        ask: "How did you narrow down the cause the last time a figure dropped suddenly?",
        explanation: "The time points to the new version. If visitors came as usual and fewer finished an order, the fault is on the site and a discount would not help.",
        options: [
          ["strongest", "How many visitors reached each step of an order before and after Wednesday at 11 am", "compared how many visitors reached each step before and after that hour", "The exact step at which orders are lost comes to light before money goes into a discount."],
          ["acceptable", "Orders by type of phone and browser, before and after Wednesday", "compared orders by device and browser around that day", "A fault on some devices would show, though a fault for everybody would not."],
          ["weak", "Last week's orders with the same week in each of the past five years", "compared the week with the same week in earlier years", "A season does not begin at a certain hour of a certain morning."],
          ["harmful", "None. The new version is clearly the cause, so you report that today", "named the new website version as the cause without a check", "Sales might undo a good release on the strength of a guess."],
        ],
      },
      {
        skill: SENSE,
        prompt: "Visitors stayed the same. On older phones, almost nobody gets past the address page since Wednesday. What can you say?",
        when: "with older phones stopping at the address page since the release",
        ask: "How do you decide how much of a change your explanation really covers?",
        explanation: "The evidence points strongly to one page on one group of phones. How much of the 18 percent it explains can be worked out, and that is what decides about the discount.",
        options: [
          ["strongest", "The address page fails on older phones, and that explains about 15 of the 18 percent", "named the failing page and how much of the fall it explains", "Sales and the website team both see what a repair would bring back."],
          ["acceptable", "The new version has a problem on older phones, and it should be looked at", "reported a problem on older phones that needs a look", "The right team is sent to the right place, without knowing how urgent it is."],
          ["weak", "People with older phones have less money to spend this month", "suggested that owners of older phones had less money", "Budgets do not shrink overnight, and the broken page would stay online."],
          ["harmful", "The website team made a serious mistake that has cost the company 18 percent of its sales", "blamed the website team for the entire fall", "More would be claimed than the data shows, and the team would defend itself first."],
        ],
      },
      {
        skill: WRITING,
        prompt: "What does your message to the head of Sales say in its first sentence?",
        when: "with Sales about to start a discount because of the fall",
        ask: "What was the first sentence of the last finding you sent to somebody senior?",
        explanation: "He is about to decide on a discount. The first sentence should tell him what the finding means for that decision, and the details can follow.",
        options: [
          ["strongest", "\"A discount would not bring these orders back: older phones cannot finish an order.\"", "opened with what the finding means for the planned discount", "A costly campaign can be stopped after reading a single line."],
          ["acceptable", "\"The fall comes from a fault on the address page for older phones.\"", "opened with the fault that had been found", "The cause is clear at once, while its meaning for the discount has to be worked out."],
          ["weak", "\"I compared five steps of the order process over fourteen days in three groups of devices.\"", "opened with a description of how the work was done", "A busy reader may stop before reaching the part that matters."],
          ["harmful", "\"You should not have planned a discount before asking for the data.\"", "opened with a reproach about the discount", "The finding would be lost in an argument about manners."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-data-better-number",
    "Could the number look better?",
    "You prepare a slide for a meeting with an investor. It shows that 71 percent of customers order again within a year. A manager asks you to leave out customers who joined in the past three months, \"because they have not had time to order again\". The figure would become 78 percent. The slide does not have much room for text.",
    [
      {
        skill: "Honest reporting",
        prompt: "What do you do?",
        when: "with a manager wanting recent customers left out of a figure for an investor",
        ask: "Has anybody asked you to make a figure look better? What did you do?",
        explanation: "The manager has a fair point about new customers. Leaving them out is right if the slide says so, and it is misleading if it does not.",
        options: [
          ["strongest", "Use 78 percent and write \"customers of at least three months\" beside it", "used the higher figure and wrote beside it which customers it covers", "The good reason is used and the investor can see it, so trust is safe."],
          ["acceptable", "Keep 71 percent, and explain the point about new customers if somebody asks", "kept the lower figure and was ready to explain", "The company stays honest, though the figure undersells how loyal customers are."],
          ["weak", "Show 78 percent, and mention the change only in your own notes for the meeting", "used the higher figure and noted the change only privately", "Knowing about the gap and not showing it would be hard to explain later."],
          ["harmful", "Show 78 percent under the old title, as the manager has asked for it", "used the higher figure under the old title", "The investor would be misled, and the company would answer for it."],
        ],
      },
    ]
  ),
  TWO_LISTS_CASE,
  FIRST_REPORT_CASE,
  coding({
    skill: DASH,
    prompt: "Write `lateByDepot`. A dashboard shows how many parcels are late at each depot. The function takes a list of parcels and today's day, and returns one entry for each depot: its name, the number of its parcels and the number that are late.\n\nPut the depot with the most late parcels first.",
    constraints: "Each parcel has a `depot` (text), a `promised` day (a whole number, larger is later) and a `delivered` day, which is empty while the parcel is on the road.\nA parcel delivered on its promised day is on time. One that is still on the road is late once today is after its promised day.\nDepots with the same number of late parcels stand in alphabetical order.",
    when: "asked to write the calculation behind a dashboard of late parcels",
    ask: "Which figure on a dashboard did you calculate yourself? Which cases did you have to decide on?",
    full: ["wrote the whole calculation behind the dashboard", "Somebody who can write this knows what stands behind the figures on a screen."],
    started: ["began the calculation for the dashboard and left it unfinished", "The figures behind a dashboard decide what people do, so this should be seen done in person."],
    explanation: "A strong answer counts every depot separately, compares a delivered parcel with its own promise and an open one with today, and only then puts the depots in order.",
    looksFor: [
      { does: "keeps a separate count for each depot", signs: ["depot", String.raw`\bmap\b|dict|dictionary|hashmap|group|\{\}|counter`] },
      { does: "counts a parcel that is still on the road once its day has passed", signs: ["delivered", String.raw`today|\bnow\b|current`] },
      { does: "leaves out a parcel that came on its promised day", signs: [String.raw`>\s*(\w+(\.|\[["']|\.get\(["']))?promised|promised\S*\s*<(?!=)|is_?late|isafter`] },
      { does: "puts the depot with the most late parcels first", signs: ["sort|order_?by", String.raw`-\s*\w|reverse|desc|b\W.*-\s*a\W|compare`] },
    ],
  }),
  coding({
    skill: SQL,
    prompt: "Write `valueByCustomer`. A query that joins orders and their items returned one row for each item, so the value of an order stands in several rows. The function takes these rows and returns what each customer has really ordered, with the largest total first.",
    constraints: "Each row has a `customer` (text), an `order_id` (text), an `order_value` (whole rupees for the whole order) and `cancelled` (true or false).\nA cancelled order counts for nothing. A customer who has only cancelled orders is left out.\nCustomers with the same total stand in alphabetical order.",
    when: "asked to write a function that repairs totals counted several times after a join",
    ask: "When did a join make a total too large? How did you notice?",
    full: ["wrote a full repair for totals that a join had counted more than once", "Doubled totals are a common fault in reports, and this shows somebody who can take them apart."],
    started: ["started on the repair of the totals and did not get far", "Whether doubled totals would be seen and put right at work is still open."],
    explanation: "A strong answer remembers which orders were counted, adds the value of each one once, leaves out cancelled orders and sorts the totals at the end.",
    looksFor: [
      { does: "counts the value of each order once", signs: ["order_?id", String.raw`\bset\b|set[<({]|hashset|distinct|not in|contains|includes|\.has\(|\bmap\b|dict|\{\}`] },
      { does: "adds up a total for each customer", signs: ["customer", "order_?value", String.raw`\+|\bsum`] },
      { does: "leaves out cancelled orders", signs: ["cancelled"] },
      { does: "puts the largest total first", signs: ["sort|order_?by", String.raw`-\s*\w|reverse|desc|b\W.*-\s*a\W|compare`] },
    ],
  }),
]);
