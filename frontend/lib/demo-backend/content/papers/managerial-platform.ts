// Platform, cloud and reliability engineers above the junior level. Ten
// conceptual and twenty case questions on running systems that others rely on.
import { DRIVER_DATA, ERROR_BUDGET, HOURLY_COPY, MANAGED_QUEUE, OUTAGE, STRUGGLING, SUPPLIER, UNTRIED_BACKUP } from "./managerial-engineering";
import { buildPaper, caseStudy, concept, tagged } from "./types";

const AWS = "AWS";
const CODE = "Infrastructure as code";
const SEEING = "Observability";
const INCIDENT = "Incident response and on-call";
const CLUSTER = "Containers and clusters";
const PIPELINE = "Deployment pipelines";

const ACCESS_WITHOUT_KEYS = concept(
  { skill: AWS, topic: 0, prompt: "A service on AWS has to read files from one S3 bucket. How do you give it access?", when: "giving a service on AWS access to one bucket", ask: "How do your services get their rights in AWS, and who checks that they are not too wide?", explanation: "A role gives the service short-lived credentials that nobody has to store or renew. Limiting it to reading one bucket keeps the harm small if the service is ever broken into." },
  [["Give the service a role that may only read this bucket", "gave the service a role limited to reading that bucket", "There is no key to steal, and a break-in would reach one bucket at most."]],
  [
    ["Create a user with an access key, and store the key in the service's settings", "stored an access key in the service's settings", "A key that lives for years ends up in logs, copies and old laptops."],
    ["Make the bucket public, with a name that is hard to guess", "relied on a name that is hard to guess", "Bucket names appear in links and logs, and then everything in it is open."],
    ["Give the service the administrator's role, and narrow it down once everything works", "began with full rights to narrow them later", "Later seldom comes, and one fault in the service would open the entire account."],
  ]
);

const REPLACED_DATABASE = concept(
  {
    skill: CODE, topic: 0, prompt: "You change the name of a database in your infrastructure code. Before it is applied, the plan shows this. What do you do?",
    code: { language: "plaintext", text: `# aws_db_instance.orders must be replaced
-/+ resource "aws_db_instance" "orders" {
      ~ identifier = "orders" -> "orders-main"  # forces replacement
    }
Plan: 1 to add, 0 to change, 1 to destroy.` },
    when: "reading a plan that would replace a database for the sake of its name",
    ask: "What was the most dangerous plan you ever stopped before it was applied?",
    explanation: "The plan says that the database is destroyed and a new, empty one is created. A nicer name is not worth that, and a real move needs a copy of the data first.",
  },
  [["Stop, because the database and its data would be destroyed", "stopped because the plan would destroy the database", "Reading the plan before applying it saved every order in that database."]],
  [
    ["Apply it, because the plan also adds one, so nothing is lost", "read the plan as an even exchange", "The new database would be empty, and the shop would open without orders."],
    ["Apply it at night, when few people use the database", "planned to apply it at night", "The data would be gone at an hour when fewer people notice."],
    ["Apply it twice, since the second run repairs what the first one breaks", "counted on a second run to repair it", "A second run would find an empty database and be content."],
  ]
);

const KILLED_AGAIN = concept(
  {
    skill: CLUSTER, topic: 1, prompt: "A container restarts every few hours. What does this tell you?",
    code: { language: "plaintext", text: `Last State:   Terminated
  Reason:     OOMKilled
  Exit Code:  137
Restart Count: 9
Limits:       memory 512Mi` },
    when: "reading why a container restarts every few hours",
    ask: "How do you choose the limits for a new container, and when do you look at them again?",
    explanation: "It was stopped because it used more memory than it may. Whether the limit is too low or the program never lets go of memory shows in how the use grows over time.",
  },
  [["It uses more memory than it may, so look at how that use grows", "saw that memory ran out and looked at how the use grows", "The curve shows whether the limit or the program is at fault, so the right thing gets repaired."]],
  [
    ["The program ends normally each time, and the cluster starts it again as it was told to", "took it for a normal end of the program", "Work would be cut off several times a day without anyone looking into it."],
    ["The network was lost, so the cluster moved it to another machine", "suspected the network", "Hours would go into a network that has done nothing wrong."],
    ["The processor is too slow for the work", "suspected a slow processor", "A faster machine would run out of memory just the same."],
  ]
);

