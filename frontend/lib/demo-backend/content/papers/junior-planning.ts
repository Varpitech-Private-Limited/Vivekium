// Junior planning: routes, shifts, forecasts and the numbers behind them.
// Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const ROUTES = "Route planning";
const FORECAST = "Forecasting";
const SQL = "SQL";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_PLANNING = buildPaper("junior-planning", "Operations Planning, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: ROUTES, topic: 0, prompt: "A driver works 450 minutes. The driving between stops takes 90 minutes in all, and each stop takes 6 minutes. How many stops fit into the shift?", explanation: "After the driving, 360 minutes are left. At 6 minutes a stop that is 60 stops." },
    [["60 stops", "Takes the driving off before dividing"]],
    [
      ["75 stops", "Forgets the driving"],
      ["90 stops", "Mixes up the driving time with the stops"],
      ["54 stops", "Takes the time for the stops off twice"],
    ]
  ),
  concept(
    { skill: ROUTES, topic: 0, prompt: "A van can carry 1,000 kg and has room for 8 cubic metres. Each box weighs 10 kg and takes 0.125 cubic metres. How many boxes fit?", explanation: "By weight 100 boxes would do, and by room only 64. The smaller limit decides." },
    [["64 boxes", "Finds the limit that is reached first"]],
    [
      ["100 boxes", "Looks at the weight only"],
      ["164 boxes", "Adds two limits together"],
      ["82 boxes", "Takes the middle of two limits"],
    ]
  ),
  concept(
    { skill: ROUTES, topic: 1, prompt: "You plan tomorrow's routes for a depot you do not know. What do you need before you draw the first one?", explanation: "The hours in which customers can receive and what each van can carry decide whether a route works at all. The other two change nothing about it." },
    [
      ["The hours in which each customer can take a delivery", "Knows what makes a route fail at the door"],
      ["What each van can carry", "Knows what makes a route fail at the depot"],
    ],
    [
      ["Last year's fuel price in the city", "Collects something that does not change the plan"],
      ["The order in which the drivers joined the company", "Collects something that does not change the plan"],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 0, prompt: "The last four Mondays had 410, 430, 400 and 440 parcels. There is no trend and no holiday. What is a sensible forecast for next Monday?", explanation: "Without a trend, the average of recent Mondays is the best guess: 1,680 divided by 4 is 420." },
    [["420 parcels", "Uses the average where nothing points up or down"]],
    [
      ["440 parcels, since that was the last one", "Lets one day decide"],
      ["470 parcels, since it rose by 40 and then a little more", "Sees a trend in ordinary change"],
      ["400 parcels, to be careful", "Takes the lowest day for the usual one"],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 0, prompt: "Sundays are always quiet and Mondays always busy. To judge whether today, a Monday, is unusual, what do you compare it with?", explanation: "The day of the week explains most of the difference. Only other Mondays show what is normal for a Monday." },
    [["The Mondays of the last few weeks", "Compares like with like"]],
    [
      ["Yesterday, because it is the most recent day there is", "Compares a busy day with a quiet one"],
      ["The average of all days of the year", "Mixes seven kinds of day"],
      ["The busiest day of last month", "Compares with an exception"],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 1, prompt: "Your forecast was above the real number on nine of the last ten days, by about 8 percent each time. What does this tell you?", explanation: "Errors that fall on both sides are ordinary. Errors that always fall on the same side can be corrected." },
    [["The method aims too high and can be corrected", "Tells a lean from chance"]],
    [
      ["The forecast is as good as it can be, because the error is small", "Accepts an error that could be removed"],
      ["The depots handled fewer parcels than they should", "Blames the facts for not fitting"],
      ["Ten days are never enough to say anything about a forecast", "Ignores a very clear pattern"],
    ]
  ),
  concept(
    { skill: SQL, topic: 0, prompt: "The table `deliveries` has one row for each delivery, with the columns `depot` and `day`. Which query gives the number of deliveries by depot for 3 June?", explanation: "The condition picks the day, the grouping makes one row for each depot, and the count gives the deliveries in it.", },
    [["`SELECT depot, COUNT(*) FROM deliveries WHERE day = '2026-06-03' GROUP BY depot`", "Can filter, group and count"]],
    [
      ["`SELECT depot, day FROM deliveries ORDER BY depot`", "Lists the rows without counting them"],
      ["`SELECT COUNT(depot) FROM deliveries WHERE day = '2026-06-03'`", "Gives one number for all depots together"],
      ["`SELECT DISTINCT depot FROM deliveries WHERE day = '2026-06-03' ORDER BY depot DESC`", "Lists which depots worked, not how much"],
    ]
  ),
  concept(
    { skill: SQL, topic: 1, prompt: "You need a list of all depots with yesterday's deliveries, and a zero for those with none. Which join keeps the depots with none?", explanation: "A left join keeps every row of the first table, even when nothing matches. An inner join would drop exactly the depots you need to see." },
    [["`depots LEFT JOIN deliveries`", "Keeps what has no match"]],
    [
      ["`depots INNER JOIN deliveries`", "Loses the depots with no deliveries"],
      ["`deliveries LEFT JOIN depots`", "Starts from the table that lacks them"],
      ["`depots CROSS JOIN deliveries`, with every row paired with every other", "Pairs everything with everything"],
    ]
  ),
  concept(
    {
      skill: SQL, topic: 1, prompt: "This query says 5,300 deliveries. The depots counted 4,800. The table `attempts` has one row for each try at the door. What is wrong?",
      code: { language: "sql", text: `SELECT COUNT(*)
FROM deliveries d
JOIN attempts a ON a.delivery_id = d.id;` },
      explanation: "A delivery that needed two tries appears twice after the join. Counting each delivery once gives the right number.",
    },
    [["Deliveries with several attempts are counted several times", "Knows what a join does to the number of rows"]],
    [
      ["Deliveries without an attempt are missing from the count", "Would make the number smaller"],
      ["The depots forgot 500 deliveries", "Trusts the query over the people at the door"],
      ["`COUNT(*)` adds a row for each column in the table", "Has a wrong idea of what a count does"],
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
      explanation: "Salem has more parcels than room and leaves 130 behind each day. Mysuru is nearly full and copes, and the other two have room to spare.",
    },
    [["Salem, because it has more parcels than room every day", "Compares the load with the room"]],
    [
      ["Mysuru, because it has the most parcels", "Looks at the size and not at the need"],
      ["Tirupur, because it has the fewest vans", "Looks at the vans and not at the work"],
      ["Hosur, because nothing is left behind there and the team clearly works well", "Rewards the depot that needs it least"],
    ]
  ),
  concept(
    { skill: ROUTES, topic: 1, prompt: "A colleague plans every van for exactly 100 percent of the driver's shift. What is the problem?", explanation: "Traffic, a customer who is not there or a flat tyre happens every day. A plan without any room turns each one into late deliveries." },
    [["Any small delay makes the rest of the route late", "Plans for an ordinary day and not for a perfect one"]],
    [
      ["None, because every empty minute costs money", "Counts the cost of time and not of lateness"],
      ["The drivers finish early and are paid for doing nothing", "Expects the opposite of what happens"],
      ["The planning program cannot work out a full shift correctly, so the times it prints are wrong", "Blames the tool"],
    ]
  ),
  concept(
    { skill: "Planning shifts", topic: 0, prompt: "Tomorrow 1,800 parcels must be sorted. One person sorts 60 an hour, and a shift has 5 hours of sorting. How many people do you need?", explanation: "One person sorts 300 in a shift. 1,800 divided by 300 is 6." },
    [["6 people", "Works out one shift first"]],
    [
      ["30 people", "Divides by the hour and forgets the shift"],
      ["5 people", "Takes the hours for the people"],
      ["12 people", "Doubles the number without a reason"],
    ]
  ),
  concept(
    { skill: FORECAST, topic: 2, prompt: "A depot head asks how many parcels to expect on Friday. Which answer helps her plan best?", explanation: "The likely number tells her what to plan for, and the range tells her how much to keep ready. One without the other leaves her guessing." },
    [["\"About 980, and very likely between 900 and 1,060.\"", "Gives the number and how sure it is"]],
    [
      ["\"983.\"", "Sounds exact and hides how uncertain it is"],
      ["\"It is hard to say, because many things can happen between now and Friday.\"", "Is true and of no use"],
      ["\"At least 500.\"", "Is safe for you and useless for her"],
    ]
  ),
  concept(
    { skill: WRITING, topic: 3, prompt: "Tomorrow route 7 starts at 6:30 in place of 7:00. Which message do you send to its driver?", explanation: "It says what changes, for when, why, and what to do if it does not work. The driver can answer in a word." },
    [["\"Route 7 starts at 6:30 tomorrow, not 7:00, because of the road closure. Please reply if you cannot make it.\"", "Says what, when, why and what to do"]],
    [
      ["\"Please note that there have been certain changes to tomorrow's schedule. Kindly check the updated plan on the portal and act accordingly.\"", "Makes the driver search for the point"],
      ["\"Be early tomorrow.\"", "Leaves the time open"],
      ["\"New plan attached.\"", "Hides a changed start in a file"],
    ]
  ),
  concept(
    { skill: "Measuring a plan", topic: 3, prompt: "A month later you want to know whether your new route plan is better. Which figures tell you?", explanation: "Customers care about the time that was promised and the company about the hours it takes. The other two describe the plan and not its result." },
    [
      ["The share of deliveries made in the promised time", "Measures what the customer gets"],
      ["The hours the routes really took, against the plan", "Measures whether the plan was true"],
    ],
    [
      ["The number of routes you drew", "Counts the work and not the result"],
      ["How tidy the routes look on the map", "Judges by the look"],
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
        explanation: "Eleven vans are not touched and should leave as planned. The hospitals cannot wait, so their parcels go first on the longer road.",
        options: [
          ["strongest", "Let the 11 other vans go as planned, and put the 12 hospital parcels in one van on the longer road", "Limits the trouble and puts the urgent first"],
          ["acceptable", "Send all three vans over the longer road and let the other eleven go", "Moves everything, with the hospitals in their usual place"],
          ["weak", "Work out all fourteen routes again so that the delay is shared equally between them", "Makes eleven good routes late"],
          ["harmful", "Tell the three drivers to try the closed road and see", "Risks people and vans"],
        ],
      },
      {
        skill: ROUTES, topic: 0, prompt: "One of the three drivers has a shift of 8 hours, and the route was planned for 7 hours and 30 minutes. With the longer road there and back, what follows?",
        explanation: "The detour adds 100 minutes, and only 30 are free. About 70 minutes of stops have to move to another van or another day.",
        options: [
          ["strongest", "It is 70 minutes too long, so take stops off and give them to a van with room", "Does the sum and draws the conclusion"],
          ["acceptable", "It is too long, so ask another driver to be ready to help in the afternoon", "Sees the problem and leaves its size open"],
          ["weak", "It fits, because the detour adds only 50 minutes", "Forgets the way back"],
          ["harmful", "The driver can make it by leaving out the breaks", "Plans on the driver's rest"],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "Forty customers will get their parcels in the afternoon in place of the morning. When and how do they hear about it?",
        explanation: "A customer told at 6:30 can still change the day. The same words at noon only confirm that nobody came.",
        options: [
          ["strongest", "By message at 6:30, with the new time and a way to choose another day", "Tells them early enough to be of use"],
          ["acceptable", "By phone in the course of the morning, starting with those who were due first", "Personal, and late for many"],
          ["weak", "On the tracking page, for those who look", "Leaves it to the customer"],
          ["harmful", "Not at all, since everybody can see that it is raining and will understand", "Lets forty people wait for nothing"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "In the afternoon all is delivered. The rains last two more months. What do you do with what you have learned?",
        explanation: "The road will flood again. A plan that is ready and a rule for who decides save the hour that was lost this morning.",
        options: [
          ["strongest", "Prepare second routes for the roads that flood, and agree who decides and by what time", "Turns one bad morning into a plan"],
          ["acceptable", "Write down what happened this morning and send it to the depot head", "Keeps the knowledge and changes little"],
          ["weak", "Check the weather every evening from now on", "Notices the rain and has no plan for it"],
          ["harmful", "Plan all Chennai routes with 50 more minutes until the end of the year", "Makes every dry day slower"],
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
        explanation: "Both sources point to more than the depot can handle. Planning between 2,000 and 2,400 fits what is known; one number alone would pretend to know more.",
        options: [
          ["strongest", "Between 2,000 and 2,400 a day, and staff for about 2,200", "Uses both sources and says how sure it is"],
          ["acceptable", "2,000 a day, since the shop knows its own sale best", "Reasonable, and forgets last year"],
          ["weak", "1,000 a day, and see on Friday how it goes", "Ignores both sources"],
          ["harmful", "1,600 a day, since the depot cannot handle more than that in any case", "Fits the forecast to the wish"],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "Your lead hesitates over the 90,000 rupees. What do you put in front of her?",
        explanation: "She decides between two costs. Showing what happens without the staff, in parcels, lets her weigh them.",
        options: [
          ["strongest", "Without it, 400 to 800 parcels a day stay behind. With it, nearly all leave the same day.", "Shows both sides of the decision in numbers"],
          ["acceptable", "Last year's figures for the three days, so that she can see how busy it was", "Useful, and leaves the conclusion to her"],
          ["weak", "That the team is worried about the weekend and would feel much better with some more people", "Gives a mood in place of a reason"],
          ["harmful", "That 3,000 parcels a day are certain, so that she agrees", "Bends the figures to win"],
        ],
      },
      {
        skill: FORECAST, topic: 3, prompt: "By Friday noon 900 parcels have come in. On a usual day it is 450 by that time. What do you conclude?",
        explanation: "Twice the usual by noon points to about 2,000 by evening, which is inside the plan. It is early, so the next look matters.",
        options: [
          ["strongest", "It points to about 2,000, inside the plan. Look again at 3 pm.", "Reads the figure and keeps watching"],
          ["acceptable", "It is going well so far, so carry on with the plan as it is", "Right, without saying why"],
          ["weak", "900 is less than 2,200, so the forecast was wrong", "Compares half a day with a whole one"],
          ["harmful", "Send the extra staff home, since the depot can handle 900 parcels without them", "Gives up the room before it is needed"],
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
        explanation: "The drivers know something the program does not. Their information makes the plan better; it does not make it wrong as a whole.",
        options: [
          ["strongest", "Ask them which streets and hours, change the plan to reach those after 10, and keep the rest", "Uses what they know and keeps the gain"],
          ["acceptable", "Go back to the old plan for now and look at the new one again when there is time", "Listens, and gives up the gain"],
          ["weak", "Ask them to give the new plan two more weeks", "Puts off a problem that is already clear"],
          ["harmful", "Tell them that the program has worked it out and the plan stays", "Trusts the map over the street"],
        ],
      },
      {
        skill: ROUTES, topic: 0, prompt: "How do you find out whether the changed plan really saves time?",
        explanation: "The same vans on the same days of the week, before and after, leave the plan as the main difference.",
        options: [
          ["strongest", "Compare the hours the same routes really took, for two weeks before and two weeks after", "Compares like with like, on real hours"],
          ["acceptable", "Ride along on one of the vans for a day and take the time at each stop", "Sees much, on one route and one day"],
          ["weak", "Look at the time that the program shows for the new plan", "Asks the plan to judge itself"],
          ["harmful", "Take the best day of the new plan and the worst of the old", "Chooses the days to fit the answer"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "The plan now saves 25 minutes and not 40. Your report is due. What do you write?",
        explanation: "25 minutes is a good result and it is true. Saying what changed also explains to others what to ask the drivers first.",
        options: [
          ["strongest", "It saves 25 minutes. The first plan promised 40 and did not know about the market.", "Is honest and passes on the lesson"],
          ["acceptable", "It saves 25 minutes for each van and each day in Pune", "True, and leaves out what was learned"],
          ["weak", "It saves time, and further savings can be expected in the months that are to come", "Leaves out the number"],
          ["harmful", "It saves 40 minutes, as planned", "Reports the plan as the result"],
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
        explanation: "The two teams probably count different things. Finding that out takes one conversation and is worth more than being right.",
        options: [
          ["strongest", "Compare the two definitions with customer service, and find which deliveries differ", "Looks for the reason in what is counted"],
          ["acceptable", "Run your query again, and check each condition in it to be sure of the 94 percent", "Checks your side only"],
          ["weak", "Bring both numbers to the meeting and let the others discuss it", "Spends everybody's time on your question"],
          ["harmful", "Change your query until it says 88", "Fits the number to somebody else's"],
        ],
      },
      {
        skill: SQL, topic: 2, prompt: "Customer service counts moved deliveries as late. With those, your number is 88 too. What do you propose for the meeting?",
        explanation: "Both numbers are right and answer different questions. One agreed definition, with the other shown beside it, ends the doubt.",
        options: [
          ["strongest", "One agreed definition from now on, and the moved deliveries shown on a line of their own", "Settles it and hides nothing"],
          ["acceptable", "Show both numbers every week, each with a note on how it was counted", "Clear, and keeps two answers alive"],
          ["weak", "Use 94, since your team owns the report", "Settles it by ownership"],
          ["harmful", "Use 94 and do not mention the moved deliveries, as nobody in the meeting has asked about them", "Leaves out what the reader should know"],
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
        explanation: "Each of the nine was given a promise as well. Looking for a way that breaks none of them, and naming the cost if there is none, lets the right person decide.",
        options: [
          ["strongest", "You will look for a van with room and call back in ten minutes, with what it would cost if there is none", "Looks for a way and is honest about the price"],
          ["acceptable", "Today will not work without making others late, but tomorrow at 9 am is possible", "Honest, and looks no further"],
          ["weak", "Sales should not promise what planning has not agreed to", "Is right about the process and helps nobody"],
          ["harmful", "Yes, and the nine other customers will simply get theirs a little later", "Breaks nine promises to make one"],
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
        explanation: "The limit protects the driver and everyone on the road, and a person who is willing is just as tired. Seventy late parcels can be put right.",
        options: [
          ["strongest", "Plan him for 9 hours, choose which parcels wait, and tell those customers today", "Keeps the limit and looks after the rest"],
          ["acceptable", "Plan him for 9 hours and leave whatever does not fit for tomorrow", "Keeps the limit, and lets chance pick the parcels"],
          ["weak", "Ask the depot head to allow 11 hours just for today", "Asks somebody else to break it"],
          ["harmful", "Let him drive for 11 hours, since he has offered to and knows the route better than anybody", "Trades safety for seventy parcels"],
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
        explanation: "The other depots need the plan at seven. A usual figure, marked as an estimate, lets the work start and tells everybody what is not certain.",
        options: [
          ["strongest", "Send the plan at 7 with 600 for Salem, marked as an estimate, and correct it when they answer", "Keeps the time and is open about the gap"],
          ["acceptable", "Send the plan for the other depots at 7, and Salem's when the figure comes", "Keeps the time and leaves Salem without a plan"],
          ["weak", "Hold the plan back for all of the depots until Salem has answered", "Makes everybody wait for one"],
          ["harmful", "Put in 600 and say nothing", "Passes a guess off as a figure"],
        ],
      },
    ]
  ),
]);
