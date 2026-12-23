// Junior, IT, for people who build phone apps. Fifteen conceptual, thirteen
// case and two coding questions, with Kotlin and work without a network first.
import { CHARGED_TWICE, EXPORT_STOPS, IS_IT_TESTED, LEAKED_KEY, MANY_CHANGES, MISSING_POSTCODE, PAGE_COUNT, PAID_TWICE, READ_THE_LOG, THREE_WEIGHTS, TWICE_THE_TIME, UNTIDY_MODULE } from "./junior-software";
import { GENERATED_CODE_CASE, REVIEW_CASE, SAVE_FAILS } from "./shared";
import { buildPaper, caseStudy, coding, concept } from "./types";

const KOTLIN = "Kotlin";
const OFFLINE = "Offline sync";

const MISSING_NAME = concept(
  {
    skill: KOTLIN, topic: 0, prompt: "Some parcels have no driver yet. What does this function return for them?",
    code: { language: "plaintext", text: `data class Driver(val name: String?)
data class Parcel(val driver: Driver?)

fun driverName(parcel: Parcel): String =
    parcel.driver?.name ?: "Not assigned"` },
    when: "reading a Kotlin function for parcels that have no driver yet",
    ask: "Where did a missing value last surprise you in Kotlin, and how did you deal with it?",
    explanation: "`?.` gives null when there is no driver, and `?:` puts the text in place of null. The same happens for a driver without a name.",
  },
  [["The text \"Not assigned\"", "read correctly what happens to a missing value", "Screens built on that knowledge show a clear word where others would crash."]],
  [
    ["It stops with a NullPointerException", "expected a crash on a missing value", "Needless checks would be written around code that is already safe."],
    ["The text \"null\"", "expected the word null on the screen", "The two signs that Kotlin offers for missing values would go unused."],
    ["An empty text", "expected an empty text", "A blank space on the screen would be accepted where a word was meant to appear."],
  ]
);

const FROZEN_SCREEN = concept(
  { skill: KOTLIN, topic: 1, prompt: "An app reads 3,000 stops from its database when a screen opens, and the screen freezes for a second. Reading happens in `viewModelScope.launch { ... }`. What is the usual repair?", when: "with a screen that freezes while an app reads its database", ask: "How do you find out what is blocking the screen in an app?", explanation: "`viewModelScope` starts on the main thread, which also draws the screen. `withContext(Dispatchers.IO)` moves the reading elsewhere and brings the result back." },
  [["Do the reading inside `withContext(Dispatchers.IO)`", "moved the reading away from the thread that draws the screen", "Drivers can scroll and tap while the data arrives."]],
  [
    ["Use `GlobalScope.launch` in place of `viewModelScope.launch`", "started the work in a scope that never ends", "The work would go on after the screen is closed and drain the battery."],
    ["Add `delay(1000)` before the reading so that the screen can be drawn first", "put a pause before the reading", "The same freeze would come one second later."],
    ["Wrap the reading in `runBlocking`", "blocked the thread until the reading was done", "The screen would freeze for certain, and Android may close the app."],
  ]
);

const EVERY_STATE = concept(
  { skill: KOTLIN, topic: 1, prompt: "A screen is loading, shows stops or shows an error. Why describe these three with a `sealed interface` and read them with `when`?", when: "asked why the states of a screen should be a closed set", ask: "How do you describe the states of a screen in your code?", explanation: "The compiler knows all three states. If a fourth is added, every `when` that must give a result and forgets it stops compiling, so nothing is overlooked." },
  [["The compiler points to every place that forgets a state", "used the compiler to find forgotten states", "A new state cannot slip into the app without a screen for it."]],
  [
    ["The app uses less memory, because only one of the states exists at any time", "expected the app to use less memory", "A small effect would be taken for the reason, and the safety would be missed."],
    ["The states can be sent to the server without any further work", "expected the states to travel to the server by themselves", "Work on sending them would be left out of the plan."],
    ["`when` is faster than `if`", "expected the code to run faster", "The choice would rest on a difference nobody can measure."],
  ]
);

