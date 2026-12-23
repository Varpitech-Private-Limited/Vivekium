import type { Dossier } from "../types";

export const ANAYA: Dossier = {
  marks: { conceptual: "RRRRRRRPRRRRWRR", cases: "AASKSKAAAAKASAK" },
  grades: { overall: "M", job: "M", functional: "P", business: "P", outcomes: "M" },
  narrative:
    "Anaya has just finished her degree and already thinks like somebody who has kept a warehouse record. She did, for three months at Saltmarsh Distribution, and the sheet she built there had a column for the cause of each difference. In the assessment she followed one box from delivery to shelf to prove an idea, and told two teams about a wrong figure before their meeting.\n\nShe tends to solve things alone. She repaired a colleague's entries without a word and tried to mend a query she did not know. A team lead who checks in often will get a great deal from her. For an entry level post this is a strong result.",
  strengths: ["Sure and careful with spreadsheets", "Admits a mistake early, to the people it affects", "Suggests simple improvements at the source"],
  gaps: ["Asks for help too late", "Sees a pattern before she thinks of its cause"],
  focus: ["How she has asked for help in the past", "Her other application in Pune"],
  skills: {
    "Spreadsheets (Excel or Google Sheets)": ["H", "Knows lookups, fixed cells, pivot tables and numbers stored as text.", "Kept a daily dispatch tracker and built a weekly reconciliation sheet during her internship."],
    "Written communication": ["M", "Answers a shop with a place and a time. Her summary for a leader held every measure and no order of importance.", "Lists written communication among her skills."],
    "Attention to detail": ["H", "Recognised two swapped digits, and checks one column at a time against its source.", "Reconciled weekly stock counts with the system."],
    "Basic SQL": ["P", "Knows how to limit rows to one date. She took a count for each depot to be a sorted list.", "Lists basic SQL."],
    "Inventory or logistics exposure": ["M", "Knows why old stock leaves first. She missed that a gap of about twelve points to a box.", "Three months in a warehouse for packaged food and household goods."],
    "Asks for help early": ["P", "Tried to repair a query alone with an hour to go, where one question to the analyst would have been quicker.", undefined],
    Reliability: ["M", "Delivers a complete answer, if need be a little late.", undefined],
  },
  job: {
    remarks:
      "Anaya meets all three must-have skills, and two of them very well. She is at home in spreadsheets and knows the traps that cost beginners hours, such as a number that is really text. Her eye for detail is good and has a method behind it. She writes politely and concretely, and is still learning to put the most important thing first. SQL is at its beginning, which is what the job expects. Her internship gives this weight: the tracker and the weekly stock counts she looked after there are close to the first tasks of this post.",
    aligned: ["Spreadsheet work of every kind the job needs", "A method for checking lists"],
    partial: ["Putting the main point first", "Reading a simple query"],
    gaps: ["Asking for help while there is still time"],
    probes: [
      "Show us the reconciliation sheet from your internship. Why did you add the column for causes?",
      "When did you last ask somebody for help, and how long did you wait before you did?",
      "What would you put at the top of a weekly summary?",
    ],
    groups: {
      must: ["H", "Spreadsheets and attention to detail are strong, writing is good."],
      nice: ["M", "Knows a warehouse from her internship. SQL has just begun."],
      capabilities: ["P", "Reliable in her work, and slow to ask for help."],
    },
  },
  functional: {
    remarks:
      "For somebody at the start of a career Anaya handles daily work with sense. When the tracker and the gate did not agree she asked for a second count, and sent her report later with the full answer. A lead would have liked the report on time with one truck marked as open. She corrected an experienced colleague's entries without telling him, which was meant kindly and leaves the cause in place. These are the usual lessons of a first job. She listens and improves, as her internship shows, so they should not take long to learn.",
    aligned: ["Careful and complete work"],
    partial: ["Sending what is known on time", "Finding a difference by comparing two lists"],
    gaps: ["Speaking to a colleague about an error", "Looking for the cause of a pattern"],
    probes: [
      "What would you say to an older colleague who makes the same mistake every week?",
      "Your report is due and one figure is missing. What do you send?",
      "Tell me about something you got wrong in your internship.",
    ],
    groups: {
      depth: ["P", "Would count the stock more often before asking why it is always short by about twelve."],
      leadership: ["P", "Corrects others in silence."],
      execution: ["M", "Thorough, with a slower first step than needed."],
      stakeholders: ["P", "Prefers a complete answer to a timely one, and followed the more senior person when two requests differed."],
    },
  },
  business: {
    remarks:
      "Nobody expects a graduate to know the business, and Anaya knows a part of it. Her warehouse months taught her that damaged goods go back to the people who can act on them, though not why the claim needs them. Her weekly summary would have listed all measures, where a reader on the phone wants the two or three that changed. When dispatches rose by half she sent the figure, as the formula had not changed. A short talk about what the figures stand for, early in the training, would give her careful work a direction.",
    aligned: ["Knows the daily flow of a warehouse"],
    partial: ["Choosing what a leader needs to read", "Asking whether a figure can be true"],
    gaps: ["Bringing in the right person when time is short"],
    probes: [
      "What did Saltmarsh earn its money with?",
      "Dispatches rise by half in a week. What could have happened?",
      "Who read the figures you prepared, and what did they do with them?",
    ],
    groups: {
      sector: ["M", "Knows whom damaged goods concern, and less why."],
      model: ["M", "Trusts a formula where the business could explain the change."],
      stage: ["P", "Tried to repair something new to her without asking."],
      agenda: ["M", "Reports everything and leaves the choice to the reader."],
    },
  },
  outcomes: {
    remarks:
      "Anaya is well prepared for the results of her first six months. An accurate tracker and weekly stock counts are things she has already done. She proves a cause by following one example through every step, and she told two teams about her own mistake before it could cost anything. With thirty waiting messages she answered them in the order they came, so that some shops with damaged goods would have waited. Sorting first is easy to teach. Her resume describes what she did and for how long, with no confirmation yet from the company where she did her internship.",
    aligned: ["Accurate tracker and stock counts", "Early warning when a figure is wrong", "Better entry at the gate"],
    partial: ["Sorting a queue before answering it"],
    gaps: [],
    assumptions: ["The internship is reported by the candidate and has not been confirmed."],
    probes: [
      "What was the most frequent cause in your column of differences?",
      "How would you begin a morning with thirty messages?",
      "Who at Saltmarsh could tell us about your work?",
    ],
    groups: {
      impact: ["H", "Proves a cause and speaks up in time."],
      delivery: ["M", "Works through a queue fairly, and does not yet sort it."],
      scale: ["M", "Answers each message with care, and could see the route behind eleven of them."],
      sustain: ["M", "Suggests one shared sheet at the gate."],
    },
    results: [
      ["H", "Has kept such a tracker and knows how errors enter it."],
      ["M", "Answers clearly. Sorting the queue first would keep the promise of one day."],
      ["H", "Reconciled weekly counts during her internship."],
      ["P", "Complete and careful, and not yet shaped for a reader with little time."],
      ["M", "Learns quickly from a lead who gives feedback."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Anaya is likely to join soon.",
    rationale: "She has no employer to give notice to and can move from Pune within two to three weeks of an offer. Her expected pay is inside the range. She is waiting for an answer from a finance role in Pune and says that she would prefer this one, so a quick decision would help.",
    unknowns: ["The date of the other company's answer"],
    probes: ["What would you do if the other offer came first?", "What do you need to arrange before you move?"],
  },
  stay: {
    likelihood: "High",
    statement: "Anaya is likely to stay through the training and beyond it.",
    rationale: "She wants to learn the work properly and then be trusted with more of it, with a plan that shows her the next step. The six-month training plan gives her this. As it is her first job and her first move to another city, regular contact in the early weeks matters.",
    unknowns: ["How she will settle in a new city"],
    probes: ["What would a good first year look like to you?", "Whom do you know in Bengaluru?"],
  },
};

export const SURAJ: Dossier = {
  marks: { conceptual: "RRRRWRRPRRRRRWR", cases: "AKKAKKAKKAKKKAK" },
  grades: { overall: "P", job: "M", functional: "P", business: "P", outcomes: "P" },
  narrative:
    "Suraj has planned routes and volumes for six depots since 2019, and his knowledge is solid. He knows that customers' receiving hours limit a city route long before distance does, that a festival week is no base for an ordinary one and which rows a query leaves out.\n\nHis decisions do less than his knowledge promises. He told the shops about a delay after the delivery, planned a festival without the depot lead who had doubts and judged a depot's room by its number of vans. He plans well on paper and brings people in late. The next conversation should find out whether that is habit or the way his present company works.",
  strengths: ["Dependable knowledge of routes, forecasts and SQL", "Learns from the drivers' experience over time", "Six years in the same line of work"],
  gaps: ["Informs customers and depots after the fact", "Chooses a middle way where a decision is needed"],
  focus: ["How he works with a depot lead who disagrees", "What he does in the first hour of a problem"],
  skills: {
    "Route planning": ["M", "Knows what limits a route and what it costs. He saw spare capacity as a shorter day for the drivers and not as room for surprises.", "Builds the route plans for six depots."],
    Forecasting: ["M", "Corrects a steady error and picks a fitting base week. For a peak he takes last year and adds a little.", "Builds the volume forecasts for six depots."],
    SQL: ["M", "Groups, filters and joins without mistakes. He overlooked reasons why a count can be wrong.", "Lists SQL among his skills."],
    "Clear writing": ["P", "Tells customers what happened, where they need to know what will happen.", undefined],
    Ownership: ["P", "Works hard on the plan, and passes on the harder conversations.", undefined],
  },
  job: {
    remarks:
      "The three must-have skills are there and they belong together in Suraj's work. He can write a query for each depot, turn it into a forecast and plan routes with it. His knowledge of route cost is good and includes the way back, which many planners forget. The gaps are small: spare capacity in a plan, what a depot needs to see beside a forecast and the silent reasons for a wrong count. With experience in six depots he could begin without long training. In clear writing and in taking the lead he has shown less so far.",
    aligned: ["Cost and limits of a route", "Forecasts corrected against what happened", "Daily SQL"],
    partial: ["Room for surprises in a plan", "Reasons for a wrong count"],
    gaps: ["Early messages to customers"],
    probes: [
      "How much room do you leave in a daily plan, and who decides it?",
      "Which forecast of yours was furthest from what happened?",
      "How do you check a count that looks right?",
    ],
    groups: {
      must: ["M", "Route planning, forecasting and SQL are all at a good working level."],
      capabilities: ["P", "The plan is his. The conversations around it are left to others."],
    },
  },
  functional: {
    remarks:
      "When a van did not start, Suraj sent the other six and ran the last route once a van was free. It works, though the clinics' medicine could have been on that route. The shops heard about it afterwards. A depot lead who refused to plan for the festival was left out of the plan. In each case the work was done and somebody was missing from it. As a planner he depends on people who follow his plan, so this matters more than one more point of accuracy. He is not difficult to work with. He is simply quiet at the wrong moments.",
    aligned: ["Keeps the routes moving"],
    partial: ["Forecasting a peak from more than one year"],
    gaps: ["Telling customers in time", "Winning over a doubtful depot"],
    probes: [
      "When did a depot refuse your plan, and what did you do?",
      "Which goods would you protect first on a day with too few vans?",
      "How do your customers learn about a delay today?",
    ],
    groups: {
      depth: ["M", "Builds on last year and adds a margin."],
      leadership: ["P", "Plans around a person who disagrees."],
      execution: ["M", "A practical first step that missed the most urgent goods."],
      stakeholders: ["P", "Customers hear the news when it is over."],
    },
  },
  business: {
    remarks:
      "Suraj knows the trade, and he sees it mostly through the plan. With a shorter route that nobody drove, he asked the drivers to follow the tool for another week, although they had a good reason. To judge the saving he would ask them which route they like. To choose his next improvement he counted complaints, which shows who is loud and not what is lost. When a depot closed he looked at no customer in particular, since the service would stay the same. Two of them collect their goods themselves and would have been surprised.",
    aligned: ["Long experience with several depots"],
    partial: ["Listening to drivers before trusting the tool"],
    gaps: ["Judging a saving by hours and failed deliveries", "Noticing which customers a change affects"],
    probes: [
      "What have drivers taught you that the tool did not know?",
      "How would you prove that a new route saves money?",
      "Which customers would notice first if a depot closed?",
    ],
    groups: {
      sector: ["M", "Knows the road through experience, and trusts the tool a little too long."],
      model: ["P", "Asks for opinions where hours and failures would tell."],
      stage: ["P", "Expects a depot closure to affect nobody."],
      agenda: ["P", "Follows complaints and not losses."],
    },
  },
  outcomes: {
    remarks:
      "A planner is judged by what happens at the depot, and here Suraj's choices were cautious. Between a low and a high forecast he hired for the middle, which is wrong in both cases. After a breakdown he would have the vans serviced more often, which helps and does not answer what to do when one fails anyway. He looked at the number of vans to decide whether a larger depot could take over a smaller one, though the doors at the busiest hour run out first. Six years of planning must hold better examples than these. We would like to hear them.",
    aligned: ["Moves quickly once a plan is made"],
    partial: ["Reading his own work twice before it goes out"],
    gaps: ["Deciding under uncertainty", "Finding the real limit of a depot", "A plan for the next breakdown"],
    probes: [
      "Which decision of yours saved a peak week?",
      "What is the tightest hour at your busiest depot?",
      "What happens at your depots today when a van does not start?",
    ],
    groups: {
      impact: ["P", "Takes the middle between two forecasts."],
      delivery: ["M", "Would move a depot in one weekend."],
      scale: ["P", "Counts vans where the loading doors decide."],
      sustain: ["P", "Prevents some breakdowns and prepares for none."],
    },
    results: [
      ["M", "Plans are ready each day, with little room for surprises."],
      ["M", "Corrects a steady error in his forecast."],
      ["P", "Hires for a figure in between and has no sign to act on."],
      ["P", "Knows route cost, and does not yet compare hours before and after."],
      ["P", "Depots and customers learn of a change late."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Suraj may join, and his notice could take two months.",
    rationale: "He lives in Chennai and would not have to move. His notice runs up to sixty days. We do not know his expected pay or what he wants to change after six years in one place.",
    unknowns: ["Expected pay", "His reason for leaving now"],
    probes: ["Why now, after six years?", "Could your notice be shortened?"],
  },
  stay: {
    likelihood: "High",
    statement: "Suraj is likely to stay.",
    rationale: "He has worked for one employer since 2019 and the job is in his own city. He does not appear to change often or lightly. The question is less whether he stays than whether he grows.",
    unknowns: ["What he would like to do next"],
    probes: ["What would you like to do better than you do today?", "Would you like to lead planners one day?"],
  },
};

export const TANYA_OPS: Dossier = {
  marks: { conceptual: "RWPRWRRRWRWRWPW", cases: "ASAAKSAAAKKSAKA" },
  grades: { overall: "P", job: "P", functional: "M", business: "M", outcomes: "P" },
  narrative:
    "Tanya is good with people and with forecasts, and she needs help with the technical half of planning. She gave each shop its new time before the van left. She went through last year's miss with a doubtful depot lead and agreed a sign that both would watch. Few candidates at this level manage that.\n\nHer SQL is not where the job needs it. She mixed up sorting with grouping and used a join that hides depots without parcels. Her route planning looks at the first stop more than at the whole day. She prepares weekly packs in Excel today, so this is a lack of practice and not of understanding. The question is how much time the team can give her.",
  strengths: ["Brings a doubtful colleague on board with facts", "Tells customers early and precisely", "Sound feeling for forecasts"],
  gaps: ["SQL below the level of daily use", "Cost of a full route"],
  focus: ["A short SQL exercise with support", "How quickly she has learned a tool before"],
  skills: {
    "Route planning": ["P", "Knows that receiving hours limit a route. She chose a depot by its distance to the first stop and left out a part of the cost.", "Prepares weekly route planning packs."],
    Forecasting: ["M", "Chooses the right base week and shows a depot what it needs to decide. A new customer without history was left out of the plan.", "Prepares weekly forecasting packs."],
    SQL: ["P", "Reads a finished query well. Writing one is harder: grouping, joins and dates each brought a mistake.", "Lists Excel and no SQL."],
    "Clear writing": ["H", "Says what will happen, when, and whom to call.", undefined],
    Ownership: ["M", "Speaks up about problems. For a wrong figure she waited until the weekly meeting.", undefined],
  },
  job: {
    remarks:
      "Tanya meets one must-have skill well and two in part. Forecasting is her strength, and she knows that a depot needs a range and a date and not only a figure. In route planning she has the right first idea, the hours in which customers receive goods, and then thinks from stop to stop. The route home and the failed delivery are costs she did not count. SQL is the clear gap. She could read what a query does and could not reliably write one. The resume says as much, since it lists Excel. Planned support in the first months would decide how this goes.",
    aligned: ["Forecasts that a depot can use", "Precise messages"],
    partial: ["Seeing the cost of a full route"],
    gaps: ["Writing SQL for daily reports"],
    contradictions: ["The job needs SQL, and the resume names Excel as the tool of daily work."],
    probes: [
      "What do you do in Excel today that a query could do for you?",
      "How would you plan the first month of a customer you know nothing about?",
      "Which costs of a route are easy to forget?",
    ],
    groups: {
      must: ["P", "Forecasting is good. Route planning and SQL are partly in place."],
      capabilities: ["M", "Writes very well and takes responsibility for people."],
    },
  },
  functional: {
    remarks:
      "This is where Tanya convinces. A depot lead refused to plan for the festival because last year's figure had been wrong. She went through that miss with him, showed what was different this year and agreed a sign that both would watch. A plan made this way is carried out. When a van failed she kept six routes moving and wrote to every shop before the delay reached it. Her forecast rested on last year with a small margin, which is a fair start and leaves out what earlier years could tell. Depots would like to work with her.",
    aligned: ["Answers doubt with facts and respect", "Informs customers before the delay"],
    partial: ["Using several years for a forecast", "Protecting the most urgent goods first"],
    gaps: [],
    probes: [
      "Whom did you convince last, and what changed their mind?",
      "Which goods would you load first if a van were missing?",
      "How do you find out that a forecast is losing its value?",
    ],
    groups: {
      depth: ["M", "Reasonable forecast from last year's peak."],
      leadership: ["H", "Wins a critic by taking the criticism seriously."],
      execution: ["M", "Keeps most routes on time."],
      stakeholders: ["H", "Gives every shop a time and a number to call."],
    },
  },
  business: {
    remarks:
      "Tanya looks for the customer behind a plan. When a depot was to close she thought first of the two customers who collect their goods themselves, and of those whose delivery time would change. They are few and they would have been the first to complain. She compared two routes by their length, where hours and failed deliveries matter more, and chose her next improvement by the length of a route. She trusted the tool over the drivers for one more week. Her sense for who is affected is excellent. Her sense for what it costs can grow with the figures.",
    aligned: ["Sees which customers a change will affect"],
    partial: ["Comparing routes by time and failure", "Listening to drivers early"],
    gaps: [],
    probes: [
      "Which customer would you call first if a depot closed, and why?",
      "What does a failed delivery cost?",
      "What did you learn about the food trade in your present job?",
    ],
    groups: {
      sector: ["M", "Gives the tool another week before she asks why drivers avoid the route."],
      model: ["M", "Compares distance first."],
      stage: ["H", "Looks at the customers who would feel the change."],
      agenda: ["M", "Starts with the longest route, which may not be the most costly."],
    },
  },
  outcomes: {
    remarks:
      "Tanya's results depend on tools she has yet to learn, and on being bolder with numbers. Between two forecasts she would hire for the middle. She would start a depot's move with the hardest routes while there is time, and so meet the largest problems first. Room at the new depot was judged by the number of vans. After a breakdown she would ask for one more van, which is an answer that costs money every day. None of this would last long next to an experienced planner. Alone at a busy depot she would struggle in the first months.",
    aligned: ["Asks for spare capacity after a breakdown"],
    partial: ["Correcting a wrong figure in time"],
    gaps: ["Acting on a range and not on its middle", "Moving work in safe stages", "Finding the real limit of a depot"],
    probes: [
      "What would tell you that the high forecast is coming true?",
      "Which routes would you move first, and what would you learn from them?",
      "Which result of your weekly pack are you proud of?",
    ],
    groups: {
      impact: ["P", "Hires for the middle, and waits for the weekly meeting to correct a figure."],
      delivery: ["P", "Begins a move with its hardest part."],
      scale: ["P", "Counts vans and not the busiest hour."],
      sustain: ["P", "Asks for more vans or for a colleague's eye."],
    },
    results: [
      ["P", "Prepares weekly packs. A daily plan would be new."],
      ["M", "Gives a depot the range and the date it needs."],
      ["P", "Plans for the middle of two cases."],
      ["P", "Counts distance and not yet time."],
      ["H", "Depots and customers hear from her early."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Tanya is likely to join.",
    rationale: "She lives in Chennai and has a notice of no more than thirty days. She has applied for two roles in this company, which shows interest in it and leaves open which work she wants.",
    unknowns: ["Which of the two roles she prefers", "Expected pay"],
    probes: ["You applied for a role in hiring as well. Which one do you want, and why?", "What do you know about our depots?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "Tanya may stay if planning turns out to be the work she wants.",
    rationale: "She has been with her present employer since 2022. Two applications in different fields suggest that she is still looking for her direction. Training in SQL in the first quarter would be a good test for both sides.",
    unknowns: ["Her long-term direction"],
    probes: ["What do you enjoy most in your present work?", "How do you feel about writing queries every day?"],
  },
};
