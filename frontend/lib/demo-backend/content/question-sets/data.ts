import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

/** Data Analyst, Junior. */
export const DATA: Paper = {
  conceptual: [
    ask("SQL", "Two tables are joined and the total comes out too high. What is the usual cause?", "One row on the left matches several rows on the right, so amounts are counted more than once", "The join repeats the amount for every match.", ["Empty values on the right side are counted as zero"]),
    ask("SQL", "Which rows does this query leave out?", "Shipments that have no delivery record", "The condition in WHERE removes the empty rows that the left join had kept.", ["Shipments that were delivered early"], {
      language: "sql",
      text: "SELECT s.id, d.delivered_on\nFROM shipments s\nLEFT JOIN deliveries d ON d.shipment_id = s.id\nWHERE d.status = 'late';",
    }),
    ask("SQL", "You need the latest status of every shipment from a history table. What fits best?", "Number the rows of each shipment by date and keep the first", "It returns one full row for each shipment, even when two events share a date.", ["Take the highest value of every column for each shipment"]),
    ask("SQL", "Which of these make a report query safe to run every morning? Choose every correct answer.", ["It gives the same result when it is run twice", "It names the date it reports on", "It fails loudly when a source is empty"], "Each one keeps a silent error out of the morning report.", ["It writes over last month's figures"]),
    ask("SQL", "A count of customers is lower than expected after a filter on region. What do you check first?", "Whether region is empty for some customers", "A comparison with an empty value is never true, so those rows disappear.", ["Whether the table has an index on region"]),
    ask("Dashboards", "A planner asks how today compares with a normal day. What do you show?", "Today's figure beside the usual range for the same weekday", "The range says whether the figure is unusual, and weekdays differ.", ["Today's figure beside yesterday's"]),
    ask("Dashboards", "A chart starts its scale at a high value, so a small change looks large. What is the fair choice for bars?", "Start the scale at zero", "The length of a bar is what people compare, so it has to start at zero.", ["Keep the scale and add a note"]),
    ask("Dashboards", "Two dashboards show different totals for the same thing. What do you fix first?", "The definition, written once and used by both", "Two definitions will drift apart again however often the figures are corrected.", ["The refresh time of the older one"]),
    ask("Dashboards", "Which of these help a planner to act? Choose every correct answer.", ["The depots that need attention at the top", "What changed since yesterday", "Whom to call about it"], "Each one shortens the way from seeing to doing.", ["Every measure the data holds"]),
    ask("Clear writing", "Which first sentence suits a note to a busy planner?", "Chennai depot will miss Thursday's plan by about sixty parcels unless one more van is added", "It says what will happen, where, and what would change it.", ["Please find attached the analysis of depot performance for this week"]),
    ask("Clear writing", "A finding is likely but not certain. How do you write it?", "Say what you think, how sure you are, and what would settle it", "The reader can decide whether to act now or wait for the answer.", ["Leave it out until it is certain"]),
    ask("Clear writing", "What belongs in the definition of a measure? Choose every correct answer.", ["What is counted and what is left out", "The time at which it is taken", "Who owns it"], "With these three another person gets the same figure.", ["The name of the chart that uses it"]),
    ask("Python", "Why read a large file in parts?", "The whole file may not fit in memory", "Each part is handled and released before the next is read.", ["Python cannot open files above a fixed size"]),
    ask("Python", "A column of dates holds two formats. What is the safe way to read it?", "Read each format by its own rule and list the rows that fit neither", "Guessing would turn some dates into wrong ones without a warning.", ["Let the library guess the format of each row"]),
    ask("SQL", "Late deliveries rise after a new depot opens. What do you check before blaming the depot?", "Whether the other depots changed in the same weeks", "A change everywhere has a wider cause.", ["Whether the depot has fewer staff than the others"]),
  ],
  cases: [
    {
      title: "The planning report is wrong at eight",
      situation:
        "The daily planning report goes out at seven. At eight a planner says that Pune shows no volume at all. The planning meeting starts at half past eight, and the person who loads the Pune data is on leave.",
      parts: [
        part("SQL", "execution", "Acting before the meeting", "What do you do in the next half hour?", [
          "Tell the planners that Pune is missing, find out whether the load ran, and give them yesterday's figure marked as such",
          "Look for the cause and write once you have found it",
          "Send the report again and see whether Pune appears",
          "Fill in an estimate for Pune without saying so",
        ], "The planners can hold a useful meeting if they know what is missing."),
        part("Dashboards", "sustain", "Making a gap visible", "How do you make sure that a missing load is seen next time?", [
          "Have the report check that each depot has data and say which one is missing, before it is sent",
          "Look at the report yourself at half past six each morning",
          "Ask the depots to call when their data is missing",
        ], "The check runs whoever is on leave."),
        part("Clear writing", "stakeholders", "Writing to people under time pressure", "What does your message to the planners say?", [
          "Write what is missing, which decisions it affects and when the figure will be there",
          "Write that there is a data problem which is being looked at",
          "Write out the technical cause in full",
        ], "The planners need the effect on their decision."),
      ],
    },
    {
      title: "A sudden rise in failed deliveries",
      situation:
        "Failed deliveries in Chennai have doubled in two weeks. The head of planning wants to know why by the end of the day. The depot says that the drivers are new. The customer team says that the addresses are wrong.",
      parts: [
        part("SQL", "depth", "Testing two explanations", "How do you begin?", [
          "Compare failures by driver, by address type and by day, to see which explanation the data supports",
          "Take the depot's explanation, because it is closest to the work",
          "Ask both teams for more examples",
        ], "Each explanation leads to a different pattern in the data."),
        part("SQL", "impact", "Finding what changed", "New drivers fail no more often than others. Failures come from one customer. What next?", [
          "Look at what that customer changed two weeks ago, and check a few of the addresses by hand",
          "Report that the customer is at fault",
          "Look at the other depots for the same pattern",
        ], "The date of the change and a few real examples turn a pattern into a cause."),
        part("Clear writing", "leadership", "Bringing a finding people will not like", "The cause is a file your own team changed. What do you write?", [
          "Say plainly that the change caused it, what it cost and when it will be right",
          "Write that a technical change has been identified and corrected",
          "Give the finding only to your manager",
        ], "People trust the next finding when this one is plain."),
      ],
    },
    {
      title: "A forecast the planners do not use",
      situation:
        "Your team built a weekly volume forecast. The planners say that it is often wrong and go on using last year's figures. When you compare them, the forecast is closer on most weeks, but it was badly wrong in the week of a festival.",
      parts: [
        part("Dashboards", "model", "Understanding why a tool is not trusted", "What do you do?", [
          "Sit with a planner through one planning round, and see what they need the forecast to tell them",
          "Send the comparison that shows the forecast is better",
          "Stop the forecast, because nobody uses it",
        ], "A tool is used when it fits the decision, and the comparison alone did not change that."),
        part("Python", "sector", "Allowing for the calendar of the business", "How do you handle festival weeks?", [
          "Mark them in the data, forecast them from earlier festival weeks, and show a wider range",
          "Leave those weeks out of the forecast",
          "Raise every festival week by a fixed share",
        ], "Festival weeks behave like each other and not like the week before."),
        part("Dashboards", "agenda", "Linking the work to a planning goal", "Which measure shows whether the forecast is worth keeping?", [
          "Show how often a planner changed a plan because of it, and what that saved",
          "Show the average error for each week",
          "Show how many people opened it",
        ], "The aim is a better plan, not a better figure."),
      ],
    },
    {
      title: "Twelve reports, one afternoon a week",
      situation:
        "You have taken over twelve weekly reports. They take most of a day. Nobody knows who reads four of them, and three show nearly the same thing. The company is adding two depots next quarter.",
      parts: [
        part("Dashboards", "scale", "Reducing work before it grows", "Where do you start?", [
          "Find the reader of each report, join those that overlap, and make the rest run without a person",
          "Automate all twelve as they are",
          "Stop the four without a known reader and wait for complaints",
        ], "Work that nobody needs should not be automated."),
        part("Clear writing", "delivery", "Handing over something usable", "Someone else will run them while you are away. What do you leave?", [
          "Leave a page for each report with its reader, its definitions and what to do when it fails, tried out by that person",
          "Leave a list of the queries",
          "Leave your phone number",
        ], "A page that somebody has already used will work when you are away."),
        part("SQL", "stage", "Preparing for growth", "The two new depots use different codes. What do you settle first?", [
          "Agree on one list of depot codes with operations before the first data arrives",
          "Translate the codes inside each report",
          "Wait and see which codes they send",
        ], "One agreed list avoids a correction in every report."),
      ],
    },
    ...earlyCareer("SQL", "Dashboards", { owns: "Ownership" }),
  ],
  coding: [],
};