const KEPT_ON_THE_PHONE = concept(
  { skill: OFFLINE, topic: 0, prompt: "Drivers mark deliveries as done in places without a signal. What must the app store on the phone for each one?", when: "asked what an app must store for work done without a signal", ask: "What did an app of yours keep on the phone, and for how long?", explanation: "The change itself has to survive a restart, and an id made on the phone lets the server see that a second attempt is the same delivery. The rest can be fetched again." },
  [
    ["The change with the time at which it was made", "stored the change with its time", "Nothing the driver did gets lost, even if the phone is switched off."],
    ["An id for the change, created on the phone", "gave each change an id on the phone", "The server can tell a repeated message from a second delivery."],
  ],
  [
    ["A picture of the screen at that moment", "stored a picture of the screen", "No server can read a delivery from a picture."],
    ["The strength of the signal", "stored the strength of the signal", "It explains the delay and saves nothing of the work."],
  ]
);

const TWO_EDITS = concept(
  { skill: OFFLINE, topic: 2, prompt: "Without a signal, a driver changes the phone number of a customer. In the office, someone changes the delivery hour of the same customer. Both reach the server later. What should happen?", when: "with two people changing different parts of the same record", ask: "Tell us how your app decided between two changes to the same thing.", explanation: "The two changed different things, so both can be kept. Sending only the field that was changed, and not the full record, makes that possible." },
  [["Both changes are kept, since the app sends only the field that was changed", "kept both changes by sending only what had changed", "Neither the driver's work nor the office's is lost."]],
  [
    ["The change that arrives last replaces the whole record", "let the last arrival replace everything", "One of the two changes would vanish without a word."],
    ["The office always wins, since it has the better overview", "always preferred the office", "The driver's correction would be lost each time, and drivers would stop making any."],
    ["Both are refused, and the two people are asked to agree by telephone", "refused both and asked people to agree", "Two people would talk about a conflict that does not exist."],
  ]
);

const WHEN_TO_SEND = concept(
  { skill: OFFLINE, topic: 3, prompt: "The signal comes back for 20 seconds at a crossing. 60 changes and 40 photos are waiting on the phone. What does the app send first?", when: "with a short moment of signal and much waiting to be sent", ask: "How does your app use a short moment of signal?", explanation: "The changes are tiny and tell customers what has happened. Photos are large and can wait for a better connection." },
  [["The changes from the oldest to the newest, and the photos later", "sent the small changes in order and left the photos for later", "Customers and the office know what has been delivered, even if the signal is lost again."]],
  [
    ["The photos first, because they take longest", "sent the large photos first", "The signal would be gone before one of them had arrived."],
    ["Everything at the same time, to use the full 20 seconds", "sent everything at the same time", "A hundred transfers would share a weak line, and few would finish."],
    ["Nothing until the phone is on wireless network in the depot", "waited for the network in the depot", "Customers would wait until the evening to learn that their parcel had come."],
  ]
);