const BUILT_ONCE = concept(
  { skill: PIPELINE, topic: 1, prompt: "Which habits make sure that what runs for customers is what was tested?", when: "asked how to make sure that customers get what was tested", ask: "How do you prove today which version is running and who released it?", explanation: "A new build can differ even from the same code, because its parts change. Building once and changing only the settings from place to place removes that doubt." },
  [
    ["Build once, and move that same package from the test environment to customers", "built once and moved the same package onward", "Nothing can slip in between the test and the release."],
    ["Keep settings outside the package, one set for each environment", "kept the settings outside the package", "The package stays the same everywhere, and only what must differ does."],
  ],
  [
    ["Build again for customers, so that the package is as fresh as possible", "built a fresh package for customers", "Customers would receive something that no test has ever seen."],
    ["Let each engineer release from their own computer after the tests have passed", "released from the engineers' own computers", "What runs would depend on whose computer was used."],
  ]
);

const WORTH_WAKING = concept(
  { skill: SEEING, topic: 0, prompt: "Which alerts deserve to wake somebody at three in the morning?", when: "asked which alerts deserve to wake somebody at night", ask: "Which alert did you last delete, and why?", explanation: "Someone should be woken when customers are harmed or soon will be, and when there is something to do about it. A busy processor may be a machine doing its work." },
  [
    ["Two in every hundred orders have failed for ten minutes", "chose the alert on failing orders", "It reports harm to customers that a person can end."],
    ["The disk of the order database will be full in two hours", "chose the alert on a disk that is about to fill up", "There is still time to act, and in the morning there would not be."],
  ],
  [
    ["The processor of one server has been at 85 percent for five minutes", "chose the alert on a busy processor", "People would be woken for a machine that does what it was bought for."],
    ["A nightly report was finished ten minutes later than usual", "chose the alert on a late report", "It could wait for the morning, and tired people miss the alert that counts."],
  ]
);

const ONE_ZONE = concept(
  { skill: AWS, topic: 2, prompt: "Your service runs on two servers in one availability zone of AWS, with its database in the same zone. That zone fails for three hours. What would have kept the service running?", when: "asked what keeps a service running when one zone fails", ask: "Which failure in the cloud have you tried out on purpose, and what did you learn?", explanation: "A zone can fail as a whole, with everything in it. Servers and a standby copy of the database in a second zone take over; more or larger servers in the same zone fail with it." },
  [["Servers and a standby database in a second zone", "spread the servers and the database over two zones", "One zone can fail and customers hardly notice it."]],
  [
    ["Four servers in the same zone in place of two", "added servers in the same zone", "All four would have been lost together."],
    ["Larger servers with more memory", "chose larger servers", "Size is no help to a machine without power."],
    ["A backup of the database every hour, stored in the same account", "relied on hourly backups", "The data would be safe, and customers would still wait for three hours."],
  ]
);

