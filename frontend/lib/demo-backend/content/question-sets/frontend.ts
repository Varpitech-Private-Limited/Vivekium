import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

/** Frontend Engineer, Junior. */
export const FRONTEND: Paper = {
  conceptual: [
    ask("TypeScript", "What does the type of `status` become inside the first branch?", "The string \"loading\" only", "The check narrows the union to the one value that passes it.", ["Any string", "The whole union, because types are not changed by a check"], {
      language: "typescript",
      text: "type Status = \"loading\" | \"ready\" | \"failed\";\n\nfunction label(status: Status) {\n  if (status === \"loading\") {\n    return status;\n  }\n}",
    }),
    ask("TypeScript", "An API may leave out a field. How should the type say so?", "Mark it optional and handle the case where it is missing", "The compiler then asks for the missing case wherever the field is read.", ["Type it as always present and trust the API"]),
    ask("TypeScript", "Why is `unknown` safer than `any` for data from outside?", "It must be checked before it is used", "The compiler refuses to use it until the code has proved what it is.", ["It is faster when the program runs"]),
    ask("TypeScript", "Which of these does the compiler catch before the code runs? Choose every correct answer.", ["A misspelt property name", "A missing case in a checked union", "A function called with too few arguments"], "All three are visible in the types, without running anything.", ["A server that answers with the wrong data"]),
    ask("React", "A list item keeps the wrong text after the list is sorted. What is the usual cause?", "The position in the list is used as the key", "React matches items by key, so a position moves the old state to a new item.", ["The list is sorted inside the component"]),
    ask("React", "When does an effect with an empty dependency list run?", "Once, after the component first appears", "Nothing it depends on can change, so it does not run again.", ["After every render"]),
    ask("React", "A value can be worked out from two props. Where should it live?", "It should be calculated while rendering", "A stored copy can fall out of step with the props.", ["In state, updated by an effect when a prop changes"]),
    ask("React", "Which of these cause a component to render again? Choose every correct answer.", ["Its state changes", "Its parent renders", "A context it reads changes"], "All three can change what it shows.", ["A plain variable outside the component changes"]),
    ask("Accessibility", "What must a button that shows only an icon have?", "A name that a screen reader can say", "Without a name it is announced only as a button.", ["A larger size than the other buttons"]),
    ask("Accessibility", "A dialog opens. Where should the keyboard focus go?", "Into the dialog, and back to the button that opened it on closing", "A person using a keyboard has to be where the work is, and return to where they were.", ["It should stay on the page behind the dialog"]),
    ask("Accessibility", "Which of these fail people who cannot see colour well? Choose every correct answer.", ["A red border as the only sign of an error", "A chart whose lines differ only by colour", "A required field marked only in orange"], "Each one carries its meaning in colour alone.", ["An error in red that also says what is wrong"]),
    ask("Accessibility", "Which element should open another page?", "A link", "A link can be opened in a new tab and is announced as leading somewhere.", ["A button with a click handler"]),
    ask("Component testing", "What should a test of a form look for?", "What a person sees and can do, such as the message after a wrong entry", "The test then survives a change of the code behind the form.", ["The names of the functions the form calls inside"]),
    ask("Component testing", "A test passes alone and fails with the others. What is the likely cause?", "Something is left behind by an earlier test", "Shared state makes the result depend on the order.", ["The test runner is too slow"]),
    ask("Page speed measurement", "Which measure shows best when a person sees the main content?", "The time until the largest item in view has been drawn", "It follows what the person is waiting to see.", ["The size of all files on the page"]),
  ],
  cases: [
    {
      title: "The dispatch screen that nobody can tab through",
      situation:
        "Dispatchers use one screen for eight hours a day. Two of them use only the keyboard. The new version has a table with menus that open on hover, and it is due on Thursday. The designer is proud of it.",
      parts: [
        part("Accessibility", "depth", "Building for the keyboard", "What do you change before Thursday?", [
          "Make every menu open and close from the keyboard, with the focus always visible, and test it without a mouse",
          "Add a note that explains the keyboard shortcuts",
          "Release it and correct the menus in the next version",
        ], "Two people cannot work with the screen as it is."),
        part("Accessibility", "stakeholders", "Working with a designer", "The designer does not want visible focus lines. What do you say?", [
          "Show the screen being used with a keyboard only, and offer a focus style that suits the design",
          "Follow the design and raise it later",
          "Add the browser's own focus line without telling the designer",
        ], "Seeing the problem changes the talk from taste to use."),
        part("Component testing", "delivery", "Keeping a fix in place", "How do you make sure that the next change does not break it?", [
          "Add a test that goes through the menu with the keyboard, and put it in the shared component",
          "Ask the reviewers to remember keyboard use",
        ], "The shared component carries the fix to every screen that uses it."),
      ],
    },
    {
      title: "Six versions of one button",
      situation:
        "You find six different buttons across the operations screens. A shared one exists, but it does not support the small size that two screens need. You have a feature to finish this week.",
      parts: [
        part("React", "execution", "Improving a shared part while delivering", "What do you do?", [
          "Add the small size to the shared button, use it in your feature, and list the other places for later",
          "Copy the closest button for this week and plan the clean-up",
          "Replace all six buttons before you begin the feature",
        ], "The feature is delivered and the shared part gets better."),
        part("TypeScript", "leadership", "Helping others adopt it", "Colleagues go on writing their own buttons. What helps most?", [
          "Show in one of their reviews how the shared button does it, and make it easy to find with examples",
          "Send a message that asks everybody to use the shared button",
        ], "People change when the shared way is the easier way."),
      ],
    },
    {
      title: "The slow planning page",
      situation:
        "Planners say that the planning page takes too long to open in the morning. It loads the map, the table and last month's history at once. A colleague suggests rewriting it.",
      parts: [
        part("Page speed measurement", "scale", "Finding what slows a page used every day", "What is your first step?", [
          "Measure what the planners wait for on their own machines, and record the times before you change anything",
          "Load the history only when it is opened",
          "Compress the images on the page",
        ], "The measure shows where the time goes and whether the change helped."),
        part("React", "stage", "Building for the size the business has reached", "The table holds nine thousand rows. How do you show it?", [
          "Draw only the rows in view and fetch more as the planner scrolls",
          "Show the first hundred rows with a button for more",
          "Show all rows and hide the ones that do not match",
        ], "The page stays quick however long the table becomes."),
      ],
    },
    {
      title: "A form that loses what people type",
      situation:
        "Depot staff fill in a long damage form on a tablet in the yard. When the connection drops they lose everything. Some have gone back to paper. The operations lead wants to know what can be done.",
      parts: [
        part("React", "sector", "Designing for the place of work", "What do you suggest?", [
          "Keep what is typed on the tablet, show that it is saved there, and send it when the connection returns",
          "Split the form into shorter pages",
          "Show a warning when the connection is weak",
        ], "The yard will always have weak spots, so the form has to work through them."),
        part("Component testing", "model", "Tying the work to its cost", "How do you explain why this should come before a new feature?", [
          "Show how many forms were lost last month and what a missing damage record costs the company",
          "Explain that staff are unhappy with the form",
        ], "A cost can be compared with the value of the feature."),
        part("TypeScript", "agenda", "Asking how the work fits the plan", "You are given a task with no reason attached. What do you do?", [
          "Ask what it should change for the depots, and offer a smaller first step if there is one",
          "Build it as described and ask at the end",
        ], "Knowing the aim lets a developer find the shorter way."),
      ],
    },
    ...earlyCareer("Component testing", "Page speed measurement", { writes: "Clear writing" }),
  ],
  coding: [
    { skill: "TypeScript", title: "Group shipments by depot", question: "Write a function that takes a list of shipments, each with a depot and a weight, and returns the total weight for each depot, heaviest first." },
    { skill: "React", title: "A search box that waits", question: "Write a hook that returns a search term only after the person has stopped typing for a given time, and that cleans up after itself." },
  ],
};
