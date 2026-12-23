import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

/** QA Engineer, Junior. */
export const QA: Paper = {
  conceptual: [
    ask("Test automation", "Which tests should run on every change?", "Fast ones that cover the parts most used and most often broken", "People wait for them, so they have to be quick and worth the wait.", ["Every test the team has, however long it takes"]),
    ask("Test automation", "A test fails about once in ten runs with no change in the code. What do you do?", "Take it out of the main run, find the cause and bring it back", "A test that cannot be trusted teaches people to ignore failures.", ["Run it again until it passes"]),
    ask("Test automation", "What is worth automating first?", "A check that is repeated often and costs much when it is missed", "The time is earned back quickly where a miss is dear.", ["The check that is hardest to do by hand"]),
    ask("Test automation", "Which of these keep a test easy to maintain? Choose every correct answer.", ["It sets up its own data", "Its name says what must be true", "It checks one behaviour"], "A failure then points at one thing and can be read by anyone.", ["It continues where the last test stopped"]),
    ask("Test automation", "All tests pass and a customer still finds a fault. What do you add?", "A test that repeats the customer's steps and fails before the repair", "The test proves both the fault and the repair.", ["More tests of the same page"]),
    ask("API testing", "An API answers 200 with an empty list when the customer does not exist. What do you raise?", "The answer hides a mistake, because the caller cannot tell it from a customer without orders", "Two different facts need two different answers.", ["Nothing, because 200 means success"]),
    ask("API testing", "Which of these belong in the test of an API that takes payments? Choose every correct answer.", ["The same request sent twice", "An amount of zero", "A request without permission"], "Each one is a case in which money or access can go wrong.", ["The colour of the pay button"]),
    ask("API testing", "What does a contract test between two teams check?", "That the shape of the messages both sides rely on has not changed", "Each team can then change its own side without breaking the other.", ["That both services answer quickly"]),
    ask("API testing", "Which status fits a request for something that belongs to another customer?", "404", "It does not reveal that the item exists.", ["200 with a warning"]),
    ask("API testing", "How do you test what happens when a provider is down?", "Replace it with a stand-in that fails or answers late", "The failure can then be repeated whenever it is needed.", ["Wait until the provider has an outage"]),
    ask("Playwright", "Why is this wait a problem?", "It is too long on a good day and too short on a bad one", "The test should wait for the thing it needs, not for a fixed time.", ["Playwright does not allow waits"], {
      language: "typescript",
      text: "await page.click(\"text=Pay\");\nawait page.waitForTimeout(5000);\nexpect(await page.textContent(\"#status\")).toBe(\"Paid\");",
    }),
    ask("Playwright", "Which way of finding a button breaks least often?", "By its role and its visible name", "Those change only when the button changes for the person too.", ["By its position in the page"]),
    ask("Playwright", "Twenty tests need a signed-in person. How do you avoid signing in twenty times?", "Sign in once, save the session and start each test from it", "The tests stay independent and the run gets shorter.", ["Run all twenty in one long test"]),
    ask("Playwright", "Which of these help to find why a test failed on the server? Choose every correct answer.", ["A trace of the run", "A screenshot at the failure", "The network calls that were made"], "Together they show what the page did and what it was told.", ["The number of tests in the file"]),
    ask("Playwright", "A payment page opens inside a frame of another site. What do you do in the test?", "Address the frame first and then the field inside it", "The field is not part of the outer page.", ["Skip it, because frames cannot be tested"]),
  ],
  cases: [
    {
      title: "A release on Thursday evening",
      situation:
        "The team wants to release at six. At four you find that the refund page shows the wrong amount for orders with a discount. Refunds are about one in fifty orders. The product owner says that it can wait until Monday.",
      parts: [
        part("Test automation", "execution", "Giving a clear release opinion", "What do you say?", [
          "Say how many refunds the fault touches by Monday, and offer to release with refunds on discounted orders held back",
          "Say that the release has to stop",
          "Agree, and write it down for Monday",
        ], "The owner can decide well when the effect and another way are on the table."),
        part("API testing", "depth", "Finding how wide a fault is", "How do you check whether other amounts are wrong?", [
          "Test the calculation behind the page with a table of orders, with and without each kind of discount",
          "Look at the refund page with several orders",
          "Ask the developer whether anything else changed",
        ], "The calculation is shared, so testing it shows every place that is affected."),
        part("Test automation", "stakeholders", "Working with a product owner", "On Monday the owner says that testing slows the team down. How do you answer?", [
          "Go through the last ten faults together, and agree which checks would have caught them sooner",
          "Explain why testing matters",
          "Offer to test less on small changes",
        ], "Real cases turn a complaint into a shared list."),
      ],
    },
    {
      title: "Two hours to run the tests",
      situation:
        "The full run takes two hours, so developers start it and forget it. Three tests fail at random. Last month a broken payment form reached customers because a real failure was taken for one of the random ones.",
      parts: [
        part("Playwright", "sustain", "Restoring trust in the tests", "What comes first?", [
          "Take the three random ones out of the main run today, and repair or delete each within the week",
          "Run failed tests a second time automatically",
          "Ask developers to read every failure with care",
        ], "A red result has to mean something again."),
        part("Test automation", "delivery", "Shortening the wait", "How do you bring two hours down?", [
          "Measure which tests take longest, move checks of rules below the browser, and run the rest side by side",
          "Buy faster machines",
          "Run the full set only at night",
        ], "Most of the time is in a few slow tests that do not need a browser."),
        part("Playwright", "impact", "Showing that the change helped", "How do you show after a month that it worked?", [
          "Show the waiting time, the false alarms and the faults that reached customers, before and after",
          "Show how many tests there are now",
        ], "Those three are what the team and the customers feel."),
      ],
    },
    {
      title: "A new payment provider in five weeks",
      situation:
        "The company will add a second payment provider in five weeks. The provider has a test system that is often down. Two developers do the work, and you are the only tester.",
      parts: [
        part("API testing", "leadership", "Bringing testing forward", "When do you begin, and with what?", [
          "Write the cases with the developers in the first week, from the provider's own description, and build a stand-in for it",
          "Prepare your test plan and begin when the first version is ready",
          "Wait until the provider's test system is stable",
        ], "The cases shape the work, and the stand-in removes the waiting."),
        part("API testing", "sector", "Knowing how payments go wrong", "Which case do you put at the top?", [
          "Put a payment that the bank took while our side timed out",
          "Put a card with a wrong number",
          "Put a very large amount",
        ], "The customer has paid and we do not know it, which is the worst outcome."),
        part("Playwright", "scale", "Covering two providers without double work", "How do you organise the tests?", [
          "Write one set of cases that runs against each provider, and keep the few differences apart",
          "Copy the present tests and change them",
          "Test the new provider by hand",
        ], "A third provider would then cost very little."),
      ],
    },
    {
      title: "Where to spend one quarter",
      situation:
        "The company wants to open in two more countries this year. Your manager asks what testing should look like by then. Today there are no checks for currencies, languages or local rules.",
      parts: [
        part("Test automation", "agenda", "Fitting quality to the plan", "What do you propose first?", [
          "Name the three things that would stop a launch if they were wrong, and build checks for those",
          "Write a full test plan for all countries",
          "Translate the present tests",
        ], "The launch depends on a few things, and they can be ready in time."),
        part("API testing", "model", "Understanding what the customer pays for", "Which currency fault matters most?", [
          "Name rounding, because it is small on one order and large over a month, and the books will not agree",
          "Name the currency sign on the wrong side",
        ], "Finance and the customer both see a rounding fault, and it adds up."),
        part("Playwright", "stage", "Growing in step with the team", "Your manager offers you a second tester or a tool. What do you choose?", [
          "Ask which gap costs most now, and choose the person if the gap is time with developers",
          "Choose the tool, because it does not need training",
          "Choose the person, because more hands are always better",
        ], "The choice follows from the gap."),
      ],
    },
    ...earlyCareer("Test automation", "API testing", { owns: "Ownership", writes: "Clear writing" }),
  ],
  coding: [],
};