const CHANGED_BY_HAND = caseStudy(
  "managerial-platform-by-hand",
  "Somebody changed it by hand",
  "All of your AWS setup is written as code. During a failure last week, a colleague, Imran, opened a firewall rule by hand in the console, and it solved the problem. Today the plan for a small, unrelated change also wants to remove \"a rule that is not in the code\". The rule lets every address on the internet reach the database port.",
  [
    {
      skill: CODE, topic: 0, prompt: "What do you do with the plan?",
      when: "with a plan that would remove a rule somebody had opened by hand",
      ask: "Tell us about a difference between your code and what was really running. How did you deal with it?",
      explanation: "The rule is dangerous and somebody may need part of it. Asking Imran today, then writing the narrow rule in code, closes the hole without bringing the failure back.",
      options: [
        ["strongest", "Ask Imran what it was for, write the narrowest rule that serves it, then apply", "asked what the rule was for and wrote the narrowest one in code", "The open door is shut today, and last week's failure does not come back."],
        ["acceptable", "Apply the plan now, since the open rule is dangerous, and tell Imran about it afterwards", "applied the plan at once and informed the colleague", "The danger ends immediately, and whatever the rule had repaired may break again."],
        ["weak", "Leave your change until somebody has cleared up the difference", "waited for somebody to clear it up", "The database would stay open to the internet for another week."],
        ["harmful", "Add the rule to the code as it is, so that the plan is clean", "wrote the open rule into the code", "A mistake made in a hurry would become the official setup."],
      ],
    },
    {
      skill: CODE, topic: 3, prompt: "How do you keep changes by hand from going unnoticed for a week?",
      when: "looking for a way to notice changes made by hand",
      ask: "How soon do you know when something in the cloud no longer matches the code?",
      explanation: "In a failure, people will sometimes change things by hand, and they should be able to. A daily comparison finds what was left behind while they still remember it.",
      options: [
        ["strongest", "Compare code and cloud every night, and send each difference to the team", "had code and cloud compared every night", "Whatever is done in a hurry is found the next morning."],
        ["acceptable", "Ask everyone to write a ticket after each change by hand", "asked for a ticket after every change by hand", "It works as long as tired people remember it at four in the morning."],
        ["weak", "Mention it in the next team meeting", "mentioned it in a meeting", "It would be remembered until the next failure."],
        ["harmful", "Take away everybody's right to change anything by hand, during a failure and on call as well", "took away the right to act by hand during a failure", "The next failure would last as long as a full release."],
      ],
    },
    {
      skill: AWS, topic: 2, prompt: "The port was open to the internet for six days. What do you check first?",
      when: "after a database port had been open to the internet for days",
      ask: "How would you find out today who has reached one of your databases?",
      explanation: "The question is whether anyone came in. The flow logs and the database's own log of sign-ins answer it, and the logs may not be kept for long.",
      options: [
        ["strongest", "The network logs and the database sign-ins of those six days", "saved and read the network logs and the sign-ins for those days", "The company knows whether data was reached, and can tell the people concerned in time."],
        ["acceptable", "Change all of the database passwords now, then look at the logs", "changed the passwords first and then turned to the logs", "The door is locked for the future, while the traces of the past grow older."],
        ["weak", "Whether other ports are open anywhere in the account", "looked for other open ports", "That matters as well, and it does not say what happened here."],
        ["harmful", "Nothing, since the database has a password", "relied on the password alone", "Passwords are guessed by machines day and night, and six days are a long time."],
      ],
    },
    {
      skill: "Technical writing", topic: 1, prompt: "You write a guide for changes by hand during a failure. What does its first screen show?",
      when: "writing a guide for people who act during a failure",
      ask: "Which guide of yours was used at night by someone else? What did they still have to ask?",
      explanation: "The reader is tired and in a hurry. The steps to take, in order, with the command to undo each one, serve that person. Reasons can come after.",
      options: [
        ["strongest", "The steps in order, each with its command and how to undo it", "began with the steps, their commands and how to undo them", "Somebody who has never done it can follow it at night."],
        ["acceptable", "Who has to be called, with the telephone numbers", "began with the people to call", "Help is one call away, and nobody can act until it is answered."],
        ["weak", "Why changes by hand are dangerous", "began with the dangers of changes by hand", "True words, and the reader would have to scroll past them while customers wait."],
        ["harmful", "A link to the maker's full documentation", "sent the reader to the maker's documentation", "Hundreds of pages are of no use at three in the morning."],
      ],
    },
  ]
);

