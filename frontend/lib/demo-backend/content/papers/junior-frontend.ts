// Junior, IT: a frontend engineer's paper. Fifteen conceptual questions,
// thirteen case questions and two coding questions, asking how somebody in
// the department thinks through a technical problem.
import { GENERATED_CODE_CASE, REVIEW_CASE, SAVE_FAILS } from "./shared";
import { buildPaper, caseStudy, coding, concept } from "./types";

const TS = "TypeScript";
const REACT = "React";
const A11Y = "Accessibility";
const TEST = "Component testing";
const SPEED = "Page speed measurement";

export const JUNIOR_FRONTEND = buildPaper("junior-frontend", "Frontend Engineer, Junior", [
  "Screens are built from these basics every day, and a gap in them shows up as faults that somebody else has to find.",
  "A frontend engineer at this level works between designers, services and users, and has to find causes instead of covering signs.",
  "The screens in this job are used all day by people with a task to finish, so the effect on those people is the measure of good work.",
  "What counts in the end is that a change helps, stays helped and is understood by the rest of the team.",
], [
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
      when: "asked what a declared type guarantees about data that arrives from outside",
      ask: "Tell us about data from another system that did not look as expected. Where did your code notice?",
      explanation: "Types are erased when the code is compiled. A cast tells the compiler what to assume and checks nothing about the data that arrives.",
    },
    [["Nothing. The body can hold any shape and no check is made", "knew that the declared type checks nothing when the program runs", "Data from outside will be checked where it enters, before it can break a screen."]],
    [
      ["A missing `weightKg` makes the promise reject with a type error", "expected a missing value to raise an error by itself", "A shipment without a weight would pass unnoticed and fail later in front of a user."],
      ["Extra fields in the body are removed before the function returns", "expected extra fields to be removed", "Private fields could travel through the page without anyone knowing that they are there."],
      ["A `weightKg` sent as text is converted to a number automatically", "expected text to be turned into a number", "Weights sent as text would be joined and not added, and the totals would be wrong."],
    ]
  ),
  concept(
    {
      skill: TS,
      topic: 0,
      prompt: "A component can be loading, loaded with rows, or failed with a message. Which type makes it impossible to write a state that shows rows and an error at once?",
      when: "asked for a type that makes contradictory screen states impossible",
      ask: "Show us how you described the states of a screen you built. Which wrong state can no longer happen?",
      explanation: "A union with a shared tag lets the compiler allow only the fields that belong to each state, so the impossible mix cannot be written.",
    },
    [["A union of three object types, each with its own `status` value and only its own fields", "modelled each state as its own type with only its own fields", "A screen that shows rows and an error together cannot even be written."]],
    [
      ["One object type with optional `rows`, `error` and `loading` fields", "put every field into one type and made them optional", "Each wrong combination stays possible, and a user will meet one of them."],
      ["Three separate boolean state variables, one for each situation", "kept a separate yes-or-no value for each situation", "Values that can disagree will, and the screen would load and fail at the same time."],
      ["An `any` value that each part of the screen checks before it reads", "left the type open and planned to check it everywhere", "The help of the language would be given up exactly where the mistakes are made."],
    ]
  ),
  concept(
    {
      skill: TS,
      topic: 0,
      prompt: "Which of these make a shared `Button` component's props safer for the teams that use it?",
      when: "asked how to make a shared button safer for the teams that use it",
      ask: "Which shared component have you changed? How did you know that nobody else's page broke?",
      explanation: "Extending the native props keeps standard attributes working, and a union of allowed variants turns a typing slip into a compile error. The other two remove checks.",
    },
    [
      ["Extending the native button props so attributes such as `type` still pass through", "built on the properties that the browser's own button already has", "Teams can use what they know, and the shared part does not get in their way."],
      ["Typing `variant` as a union of the allowed names instead of `string`", "allowed only the button styles that exist", "A slip in typing is found while the code is written and not by a customer."],
    ],
    [
      ["Adding an index signature so any prop name is accepted", "accepted any property name at all", "Mistakes would pass in silence, and pages would show buttons that do nothing."],
      ["Marking every prop optional so no caller ever sees an error", "made every property optional so that nobody sees an error", "A missing label would reach the page, where only the user would notice."],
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
      when: "reading a component that raises the same count several times in one click",
      ask: "Tell us about a screen that showed an old value. What was the reason?",
      explanation: "Each call reads the same `count` from this render, so all three ask for the value 1. Passing a function to `setCount` would add up.",
    },
    [["1, because all three calls read the same value of `count`", "saw that every line reads the same value within one render", "Counters and totals will be right the first time, which is where many beginners' screens fail."]],
    [
      ["3, because React runs each update in the order it was written", "expected each line to see the result of the one before", "Totals on the screen would be too low, and the reason would be hard to see."],
      ["0, because updates to the same state in one handler are dropped", "expected repeated updates to be dropped", "A rule that does not exist would lead the search for a fault in the wrong direction."],
      ["2, because the first call and the last call are kept", "expected only the first and the last update to count", "Guessing at how a screen updates makes every fault slow to find."],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 0,
      prompt: "A search box fetches results on every change. Sometimes the results of an earlier, slower request replace the newer ones. What fixes the cause?",
      when: "asked why older search results sometimes replace newer ones",
      ask: "Describe a fault that depended on timing. How did you make it happen on purpose?",
      explanation: "The answers arrive out of order. Ignoring or cancelling the request of an outdated render means only the latest search can write the results.",
    },
    [["Cancel or ignore the earlier request in the effect's cleanup function", "cancelled the earlier request as soon as a newer one starts", "Old results can no longer win, so users always see the answer to what they typed."]],
    [
      ["Wait 300 milliseconds after the last key before the request is sent to the server", "waited a moment after the last key before searching", "The fault becomes rarer and harder to repeat, and it is still there."],
      ["Move the results into a context so every component shares them", "moved the results to a place that every part of the page can read", "The same wrong results would simply be shown in more places."],
      ["Wrap the results list in `React.memo` so it renders less often", "kept the list from drawing so often", "A tool for speed was used on a fault of order, so wrong results would appear faster."],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 0,
      prompt: "A list of editable rows uses the array index as its `key`. A user deletes the first row, and the text typed in the second row now appears in the wrong place. Why?",
      when: "asked why typed text jumps to the wrong row after a deletion",
      ask: "Tell us about a list on a screen that mixed up its rows. What had been used to tell them apart?",
      explanation: "React matches components by key. With index keys the first component is kept and given the next row's data, so state inside it stays where it was.",
    },
    [["React matched components by index, so their inner state stayed with the old position", "traced it to rows being recognised by their position and not by their identity", "A dispatcher's note stays with the right parcel once this is understood."]],
    [
      ["Deleting a row empties the state of every row, and React then refills it in a new order", "supposed that a deletion empties every row", "The wrong part of the screen would be repaired and the text would go on jumping."],
      ["The array was changed in place, so React did not notice the deletion", "supposed that the deletion had gone unnoticed", "That is a real kind of fault, but not this one, and the list would still mix up its rows."],
      ["Inputs without a `name` attribute share one value across the list", "supposed that unnamed fields share one value", "Time would go into a rule that browsers do not have."],
    ]
  ),
  concept(
    {
      skill: REACT,
      topic: 1,
      prompt: "Which of these values should be calculated while rendering rather than kept in their own state?",
      when: "asked which values a screen should work out and which it should store",
      ask: "Tell us about the same fact being stored twice in something you built. What happened?",
      explanation: "The total and the filtered list follow from data the component already has. The text being typed and the open menu are facts nothing else holds.",
    },
    [
      ["The total weight of the shipments already held in state", "worked out the total from the list each time", "A total made this way can never disagree with the parcels it counts."],
      ["The list left after applying the current filter to the shipments", "worked out the filtered list from the filter and the full list", "There is no second copy that could fall behind."],
    ],
    [
      ["The text a user is typing in a field before it is saved", "would not store the text that a person is still typing", "Words that exist nowhere else would be lost."],
      ["Whether the row's menu is open at the moment", "would not store whether a menu is open", "The menu could not stay open, because nothing else on the page knows about it."],
    ]
  ),
  concept(
    {
      skill: A11Y,
      topic: 0,
      prompt: "A design uses a `div` with a click handler as a button. What is missing for a person who uses only a keyboard?",
      when: "asked what a home-made button lacks for people who use only a keyboard",
      ask: "When did you last use your own work with the keyboard alone? What did you find?",
      explanation: "A `div` takes no focus and does not answer Enter or Space, so the control cannot be reached or used. A native `button` gives all of it.",
    },
    [["It cannot be reached with Tab or pressed with Enter or Space", "saw that it cannot be reached or pressed from the keyboard", "Using the browser's own button gives people this at no cost, and it will be used here."]],
    [
      ["Its click handler runs twice when the page is zoomed in", "expected the click to run twice after zooming", "A fault that does not exist would be repaired, and keyboard users would still be shut out."],
      ["Its colours cannot be changed by the user's own settings", "worried about the colours", "The look would be adjusted while some people could not press the button at all."],
      ["Nothing, because browsers turn a clickable `div` into a button", "believed that browsers turn such an element into a button", "Pages would go live that part of the staff could not operate."],
    ]
  ),
  concept(
    {
      skill: A11Y,
      topic: 0,
      prompt: "A dialog opens over the page. Which behaviours does a keyboard or screen reader user need from it?",
      when: "asked how a dialog should behave for someone who cannot see or use a mouse",
      ask: "How do you check a dialog before you hand it over? Show us on one of ours.",
      explanation: "Focus must enter the dialog, stay in it while it is open, and go back to the control that opened it. Changing the page address or speaking the whole page helps nobody.",
    },
    [
      ["Focus moves into the dialog and stays there until it closes", "moved the focus into the dialog and kept it there until it closes", "A person who cannot see the screen always knows where they are."],
      ["Focus returns to the control that opened it after it closes", "returned the focus to the control that opened the dialog", "Work goes on from the same place, which matters to somebody who does this all day."],
    ],
    [
      ["The page address changes so the dialog can be bookmarked", "changed the page address for the dialog", "A different problem would be solved, and the person would still be lost."],
      ["The whole page behind it is read aloud before the dialog", "had the whole page read aloud first", "The message would be buried under everything behind it."],
    ]
  ),
  concept(
    {
      skill: A11Y,
      topic: 1,
      prompt: "A form shows errors by turning the border of the field red. What is the smallest complete improvement?",
      when: "asked to improve a form that marks its errors only in red",
      ask: "Tell us about an error message you improved. How did you know that people understood it?",
      explanation: "The error has to exist as text and be tied to its field, so it reaches people who cannot see the colour and people who cannot see the screen.",
    },
    [["Write the error as text beside the field and link it with `aria-describedby`", "wrote the error as text beside its field and linked the two", "Everyone receives the message, whether or not they can see the colour or the screen."]],
    [
      ["Choose a darker red so the border is easier to notice", "chose a darker red", "People who cannot tell red from grey would still see nothing wrong."],
      ["Show a red icon and a count of the errors in the corner of the form when anything is wrong", "added a red icon with a count in the corner", "People would learn that something is wrong, and not what or where."],
      ["Clear the field so the user knows the value was refused", "emptied the field to show that the value was refused", "A driver would lose what was typed and still not know what was wrong with it."],
    ]
  ),
  concept(
    {
      skill: TEST,
      topic: 1,
      prompt: "Which test of a sign-in form is most likely to still pass after the markup is rewritten, and to fail when the form really breaks?",
      when: "asked for a test that survives a rewrite and still fails when sign-in breaks",
      ask: "Which of your tests has caught a real fault? What does it look at?",
      explanation: "A test that finds fields the way a person does and checks the result survives a rewrite. Tests tied to classes, state names or snapshots break for the wrong reasons.",
    },
    [["Find the fields by their labels, submit, and check the message that appears", "found the fields by their labels, signed in and checked the message", "The test does what a person does, so it fails only when a person would be stuck."]],
    [
      ["Compare the rendered markup with a stored snapshot", "compared the page with a stored copy", "Harmless changes would raise the alarm until nobody listened to it."],
      ["Render the form alone and check that the component's `isSubmitting` state becomes true", "checked a value inside the component", "The inside could be right while the user sees nothing happen."],
      ["Find the button by its CSS class and check it was rendered", "looked for the button by its style name", "A new look would break the test, and a broken sign-in would not."],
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
      when: "reading measurements of a slow page to choose the first improvement",
      ask: "Tell us about a page you made faster. Which measurement told you where to begin?",
      explanation: "Running the script takes most of the time before the page can be used. The rest is small beside it, or happens below what the user sees first.",
    },
    [["Send and run less script on first load", "went for the script, which takes most of the time before the page can be used", "Effort follows the measurement, so users feel the first improvement."]],
    [
      ["Move the server to a faster machine", "wanted a faster server", "Money would go into the smallest part of the wait."],
      ["Compress the images below the fold further", "wanted smaller images further down the page", "People would wait just as long for the part they came to use."],
      ["Cache the data request in the browser", "wanted to keep the data in the browser", "A second visit would be quicker, and the first would stay as slow as it is."],
    ]
  ),
  concept(
    {
      skill: SPEED,
      topic: 1,
      prompt: "A table of 5,000 rows makes scrolling stutter. Profiling shows the time goes to rendering rows that are off screen. Which change deals with that?",
      when: "asked how to stop a very long table from stuttering",
      ask: "What is the longest list you have had to show? How did it behave on an old phone?",
      explanation: "Only the visible rows need to exist. Drawing just those removes the work the profile found.",
    },
    [["Render only the rows in view, plus a few on each side", "drew only the rows in view and a few on each side", "The work that the measurement blamed is gone, so the table stays smooth at any length."]],
    [
      ["Move the sort into a web worker", "moved the sorting to the background", "Something that was not slow would be made quicker, and the stutter would stay."],
      ["Add a loading spinner while the table scrolls", "showed a loading sign during scrolling", "The stutter would be decorated and not removed."],
      ["Fetch the rows again from the server each time the user scrolls", "fetched the rows again on every scroll", "Waiting for the network would be added to a table that is already slow."],
    ]
  ),
  concept(
    {
      skill: "Shared components",
      topic: 3,
      prompt: "You need a date field that the shared component library almost provides. Which steps keep the library useful for everyone?",
      when: "needing a date field that the shared library almost provides",
      ask: "When did you last add something to shared code? Whom did you ask first?",
      explanation: "Asking first and extending the shared field keeps one implementation. A private copy or a style override starts a second one that nobody maintains.",
    },
    [
      ["Ask the library's owners whether others need the same option", "asked the library's owners whether others need the same", "A short question avoids a second version that nobody would maintain."],
      ["Add the option to the shared field, with a test and an example", "added the option to the shared field with a test and an example", "The next team finds it ready, which is what a shared library is for."],
    ],
    [
      ["Copy the field into your feature and change it there", "copied the field and changed the copy", "Two versions would drift apart, and every later repair would be needed twice."],
      ["Override its styles from outside until it looks right", "changed its look from outside", "The field would break the day the library changes, without a warning."],
    ]
  ),
  SAVE_FAILS,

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
        when: "with dispatchers reporting freezes that do not appear on the engineer's own laptop",
        ask: "Tell us about a fault you could not see on your own computer. How did you get to it?",
        explanation: "The problem depends on real conditions. Seeing it there, with a recording, turns a report into evidence before anybody changes code.",
        options: [
          ["strongest", "Join the dispatcher's call and record a performance profile while they type", "joined a dispatcher's call and recorded the freeze while they typed", "The problem is seen where it hurts, and a recording takes the place of opinions."],
          ["acceptable", "Load a copy of the Chennai data on your laptop and slow the processor down", "loaded the same data on the laptop and slowed it down", "The conditions are close, though the real cause might not be among them."],
          ["weak", "Read through all eleven changes and look for the one that seems most suspicious", "read through every change in the release to find a suspect", "Hours would go into opinions while dispatchers wait for each search."],
          ["harmful", "Tell the dispatchers the screen works here and ask them to clear their browser", "told the dispatchers that it works here and to clear their browser", "The people who are hurt by the fault would be left to solve it."],
        ],
      },
      {
        skill: REACT,
        topic: 0,
        prompt: "The profile shows that every key press renders the whole list of 3,000 parcels. The list sits in the component that holds the search text. What is the most fitting change?",
        when: "with a recording showing that each key press redraws the entire parcel list",
        ask: "Describe a change to the structure of a screen that made it faster. What did you move?",
        explanation: "The text changes on every key, and the list does not need to. Keeping the text in its own small component removes the work at its cause.",
        options: [
          ["strongest", "Move the search text into its own component and pass the list the finished query", "moved the search text into a part of its own", "The needless work ends at its cause, and the screen stays simple for the next person."],
          ["acceptable", "Wrap the list in `React.memo` and keep each of its props the same between key presses", "told the list not to redraw as long as its inputs stay the same", "It works today, and a careless change elsewhere would bring the freeze back."],
          ["weak", "Wait half a second after the last key before updating the text on screen", "delayed what the user types on the screen", "Dispatchers would exchange a freeze for letters that appear late."],
          ["harmful", "Remove the search box until the whole screen can be rewritten", "took the search box away until a rewrite", "People who search all day would lose the tool they need."],
        ],
      },
      {
        skill: "Releasing safely",
        topic: 3,
        prompt: "Your fix works on the call. It is 4 pm on Friday, dispatchers work through Saturday, and undoing Monday's release would also remove a tax change that must stay. What do you propose to your lead?",
        when: "with a tested repair ready late on a Friday and people working through Saturday",
        ask: "Tell us about something you released at an awkward time. How did you keep it safe?",
        explanation: "The fix is small, measured and reversible, and people suffer through Saturday without it. Releasing it to a few first with someone watching keeps the risk small.",
        options: [
          ["strongest", "Release only this fix to one depot now, watch it for an hour, then release it to all", "released only this repair to one depot, watched it and then gave it to all", "People get help before the weekend, and there is still a way back."],
          ["acceptable", "Release the fix to everyone now and stay available on Saturday morning", "released it to everyone and stayed available on Saturday", "Users come first here, with more depots at risk than was necessary."],
          ["weak", "Hold it until Monday, because Friday releases are bad practice", "held it back because Friday releases are bad practice", "A rule was followed while people worked a whole Saturday with a frozen screen."],
          ["harmful", "Release it together with two other changes that are waiting in the queue", "released it with two other waiting changes", "The one change that had been checked would carry two that had not."],
        ],
      },
      {
        skill: TEST,
        topic: 3,
        prompt: "On Monday your lead asks how the team would notice this earlier next time. What do you suggest?",
        when: "asked how the team could notice such a freeze before users do",
        ask: "What check exists today because of a mistake you were part of?",
        explanation: "The gap was that nobody tested with real amounts of data. A small check with a full list would have shown it before the release.",
        options: [
          ["strongest", "Add a check that types in the search with 3,000 parcels and fails above a time limit", "added a check that types into a full-size list and fails when it is slow", "The gap that let the fault through is closed for good."],
          ["acceptable", "Ask reviewers to try each change with a full depot's data before approving", "asked reviewers to try each change with a full depot's data", "It aims at the right gap, and it works only while everybody remembers."],
          ["weak", "Write a page explaining how React decides what to render", "wrote a page about how screens are drawn", "Colleagues would learn something, and the same fault would still be released."],
          ["harmful", "Name who made the change in the release notes so people take more care", "named the person behind the fault in the release notes", "People would start to hide their mistakes, and faults would be found later."],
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
        when: "with a driver who cannot tell the fields of a form apart with a screen reader",
        ask: "Tell us about a change you made for one person that helped everybody.",
        explanation: "A visible label tied to its field names it for a screen reader, stays when typing starts and gives a larger target to tap.",
        options: [
          ["strongest", "Add a visible label to each field, tied to it, and keep the hint for the format", "gave every field a visible label tied to it and kept the hint for the format", "One driver's problem is solved in a way that helps every driver on a moving van."],
          ["acceptable", "Add an `aria-label` to each field and leave the look of the form as it is", "named the fields for the screen reader only", "The driver can work again, while everyone else still loses the hint on typing."],
          ["weak", "Set the hint text again when a field loses focus", "brought the hint back when a field is left", "The driver would still hear fields without names and need a colleague's help."],
          ["harmful", "Build a second, simpler form for drivers who use a screen reader", "built a second form for people who use a screen reader", "Some drivers would be sent to a form that soon falls behind the main one."],
        ],
      },
      {
        skill: "Working with design",
        topic: 3,
        prompt: "The designer is not convinced. How do you take the conversation forward?",
        when: "with a designer who left the labels out on purpose",
        ask: "Tell us about a disagreement with a designer or a colleague from another field. What changed somebody's mind?",
        explanation: "Showing the real experience and a workable option keeps the designer in the decision and moves it on without a contest of opinions.",
        options: [
          ["strongest", "Play the form through a screen reader together and bring a version with small labels", "listened to the form together with the designer and brought a version with small labels", "Shared experience persuades, and the designer keeps a part in the solution."],
          ["acceptable", "Send the accessibility guideline that asks for visible labels and suggest a time to talk it over", "sent the guideline and suggested a time to talk", "The argument is well founded, though hearing the form would have said more."],
          ["weak", "Ask your lead to decide between the two of you", "asked the lead to decide", "A conversation between two colleagues would become a ruling that one of them loses."],
          ["harmful", "Add the labels without saying so, since the change is small", "added the labels without saying so", "The designer would find out later and trust the next change less."],
        ],
      },
      {
        skill: A11Y,
        topic: 2,
        prompt: "The labels are live. You have one more day to spend on accessibility this month. What gives the most for drivers and for the business?",
        when: "with one more day to spend on making the forms usable for all drivers",
        ask: "If you had a day to make our screens easier to use, how would you find out where to spend it?",
        explanation: "The drivers' other daily forms carry the same fault and the same cost. Fixing the shared field repairs all of them at once.",
        options: [
          ["strongest", "Make the shared field require a label, then fix each form that fails to build", "made the shared field demand a label and repaired every form that then failed", "The fault is ended everywhere at once and cannot return unseen."],
          ["acceptable", "Test the three forms drivers use most and fix what you find there", "tested and repaired the forms drivers use most", "The effort goes where the use is, and the remaining forms keep the fault."],
          ["weak", "Run an automatic checker over the public website and list its findings", "ran an automatic checker over the public website", "A long list would be produced about pages that drivers do not use."],
          ["harmful", "Add a note to the form asking drivers to report anything on it that they cannot use", "asked drivers to report what they cannot use", "The people who are shut out would be given the work of finding the faults."],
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
        when: "with several possible reasons for a parcel status that is sometimes wrong",
        ask: "Tell us about a problem with several possible causes. How did you decide where to look?",
        explanation: "There are three possible causes with three different owners. Sorting real complaints by cause shows which one is worth fixing first.",
        options: [
          ["strongest", "For a week of complaints, how long after delivery each wrong status was seen", "compared how long after delivery each wrong status had been seen", "The complaints themselves show which cause matters most, before any work is spent."],
          ["acceptable", "How often drivers' updates arrive more than ten minutes late", "counted how often drivers' updates come in late", "One cause is measured well, and the other two stay unknown."],
          ["weak", "Which browsers and which phones the customers who complained this week were using", "asked which browsers and phones the customers used", "None of the causes depends on that, so a week of answers would settle nothing."],
          ["harmful", "Nothing. Refresh the page every second, which covers every cause", "made the page ask for the status every second", "The service would be flooded, and late updates from drivers would still be late."],
        ],
      },
      {
        skill: "Working with an API",
        topic: 1,
        prompt: "It turns out that two thirds of the complaints come from pages left open. What is the most fitting change?",
        when: "with most wrong statuses coming from pages that customers leave open",
        ask: "How do you decide how often a screen should ask for new data?",
        explanation: "An open page needs a fresh answer while someone is looking. Asking again when the tab is looked at, and now and then while it is, gives that at little cost.",
        options: [
          ["strongest", "Ask again when the tab becomes visible and once a minute while it is", "asked for the status again when the page is looked at and now and then while it is open", "Customers see fresh news, and the service is not asked for anything nobody reads."],
          ["acceptable", "Add a Refresh button beside the status with the time it was last read", "added a button to refresh and the time of the last reading", "It is honest and simple, and the customer has to do the work."],
          ["weak", "Reload the whole page every five minutes", "reloaded the whole page every few minutes", "Readers would be interrupted, and the news could still be old."],
          ["harmful", "Turn off all caching for the tracking service", "turned off all reuse of answers in the tracking service", "Every other page that relies on the service would become slower to help this one."],
        ],
      },
      {
        skill: "Honest interfaces",
        topic: 2,
        prompt: "Late updates from drivers remain and cannot be fixed this quarter. What should the page say in the meantime?",
        when: "choosing what the page should say while some updates still arrive late",
        ask: "Tell us about a time a screen or a message had to admit that something was uncertain. What did it say?",
        explanation: "The page knows when the status was reported. Saying so lets the customer judge, without claiming more than is known.",
        options: [
          ["strongest", "\"Out for delivery, reported at 2:10 pm. Updates can arrive late in some areas.\"", "showed the status with the time it was reported and said that updates can be late", "Customers can judge for themselves, and fewer of them need to call."],
          ["acceptable", "\"Out for delivery. This status may not be up to date.\"", "said that the status might be out of date", "That is truthful, and it leaves the customer without a time to go by."],
          ["weak", "\"Your parcel is on its way! We will update you soon.\"", "wrote a cheerful message without any facts", "A worried customer would learn nothing and call Support."],
          ["harmful", "\"Delivered\", once the expected time has passed", "showed the parcel as delivered once the expected time had passed", "The page would state something that nobody has confirmed, and complaints would grow."],
        ],
      },
    ]
  ),
  REVIEW_CASE,
  caseStudy(
    "junior-frontend-vague-ticket",
    "One line of instructions",
    "You pick up a ticket that says only \"Make the shipments table better on mobile\". It was written by a product manager who is on leave until Thursday. The table has nine columns, and warehouse staff open it on phones. You have two days for it.",
    [
      {
        skill: "Understanding the need",
        topic: 2,
        prompt: "How do you begin?",
        when: "with a one-line ticket and its author on leave",
        ask: "Tell us about a task that was described badly. What did you do before you started?",
        explanation: "The people who use the table know what is wrong with it. Ten minutes with one of them gives the ticket the meaning it lacks.",
        options: [
          ["strongest", "Ask a warehouse colleague which columns they need on a phone, and sketch from that", "asked a warehouse colleague what they need on a phone and sketched from that", "Two days of work begin with the real need and not with a guess."],
          ["acceptable", "Look at usage data for the columns people sort and filter by on phones", "looked at what people sort and filter by on their phones", "The figures show what is used, though not why people struggle with it."],
          ["weak", "Shrink the text until all nine columns fit on the screen", "made the text smaller until all columns fit", "The words of the ticket would be met, and nobody could read the table."],
          ["harmful", "Hide the last five columns on phones, since they would not fit anyway", "hid the last columns on phones", "Somebody in the warehouse may lose the one column their work depends on."],
        ],
      },
    ]
  ),
  GENERATED_CODE_CASE,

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
    when: "asked to write a function that groups delivery events by day",
    ask: "Talk us through a function you wrote that sorts or groups data. Which cases did you test?",
    full: ["wrote a full solution that groups the events", "A complete attempt shows somebody who can turn a list of rules into working code."],
    started: ["started grouping the events and stopped before the function was usable", "There is too little code to show how everyday data would be handled at work."],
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
    when: "asked to write the part of a tracking page that loads a parcel's status",
    ask: "Show us how a screen of yours loads data. What does the user see when it fails?",
    full: ["wrote a complete piece that loads the status", "A finished piece of this kind is the core of most screens in this job."],
    started: ["started the loading code and did not finish it", "Loading data safely is daily work here, so this is worth seeing done in person."],
    explanation: "A strong answer models the three states as one value, aborts in the effect's cleanup and gives the page a retry that runs the same path.",
    looksFor: [
      "Aborts or ignores the earlier request when `id` changes or the page closes",
      "Keeps loading, loaded and failed as one state that cannot contradict itself",
      "Does not report an aborted request as an error",
      "Offers a retry without repeating the loading code",
    ],
  }),
]);
