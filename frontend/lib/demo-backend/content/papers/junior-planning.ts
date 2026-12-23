// Junior planning: routes, shifts, forecasts and the numbers behind them.
// Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const ROUTES = "Route planning";
const FORECAST = "Forecasting";
const SQL = "SQL";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_PLANNING = buildPaper("junior-planning", "Operations Planning, Junior", [
  "A planner turns volumes, vans and hours into a plan that people drive the next morning, so simple sums and queries must hold.",
  "Every plan rests on what is normal for a depot and a day, and the skill is to notice when the figures or the streets say otherwise.",
  "Late parcels, tired drivers and broken promises are what a poor plan costs, and a junior planner decides on them within minutes.",
  "Drivers and depots follow a plan they understand, which makes early notice, honest results and lessons learned part of the work.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: ROUTES, topic: 0, prompt: "A driver works 450 minutes. The driving between stops takes 90 minutes in all, and each stop takes 6 minutes. How many stops fit into the shift?", when: "asked how many stops fit into a shift that includes driving", ask: "How do you check that a route can really be driven in one shift?", explanation: "After the driving, 360 minutes are left. At 6 minutes a stop that is 60 stops." },
    [["60 stops", "took the driving time off first and shared the rest among the stops", "The driver gets a round that can be finished within the shift."]],
    [
      ["75 stops", "forgot the time spent driving between stops", "The last customers on the list would wait for a van that never comes."],
      ["90 stops", "mistook the driving minutes for the number of stops", "The route would be far too long before it had even begun."],
      ["54 stops", "took the time for the stops off twice", "A van would come back early while parcels stayed at the depot."],
    ]
  ),
  concept(
    { skill: ROUTES, topic: 0, prompt: "A van can carry 1,000 kg and has room for 8 cubic metres. Each box weighs 10 kg and takes 0.125 cubic metres. How many boxes fit?", when: "asked how many boxes fit when a van has two limits", ask: "Tell us about a plan that failed because of a limit nobody had thought of.", explanation: "By weight 100 boxes would do, and by room only 64. The smaller limit decides." },
    [["64 boxes", "worked out both limits and kept to the smaller one", "All planned boxes fit, and nobody has to unload at the gate."]],
    [
      ["100 boxes", "looked only at the weight limit", "A third of the boxes would be left standing beside a full van."],
      ["164 boxes", "added the two limits to one another", "A load that no van could take would be promised to customers."],
      ["82 boxes", "took the middle of the two limits", "The doors would not close, because a van cannot be filled past its room."],
    ]
  ),
  concept(
    { skill: ROUTES, topic: 1, prompt: "You plan tomorrow's routes for a depot you do not know. What do you need before you draw the first one?", when: "asked what to find out before planning for an unknown depot", ask: "What did you ask first when you took over work in a place you did not know?", explanation: "The hours in which customers can receive and what each van can carry decide whether a route works at all. The other two change nothing about it." },
    [
      ["The hours in which each customer can take a delivery", "asked when each customer can receive goods", "Drivers do not stand with full vans before closed shutters."],
      ["What each van can carry", "asked what each van can carry", "Routes are planned that can truly be loaded in the morning."],
    ],
    [
      ["Last year's fuel price in the city", "asked for the previous year's fuel price", "The figure is easy to get and changes nothing about the next day."],
      ["The order in which the drivers joined the company", "asked in what order the drivers had joined", "Years of service say nothing about streets, loads or opening hours."],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 0, prompt: "The last four Mondays had 410, 430, 400 and 440 parcels. There is no trend and no holiday. What is a sensible forecast for next Monday?", when: "asked for a forecast from a few steady weeks without a trend", ask: "Explain how you made a forecast and how close it came.", explanation: "Without a trend, the average of recent Mondays is the best guess: 1,680 divided by 4 is 420." },
    [["420 parcels", "took the average of the recent weeks", "The depot staffs for a usual day and is seldom far wrong."]],
    [
      ["440 parcels, since that was the last one", "took the latest figure as the next one", "Staffing would jump up and down after every single week."],
      ["470 parcels, since it rose by 40 and then a little more", "saw a rising trend in ordinary ups and downs", "Extra people would be paid to wait for parcels that do not come."],
      ["400 parcels, to be careful", "took the lowest week to be careful", "The depot would be short of hands on most weeks."],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 0, prompt: "Sundays are always quiet and Mondays always busy. To judge whether today, a Monday, is unusual, what do you compare it with?", when: "asked what to compare a busy weekday with", ask: "Which comparison do you use to say that a day was unusual?", explanation: "The day of the week explains most of the difference. Only other Mondays show what is normal for a Monday." },
    [["The Mondays of the last few weeks", "compared it with the same weekday in recent weeks", "A real change stands out, because the weekly rhythm is taken away."]],
    [
      ["Yesterday, because it is the most recent day there is", "compared it with the day before", "Every start of the week would look like an alarm."],
      ["The average of all days of the year", "compared it with the average of the whole year", "Quiet and busy days would blur into a figure that fits none of them."],
      ["The busiest day of last month", "compared it with the busiest day of the month", "A normal day would look weak beside an exception."],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 1, prompt: "Your forecast was above the real number on nine of the last ten days, by about 8 percent each time. What does this tell you?", when: "asked about a forecast that is nearly always too high", ask: "How do you find out whether your own estimates lean to one side?", explanation: "Errors that fall on both sides are ordinary. Errors that always fall on the same side can be corrected." },
    [["The method aims too high and can be corrected", "saw a steady lean that can be corrected", "A small change in the method saves staff hours every week."]],
    [
      ["The forecast is as good as it can be, because the error is small", "accepted the error because it was small", "The depot would go on paying for hours nobody needs."],
      ["The depots handled fewer parcels than they should", "blamed the depots for handling too little", "The people would be asked to fit the forecast and not the other way round."],
      ["Ten days are never enough to say anything about a forecast", "found the period too short to say anything", "A clear sign would be ignored for weeks more."],
    ]
  ),
  concept(
    { skill: SQL, topic: 0, prompt: "The table `deliveries` has one row for each delivery, with the columns `depot` and `day`. Which query gives the number of deliveries by depot for 3 June?", when: "asked for a query that counts one day's deliveries by depot", ask: "Describe a query you wrote to answer a colleague's question.", explanation: "The condition picks the day, the grouping makes one row for each depot, and the count gives the deliveries in it.", },
    [["`SELECT depot, COUNT(*) FROM deliveries WHERE day = '2026-06-03' GROUP BY depot`", "filtered the day, grouped by depot and counted", "Every depot head sees the right number each morning without a manual count."]],
    [
      ["`SELECT depot, day FROM deliveries ORDER BY depot`", "listed the rows and sorted them by depot", "Somebody would have to count thousands of lines by hand."],
      ["`SELECT COUNT(depot) FROM deliveries WHERE day = '2026-06-03'`", "counted the day without splitting it by depot", "One total would not show which depot needs help."],
      ["`SELECT DISTINCT depot FROM deliveries WHERE day = '2026-06-03' ORDER BY depot DESC`", "listed the depots that had worked that day", "Names without numbers cannot be used to plan vans."],
    ]
  ),
  concept(
    { skill: SQL, topic: 1, prompt: "You need a list of all depots with yesterday's deliveries, and a zero for those with none. Which join keeps the depots with none?", when: "asked for a list that must include depots without deliveries", ask: "When did missing rows in a result mislead you or somebody else?", explanation: "A left join keeps every row of the first table, even when nothing matches. An inner join would drop exactly the depots you need to see." },
    [["`depots LEFT JOIN deliveries`", "started from all depots and kept those without a match", "A silent depot shows up as a zero and somebody can call it."]],
    [
      ["`depots INNER JOIN deliveries`", "kept only depots that had deliveries", "The depot with a problem would be the very one missing from the list."],
      ["`deliveries LEFT JOIN depots`", "started from the table of deliveries", "A depot that sent nothing has no row there, so it would not appear."],
      ["`depots CROSS JOIN deliveries`, with every row paired with every other", "paired every depot with every delivery", "The list would be enormous and wrong in every line."],
    ]
  ),
  concept(
    {
      skill: SQL, topic: 1, prompt: "This query says 5,300 deliveries. The depots counted 4,800. The table `attempts` has one row for each try at the door. What is wrong?",
      code: { language: "sql", text: `SELECT COUNT(*)
FROM deliveries d
JOIN attempts a ON a.delivery_id = d.id;` },
      when: "asked why a query counts more deliveries than the depots did",
      ask: "Your number and the number from the floor differ. How do you find out who is right?",
      explanation: "A delivery that needed two tries appears twice after the join. Counting each delivery once gives the right number.",
    },
    [["Deliveries with several attempts are counted several times", "saw that repeated attempts were counted as extra deliveries", "The count is put right before the depots are asked about parcels that never existed."]],
    [
      ["Deliveries without an attempt are missing from the count", "suspected deliveries without an attempt to be missing", "That would make the count too low, and here it is too high."],
      ["The depots forgot 500 deliveries", "blamed the depots for forgetting hundreds of deliveries", "People who had counted correctly would be told to count again."],
      ["`COUNT(*)` adds a row for each column in the table", "blamed the way the database counts columns", "The query would be rewritten and still count each attempt."],
    ]
  ),
  concept(
    {
      skill: ROUTES, topic: 2, prompt: "You can give one more van to one depot. The table shows a normal day. Where does it help most?",
      code: { language: "plaintext", text: `Depot       Vans   Parcels   Room in the vans   Left behind
Hosur          6       540                720             0
Salem          4       610                480           130
Mysuru         9     1,020              1,080            15
Tirupur        3       200                360             0` },
      when: "asked which depot should get an additional van",
      ask: "How would you decide between two teams that both ask for more resources?",
      explanation: "Salem has more parcels than room and leaves 130 behind each day. Mysuru is nearly full and copes, and the other two have room to spare.",
    },
    [["Salem, because it has more parcels than room every day", "chose the depot with more parcels than room", "The parcels left behind each day finally get a van of their own."]],
    [
      ["Mysuru, because it has the most parcels", "chose the depot with the most parcels", "That depot nearly copes already, while another falls further behind each day."],
      ["Tirupur, because it has the fewest vans", "chose the depot with the fewest vans", "The van would stand half empty at a place with room to spare."],
      ["Hosur, because nothing is left behind there and the team clearly works well", "chose the depot that leaves nothing behind", "Good work would be rewarded with something it has no use for."],
    ]
  ),
  concept(
    { skill: ROUTES, topic: 1, prompt: "A colleague plans every van for exactly 100 percent of the driver's shift. What is the problem?", when: "asked about routes that fill each shift to the last minute", ask: "How much room do you leave in a plan, and how do you defend it?", explanation: "Traffic, a customer who is not there or a flat tyre happens every day. A plan without any room turns each one into late deliveries." },
    [["Any small delay makes the rest of the route late", "saw that any small delay would spoil the rest of the round", "A little spare time keeps the promises made to the last customers."]],
    [
      ["None, because every empty minute costs money", "found no fault because empty minutes cost money", "The saving would be spent on overtime and second attempts."],
      ["The drivers finish early and are paid for doing nothing", "feared that drivers would finish early", "A full route ends late on most days, so the wrong risk was seen."],
      ["The planning program cannot work out a full shift correctly, so the times it prints are wrong", "blamed the program for wrong times", "A new program would print the same tight plan."],
    ]
  ),
  concept(
    { skill: "Planning shifts", topic: 0, prompt: "Tomorrow 1,800 parcels must be sorted. One person sorts 60 an hour, and a shift has 5 hours of sorting. How many people do you need?", when: "asked how many people a sorting shift needs", ask: "How do you work out how many people a day needs?", explanation: "One person sorts 300 in a shift. 1,800 divided by 300 is 6." },
    [["6 people", "worked out what one person sorts in a shift and divided", "The hall is staffed for the work there is, and the vans leave on time."]],
    [
      ["30 people", "divided by the output of a single hour", "Many more people would be called in than there is work for."],
      ["5 people", "took the hours of the shift for the number of people", "One pair of hands would be missing, and the last parcels would stay."],
      ["12 people", "doubled the number without a reason", "Half of the team would stand idle all evening."],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 2, prompt: "A depot head asks how many parcels to expect on Friday. Which answer helps her plan best?", when: "asked by a depot head how much to expect on a certain day", ask: "How do you tell somebody that a forecast is uncertain and still help them?", explanation: "The likely number tells her what to plan for, and the range tells her how much to keep ready. One without the other leaves her guessing." },
    [["\"About 980, and very likely between 900 and 1,060.\"", "gave a likely figure and the range around it", "The depot head can staff for the usual case and prepare for the high one."]],
    [
      ["\"983.\"", "gave one exact figure without a range", "It would be taken as certain, and a normal difference would look like a failure."],
      ["\"It is hard to say, because many things can happen between now and Friday.\"", "said that it was too early to tell", "The depot head would have to guess without the data that planning has."],
      ["\"At least 500.\"", "gave a very low figure that is sure to be passed", "The depot would be unprepared, although nobody could call the forecast wrong."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 3, prompt: "Tomorrow route 7 starts at 6:30 in place of 7:00. Which message do you send to its driver?", when: "asked to tell a driver about an earlier start", ask: "Show us how you would announce a change that affects somebody's morning.", explanation: "It says what changes, for when, why, and what to do if it does not work. The driver can answer in a word." },
    [["\"Route 7 starts at 6:30 tomorrow, not 7:00, because of the road closure. Please reply if you cannot make it.\"", "wrote the new time, the reason and what to do if it does not suit", "The driver sets the alarm and planning knows early about any problem."]],
    [
      ["\"Please note that there have been certain changes to tomorrow's schedule. Kindly check the updated plan on the portal and act accordingly.\"", "wrote formally about certain changes in the schedule", "The driver might only find the earlier start when it had already passed."],
      ["\"Be early tomorrow.\"", "asked the driver to be early without a time", "Early means something different to everybody, and the van leaves at one time."],
      ["\"New plan attached.\"", "attached the new plan without a remark", "An unopened file would leave a loaded van without its driver."],
    ]
  ),
  concept(
    { skill: "Measuring a plan", topic: 3, prompt: "A month later you want to know whether your new route plan is better. Which figures tell you?", when: "asked how to judge a new route plan after some weeks", ask: "How did you find out whether a change of yours had worked?", explanation: "Customers care about the time that was promised and the company about the hours it takes. The other two describe the plan and not its result." },
    [
      ["The share of deliveries made in the promised time", "measured how often the promised time was kept", "The plan is judged by what customers notice."],
      ["The hours the routes really took, against the plan", "compared the hours really driven with the planned ones", "It comes to light whether the plan fits the streets or only the screen."],
    ],
    [
      ["The number of routes you drew", "counted the routes that had been drawn", "A long list of routes can still bring late parcels."],
      ["How tidy the routes look on the map", "judged the look of the routes on the map", "Neat lines tell nothing about traffic or closed gates."],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-planning-flood",
    "Rain at five in the morning",
    "It is 5:10 am. The main road out of the Chennai depot is under water and will stay closed until about noon. Fourteen vans leave at 7:00. Three of them, with 160 parcels in all, use that road. There is another road that takes 50 minutes longer. Among the 160 parcels are 12 for hospitals.",
    [
      {
        skill: ROUTES, topic: 1, prompt: "What do you do first?",
        when: "with a flooded road shortly before the vans leave",
        ask: "Tell us about a morning when the plan broke. What did you save first?",
        explanation: "Eleven vans are not touched and should leave as planned. The hospitals cannot wait, so their parcels go first on the longer road.",
        options: [
          ["strongest", "Let the 11 other vans go as planned, and put the 12 hospital parcels in one van on the longer road", "let the unaffected vans go and sent the hospital parcels ahead by the longer road", "Most customers notice nothing, and the most urgent goods are on their way."],
          ["acceptable", "Send all three vans over the longer road and let the other eleven go", "sent all affected vans by the longer road", "Everything moves, though the hospitals wait their usual turn."],
          ["weak", "Work out all fourteen routes again so that the delay is shared equally between them", "planned all routes again to share the delay", "Customers on dry roads would get late parcels as well."],
          ["harmful", "Tell the three drivers to try the closed road and see", "told the drivers to try the closed road", "A van in deep water costs far more than a late parcel."],
        ],
      },
      {
        skill: ROUTES, topic: 0, prompt: "One of the three drivers has a shift of 8 hours, and the route was planned for 7 hours and 30 minutes. With the longer road there and back, what follows?",
        when: "with a detour that no longer fits into the driver's shift",
        ask: "How do you decide what to take off a plan that has become too long?",
        explanation: "The detour adds 100 minutes, and only 30 are free. About 70 minutes of stops have to move to another van or another day.",
        options: [
          ["strongest", "It is 70 minutes too long, so take stops off and give them to a van with room", "worked out how far it runs over and moved those stops to another van", "The driver is home on time and the stops are still served."],
          ["acceptable", "It is too long, so ask another driver to be ready to help in the afternoon", "saw the problem and asked another driver to stand by", "Help is at hand, but nobody knows yet how much of it is needed."],
          ["weak", "It fits, because the detour adds only 50 minutes", "counted the detour in one direction only", "The gap would show in the afternoon, when no van is free."],
          ["harmful", "The driver can make it by leaving out the breaks", "planned to leave out the driver's breaks", "A tired driver on wet roads is a danger to everybody."],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "Forty customers will get their parcels in the afternoon in place of the morning. When and how do they hear about it?",
        when: "with deliveries moving from the morning to the afternoon",
        ask: "When did you last have to give customers bad news early? How did you do it?",
        explanation: "A customer told at 6:30 can still change the day. The same words at noon only confirm that nobody came.",
        options: [
          ["strongest", "By message at 6:30, with the new time and a way to choose another day", "wrote to them before the day began, with a new time and a choice", "People can still change their plans, and fewer doors stay closed."],
          ["acceptable", "By phone in the course of the morning, starting with those who were due first", "called them one after another during the morning", "A personal call is kind, but the last ones hear it after waiting for hours."],
          ["weak", "On the tracking page, for those who look", "updated the tracking page and nothing else", "Those who do not look would stay at home for nothing."],
          ["harmful", "Not at all, since everybody can see that it is raining and will understand", "told nobody because the rain was obvious", "Seeing rain does not tell a customer when the parcel comes."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "In the afternoon all is delivered. The rains last two more months. What do you do with what you have learned?",
        when: "with the day saved and many more weeks of rain ahead",
        ask: "What did you prepare after a difficult day so that the next one was easier?",
        explanation: "The road will flood again. A plan that is ready and a rule for who decides save the hour that was lost this morning.",
        options: [
          ["strongest", "Prepare second routes for the roads that flood, and agree who decides and by what time", "prepared second routes and settled who decides and by when", "The next flood costs minutes, because the thinking is already done."],
          ["acceptable", "Write down what happened this morning and send it to the depot head", "wrote a report on the morning for the depot head", "The facts are kept, but the next flood would find no plan ready."],
          ["weak", "Check the weather every evening from now on", "decided to watch the weather each evening", "The rain would be known in advance and the routes would still be missing."],
          ["harmful", "Plan all Chennai routes with 50 more minutes until the end of the year", "added the detour time to all routes for months", "Dry days would lose an hour in every van."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-planning-sale",
    "The sale weekend",
    "An online shop, your largest customer, has a sale from Friday to Sunday. Last year's sale brought 2.4 times the usual parcels. This year the shop says to expect \"about double\". A usual day is 1,000 parcels, and the depot can handle 1,600. Extra staff must be booked by Tuesday and cost 90,000 rupees for the three days.",
    [
      {
        skill: FORECAST, topic: 1, prompt: "What do you plan for?",
        when: "with two sources pointing to a sale far above the depot's room",
        ask: "How do you plan when two sources give you different figures?",
        explanation: "Both sources point to more than the depot can handle. Planning between 2,000 and 2,400 fits what is known; one number alone would pretend to know more.",
        options: [
          ["strongest", "Between 2,000 and 2,400 a day, and staff for about 2,200", "planned for a range from both sources and staffed for the middle", "The depot is ready for the likely case and warned about the high one."],
          ["acceptable", "2,000 a day, since the shop knows its own sale best", "took the customer's own estimate as it was", "The estimate is sensible, although last year's sale went well beyond it."],
          ["weak", "1,000 a day, and see on Friday how it goes", "planned a usual day and waited to see", "Parcels would pile up on the first day with nobody left to call in."],
          ["harmful", "1,600 a day, since the depot cannot handle more than that in any case", "planned only for what the depot can handle", "The extra parcels would come anyway and find no hands."],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "Your lead hesitates over the 90,000 rupees. What do you put in front of her?",
        when: "with the lead unsure about paying for additional staff",
        ask: "How have you convinced somebody to spend money? What did you show?",
        explanation: "She decides between two costs. Showing what happens without the staff, in parcels, lets her weigh them.",
        options: [
          ["strongest", "Without it, 400 to 800 parcels a day stay behind. With it, nearly all leave the same day.", "showed what stays behind each day with and without the staff", "The lead can weigh the cost against customers left waiting."],
          ["acceptable", "Last year's figures for the three days, so that she can see how busy it was", "showed the figures of the previous sale", "They prove how busy it was, but the lead must draw the conclusion alone."],
          ["weak", "That the team is worried about the weekend and would feel much better with some more people", "spoke of a team worried about the weekend", "A feeling is easily set aside when a budget is being discussed."],
          ["harmful", "That 3,000 parcels a day are certain, so that she agrees", "claimed a volume higher than any source supports", "Once found out, the next honest forecast would not be believed."],
        ],
      },
      {
        skill: FORECAST, topic: 3, prompt: "By Friday noon 900 parcels have come in. On a usual day it is 450 by that time. What do you conclude?",
        when: "with twice the usual volume in by midday on the first sale day",
        ask: "How do you check during the day whether a forecast is holding?",
        explanation: "Twice the usual by noon points to about 2,000 by evening, which is inside the plan. It is early, so the next look matters.",
        options: [
          ["strongest", "It points to about 2,000, inside the plan. Look again at 3 pm.", "read it as within the plan and set a time for another look", "The staff stay calm and a late surge would still be seen in time."],
          ["acceptable", "It is going well so far, so carry on with the plan as it is", "was content that the day was going well", "The conclusion is right, but without a reason nobody knows what to watch."],
          ["weak", "900 is less than 2,200, so the forecast was wrong", "took half a day's figure for the whole day", "The forecast would be dropped just as it was proving right."],
          ["harmful", "Send the extra staff home, since the depot can handle 900 parcels without them", "sent the additional staff home at midday", "The evening parcels would meet a half-empty hall."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-planning-drivers",
    "A shorter route the drivers do not want",
    "Your new plan for Pune saves 40 minutes for each van on paper. After three days the drivers ask for the old one back. They say that two streets on the new route are blocked by a market until 10 am. The program does not know about the market.",
    [
      {
        skill: ROUTES, topic: 1, prompt: "What do you do?",
        when: "with drivers reporting a market that blocks the new route in the morning",
        ask: "Tell us about somebody on the ground who knew better than your plan.",
        explanation: "The drivers know something the program does not. Their information makes the plan better; it does not make it wrong as a whole.",
        options: [
          ["strongest", "Ask them which streets and hours, change the plan to reach those after 10, and keep the rest", "asked for the streets and hours and changed only that part of the plan", "The drivers' knowledge is used and most of the saved time stays."],
          ["acceptable", "Go back to the old plan for now and look at the new one again when there is time", "went back to the old route for the moment", "The drivers are heard, but the saving is lost with no date for a new attempt."],
          ["weak", "Ask them to give the new plan two more weeks", "asked the drivers to try it for longer", "The market would block the same streets every morning in the meantime."],
          ["harmful", "Tell them that the program has worked it out and the plan stays", "insisted on the route from the program", "Drivers would stop reporting what they see, and planning would go blind."],
        ],
      },
      {
        skill: ROUTES, topic: 0, prompt: "How do you find out whether the changed plan really saves time?",
        when: "with a changed plan whose saving still has to be proved",
        ask: "Which before and after comparison have you made, and was it a fair one?",
        explanation: "The same vans on the same days of the week, before and after, leave the plan as the main difference.",
        options: [
          ["strongest", "Compare the hours the same routes really took, for two weeks before and two weeks after", "compared the hours really driven on the same routes before and after", "The result holds up when somebody asks whether it was only a good week."],
          ["acceptable", "Ride along on one of the vans for a day and take the time at each stop", "rode along on one van for a day", "Much is learned about the stops, though one day cannot speak for all."],
          ["weak", "Look at the time that the program shows for the new plan", "read the time from the planning program", "The program would be asked to mark its own work."],
          ["harmful", "Take the best day of the new plan and the worst of the old", "set the best new day against the worst old one", "A saving would be reported that nobody sees in the wages."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "The plan now saves 25 minutes and not 40. Your report is due. What do you write?",
        when: "with a saving smaller than the first plan had promised",
        ask: "Tell us about a result that was lower than you had announced.",
        explanation: "25 minutes is a good result and it is true. Saying what changed also explains to others what to ask the drivers first.",
        options: [
          ["strongest", "It saves 25 minutes. The first plan promised 40 and did not know about the market.", "reported the real saving and why the first estimate had been higher", "The figure can be relied on, and the next planner asks the drivers first."],
          ["acceptable", "It saves 25 minutes for each van and each day in Pune", "reported the real saving without the reason", "The figure is honest, while others may repeat the same oversight."],
          ["weak", "It saves time, and further savings can be expected in the months that are to come", "spoke of savings without naming them", "Leadership would suspect that the plan had failed."],
          ["harmful", "It saves 40 minutes, as planned", "reported the promised saving as achieved", "The missing hours would soon show in the wage bill."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-planning-two-numbers",
    "Two reports, two numbers",
    "Your report says that 94 percent of last week's deliveries were on time. The customer service team reports 88 percent for the same week. Both go to the same meeting tomorrow at 9 am. Your query leaves out deliveries that were moved to another day at the customer's request.",
    [
      {
        skill: SQL, topic: 0, prompt: "What do you do today?",
        when: "with two teams bringing different figures to the same meeting",
        ask: "How did you prepare for a meeting in which your number would be questioned?",
        explanation: "The two teams probably count different things. Finding that out takes one conversation and is worth more than being right.",
        options: [
          ["strongest", "Compare the two definitions with customer service, and find which deliveries differ", "compared definitions with the other team and looked for the deliveries that differ", "The meeting can talk about late parcels and not about whose figure is right."],
          ["acceptable", "Run your query again, and check each condition in it to be sure of the 94 percent", "checked the own query once more and nothing else", "Any slip in the query is ruled out, but the real cause lies in the definitions."],
          ["weak", "Bring both numbers to the meeting and let the others discuss it", "brought both numbers and left the question to the meeting", "A room full of managers would spend its time on a matter for two people."],
          ["harmful", "Change your query until it says 88", "changed the query until the figures agreed", "The number would match and nobody could say what it measures."],
        ],
      },
      {
        skill: SQL, topic: 2, prompt: "Customer service counts moved deliveries as late. With those, your number is 88 too. What do you propose for the meeting?",
        when: "with both figures explained by one difference in counting",
        ask: "How do you get two teams to agree on what a word means?",
        explanation: "Both numbers are right and answer different questions. One agreed definition, with the other shown beside it, ends the doubt.",
        options: [
          ["strongest", "One agreed definition from now on, and the moved deliveries shown on a line of their own", "proposed one definition and a separate line for moved deliveries", "The figure is the same everywhere, and nothing disappears behind it."],
          ["acceptable", "Show both numbers every week, each with a note on how it was counted", "proposed showing both figures with notes", "Everybody can follow it, but the question of which one counts returns every week."],
          ["weak", "Use 94, since your team owns the report", "insisted on the planning figure because planning owns the report", "Customer service would go on publishing its own, and the doubt would stay."],
          ["harmful", "Use 94 and do not mention the moved deliveries, as nobody in the meeting has asked about them", "used the higher figure and kept quiet about the difference", "When it came out, every other figure in the report would be doubted."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-planning-same-day",
    "Just one more stop",
    "At 10 am a sales colleague calls. An important customer wants a delivery today by 1 pm. The nearest van has 9 stops left before 1 pm, all of them promised. The extra stop would take 35 minutes.",
    [
      {
        skill: "Weighing requests", topic: 2, prompt: "What do you answer?",
        when: "with sales asking for a stop that would delay promised deliveries",
        ask: "How do you answer an urgent request that would hurt other people's plans?",
        explanation: "Each of the nine was given a promise as well. Looking for a way that breaks none of them, and naming the cost if there is none, lets the right person decide.",
        options: [
          ["strongest", "You will look for a van with room and call back in ten minutes, with what it would cost if there is none", "offered to look for room and to call back soon with the cost", "Sales gets a real answer quickly and no promise is broken unknowingly."],
          ["acceptable", "Today will not work without making others late, but tomorrow at 9 am is possible", "declined for the day and offered the next morning", "The other customers are safe, though a van with room may have been overlooked."],
          ["weak", "Sales should not promise what planning has not agreed to", "told sales not to promise without asking planning", "The point is fair, but the customer still has no delivery."],
          ["harmful", "Yes, and the nine other customers will simply get theirs a little later", "agreed and let the other customers wait", "Several customers would pay for a favour done to one."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-planning-hours",
    "Eleven hours",
    "Two drivers are ill. To deliver everything, one of the others would have to drive for 11 hours. The company's limit is 9 hours. The driver says, \"I can do it, I have done it before.\" 70 parcels would otherwise wait until tomorrow.",
    [
      {
        skill: "Working safely", topic: 1, prompt: "What do you do?",
        when: "with drivers ill and one colleague offering to drive beyond the limit",
        ask: "Tell us about a time when you kept to a safety rule although it cost something.",
        explanation: "The limit protects the driver and everyone on the road, and a person who is willing is just as tired. Seventy late parcels can be put right.",
        options: [
          ["strongest", "Plan him for 9 hours, choose which parcels wait, and tell those customers today", "kept to the limit, chose which parcels wait and told those customers", "Nobody is put in danger, and the customers can plan for the next day."],
          ["acceptable", "Plan him for 9 hours and leave whatever does not fit for tomorrow", "kept to the limit and left over whatever did not fit", "The road stays safe, but an urgent parcel may be among those left."],
          ["weak", "Ask the depot head to allow 11 hours just for today", "asked the depot head to allow the longer day", "The risk would be the same with a signature under it."],
          ["harmful", "Let him drive for 11 hours, since he has offered to and knows the route better than anybody", "let the willing driver do the long day", "Being willing does not keep a tired driver awake."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-planning-gap",
    "Salem sent nothing",
    "Every evening the depots send their volumes, and at 7 pm you send the plan for the next day. At 6:40 pm Salem's figure is missing and nobody answers the phone. Salem usually has about 600 parcels.",
    [
      {
        skill: OWNERSHIP, topic: 3, prompt: "What do you do?",
        when: "with one depot silent just before the daily plan is due",
        ask: "What do you do when one figure is missing and everybody waits for the rest?",
        explanation: "The other depots need the plan at seven. A usual figure, marked as an estimate, lets the work start and tells everybody what is not certain.",
        options: [
          ["strongest", "Send the plan at 7 with 600 for Salem, marked as an estimate, and correct it when they answer", "sent the plan on time with a usual figure marked as an estimate", "The depots can start, and everybody knows which figure may still change."],
          ["acceptable", "Send the plan for the other depots at 7, and Salem's when the figure comes", "sent the plan on time without the silent depot", "The others can start, but that depot begins the morning with nothing."],
          ["weak", "Hold the plan back for all of the depots until Salem has answered", "held back the plan for all depots", "Many teams would lose their evening because of one missing call."],
          ["harmful", "Put in 600 and say nothing", "filled in a usual figure and did not mention it", "Vans would be booked on a guess that looks like a report."],
        ],
      },
    ]
  ),
]);