const NIGHT_ALERTS = caseStudy(
  "managerial-platform-night-alerts",
  "Ninety alerts a week",
  "Five people share the on-call duty. Last week they got 90 alerts, 31 of them at night, and seven needed any action. On Thursday the payment service was slow for 50 minutes. No alert was sent, because the average response time looked normal. A customer called. One of the five, Meenal, has asked to leave the rota.",
  [
    {
      skill: SEEING, topic: 0, prompt: "The average looked normal while customers waited. What should the payment service be measured by?",
      when: "after a slow service had gone unnoticed behind a normal average",
      ask: "Which measurement of yours looked fine while customers were suffering?",
      explanation: "An average hides the few who wait very long. The share of payments that take longer than customers accept shows exactly those.",
      options: [
        ["strongest", "The share of payments that take longer than two seconds", "measured the share of payments that take too long", "The customers who wait can no longer disappear behind those who do not."],
        ["acceptable", "The average, with a lower limit for the alert than today", "kept the average with a stricter limit", "It would speak up sooner, and small groups of customers would stay hidden."],
        ["weak", "The load of the servers that run it", "measured the load of the servers", "Servers can be idle while they wait for something else, as customers do."],
        ["harmful", "The number of calls from customers", "counted the calls from customers", "The customers would become the alarm system."],
      ],
    },
    {
      skill: SEEING, topic: 3, prompt: "What do you do about the 90 alerts?",
      when: "with ninety alerts a week of which few need action",
      ask: "How did you bring down the number of alerts without missing something important?",
      explanation: "Seven of 90 were worth having. Going through each kind and asking what a person has to do turns the others into reports or removes them.",
      options: [
        ["strongest", "Go through each kind, keep those that need a person, and make the others a daily report", "kept the alerts that need a person and turned the others into a report", "An alert means something again, and people sleep in the nights between."],
        ["acceptable", "Send no alerts at all during the night, with the exception of those from the payment service", "silenced all night alerts but one kind", "The nights get quiet at once, and another serious failure could be quiet as well."],
        ["weak", "Add a sixth person, so that each has fewer nights", "added a person to the rota", "The same noise would be spread over more tired people."],
        ["harmful", "Raise every limit until the alerts are down to ten", "raised every limit to reach a number", "Nobody would know which real failures had been silenced."],
      ],
    },
    {
      skill: INCIDENT, topic: 1, prompt: "The payment service becomes slow again, on a Tuesday at 11 am. Three people start to look into it at once. What is your first step?",
      when: "with three people looking into the same failure at once",
      ask: "Who decides during a failure in your team, and how does everybody know?",
      explanation: "Three people who change things at the same time hide each other's effects. One person who leads, one who works on it and one who informs customers is enough order.",
      options: [
        ["strongest", "Name who leads, who works on it and who writes to customers", "named who leads, who works on it and who informs customers", "Every change is known to all, and customers hear something before they call."],
        ["acceptable", "Look for whatever was changed in the system that morning, and undo it", "looked for the morning's changes to undo them", "It is often the right repair, while two others may be changing things as well."],
        ["weak", "Let all three follow their own ideas, as that is faster", "let everybody follow their own idea", "When it recovers, nobody will know why."],
        ["harmful", "Restart the database, since that helped the last time", "restarted the database on a hunch", "Slow payments could turn into no payments at all."],
      ],
    },
    {
      skill: "Ownership", topic: 3, prompt: "Meenal still wants to leave the rota. What do you do?",
      when: "with a tired colleague asking to leave the on-call rota",
      ask: "What did you change when a duty became too heavy for the people who carried it?",
      explanation: "She is telling you what the 31 nights cost. A break for her now, and a promise about the nights that all five can measure, repairs the duty and not only the rota.",
      options: [
        ["strongest", "Give her a month off it, take her nights yourself, and set a limit for night alerts", "took over the nights of the tired colleague and set a limit for alerts", "The one who can change the cause feels it too, and the rota becomes bearable for all."],
        ["acceptable", "Let her leave, and share her nights among the other four", "agreed and shared the nights among the others", "One person gets some rest, and the next request to leave will come sooner."],
        ["weak", "Ask her to hold on for as long as it takes until the alerts have been sorted out", "asked for patience without naming a date", "A tired colleague who has been patient already would hear no date."],
        ["harmful", "Remind her that on-call duty is part of her contract", "answered with a reminder of the contract", "The colleague would leave the company in place of the rota."],
      ],
    },
  ]
);