const LOST_DELIVERIES = caseStudy(
  "junior-mobile-lost",
  "Delivered twice, or not at all",
  "The drivers' app keeps deliveries on the phone and sends them when there is a signal. Since version 4.2, the office has seen two things. Some deliveries appear twice. Others are missing, although the driver saw a green tick. The missing ones come from drivers who closed the app straight after the tick. About 1,200 drivers use the app, and half have version 4.2.",
  [
    {
      skill: OFFLINE, topic: 1, prompt: "What do you look into first?",
      when: "with deliveries missing although drivers had seen a green tick",
      ask: "How did you find a fault that only appeared on other people's phones?",
      explanation: "The missing ones belong to drivers who closed the app at once. That points to a tick shown before the change was safely stored, and it can be tried out in a minute.",
      options: [
        ["strongest", "Whether the tick appears before the change is stored: mark one, close the app, open it", "tried out whether the tick appears before the change is stored", "One minute with a phone shows whether the app promises too much."],
        ["acceptable", "The server's log for one of the missing deliveries", "looked for a missing delivery in the server's log", "It shows that nothing arrived, and the reason is still on the phone."],
        ["weak", "Which phones the drivers use, and how old they are", "looked at the drivers' phones", "Time would go into a list, although the pattern is already known."],
        ["harmful", "Nothing yet: ask the drivers to wait a moment before they close the app", "asked drivers to wait before closing the app", "The company's records would depend on drivers never being in a hurry."],
      ],
    },
    {
      skill: KOTLIN, topic: 0, prompt: "The code shows the tick, and only then calls `scope.launch { dao.save(delivery) }`. Which change repairs it?",
      when: "repairing Kotlin code that shows success before it has saved",
      ask: "How do you make sure in Kotlin that one step waits for another?",
      explanation: "The launch only starts the saving. Inside one coroutine, the line after `dao.save` runs when the saving is done, so the tick belongs there.",
      options: [
        ["strongest", "Put both in one `launch`: first `dao.save(delivery)`, then show the tick", "saved first and showed the tick after it, in one coroutine", "The tick tells the truth, and the screen stays quick."],
        ["acceptable", "Call `runBlocking { dao.save(delivery) }` before showing the tick", "blocked the screen until the saving was done", "Nothing gets lost any more, and slow phones will stutter with every tick."],
        ["weak", "Show the tick two seconds later", "delayed the tick by a fixed time", "On a slow phone, two seconds will one day be too short."],
        ["harmful", "Catch every exception around the launch, so that nothing can go wrong", "caught every error without looking at it", "Failed saves would become invisible as well."],
      ],
    },
    {
      skill: OFFLINE, topic: 2, prompt: "The doubles have another cause: the phone sends again when it gets no answer. What is the lasting repair?",
      when: "with a phone that sends again whenever no answer comes",
      ask: "Why can a phone never be sure that a message has arrived? What follows from that?",
      explanation: "A lost answer looks the same as a lost message, so sending again is right. The same id on each attempt lets the server store the delivery once.",
      options: [
        ["strongest", "Send the same id with every attempt, and let the server store each id once", "sent the same id each time so that the server stores it once", "The phone may try as often as it likes, and the office sees one delivery."],
        ["acceptable", "Have the server ignore a second delivery of the same parcel on the same day", "had the server ignore a second delivery on the same day", "The doubles go away, along with the rare parcel that really was delivered twice."],
        ["weak", "Wait for the answer a minute longer before trying again", "waited longer before sending again", "There will be fewer doubles, and they will never stop."],
        ["harmful", "Send each delivery once and never again", "gave up sending again", "Each lost message would be a delivery nobody hears of."],
      ],
    },
    {
      skill: "Releasing safely", topic: 3, prompt: "The repair is ready. How does it reach the drivers?",
      when: "bringing a repair to drivers who work all day with the app",
      ask: "How do you release a new version of an app that people need for their work?",
      explanation: "An app cannot be taken back from a phone. A small group first shows whether the repair works in real vans, before 1,200 drivers depend on it.",
      options: [
        ["strongest", "To 50 drivers for two days, then to all, while the office watches doubles and gaps", "released it to a small group first and watched the result", "If something is wrong with the repair, it shows in fifty vans and not in all."],
        ["acceptable", "To all drivers tonight, after a careful test on three phones", "released it to everybody after a careful test", "The harm ends sooner, and three phones have to speak for all the others."],
        ["weak", "With the next planned version in five weeks", "waited for the next planned version", "Five more weeks of missing deliveries would follow."],
        ["harmful", "To all drivers now, and the test can follow tomorrow", "released it before it was tested", "A new fault could stop every van, and no phone can be called back."],
      ],
    },
  ]
);

