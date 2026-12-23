// Entry and Junior, data roles that are not asked to write programs: a data
// analyst's paper. Fifteen conceptual and fifteen case questions about SQL,
// dashboards, and saying what a number does and does not show.
import { CHECK_A_REPORT, DEPOT_TABLE, FIRST_REPORT_CASE, PIVOT_TABLE, SUBJECT_LINE, SWAPPED_DIGITS, TWO_LISTS_CASE } from "./shared";
import { buildPaper, caseStudy, concept } from "./types";

const SQL = "SQL";
const DASH = "Dashboards";
const WRITING = "Clear writing";
const SENSE = "Reading numbers";

export const JUNIOR_DATA = buildPaper("junior-data", "Data Analyst, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: SQL,
      topic: 0,
      prompt: "In the table `parcels`, the column `delivered_at` is empty until a parcel arrives. What does `SELECT COUNT(delivered_at) FROM parcels` return?",
      explanation: "`COUNT` of a column leaves out the rows where that column is empty. `COUNT(*)` would count every row.",
    },
    [["The number of parcels that have arrived", "Knows that counting a column skips empty values"]],
    [
      ["The number of all parcels in the table, whether or not they have arrived", "Reads it as if it were `COUNT(*)`"],
      ["The number of different delivery times", "Reads it as if it said `DISTINCT`"],
      ["An error, because a column with empty values cannot be counted", "Expects empty values to break the query"],
    ]
  ),
  concept(
    {
      skill: SQL,
      topic: 0,
      prompt: "You want the depots that had more than 500 late parcels in a month. The query groups by depot. Where does the limit of 500 go?",
      explanation: "`WHERE` picks rows before they are grouped, when no total exists yet. `HAVING` picks groups after they are counted.",
    },
    [["In `HAVING COUNT(*) > 500`, after the grouping", "Knows what is known at each step of a query"]],
    [
      ["In `WHERE COUNT(*) > 500`, before the grouping", "Asks for a total before it exists"],
      ["In `ORDER BY COUNT(*) > 500`, at the end", "Sorts the depots and removes none"],
      ["In `LIMIT 500`, so that no depot can go above that number of rows", "Limits the rows shown and not the depots"],
    ]
  ),
  concept(
    {
      skill: SQL,
      topic: 1,
      prompt: "You join `orders` to `parcels` and add up `orders.value`. The total is almost twice what Finance reports. What is the most likely reason?",
      explanation: "The join gives one row for each parcel. An order with three parcels appears three times, and its value is added three times.",
    },
    [["Orders with several parcels are counted once for each parcel", "Sees how a join multiplies rows"]],
    [
      ["Finance leaves out the tax, and your total includes it", "Explains a doubling with a much smaller difference"],
      ["The join drops the orders that have no parcels yet", "Names a real effect that would make the total smaller"],
      ["The value column is stored as text, so the database adds the digits one after the other", "Suspects a fault that would look quite different"],
    ]
  ),
  concept(
    {
      skill: SQL,
      topic: 1,
      prompt: "You run the same query for \"last month's deliveries\" on Monday and again on Thursday. Thursday's number is higher. Which reasons are likely?",
      explanation: "Records that arrive late and a period that moves with today's date both change the answer. Sorting and other people's queries do not.",
    },
    [
      ["Some drivers' updates for last month arrived after Monday", "Knows that data can arrive late"],
      ["The query counts back 30 days from today instead of using the calendar month", "Checks whether the period itself moved"],
    ],
    [
      ["A colleague ran another query at the same time", "Thinks that reading changes the data"],
      ["The result was sorted in a different order", "Mixes up order and amount"],
    ]
  ),
  concept(
    {
      skill: SENSE,
      topic: 1,
      prompt: "The table shows the average delivery time for each depot. A colleague adds the three averages, divides by three and reports 30 hours for the company. What is wrong?",
      code: {
        language: "plaintext",
        text: `Depot      Parcels   Average hours
Mumbai       9,000              20
Pune           900              30
Jaipur         100              40`,
      },
      explanation: "Nine out of ten parcels go through Mumbai at 20 hours. Weighted by parcels, the average is about 21 hours, and not 30.",
    },
    [["Each depot counts the same, although Mumbai handles most parcels", "Weighs an average by what is behind it"]],
    [
      ["Jaipur should be left out, since it only handles a hundred of the parcels", "Drops data in place of weighing it"],
      ["The middle value should be used, which is 30 as well", "Swaps the method and keeps the fault"],
      ["Nothing. An average of averages is the correct way to combine depots", "Accepts the most common mistake with averages"],
    ]
  ),
  concept(
    {
      skill: DASH,
      topic: 0,
      prompt: "You want to show how the share of late parcels moved at four depots over 52 weeks. Which chart suits it best?",
      explanation: "The question is about change over time. Four lines on one time axis show both the movement and the difference between depots.",
    },
    [["A line chart with weeks along the bottom and one line for each depot", "Matches the chart to the question"]],
    [
      ["A pie chart for every week, 52 in all, with a slice for each depot", "Shows parts of a whole when the question is change"],
      ["One bar for each depot with the average of the year", "Removes the movement that was asked for"],
      ["A table with 208 figures, coloured from green to red", "Leaves the reader to find the pattern"],
    ]
  ),
  concept(
    {
      skill: DASH,
      topic: 2,
      prompt: "Planners look at a dashboard for two minutes before their morning meeting. Which features help them most?",
      explanation: "In two minutes, a reader needs to see what is unusual and whether the data is fresh. More figures and more colours make both harder to find.",
    },
    [
      ["Today's figure next to what is normal for that weekday", "Gives a number something to be compared with"],
      ["The time at which the data was last updated", "Lets the reader judge whether to trust it"],
    ],
    [
      ["Every figure the database holds, so that nothing is missing", "Fills the screen and hides the news"],
      ["A different bright colour for each of the numbers", "Makes everything look equally important"],
    ]
  ),
  concept(
    {
      skill: DASH,
      topic: 2,
      prompt: "A bar chart compares two depots: 96 and 98 percent on time. Its axis starts at 95, so one bar is three times as high as the other. What is the problem?",
      explanation: "The length of a bar stands for its value, so an axis that starts at 95 makes a small difference look very large.",
    },
    [["The bars make a small difference look like a very large one", "Sees what the reader will take away"]],
    [
      ["None. The numbers written on the axis are correct", "Checks the labels and not the impression"],
      ["A bar chart cannot be used for percentages, only for whole numbers", "Remembers a rule that does not exist"],
      ["The chart needs a third depot before anybody can compare the two of them", "Asks for more data where the scale is at fault"],
    ]
  ),
  concept(
    {
      skill: SENSE,
      topic: 3,
      prompt: "Depots that give more hours of training have fewer late parcels. Your manager wants to write that training reduces delays. What would make the claim stronger?",
      explanation: "Depots that find time for training may be calmer or better staffed. Comparing the same depot before and after training removes much of that difference.",
    },
    [["Compare the same depots before and after they increased their training", "Looks for a fairer comparison"]],
    [
      ["Show the same figures in a larger chart with a line through the points", "Makes the pattern clearer and no truer"],
      ["Add more depots from the same month, until the pattern is easy to see", "Adds data with the same weakness"],
      ["Ask the depot managers whether they believe in training", "Collects opinions about the claim"],
    ]
  ),
  concept(
    {
      skill: "Handling information",
      topic: 2,
      prompt: "A partner asks for data to draw a map of deliveries by city. Your table has names, phone numbers, addresses and cities. What do you send?",
      explanation: "The map needs a count for each city. Everything else is personal information that the partner has no use for and that you would have to answer for.",
    },
    [["The number of deliveries for each city", "Shares what the purpose needs and nothing more"]],
    [
      ["The whole table, with a note that asks them to use only the city", "Hands over the data and hopes"],
      ["The table without the names, since a phone number alone does not identify a person", "Removes one identifier and leaves two others"],
      ["Nothing, as no data may ever leave the company", "Is safe, and refuses a request that can be met"],
    ]
  ),
  PIVOT_TABLE,
  SWAPPED_DIGITS,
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
        topic: 1,
        prompt: "What do you check first?",
        explanation: "Only one depot is off, and each depot sends its own file. Looking at Chennai's file tests the likeliest cause within a minute.",
        options: [
          ["strongest", "Whether Chennai's file for last night arrived and whether it is complete", "Follows the figure back to where it came from"],
          ["acceptable", "Whether Chennai had an unusual day, by calling the depot", "May explain it, and takes some of the 25 minutes"],
          ["weak", "Whether the formula in the report has been changed since yesterday by anyone in the team", "Looks at the part that the other five depots share"],
          ["harmful", "Nothing. Correct the figure to 1,400, since that is the normal value", "Puts an invented number in front of people who act on it"],
        ],
      },
      {
        skill: WRITING,
        topic: 2,
        prompt: "The file stopped halfway. A new one will take until 9 am. What do you send to the planners at 8:15?",
        explanation: "They need to know which figure not to trust, what they can use meanwhile and when the right one comes. All of that fits into three short sentences.",
        options: [
          ["strongest", "\"Do not use Chennai's 212: the file is incomplete. Plan on last Tuesday's 1,380. New figure at 9.\"", "Says what is wrong, what to use and until when"],
          ["acceptable", "\"Chennai's figure is wrong today. I will send you the correct one at 9 am.\"", "Is clear, and leaves them without a number for 45 minutes"],
          ["weak", "\"There are some data quality issues in this morning's report. We are looking into them.\"", "Makes all six depots doubtful and helps with none"],
          ["harmful", "Nothing yet, so that you can send one message when it is solved", "Lets drivers be called on a figure you know is wrong"],
        ],
      },
      {
        skill: SQL,
        topic: 0,
        prompt: "You want the report to notice an incomplete file by itself. Which check would have caught today's?",
        explanation: "The file was there, and it had rows, only far too few. Comparing the count with recent days of the same weekday catches that and allows for normal ups and downs.",
        options: [
          ["strongest", "Compare each depot's row count with the average of its last four same weekdays", "Compares with what is normal for that depot and day"],
          ["acceptable", "Warn if any depot has fewer than 500 rows", "Catches today's case, and would misjudge a small depot"],
          ["weak", "Warn if a depot's file has not arrived by 6 am", "Catches a missing file and not half a file"],
          ["harmful", "Fill a low figure with the average of the other depots, so that the report is always complete", "Hides the next fault inside a made-up number"],
        ],
      },
      {
        skill: "Working with others",
        topic: 3,
        prompt: "Your lead lands at noon. What do you tell her?",
        explanation: "She needs to know what happened, what you did and what you want from her. The check is a change to her report, so it is hers to approve.",
        options: [
          ["strongest", "What happened, what the planners used, and the check you propose to add, if she agrees", "Reports briefly and brings a next step"],
          ["acceptable", "That Chennai's file was incomplete and has been solved", "Informs her and leaves out that it can happen again"],
          ["weak", "Nothing, since it was solved before nine and no driver was affected", "Decides alone that she need not know"],
          ["harmful", "That Chennai sent a bad file again and that somebody should speak to them", "Passes on blame without knowing the cause"],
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
        topic: 2,
        prompt: "What do you tell the head of Planning first?",
        explanation: "Both figures are correct answers to different questions. She can only choose if she knows that there are two and what each one measures.",
        options: [
          ["strongest", "That the two teams measure different things, and ask which decision the figure is for", "Finds the question before giving the number"],
          ["acceptable", "Both figures, with one line that explains each of them", "Is open about the difference, and leaves the choice to her"],
          ["weak", "87 percent, which is halfway between what the two teams report", "Mixes two measures into one that means nothing"],
          ["harmful", "94 percent, since Operations is the team that is responsible for deliveries", "Picks a number by who it comes from and hides the other"],
        ],
      },
      {
        skill: SQL,
        topic: 0,
        prompt: "She wants to know how often customers get what they were promised. The table has `first_promised`, `current_date` and `delivered_at`. What do you compare?",
        explanation: "The promise to the customer is the first date. A parcel that has not arrived and is past that date is late too, so it must stay in the count.",
        options: [
          ["strongest", "`delivered_at` with `first_promised`, and count parcels that are overdue as late", "Uses the promise and keeps the missing parcels in"],
          ["acceptable", "`delivered_at` with `first_promised`, for all of the parcels that have been delivered", "Uses the right date and leaves out the worst cases"],
          ["weak", "`delivered_at` with `current_date`, and mention that the date may have moved", "Answers the other question with a warning"],
          ["harmful", "`current_date` with `first_promised`, and leave out the parcels where they differ", "Removes every delay from the answer"],
        ],
      },
      {
        skill: DASH,
        topic: 1,
        prompt: "The result is 81 percent. Operations is unhappy that \"their\" 94 is gone from the dashboard. What do you suggest?",
        explanation: "Operations uses its figure to run the day, and that is a fair use. Names that say what each one measures let both stand without confusion.",
        options: [
          ["strongest", "Show both, named \"Kept the first promise\" and \"Met the latest date\"", "Gives each measure a name that says what it is"],
          ["acceptable", "Show the 81 percent and explain in a note how Operations' figure is calculated", "Is accurate, and takes a working tool from a team"],
          ["weak", "Let the two teams agree between themselves on what the dashboard should show", "Leaves out what you know about both"],
          ["harmful", "Show 94 percent again, so that nobody is unhappy", "Lets the mood decide what is shown"],
        ],
      },
      {
        skill: WRITING,
        topic: 3,
        prompt: "How do you keep this question from coming back next quarter?",
        explanation: "The two teams used one phrase for two things. A short written definition that both have agreed on, kept beside the figure, ends that.",
        options: [
          ["strongest", "Write down both definitions with the two teams, and link them from the dashboard", "Settles the meaning where people read the number"],
          ["acceptable", "Send both of the teams an email that explains the difference between the two figures", "Explains it once to those who read it"],
          ["weak", "Keep your query so that you can explain it when someone asks", "Keeps the answer in one person's folder"],
          ["harmful", "Remove \"on time\" from every report, as the term causes trouble", "Takes away a figure that people need"],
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
        topic: 1,
        prompt: "Which comparison tells you most?",
        explanation: "The time points to the new version. If visitors came as usual and fewer finished an order, the fault is on the site and a discount would not help.",
        options: [
          ["strongest", "How many visitors reached each step of an order before and after Wednesday at 11 am", "Shows where people were lost"],
          ["acceptable", "Orders by type of phone and browser, before and after Wednesday", "May point to a fault, if it affects only some devices"],
          ["weak", "Last week's orders with the same week in each of the past five years", "Looks for a season when the fall began at an hour"],
          ["harmful", "None. The new version is clearly the cause, so you report that today", "Presents a likely cause as a proven one"],
        ],
      },
      {
        skill: SENSE,
        topic: 0,
        prompt: "Visitors stayed the same. On older phones, almost nobody gets past the address page since Wednesday. What can you say?",
        explanation: "The evidence points strongly to one page on one group of phones. How much of the 18 percent it explains can be worked out, and that is what decides about the discount.",
        options: [
          ["strongest", "The address page fails on older phones, and that explains about 15 of the 18 percent", "Names the place and how much of the fall it covers"],
          ["acceptable", "The new version has a problem on older phones, and it should be looked at", "Points to the right place without its size"],
          ["weak", "People with older phones have less money to spend this month", "Explains a sudden fall with a slow cause"],
          ["harmful", "The website team made a serious mistake that has cost the company 18 percent of its sales", "Blames a team and claims more than the data shows"],
        ],
      },
      {
        skill: WRITING,
        topic: 3,
        prompt: "What does your message to the head of Sales say in its first sentence?",
        explanation: "He is about to decide on a discount. The first sentence should tell him what the finding means for that decision, and the details can follow.",
        options: [
          ["strongest", "\"A discount would not bring these orders back: older phones cannot finish an order.\"", "Starts with what it means for his decision"],
          ["acceptable", "\"The fall comes from a fault on the address page for older phones.\"", "Starts with the finding and leaves the decision to him"],
          ["weak", "\"I compared five steps of the order process over fourteen days in three groups of devices.\"", "Starts with the work and not the result"],
          ["harmful", "\"You should not have planned a discount before asking for the data.\"", "Starts with a reproach"],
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
        topic: 2,
        prompt: "What do you do?",
        explanation: "The manager has a fair point about new customers. Leaving them out is right if the slide says so, and it is misleading if it does not.",
        options: [
          ["strongest", "Use 78 percent and write \"customers of at least three months\" beside it", "Accepts a good reason and shows it to the reader"],
          ["acceptable", "Keep 71 percent, and explain the point about new customers if somebody asks", "Is safe, though the figure is harsher than it needs to be"],
          ["weak", "Show 78 percent, and mention the change only in your own notes for the meeting", "Knows it matters and does not tell the reader"],
          ["harmful", "Show 78 percent under the old title, as the manager has asked for it", "Lets an investor believe something that is not so"],
        ],
      },
    ]
  ),
  TWO_LISTS_CASE,
  FIRST_REPORT_CASE,
]);
