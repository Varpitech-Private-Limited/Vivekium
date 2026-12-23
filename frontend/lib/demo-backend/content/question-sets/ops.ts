import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

/** Operations Planner, Junior. */
export const OPS: Paper = {
  conceptual: [
    ask("Route planning", "What usually limits a delivery route in a city first?", "The hours in which customers can receive goods", "A van can be half empty and still run out of time.", ["The range of the van on one tank"]),
    ask("Route planning", "Two depots can serve the same area. What decides which one should?", "The cost of the whole route, including the way back", "The distance to the first stop says little about the full day.", ["Which depot is nearer to the first customer"]),
    ask("Route planning", "Which of these belong in the cost of a route? Choose every correct answer.", ["Driver hours, waiting included", "Fuel and tolls", "Deliveries that fail and are repeated"], "Each of the three grows with a poor plan.", ["The price of the goods on board"]),
    ask("Route planning", "A route has twelve stops and is late every day after the ninth. What do you change first?", "Look at the stop times of the first nine and correct the plan to what they really take", "The plan is wrong early in the day and the delay adds up.", ["Move the last three stops to another day"]),
    ask("Route planning", "Why keep some spare capacity in a daily plan?", "To take in orders and faults that nobody could foresee", "A plan without slack breaks at the first surprise.", ["To give drivers a shorter day"]),
    ask("Forecasting", "Last week was a festival. Which figure is the best base for next week?", "The same weekday in ordinary weeks", "A festival week says little about an ordinary one.", ["Last week's volume"]),
    ask("Forecasting", "A forecast is always ten in a hundred too high. What is that called, and what helps?", "Bias, which can be corrected by comparing forecast and actual each week", "A steady error in one direction can be measured and removed.", ["Noise, which cannot be reduced"]),
    ask("Forecasting", "Which of these make a forecast more useful to a depot? Choose every correct answer.", ["A likely range beside the figure", "The day by which the depot must decide", "What changed since the last one"], "The depot can plan for the range and act in time.", ["Two decimal places"]),
    ask("Forecasting", "A new customer has no history. How do you plan its first month?", "Start from the contract and a similar customer, and correct it every week", "A stated guess that is corrected beats a figure with no basis.", ["Leave it out until there is data"]),
    ask("Forecasting", "Which error costs more in a cold store, too high or too low?", "It depends on the cost of waste against the cost of a missed order, so both must be known", "The right plan leans towards the cheaper error.", ["Too high, because goods are always wasted"]),
    ask("SQL", "You need parcels for each depot in March. Which clause makes one row for each depot?", "GROUP BY depot", "It collects the rows of each depot before they are counted.", ["ORDER BY depot"]),
    ask("SQL", "What does this query show?", "Depots that sent more than five hundred parcels", "HAVING filters the groups after they are counted.", ["Parcels that weigh more than five hundred"], {
      language: "sql",
      text: "SELECT depot, COUNT(*) AS parcels\nFROM shipments\nGROUP BY depot\nHAVING COUNT(*) > 500;",
    }),
    ask("SQL", "You want every depot in the result, even those without parcels. Which join do you use?", "A left join from depots to parcels", "It keeps each depot and leaves the parcel side empty.", ["An inner join between the two"]),
    ask("SQL", "Which of these can make a count wrong? Choose every correct answer.", ["The same parcel recorded twice", "Cancelled parcels left in", "A date stored in another time zone"], "Each one adds or moves rows without any error.", ["The order of the columns"]),
    ask("SQL", "A planner needs yesterday's figures every morning. What is the safest form?", "A saved query that works out yesterday's date by itself", "Nobody has to change the date, so nobody can forget it.", ["A query in which the date is typed each day"]),
  ],
  cases: [
    {
      title: "Six vans, seven routes",
      situation:
        "At six in the morning one of seven vans at the Chennai depot does not start. All seven routes are loaded. Three routes serve shops that open at nine, and one route carries medicine for two clinics.",
      parts: [
        part("Route planning", "execution", "Replanning in the first hour", "What do you do?", [
          "Protect the clinic route, split the lightest route among vans that pass nearby, and call the shops that will be late",
          "Send six routes and run the seventh when a van is back",
          "Hire a van and wait for it to arrive",
        ], "The most important goods go on time and few customers are late."),
        part("Clear writing", "stakeholders", "Telling customers in time", "What do the shops on the split route hear?", [
          "Give each shop its new time before the van leaves, and a number to call",
          "Tell them that there may be delays today",
          "Tell them after the delivery what happened",
        ], "A shop can plan its staff around a time."),
        part("Forecasting", "sustain", "Planning for the next breakdown", "What do you put in place afterwards?", [
          "Keep a written plan for one missing van at each depot, and agree a hire firm that answers at six",
          "Ask for an eighth van",
          "Service the vans more often",
        ], "A missing van will happen again, and a ready plan makes it ordinary."),
      ],
    },
    {
      title: "The festival peak",
      situation:
        "Two weeks before a festival, volume usually rises by two thirds. Last year the depots hired too late and forty thousand parcels waited. This year the sales team says that it expects more than ever, without a figure.",
      parts: [
        part("Forecasting", "depth", "Building a forecast from weak inputs", "How do you make a figure?", [
          "Start from the last three festivals, add the customers won since, and give a low and a high case",
          "Take last year's peak and add a tenth",
          "Ask sales for a figure and use it",
        ], "The figure rests on what happened, and the range shows what is not known."),
        part("Forecasting", "impact", "Turning a forecast into a decision", "The two cases differ by a third. What do you tell the depots?", [
          "Hire for the low case now, and agree the date and the sign that release the extra staff",
          "Hire for the high case to be safe",
          "Hire for the middle of the two",
        ], "The depots spend early only on what is nearly certain."),
        part("Route planning", "leadership", "Bringing depots along", "One depot lead refuses to plan for the peak because last year's figure was wrong. What do you do?", [
          "Go through last year's miss with the lead, show what is different, and agree the sign that both will watch",
          "Ask the head of planning to instruct the depot",
          "Plan without that depot",
        ], "The lead's doubt has a reason, and answering it wins the plan."),
      ],
    },
    {
      title: "A cheaper route that nobody drives",
      situation:
        "The planning tool suggests a route that is shorter by nine kilometres. After three weeks the drivers still take the old one. They say that the new road is blocked by the market each morning.",
      parts: [
        part("Route planning", "sector", "Learning from people on the road", "What do you do with the drivers' point?", [
          "Ride the route once at the usual time, and enter the market hours in the tool",
          "Ask the drivers to follow the tool for one more week",
          "Go back to the old route",
        ], "The tool is only as good as what it knows of the road."),
        part("SQL", "model", "Checking a saving that was promised", "How do you test whether the new route saves money?", [
          "Compare the hours and failed deliveries of both routes on the same weekdays",
          "Compare the kilometres of both routes",
          "Ask the drivers which one they like",
        ], "The customer and the driver pay in time, not in distance."),
        part("SQL", "agenda", "Choosing the next improvement", "You have time to improve one thing this month. How do you choose?", [
          "List the routes by what they lose each week, and take the one where a change is in your hands",
          "Take the longest route",
          "Take the route with the most complaints",
        ], "The choice follows the loss and what can be changed."),
      ],
    },
    {
      title: "Two depots become one",
      situation:
        "The company will close a small depot in eight weeks and serve its area from a larger one. You are asked for a plan. The small depot has fourteen drivers, forty daily stops and two customers who collect goods themselves.",
      parts: [
        part("Route planning", "delivery", "Planning a move in stages", "How do you order the move?", [
          "Move the routes in groups, begin with the easiest, and keep the small depot open until the last group has run well",
          "Move everything on one weekend",
          "Move the hardest routes first while there is time",
        ], "Each group teaches something before the next one moves."),
        part("Forecasting", "scale", "Testing whether capacity is there", "What do you check at the larger depot?", [
          "Check the busiest hour at the loading doors with both volumes together",
          "Check the total floor space",
          "Check the number of vans",
        ], "Doors at the busiest hour are what run out first."),
        part("SQL", "stage", "Seeing who is affected by growth", "Which customers do you look at one by one?", [
          "Look at the two that collect themselves and at any whose delivery time would change",
          "Look at the ten largest",
          "Look at none, because the service stays the same",
        ], "Those customers feel the change, whatever their size."),
      ],
    },
    ...earlyCareer("SQL", "Route planning", { owns: "Ownership", writes: "Clear writing" }),
  ],
  coding: [],
};