export const JUNIOR_MOBILE = buildPaper("junior-mobile", "Mobile engineering, Junior", [
  "An app lives on phones that nobody can reach, so knowing Kotlin well and storing work safely matter from the very first task.",
  "Phones lose their signal, their battery and their users' patience, and the craft lies in expecting each of these before it happens.",
  "Drivers do their work with the app in one hand, and what it promises on the screen is what customers are told.",
  "A release cannot be taken back from a phone, which makes small steps and early honesty the way to good results here.",
], [
  MISSING_NAME, FROZEN_SCREEN, EVERY_STATE, KEPT_ON_THE_PHONE, TWO_EDITS, WHEN_TO_SEND, THREE_WEIGHTS, MISSING_POSTCODE, PAID_TWICE, PAGE_COUNT, MANY_CHANGES, READ_THE_LOG, LEAKED_KEY, TWICE_THE_TIME, SAVE_FAILS,
  LOST_DELIVERIES, CHARGED_TWICE, EXPORT_STOPS, IS_IT_TESTED, UNTIDY_MODULE, REVIEW_CASE, GENERATED_CODE_CASE,
  coding({
    skill: OFFLINE,
    topic: 0,
    // shortcut: the coding questions are in Java, because the product's editor has no Kotlin.
    language: "java",
    languages: ["java"],
    prompt: "Write `toSend`. A phone has stored changes to deliveries while it was offline. The method returns the changes that still have to be sent.\n\nIf a delivery was changed several times, only its newest change is sent. Changes the server has already confirmed are left out. The result goes from the oldest to the newest.",
    constraints: "Each `Change` has a `deliveryId`, a `madeAt` in milliseconds and `confirmed`.\nIf the newest change of a delivery is confirmed, nothing is sent for that delivery.\nAn empty list gives an empty result.",
    starter: `record Change(String deliveryId, long madeAt, boolean confirmed) {}

class Outbox {
    static List<Change> toSend(List<Change> stored) {
        // Your code here
        return List.of();
    }
}
`,
    when: "asked to write the method that decides what a phone still has to send",
    ask: "Talk us through a piece of code of yours that works without a network. What did you do about old changes?",
    full: ["wrote a full solution for choosing what a phone still has to send", "Somebody who can write this can be trusted with work that drivers did without a signal."],
    started: ["began the method for unsent changes and left most of it open", "The heart of an app that works offline is still missing, so ask to see it done in person."],
    explanation: "A clear answer finds the newest change of each delivery first and looks at the confirmation only afterwards, so an older change is never sent over a newer one.",
    looksFor: [
      "Finds the newest change of each delivery before looking at whether it is confirmed",
      "Never sends an older change of a delivery whose newest one is confirmed",
      "Returns the result from the oldest to the newest",
      "Does not change the list it was given",
    ],
  }),
  coding({
    skill: "Reading and writing code",
    topic: 1,
    language: "java",
    languages: ["java"],
    prompt: "Write `nextStops`. It takes a driver's stops for the day and returns the ids of the stops that are still open and must be reached within the next `minutes`.\n\nThe most urgent stop comes first. If two stops have the same time, the one with the smaller id comes first.",
    constraints: "Each `Stop` has an `id`, a `dueAt` in minutes since midnight and `done`.\nA stop that is already late still counts and comes before the others.\nA stop due exactly at the end of the period counts.",
    starter: `record Stop(int id, int dueAt, boolean done) {}

class Route {
    static List<Integer> nextStops(List<Stop> stops, int now, int minutes) {
        // Your code here
        return List.of();
    }
}
`,
    when: "asked to write the method that picks a driver's next stops",
    ask: "Which unusual cases do you try before you call a method finished?",
    full: ["wrote a full solution for picking the next stops", "The rules were turned into working code, with their edges included."],
    started: ["began the method for the next stops without finishing it", "It is too early to say how rules with edges would be handled in daily work."],
    explanation: "A strong answer keeps late stops, includes the last minute of the period and sorts by time first and id second.",
    looksFor: [
      "Leaves out stops that are done",
      "Keeps stops that are already late",
      "Includes a stop due exactly at the end",
      "Sorts by time and then by id",
    ],
  }),
]);