const PLANT_UPDATE = caseStudy(
  "managerial-platform-plants",
  "Eleven plants, one update",
  "The same system runs in a small cluster in each of eleven plants. An update takes each plant's system down for two minutes. Plants work in shifts, and a stop on the line costs about 1 lakh rupees a minute. Last time all eleven were updated at once. The new version did not start, and it took 40 minutes to go back.",
  [
    {
      skill: CLUSTER, topic: 0, prompt: "How can a plant be updated without the two minutes of standstill?",
      when: "asked to update a running system without a standstill",
      ask: "How do you make sure that a new container is ready before the old one goes?",
      explanation: "The cluster can start the new copy beside the old one, and send work to it only when it reports that it is ready. The old one stops last.",
      options: [
        ["strongest", "Start the new copy beside the old one, and switch once it reports that it is ready", "started the new copy beside the old one and switched when it was ready", "The line keeps running, and a version that does not start never gets any work."],
        ["acceptable", "Update during the break between two shifts", "updated in the break between two shifts", "Nobody loses work, as long as the break is longer than the trouble."],
        ["weak", "Give the cluster more memory, so that it starts faster", "gave the cluster more memory", "Two minutes might become one, and the line would still stop."],
        ["harmful", "Turn off the check that asks whether the new copy is ready", "turned off the check for readiness", "The line would be handed to a system that cannot answer."],
      ],
    },
    {
      skill: PIPELINE, topic: 3, prompt: "In which way does the next version reach the eleven plants?",
      when: "bringing a new version to eleven plants after a failed update",
      ask: "How far does a faulty version get in your company before somebody notices?",
      explanation: "One plant shows what the test environment cannot. Going on only when it has run well for a day, with a tested way back, keeps a fault in one place.",
      options: [
        ["strongest", "One plant first, then the others after a day without faults, with a tried way back", "updated one plant first and went on after a day without faults", "A fault stops at one plant and is undone in minutes."],
        ["acceptable", "All eleven on a Sunday, with the team standing by", "updated all plants on a Sunday with the team at hand", "Help is there at once, for eleven plants with the same trouble."],
        ["weak", "All eleven at once, after more tests than the last time", "added tests and updated all plants together", "The last fault would be caught, and a new one would again hit everybody."],
        ["harmful", "Each plant whenever its own staff find the time", "left the moment to each plant", "Soon there would be eleven versions, and nobody could say which one has which fault."],
      ],
    },
    {
      skill: "Clear writing", topic: 2, prompt: "What do you tell the first plant's shift lead, who remembers the last update well?",
      when: "writing to a shift lead who remembers a failed update",
      ask: "How do you announce a change to people who have had a bad experience with the last one?",
      explanation: "She wants to know what will happen on her line, what is different this time and whom to call. Admitting the last failure makes the rest believable.",
      options: [
        ["strongest", "When it happens, what is different from last time, and whom she can call to stop it", "wrote when it happens, what is different and whom to call to stop it", "The shift can prepare, and somebody on the spot has a hand on the brake."],
        ["acceptable", "That the update will not stop the line this time, and the date", "promised that the line would not stop and gave the date", "It is what a shift lead wants to hear, and it was said before the last update too."],
        ["weak", "Which parts of the cluster will be replaced, with the old and the new version number of each", "listed the parts and their versions", "The message would be correct and tell a shift lead nothing."],
        ["harmful", "Nothing beforehand, so as not to worry her", "said nothing beforehand", "The shift lead would find out from the line, as the last time."],
      ],
    },
  ]
);

const CLOUD_BILL = caseStudy(
  "managerial-platform-bill",
  "The bill that doubled",
  "The AWS bill has risen from 11 to 23 lakh rupees in two months. Orders have grown by a tenth. The finance team asks for an answer by Friday and suggests \"smaller servers\". You can see the bill by service, but most of the resources carry no name that says which team they belong to.",
  [
    {
      skill: AWS, topic: 3, prompt: "What do you do first?",
      when: "with a cloud bill that doubled while orders hardly grew",
      ask: "What was behind the last unexpected rise in your cloud bill?",
      explanation: "The bill already shows which service has grown and since which day. That day leads to a change, and the change leads to a team.",
      options: [
        ["strongest", "See which service grew and from which day, then look for what changed on that day", "looked for the service that grew and the day on which it began", "The search leads to one cause within hours, and finance gets a real answer by Friday."],
        ["acceptable", "Ask all teams to name their resources, and add up the cost for each team", "had all resources named by team", "It will help every month from now on, and it will not be done by Friday."],
        ["weak", "Move to smaller servers, as finance suggests", "moved to smaller servers", "Something would be cut, and probably not what has grown."],
        ["harmful", "Switch off everything that has no name", "switched off whatever had no name", "Among the nameless resources are the ones that customers use."],
      ],
    },
  ]
);

export const MANAGERIAL_PLATFORM = buildPaper("managerial-platform", "Platform and reliability engineering, Managerial", [
  "Other teams build on what this role runs, and one careless plan or one open port can undo the work of all of them, so the basics of the cloud must be second nature.",
  "The hard hours of this job come at night and without warning, when order, calm and a clear division of work count for more than brilliance.",
  "Plants and customers feel this work only when it fails, and what they are told in that moment decides whether they agree to the next change.",
  "A platform is well run when its alerts mean something, its updates go unnoticed and the people on call can sleep.",
], [
  ACCESS_WITHOUT_KEYS, ONE_ZONE, REPLACED_DATABASE, KILLED_AGAIN, BUILT_ONCE, WORTH_WAKING, HOURLY_COPY, ERROR_BUDGET, tagged(UNTRIED_BACKUP, "Backups and recovery"), MANAGED_QUEUE,
  tagged(OUTAGE, INCIDENT, "Calm under pressure", "Team leadership", PIPELINE), CHANGED_BY_HAND, NIGHT_ALERTS, PLANT_UPDATE, CLOUD_BILL, SUPPLIER, STRUGGLING, DRIVER_DATA,
]);
