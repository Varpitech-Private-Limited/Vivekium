// Short pieces of code to read, for the first levels of an IT job. A paper of
// that kind asks six (backend/app/services/assessment_paper/blueprint.py), and
// one person may sit several.
import { concept, type Written } from "./types";

export const CODE_READING: Written[] = [
  concept(
    {
      skill: "TypeScript",
      prompt: "`saved` is the settings object of the page. What does `saved` hold after these lines have run?",
      code: { language: "typescript", text: "const saved = { theme: \"light\", columns: [\"id\", \"city\"] };\nconst draft = { ...saved };\n\ndraft.theme = \"dark\";\ndraft.columns.push(\"weight\");" },
      when: "shown an object that was copied with a spread and then changed",
      ask: "How do you change a copy of some data without touching the original?",
      explanation: "The spread copies one level. The theme is a value of its own in the copy, while the list of columns is still the same list in both.",
    },
    [["The light theme and three columns", "saw that the copy still shares its inner list with the original", "Changes that leak into saved data are caught before anybody loses a setting."]],
    [
      ["The light theme and two columns", "took a spread for a full copy", "A setting would change for the user without being saved by the user."],
      ["The dark theme and three columns", "took a spread for no copy at all", "Someone who reads it so would write copies that are not needed."],
      ["The dark theme and two columns", "read the effect of both lines the wrong way round", "The most common line for copying data in a web project was not understood."],
    ]
  ),
  concept(
    {
      skill: "TypeScript",
      prompt: "Which sentence about this function is true?",
      code: { language: "typescript", text: "type Payment =\n  | { kind: \"card\"; last4: string }\n  | { kind: \"cash\" };\n\nfunction label(payment: Payment): string {\n  if (payment.kind === \"cash\") return \"Cash\";\n  return \"Card \" + payment.last4;\n}" },
      when: "shown a function over a type with two shapes",
      ask: "How do you describe data in TypeScript that comes in more than one shape?",
      explanation: "The check on the kind leaves only the card shape for the last line, so the field is known to be there and no cast is needed.",
    },
    [["The last line is safe, because only a card can reach it", "saw that the check leaves only the card for the last line", "Types are used to rule out mistakes and not only to describe data."]],
    [
      ["The last line needs a cast, because cash has no `last4`", "asked for a cast that is not needed", "Casts of this kind switch off the check that would find the next mistake."],
      ["It fails while running when the payment is in cash", "expected a failure for a payment in cash", "The first line of the function was passed over in reading."],
      ["It prints an empty number when the payment is in cash", "expected an empty card number for cash", "A reader who misses an early return will look for faults in the wrong place."],
    ]
  ),
  concept(
    {
      skill: "React",
      prompt: "The list of parcels is empty. What does a user see in place of the list?",
      code: { language: "typescript", text: "function Parcels({ parcels }: { parcels: Parcel[] }) {\n  return (\n    <section>\n      {parcels.length && <ParcelTable rows={parcels} />}\n    </section>\n  );\n}" },
      when: "shown a component that hides a table when its list is empty",
      ask: "How do you show nothing, or something else, when a list is empty?",
      explanation: "The length of an empty list is the number 0. React leaves out `false` and `null` and prints a number, so the condition has to be a comparison.",
    },
    [["The digit 0", "saw that the number of rows itself would be printed", "A stray digit on a customer's screen is found in reading and not in a complaint."]],
    [
      ["Nothing, because 0 counts as false", "expected a zero to be left out like false", "The rule is right for plain JavaScript and leaves a digit on the screen here."],
      ["An empty table with its headings", "expected the table to appear without rows", "The condition in front of the table was not taken into account."],
      ["An error, because a number is not a component", "expected an error for a number", "A person who expects an error will not think of looking at the page."],
    ]
  ),
  concept(
    {
      skill: "React",
      prompt: "A user opens this page and stays on it for a minute. What does the clock show?",
      code: { language: "typescript", text: "function Clock() {\n  const [seconds, setSeconds] = useState(0);\n\n  useEffect(() => {\n    const timer = setInterval(() => setSeconds(seconds + 1), 1000);\n    return () => clearInterval(timer);\n  }, []);\n\n  return <p>{seconds} seconds</p>;\n}" },
      when: "shown a clock whose timer keeps an old value",
      ask: "Tell us about a time when code of yours worked with an old value. How did you notice?",
      explanation: "The effect runs once and remembers the seconds of that moment, which were zero. It sets one again and again until the update is written as a function of the last value.",
    },
    [["It goes to 1 and stays there", "saw that the timer remembers the first value", "A display that stands still is explained from the code within a minute."]],
    [
      ["It counts up to 60", "expected the clock to count", "The code reads well and does something else, which is the kind of fault that reaches users."],
      ["It stays at 0", "expected the clock never to move", "The first update does happen, so the search would begin in the wrong place."],
      ["It counts too fast, because timers pile up", "expected several timers to run at once", "The line that clears the timer was not seen."],
    ]
  ),
  concept(
    {
      skill: "Test automation",
      prompt: "`saveParcel` is broken and always fails. What does this check report?",
      code: { language: "javascript", text: "test(\"saves a parcel\", () => {\n  saveParcel({ weight: 4 }).then((saved) => {\n    expect(saved.id).toBeDefined();\n  });\n});" },
      when: "shown an automated check that does not wait for its result",
      ask: "How do you make sure that an automated check can fail at all?",
      explanation: "The check ends before the answer arrives, because nothing waits for it. It should return the promise or use `await`, and it is worth breaking the code once to see it fail.",
    },
    [["That it passed, because it does not wait for the answer", "saw that the check ends before the answer arrives", "A check that cannot fail is found before a team relies on it."]],
    [
      ["That it failed, because the save fails and the parcel has no id", "expected the broken save to be reported", "A team would release with a fault that its own checks were meant to stop."],
      ["That it failed, because `saved.id` is missing", "expected the comparison to be reached", "The order in which the lines run was not followed."],
      ["Nothing, because it waits for ever", "expected the check to wait for ever", "Somebody would look for a hanging program and find none."],
    ]
  ),
  concept(
    {
      skill: "Test automation",
      prompt: "Both checks pass when they run together. The second one fails when it runs alone. Why?",
      code: { language: "python", text: "cart = []\n\ndef test_add_one():\n    cart.append(\"box\")\n    assert len(cart) == 1\n\ndef test_add_another():\n    cart.append(\"envelope\")\n    assert len(cart) == 2" },
      when: "shown two automated checks that share a list",
      ask: "How do you keep one automated check from depending on another?",
      explanation: "The list lives outside both checks, so the second one counts on what the first left in it. Each check should make its own cart.",
    },
    [["It needs the box that the first check left in the cart", "saw that one check lives on what the other left behind", "Checks that stand on their own can run in any order and on several machines."]],
    [
      ["An envelope is not counted as an item", "looked for the reason in the kind of item", "The list treats every item alike, so the search would go nowhere."],
      ["The cart is emptied after each check", "expected the cart to be emptied after each check", "If that were so, the two would not pass together either."],
      ["Checks run in a different order when alone", "blamed the order in which a single check runs", "A lone check has no order, and the shared list would stay as it is."],
    ]
  ),
  concept(
    {
      skill: "API testing",
      prompt: "The order was refused because the address is missing. What does this check do?",
      code: { language: "python", text: "# The server answers with status 200 and this body:\n# {\"ok\": false, \"error\": \"address missing\"}\n\ndef test_create_order(client):\n    answer = client.post(\"/orders\", json={\"item\": \"box\"})\n    assert answer.status_code == 200" },
      when: "shown a check that looks only at the status of an answer",
      ask: "Which parts of an answer from an API do you check, and why those?",
      explanation: "The check reads the status and nothing else. An order that was refused looks like one that was taken, so the body has to be checked too.",
    },
    [["It passes, although no order was created", "saw that the check passes while the order was refused", "Checks written by such a reader look at what the customer gets."]],
    [
      ["It fails, because `ok` is false", "expected the body to be looked at", "A refused order would pass every release without a word."],
      ["It fails, because the address is missing in the request", "expected the missing address to stop the check", "What the server says and what the check reads were mixed up."],
      ["It passes, because the order was created without an address", "believed that the order had been created", "The body of the answer says the opposite, and it was not read."],
    ]
  ),
  concept(
    {
      skill: "API testing",
      prompt: "The list has 45 orders and a page holds 20. What does this program print?",
      code: { language: "python", text: "orders = []\npage = 1\nwhile True:\n    batch = get(\"/orders\", page=page)[\"items\"]\n    orders += batch\n    if len(batch) < 20:\n        break\n    page += 1\n\nprint(page, len(orders))" },
      when: "shown a program that reads a long list page by page",
      ask: "What do you look out for when an API gives its answer in pages?",
      explanation: "Two full pages bring 40 orders and the third brings the last five. That page is not full, so the loop ends there without asking again.",
    },
    [["3 and 45", "followed the loop to the last page, which is not full", "Reports built on such a list will hold every order."]],
    [
      ["2 and 40", "stopped after the last full page", "The five newest orders would be missing, and nobody would see it in the figures."],
      ["4 and 45", "expected one more page after the last orders", "It does no harm to the orders and shows that the end of the loop was not read."],
      ["3 and 60", "counted the last page as a full one", "A total made of page sizes is wrong on almost every day."],
    ]
  ),
  concept(
    {
      skill: "SQL",
      prompt: "The report should list every customer, also those without an order in June. What does this query return?",
      code: { language: "sql", text: "SELECT c.name, o.id\nFROM customers c\nLEFT JOIN orders o ON o.customer_id = c.id\nWHERE o.ordered_on >= '2026-06-01'\n  AND o.ordered_on < '2026-07-01';" },
      when: "shown a left join whose condition stands in the wrong place",
      ask: "When did a query of yours leave out rows that belonged in it? How did you find out?",
      explanation: "A customer without an order has an empty date, and an empty date meets no condition. The dates belong in the join, so that such customers stay in the list.",
    },
    [["Only the customers who ordered in June", "saw that the condition removes customers without an order", "The people a report was made for are not lost from it unseen."]],
    [
      ["Every customer, with an empty order where there was none", "took the kind of join as proof that everybody is listed", "The report would be handed over with customers missing."],
      ["Only the customers who have never ordered", "expected only the customers without orders", "The query would be used for the opposite of what it finds."],
      ["Every customer who has ever ordered, once", "expected each customer who ever ordered", "The dates in the last two lines were passed over."],
    ]
  ),
  concept(
    {
      skill: "SQL",
      prompt: "The table `parcels` has 10 rows. In 3 of them `delivered_at` is empty. Which numbers does the query return?",
      code: { language: "sql", text: "SELECT COUNT(*) AS a,\n       COUNT(delivered_at) AS b\nFROM parcels;" },
      when: "shown a query that counts rows and dates side by side",
      ask: "What do empty values do to your counts and averages? Give an example.",
      explanation: "Counting the star counts rows. Counting a column counts only the rows where it holds a value, which here means the parcels that arrived.",
    },
    [["10 and 7", "knew that a count of a column leaves out empty values", "Open parcels and delivered ones will not be mixed up in a report."]],
    [
      ["10 and 10", "counted empty values as if they were there", "Parcels still on the road would be reported as delivered."],
      ["7 and 7", "left out the open parcels from both counts", "The share of late parcels would be worked out from the wrong total."],
      ["10 and 3", "expected the second count to count the empty rows", "The report would say the opposite of what happened."],
    ]
  ),
  concept(
    {
      skill: "SQL",
      prompt: "Which cities does this query return?",
      code: { language: "sql", text: "SELECT city\nFROM deliveries\nWHERE late = TRUE\nGROUP BY city\nHAVING COUNT(*) > 100;" },
      when: "shown a query that filters both rows and groups",
      ask: "Explain to a colleague what the difference between WHERE and HAVING is.",
      explanation: "The late deliveries are picked first, then counted for each city, and the last line keeps the cities whose count is above one hundred.",
    },
    [["Cities with more than 100 late deliveries", "read the filter on rows and the filter on groups in the right order", "A list of problem cities will hold the cities that have the problem."]],
    [
      ["Cities with more than 100 deliveries, some of them late", "counted all deliveries and not only the late ones", "Large cities would be named as problems because they are large."],
      ["Cities where every delivery is late, if there are over 100", "expected a city to be late throughout", "The list would look far worse than it is."],
      ["The 100 cities with most late deliveries", "took the number for a limit on the list", "Somebody would plan for a list of a hundred and get another."],
    ]
  ),
  concept(
    {
      skill: "Python",
      prompt: "What do the two calls print?",
      code: { language: "python", text: "def add_stop(stop, route=[]):\n    route.append(stop)\n    return route\n\nprint(add_stop(\"Pune\"))\nprint(add_stop(\"Mumbai\"))" },
      when: "shown a function whose default value is a list",
      ask: "Which surprise in Python has cost you the most time?",
      explanation: "The empty list is made once, when the function is defined, and both calls add to that same list. A default of `None` and a new list inside the function avoid it.",
    },
    [["`['Pune']`, then `['Pune', 'Mumbai']`", "saw that both calls share one list", "Stops of one driver will not turn up on the route of the next."]],
    [
      ["`['Pune']`, then `['Mumbai']`", "expected a new list for each call", "A program would mix the routes of two drivers, and only now and then."],
      ["`['Pune', 'Mumbai']` both times", "expected both calls to print the final list", "The order in which the lines run was not followed."],
      ["An error, because the second call gives no route", "expected an error for the missing route", "The default value in the first line was not taken into account."],
    ]
  ),
  concept(
    {
      skill: "Python",
      prompt: "The parcel numbers come from a file as text. What does this program print?",
      code: { language: "python", text: "numbers = [\"9\", \"10\", \"100\", \"25\"]\nnumbers.sort()\nprint(numbers[-1])" },
      when: "shown a program that sorts numbers kept as text",
      ask: "What do you check first when data arrives in a file from somewhere else?",
      explanation: "Text is sorted letter by letter, so 9 comes after everything that begins with 1 or 2. The values have to be turned into numbers first.",
    },
    [["9", "saw that text is sorted letter by letter", "The largest value in a report will be the largest value."]],
    [
      ["100", "expected text to be sorted by its value", "The highest parcel number would be wrong as soon as a file is read."],
      ["10", "expected a different place for the shorter texts", "The rule by which text is sorted was guessed and not known."],
      ["25", "took the last item in the file for the last after sorting", "The line that sorts the list was passed over."],
    ]
  ),
  concept(
    {
      skill: "Kotlin",
      prompt: "No parcel in the list is heavier than 30 kg. What happens?",
      code: { language: "kotlin", text: "data class Parcel(val id: String, val weightKg: Int)\n\nfun firstHeavy(parcels: List<Parcel>): Parcel =\n    parcels.first { it.weightKg > 30 }" },
      when: "shown a function that expects at least one match in a list",
      ask: "How do you write a search that may find nothing?",
      explanation: "This search promises a parcel and stops the program when there is none. The version that may answer with nothing makes the caller deal with that case.",
    },
    [["The app stops with an exception", "saw that the search fails when nothing matches", "A quiet day without heavy parcels will not close the app in a driver's hand."]],
    [
      ["The function returns `null`", "expected an empty answer", "The type in the first line promises a parcel, so the caller would not be ready for it."],
      ["The function returns the heaviest parcel it has", "expected the nearest match", "A driver would be warned of a heavy parcel that is not there."],
      ["The code does not compile", "expected the compiler to refuse the code", "Relying on the compiler for this would let the fault reach a phone."],
    ]
  ),
  concept(
    {
      skill: "Kotlin",
      prompt: "What do the two lines print?",
      code: { language: "kotlin", text: "data class Stop(val city: String, val done: Boolean)\n\nval first = Stop(\"Hosur\", false)\nval second = first.copy(done = true)\n\nprintln(first.done)\nprintln(first == second.copy(done = false))" },
      when: "shown two copies of a small data class",
      ask: "When do you change an object, and when do you make a changed copy of it?",
      explanation: "A copy leaves the original alone. Two objects of a data class are equal when their contents are equal, whichever way they were made.",
    },
    [["`false`, then `true`", "knew that a copy leaves the original alone and that contents decide equality", "The state of a screen can be compared and changed without surprises."]],
    [
      ["`true`, then `true`", "expected the copy to change the original", "A stop would seem to be done on every screen that shows it."],
      ["`false`, then `false`", "expected two equal objects to differ", "Screens would be drawn again although nothing had changed."],
      ["`true`, then `false`", "misread both the copy and the comparison", "Two basic ideas of the language would first have to be learned."],
    ]
  ),
  concept(
    {
      skill: "Offline sync",
      prompt: "Two phones changed the same delivery while offline. Phone A changed it at 10:00 and phone B at 10:05. Phone B connects first. What is stored in the end?",
      code: { language: "python", text: "stored = {}\n\ndef receive(change):\n    stored[change[\"delivery_id\"]] = change\n\n# phone B connects at 10:30, phone A at 10:40" },
      when: "shown a server that keeps whichever change arrives last",
      ask: "Two people change the same thing without a network. What should happen when they are back?",
      explanation: "The server keeps what arrives last and does not look at the time of the change. The older change from phone A replaces the newer one.",
    },
    [["The change from phone A, although it is the older one", "saw that the last to arrive replaces the last to be made", "Lost work on the road is prevented before a driver notices it."]],
    [
      ["The change from phone B, because it is the newer one", "expected the newer change to win", "Drivers would lose their latest entry and nobody would know why."],
      ["Both changes, one after the other", "expected both changes to be kept", "The single place for each delivery in the code was not seen."],
      ["Neither, because the two contradict each other", "expected a conflict to be noticed", "Nothing in these lines compares anything, so no warning would ever come."],
    ]
  ),
  concept(
    {
      skill: "Reading and writing code",
      prompt: "A parcel weighs exactly 5 kg. Which price does the function return?",
      code: { language: "javascript", text: "function price(weightKg) {\n  if (weightKg > 20) return 300;\n  if (weightKg > 5) return 150;\n  if (weightKg > 1) return 80;\n  return 50;\n}" },
      when: "shown a price list written as a chain of conditions",
      ask: "How do you find out what a function does at the edges of its rules?",
      explanation: "Five is not greater than five, so the second condition does not hold. The third one does, and its price is returned.",
    },
    [["80", "followed the conditions exactly at the limit", "Customers at the edge of a price will pay what the list says."]],
    [
      ["150", "counted the limit itself as above the limit", "Everybody with a parcel of exactly that weight would be told the wrong price."],
      ["50", "went past the condition that holds", "The chain was read to its end and not until the first match."],
      ["230, because two conditions are true", "added up the prices of several conditions", "What a return does in a function was not understood."],
    ]
  ),
  concept(
    {
      skill: "Reading and writing code",
      prompt: "What does this function return for `[3, 8, 2]`?",
      code: { language: "javascript", text: "function busiest(hours) {\n  let best = 0;\n  for (let i = 1; i < hours.length; i++) {\n    if (hours[i] > hours[best]) best = i;\n  }\n  return best;\n}" },
      when: "shown a loop that remembers a place and not a value",
      ask: "Walk us through a loop you wrote lately. What does it remember from one round to the next?",
      explanation: "The variable holds the place of the largest value and not the value. The largest one stands second, and places are counted from zero.",
    },
    [["1", "saw that the function returns a place and not a value", "The right hour will be staffed and not the hour with that number of parcels."]],
    [
      ["8", "took the place for the value", "A plan would be made for eight o'clock because eight parcels came."],
      ["2", "counted the places from one", "Each report built on it would be off by one hour."],
      ["0", "expected the first place to stay the best", "The condition inside the loop was not followed."],
    ]
  ),
];
