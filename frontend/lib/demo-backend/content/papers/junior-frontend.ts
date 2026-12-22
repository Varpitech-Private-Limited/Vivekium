// Junior, IT: a frontend engineer's paper. Fifteen conceptual questions,
// thirteen case questions and two coding questions, asking how somebody in
// the department thinks through a technical problem.
import { buildPaper, caseStudy, coding, concept } from "./types";

const TS = "TypeScript";
const REACT = "React";
const A11Y = "Accessibility";
const TEST = "Component testing";
const SPEED = "Page speed measurement";

export const JUNIOR_FRONTEND = buildPaper("junior-frontend", "Frontend Engineer, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: TS,
      topic: 0,
      prompt: "The function below reads the body of a network response. What does its return type guarantee when the program runs?",
      code: {
        language: "typescript",
        text: `interface Shipment {
  id: string;
  weightKg: number;
}

async function parse(response: Response): Promise<Shipment> {
  return (await response.json()) as Shipment;
}`,
      },
      explanation: "Types are erased when the code is compiled. A cast tells the compiler what to assume and checks nothing about the data that arrives.",
    },
    [["Nothing. The body can hold any shape and no check is made", "Knows that types are gone at run time and data from outside needs checking"]],
    [
      ["A missing `weightKg` makes the promise reject with a type error", "Expects the compiler's types to be enforced at run time"],
      ["Extra fields in the body are removed before the function returns", "Confuses a type cast with a transformation of the data"],
      ["A `weightKg` sent as text is converted to a number automatically", "Assumes conversion that JavaScript does not do"],
    ]
  ),
  concept(
    {
      skill: TS,
      topic: 0,
      prompt: "A component can be loading, loaded with rows, or failed with a message. Which type makes it impossible to write a state that shows rows and an error at once?",
      explanation: "A union with a shared tag lets the compiler allow only the fields that belong to each state, so the impossible mix cannot be written.",
    },
    [["A union of three object types, each with its own `status` value and only its own fields", "Models state so that wrong combinations cannot be written"]],
    [
      ["One object type with optional `rows`, `error` and `loading` fields", "Leaves every wrong combination possible"],
      ["Three separate boolean state variables, one for each situation", "Spreads one fact over values that can disagree"],
      ["An `any` value that each part of the screen checks before it reads", "Gives up the help the type system offers"],
    ]
  ),
  concept(
    {
      skill: TS,
      topic: 0,
      prompt: "Which of these make a shared `Button` component's props safer for the teams that use it?",
      explanation: "Extending the native props keeps standard attributes working, and a union of allowed variants turns a typing slip into a compile error. The other two remove checks.",
    },
    [
      ["Extending the native button props so attributes such as `type` still pass through", "Builds on what the platform already defines"],
      ["Typing `variant` as a union of the allowed names instead of `string`", "Narrows an input to the values that work"],
    ],
    [
      ["Adding an index signature so any prop name is accepted", "Trades safety for silence from the compiler"],
      ["Marking every prop optional so no caller ever sees an error", "Hides missing input instead of preventing it"],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 0,
      prompt: "The button is pressed once. What does `count` hold after the next render?",
      code: {
        language: "typescript",
        text: `const [count, setCount] = useState(0);

function addThree() {
  setCount(count + 1);
  setCount(count + 1);
  setCount(count + 1);
}`,
      },
      explanation: "Each call reads the same `count` from this render, so all three ask for the value 1. Passing a function to `setCount` would add up.",
    },
    [["1, because all three calls read the same value of `count`", "Understands that state is fixed for the length of one render"]],
    [
      ["3, because React runs each update in the order it was written", "Expects state to change immediately after each call"],
      ["0, because updates to the same state in one handler are dropped", "Mixes up batching with ignoring updates"],
      ["2, because the first call and the last call are kept", "Guesses at how updates are combined"],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 0,
      prompt: "A search box fetches results on every change. Sometimes the results of an earlier, slower request replace the newer ones. What fixes the cause?",
      explanation: "The answers arrive out of order. Ignoring or cancelling the request of an outdated render means only the latest search can write the results.",
    },
    [["Cancel or ignore the earlier request in the effect's cleanup function", "Finds the race and closes it where it starts"]],
    [
      ["Wait 300 milliseconds after the last key before the request is sent to the server", "Makes the race rarer without removing it"],
      ["Move the results into a context so every component shares them", "Changes where the data lives, not the order it arrives in"],
      ["Wrap the results list in `React.memo` so it renders less often", "Reaches for a speed tool to fix a correctness problem"],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 0,
      prompt: "A list of editable rows uses the array index as its `key`. A user deletes the first row, and the text typed in the second row now appears in the wrong place. Why?",
      explanation: "React matches components by key. With index keys the first component is kept and given the next row's data, so state inside it stays where it was.",
    },
    [["React matched components by index, so their inner state stayed with the old position", "Knows what a key identifies"]],
    [
      ["Deleting a row empties the state of every row, and React then refills it in a new order", "Does not know when state is kept or lost"],
      ["The array was changed in place, so React did not notice the deletion", "Names a real problem that does not explain this one"],
      ["Inputs without a `name` attribute share one value across the list", "Invents a rule the platform does not have"],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 1,
      prompt: "Which of these values should be calculated while rendering rather than kept in their own state?",
      explanation: "The total and the filtered list follow from data the component already has. The text being typed and the open menu are facts nothing else holds.",
    },
    [
      ["The total weight of the shipments already held in state", "Derives a value instead of storing it twice"],
      ["The list left after applying the current filter to the shipments", "Avoids a copy that can fall out of step"],
    ],
    [
      ["The text a user is typing in a field before it is saved", "Would lose input that exists nowhere else"],
      ["Whether the row's menu is open at the moment", "Treats a fact of the screen as something derivable"],
    ]
  ),
  concept(
    {
      skill: A11Y,
      topic: 0,
      prompt: "A design uses a `div` with a click handler as a button. What is missing for a person who uses only a keyboard?",
      explanation: "A `div` takes no focus and does not answer Enter or Space, so the control cannot be reached or used. A native `button` gives all of it.",
    },
    [["It cannot be reached with Tab or pressed with Enter or Space", "Knows what a native control does for free"]],
    [
      ["Its click handler runs twice when the page is zoomed in", "Guesses at a problem that does not exist"],
      ["Its colours cannot be changed by the user's own settings", "Looks at appearance rather than use"],
      ["Nothing, because browsers turn a clickable `div` into a button", "Believes browsers repair the markup"],
    ]
  ),
  concept(
    {
      skill: A11Y,
      topic: 0,
      prompt: "A dialog opens over the page. Which behaviours does a keyboard or screen reader user need from it?",
      explanation: "Focus must enter the dialog, stay in it while it is open, and go back to the control that opened it. Changing the page address or speaking the whole page helps nobody.",
    },
    [
      ["Focus moves into the dialog and stays there until it closes", "Knows that focus must follow what is on screen"],
      ["Focus returns to the control that opened it after it closes", "Thinks about where the person continues from"],
    ],
    [
      ["The page address changes so the dialog can be bookmarked", "Adds a feature that solves a different problem"],
      ["The whole page behind it is read aloud before the dialog", "Would bury the message the dialog is there to give"],
    ]
  ),
  concept(
    {
      skill: A11Y,
      topic: 1,
      prompt: "A form shows errors by turning the border of the field red. What is the smallest complete improvement?",
      explanation: "The error has to exist as text and be tied to its field, so it reaches people who cannot see the colour and people who cannot see the screen.",
    },
    [["Write the error as text beside the field and link it with `aria-describedby`", "Gives the message in a form everyone receives"]],
    [
      ["Choose a darker red so the border is easier to notice", "Still depends on seeing a colour"],
      ["Show a red icon and a count of the errors in the corner of the form when anything is wrong", "Says that something is wrong but not what or where"],
      ["Clear the field so the user knows the value was refused", "Destroys the user's input to send a signal"],
    ]
  ),
  concept(
    {
      skill: TEST,
      topic: 1,
      prompt: "Which test of a sign-in form is most likely to still pass after the markup is rewritten, and to fail when the form really breaks?",
      explanation: "A test that finds fields the way a person does and checks the result survives a rewrite. Tests tied to classes, state names or snapshots break for the wrong reasons.",
    },
    [["Find the fields by their labels, submit, and check the message that appears", "Tests what the user sees and does"]],
    [
      ["Compare the rendered markup with a stored snapshot", "Fails on every harmless change"],
      ["Render the form alone and check that the component's `isSubmitting` state becomes true", "Tests the inside rather than the behaviour"],
      ["Find the button by its CSS class and check it was rendered", "Ties the test to styling and checks no behaviour"],
    ]
  ),
  concept(
    {
      skill: SPEED,
      topic: 1,
      prompt: "A page feels slow. The table below was measured on a mid-range phone. Where should the first improvement go?",
      code: {
        language: "plaintext",
        text: `Server answers with HTML     180 ms
Script downloaded            420 ms
Script parsed and run      2,900 ms
Data request                 260 ms
Images below the fold        900 ms`,
      },
      explanation: "Running the script takes most of the time before the page can be used. The rest is small beside it, or happens below what the user sees first.",
    },
    [["Send and run less script on first load", "Goes where the measurement points"]],
    [
      ["Move the server to a faster machine", "Works on the smallest number in the table"],
      ["Compress the images below the fold further", "Improves what nobody is waiting for"],
      ["Cache the data request in the browser", "Helps the second visit and leaves the delay in place"],
    ]
  ),
  concept(
    {
      skill: SPEED,
      topic: 1,
      prompt: "A table of 5,000 rows makes scrolling stutter. Profiling shows the time goes to rendering rows that are off screen. Which change deals with that?",
      explanation: "Only the visible rows need to exist. Drawing just those removes the work the profile found.",
    },
    [["Render only the rows in view, plus a few on each side", "Matches the fix to the measured cause"]],
    [
      ["Move the sort into a web worker", "Speeds up work the profile did not blame"],
      ["Add a loading spinner while the table scrolls", "Covers the symptom"],
      ["Fetch the rows again from the server each time the user scrolls", "Adds network time to a rendering problem"],
    ]
  ),
  concept(
    {
      skill: "Shared components",
      topic: 3,
      prompt: "You need a date field that the shared component library almost provides. Which steps keep the library useful for everyone?",
      explanation: "Asking first and extending the shared field keeps one implementation. A private copy or a style override starts a second one that nobody maintains.",
    },
    [
      ["Ask the library's owners whether others need the same option", "Checks before adding to shared code"],
      ["Add the option to the shared field, with a test and an example", "Improves the common part instead of working around it"],
    ],
    [
      ["Copy the field into your feature and change it there", "Creates a second version that will drift"],
      ["Override its styles from outside until it looks right", "Depends on details the library may change"],
    ]
  ),
  concept(
    {
      skill: "Working with an API",
      topic: 1,
      prompt: "Saving a form fails because the network drops. Which behaviour serves the user best?",
      explanation: "The person's work is the thing to protect. Keeping it, saying plainly that it was not saved and offering another try does that without risking a double save.",
    },
    [["Keep what was typed, say it was not saved, and offer to try again", "Protects the user's work and tells the truth"]],
    [
      ["Show that it was saved and send it again quietly later", "Claims something that has not happened"],
      ["Reload the page so the form starts from a clean state", "Throws the user's work away"],
      ["Log the error to the console for the team and leave the form as it is for the user", "Leaves the user believing it worked"],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-frontend-dispatch",
    "The dispatch screen that freezes",
    "You have been on the team for two months. Dispatchers use one screen all day to assign parcels to drivers. Since Monday's release, some of them report that the screen freezes for several seconds when they type in the search box. It does not happen on your laptop.\n\nThe release contained eleven changes from four people. One of them, yours, moved the parcel list into the same component as the search box. A dispatcher in Chennai has offered to show you the problem on a call.",
    [
      {
        skill: SPEED,
        topic: 1,
        prompt: "What do you do first?",
        explanation: "The problem depends on real conditions. Seeing it there, with a recording, turns a report into evidence before anybody changes code.",
        options: [
          ["strongest", "Join the dispatcher's call and record a performance profile while they type", "Goes to where the problem is and collects evidence"],
          ["acceptable", "Load a copy of the Chennai data on your laptop and slow the processor down", "Recreates the conditions, with some risk of missing the real one"],
          ["weak", "Read through all eleven changes and look for the one that seems most suspicious", "Spends time on opinion before measuring"],
          ["harmful", "Tell the dispatchers the screen works here and ask them to clear their browser", "Hands the problem back to the people it is hurting"],
        ],
      },
      {
        skill: REACT,
        topic: 0,
        prompt: "The profile shows that every key press renders the whole list of 3,000 parcels. The list sits in the component that holds the search text. What is the most fitting change?",
        explanation: "The text changes on every key, and the list does not need to. Keeping the text in its own small component removes the work at its cause.",
        options: [
          ["strongest", "Move the search text into its own component and pass the list the finished query", "Fixes the structure that causes the work"],
          ["acceptable", "Wrap the list in `React.memo` and keep each of its props the same between key presses", "Works, but depends on every prop staying stable"],
          ["weak", "Wait half a second after the last key before updating the text on screen", "Hides the freeze behind a delay the user will notice"],
          ["harmful", "Remove the search box until the whole screen can be rewritten", "Takes away something people need all day"],
        ],
      },
      {
        skill: "Releasing safely",
        topic: 3,
        prompt: "Your fix works on the call. It is 4 pm on Friday, dispatchers work through Saturday, and undoing Monday's release would also remove a tax change that must stay. What do you propose to your lead?",
        explanation: "The fix is small, measured and reversible, and people suffer through Saturday without it. Releasing it to a few first with someone watching keeps the risk small.",
        options: [
          ["strongest", "Release only this fix to one depot now, watch it for an hour, then release it to all", "Weighs harm against risk and keeps a way back"],
          ["acceptable", "Release the fix to everyone now and stay available on Saturday morning", "Acts for the users, with a wider risk than needed"],
          ["weak", "Hold it until Monday, because Friday releases are bad practice", "Follows a rule without looking at the people affected"],
          ["harmful", "Release it together with two other changes that are waiting in the queue", "Adds risk to the one change that has been checked"],
        ],
      },
      {
        skill: TEST,
        topic: 3,
        prompt: "On Monday your lead asks how the team would notice this earlier next time. What do you suggest?",
        explanation: "The gap was that nobody tested with real amounts of data. A small check with a full list would have shown it before the release.",
        options: [
          ["strongest", "Add a check that types in the search with 3,000 parcels and fails above a time limit", "Closes the gap that let the problem through"],
          ["acceptable", "Ask reviewers to try each change with a full depot's data before approving", "Aims at the right gap but relies on memory"],
          ["weak", "Write a page explaining how React decides what to render", "Shares knowledge but would not have caught this"],
          ["harmful", "Name who made the change in the release notes so people take more care", "Makes people hide problems"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-frontend-driver-form",
    "A form a driver cannot use",
    "A driver who uses a screen reader writes in. On the new delivery confirmation form she hears \"edit text, edit text, button\" and cannot tell which field is which. She has been asking a colleague to fill it in for her.\n\nThe form follows an approved design that has no visible labels, only grey hints inside the fields that vanish when typing starts. The designer says labels were left out on purpose to keep the screen clean. The form is used about 4,000 times a day.",
    [
      {
        skill: A11Y,
        topic: 0,
        prompt: "Which change to the form solves the driver's problem and helps other drivers too?",
        explanation: "A visible label tied to its field names it for a screen reader, stays when typing starts and gives a larger target to tap.",
        options: [
          ["strongest", "Add a visible label to each field, tied to it, and keep the hint for the format", "Fixes it for everyone, not only for one person"],
          ["acceptable", "Add an `aria-label` to each field and leave the look of the form as it is", "Fixes the screen reader and leaves the vanishing hints"],
          ["weak", "Set the hint text again when a field loses focus", "Does not name the fields for a screen reader"],
          ["harmful", "Build a second, simpler form for drivers who use a screen reader", "Splits people off into a form that will fall behind"],
        ],
      },
      {
        skill: "Working with design",
        topic: 3,
        prompt: "The designer is not convinced. How do you take the conversation forward?",
        explanation: "Showing the real experience and a workable option keeps the designer in the decision and moves it on without a contest of opinions.",
        options: [
          ["strongest", "Play the form through a screen reader together and bring a version with small labels", "Uses evidence and offers a way forward"],
          ["acceptable", "Send the accessibility guideline that asks for visible labels and suggest a time to talk it over", "Has a good basis but persuades less than showing it"],
          ["weak", "Ask your lead to decide between the two of you", "Hands over a conversation you could have"],
          ["harmful", "Add the labels without saying so, since the change is small", "Breaks trust that later work depends on"],
        ],
      },
      {
        skill: A11Y,
        topic: 2,
        prompt: "The labels are live. You have one more day to spend on accessibility this month. What gives the most for drivers and for the business?",
        explanation: "The drivers' other daily forms carry the same fault and the same cost. Fixing the shared field repairs all of them at once.",
        options: [
          ["strongest", "Make the shared field require a label, then fix each form that fails to build", "Repairs the cause everywhere and stops it returning"],
          ["acceptable", "Test the three forms drivers use most and fix what you find there", "Goes where the use is, one form at a time"],
          ["weak", "Run an automatic checker over the public website and list its findings", "Produces a list far from the people who are stuck"],
          ["harmful", "Add a note to the form asking drivers to report anything on it that they cannot use", "Leaves the work of finding faults to the people they shut out"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-frontend-status",
    "The status that is sometimes wrong",
    "The tracking page shows a parcel's status. Customers say it sometimes says \"Out for delivery\" after the parcel has arrived. Support counts about 30 complaints a week.\n\nYou find three things. The page asks for the status once, when it opens. The server's answer may be reused for ten minutes. And drivers in areas with poor signal send their updates late, sometimes by an hour.",
    [
      {
        skill: "Diagnosing a fault",
        topic: 1,
        prompt: "Before changing anything, what do you most need to know?",
        explanation: "There are three possible causes with three different owners. Sorting real complaints by cause shows which one is worth fixing first.",
        options: [
          ["strongest", "For a week of complaints, how long after delivery each wrong status was seen", "Lets the evidence separate the three causes"],
          ["acceptable", "How often drivers' updates arrive more than ten minutes late", "Sizes one cause well and leaves the other two"],
          ["weak", "Which browsers and which phones the customers who complained this week were using", "Asks something none of the three causes depends on"],
          ["harmful", "Nothing. Refresh the page every second, which covers every cause", "Adds heavy load and does nothing for late drivers"],
        ],
      },
      {
        skill: "Working with an API",
        topic: 1,
        prompt: "It turns out that two thirds of the complaints come from pages left open. What is the most fitting change?",
        explanation: "An open page needs a fresh answer while someone is looking. Asking again when the tab is looked at, and now and then while it is, gives that at little cost.",
        options: [
          ["strongest", "Ask again when the tab becomes visible and once a minute while it is", "Freshens what is being looked at and nothing else"],
          ["acceptable", "Add a Refresh button beside the status with the time it was last read", "Honest and simple, and leaves the work to the customer"],
          ["weak", "Reload the whole page every five minutes", "Interrupts the reader and still shows old news"],
          ["harmful", "Turn off all caching for the tracking service", "Moves the cost to every other page that depends on it"],
        ],
      },
      {
        skill: "Honest interfaces",
        topic: 2,
        prompt: "Late updates from drivers remain and cannot be fixed this quarter. What should the page say in the meantime?",
        explanation: "The page knows when the status was reported. Saying so lets the customer judge, without claiming more than is known.",
        options: [
          ["strongest", "\"Out for delivery, reported at 2:10 pm. Updates can arrive late in some areas.\"", "Says what is known and when it was known"],
          ["acceptable", "\"Out for delivery. This status may not be up to date.\"", "Truthful, with less to go on"],
          ["weak", "\"Your parcel is on its way! We will update you soon.\"", "Cheerful and tells the customer nothing"],
          ["harmful", "\"Delivered\", once the expected time has passed", "States something nobody has confirmed"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-frontend-review",
    "A review comment you disagree with",
    "A senior engineer reviews your change and asks you to replace your 12-line sorting function with a library the project does not use yet. Your function has tests and handles the two cases the screen needs. The change is due today, and she is in meetings until 5 pm.",
    [
      {
        skill: "Giving and taking review",
        topic: 3,
        prompt: "How do you respond?",
        explanation: "She may know something you do not. Asking for the reason and setting out the trade lets the better argument win, and keeps the work moving.",
        options: [
          ["strongest", "Reply with your reasons and the library's cost, and ask what case she has in mind", "Engages with the point and stays open to being wrong"],
          ["acceptable", "Add the library as she asked and note in the change that the size of the page grows a little", "Keeps things moving and misses a useful conversation"],
          ["weak", "Wait for her to come out of her meetings before you do anything", "Loses the day without moving the question on"],
          ["harmful", "Ask a different reviewer to approve the change as it is", "Goes round a colleague's concern"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-frontend-vague-ticket",
    "One line of instructions",
    "You pick up a ticket that says only \"Make the shipments table better on mobile\". It was written by a product manager who is on leave until Thursday. The table has nine columns, and warehouse staff open it on phones. You have two days for it.",
    [
      {
        skill: "Understanding the need",
        topic: 2,
        prompt: "How do you begin?",
        explanation: "The people who use the table know what is wrong with it. Ten minutes with one of them gives the ticket the meaning it lacks.",
        options: [
          ["strongest", "Ask a warehouse colleague which columns they need on a phone, and sketch from that", "Finds the real need from the person who has it"],
          ["acceptable", "Look at usage data for the columns people sort and filter by on phones", "A sound substitute that says what, but not why"],
          ["weak", "Shrink the text until all nine columns fit on the screen", "Answers the words of the ticket and not the need"],
          ["harmful", "Hide the last five columns on phones, since they would not fit anyway", "May take away the thing somebody's work depends on"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-frontend-generated-code",
    "Help from an AI tool",
    "You used an AI coding assistant to write a function that masks phone numbers before they are shown to drivers. It looks right, and it passes the three examples in the ticket. Customers' numbers come from eleven countries, and a number shown in full by mistake would have to be reported as a privacy incident.",
    [
      {
        skill: "Judging generated work",
        topic: 2,
        prompt: "What do you do before you ask for a review?",
        explanation: "The examples cover the easy cases and the harm sits in the others. You are answerable for the code, so you test what could go wrong and say how it was made.",
        options: [
          ["strongest", "Test it with real formats from all eleven countries and tell the reviewer how it was written", "Checks where the harm is and is open about it"],
          ["acceptable", "Read it line by line until you could explain every part of it yourself", "Takes ownership, and may still miss a format"],
          ["weak", "Ask the assistant whether the function handles every country", "Asks the author to mark its own work"],
          ["harmful", "Send it for review as it is, since the examples in the ticket pass", "Lets a known privacy risk through unspoken"],
        ],
      },
    ]
  ),

  // ── Coding ───────────────────────────────────────────────────────────────
  coding({
    skill: TS,
    topic: 0,
    language: "typescript",
    languages: ["typescript", "javascript"],
    prompt: "Write `groupByDay`. It takes a list of delivery events and returns them grouped by calendar day, newest day first, with the events inside each day from oldest to newest.\n\nEvents arrive in no particular order. Do not change the list you are given.",
    constraints: "Each event has an `id` and an `at`, an ISO 8601 time in UTC such as `2026-12-22T09:30:00Z`.\nTreat days as UTC days.\nAn empty list gives an empty result.",
    starter: `interface DeliveryEvent {
  id: string;
  at: string;
}

interface Day {
  date: string; // "2026-12-22"
  events: DeliveryEvent[];
}

export function groupByDay(events: DeliveryEvent[]): Day[] {
  // Your code here
}
`,
    explanation: "A clear answer copies before sorting, groups with a map in one pass and handles the empty list without a special case.",
    looksFor: [
      "Leaves the given list unchanged",
      "Groups in one pass instead of searching the list again for each day",
      "Gets both orders right: days newest first, events oldest first",
      "Uses names a colleague would understand",
    ],
  }),
  coding({
    skill: REACT,
    topic: 1,
    language: "typescript",
    languages: ["typescript", "javascript"],
    prompt: "Write a React hook `useParcelStatus(id)` that returns the status of a parcel for a tracking page.\n\nIt loads the status when the page opens and again whenever `id` changes. The page needs to show that it is loading, the status once it arrives, or a message when it could not be loaded, with a way to try again.",
    constraints: "Call `fetchStatus(id, signal)`. It returns a promise of a string and rejects when the request fails or the signal is aborted.\nA slow answer for an old `id` must never appear under a new one.\nYou may use React's own hooks and nothing else.",
    starter: `import { useEffect, useState } from "react";

declare function fetchStatus(id: string, signal: AbortSignal): Promise<string>;

export function useParcelStatus(id: string) {
  // Your code here
}
`,
    explanation: "A strong answer models the three states as one value, aborts in the effect's cleanup and gives the page a retry that runs the same path.",
    looksFor: [
      "Aborts or ignores the earlier request when `id` changes or the page closes",
      "Keeps loading, loaded and failed as one state that cannot contradict itself",
      "Does not report an aborted request as an error",
      "Offers a retry without repeating the loading code",
    ],
  }),
]);
