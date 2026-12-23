// Junior legal: reading contracts closely, deadlines, confidential papers and
// plain advice. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const CONTRACTS = "Contract review";
const RESEARCH = "Legal research";
const DEADLINES = "Managing deadlines";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_LEGAL = buildPaper("junior-legal", "Legal, Junior", [
  "A legal team stands behind every contract, so clauses, dates and amounts have to be read exactly as they are written.",
  "A rule fits only the facts it was made for, and the skill is to ask for those facts before giving an answer.",
  "Colleagues act on what the legal team tells them, so advice has to be plain, honest about risk and safe with secrets.",
  "A missed date can cost a right for ever, which makes reliable records and early warnings part of good legal work.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    {
      skill: CONTRACTS, topic: 0, prompt: "The contract ends on 31 December. By which day must the notice have arrived at the latest?",
      code: { language: "plaintext", text: `Clause 9. This agreement ends on 31 December. It is extended by
one year unless a party gives notice in writing. The notice must
reach the other party at least 60 days before the end.` },
      when: "asked for the last day on which a notice can arrive",
      ask: "How do you make sure that you have read a deadline correctly?",
      explanation: "Sixty days before 31 December is 1 November. The notice has to have arrived by then; the day of posting does not count.",
    },
    [["1 November", "counted back from the end and looked at the day of arrival", "The notice is sent early enough to count."]],
    [
      ["31 December", "took the end of the contract for the deadline", "The company would be bound for another whole year."],
      ["1 November, as long as it is posted on that day", "took the day of posting for the day of arrival", "A letter under way on the last day is a letter too late."],
      ["1 October", "counted a month too much", "It would do no harm, but the date in the calendar would be wrong."],
    ]
  ),
  concept(
    { skill: CONTRACTS, topic: 1, prompt: "A colleague asks, \"Is this contract okay?\" Which two questions do you ask first?", when: "asked whether a contract is all right without any background", ask: "What do you need to know before you read a contract?", explanation: "What the company wants from the deal and what has already been agreed show which clauses matter. The rest can wait." },
    [
      ["\"What do we want to achieve with it?\"", "asked what the company wants from the contract", "The reading can look for what stands in the way of that goal."],
      ["\"What have you already promised the other side?\"", "asked what had already been promised", "Nothing in the review contradicts a handshake that nobody mentioned."],
    ],
    [
      ["\"How many pages does it have?\"", "asked for the number of pages", "The length says how long it takes and not what to look for."],
      ["\"Do you like the people on the other side?\"", "asked whether the other side is likeable", "Contracts are written for the day when people no longer get on."],
    ]
  ),
  concept(
    { skill: CONTRACTS, topic: 0, prompt: "A contract says that late payments cost 1.5 percent interest a month. An invoice of 200,000 rupees is paid two months late. How much interest is due, without interest on interest?", when: "asked to work out interest for a late payment", ask: "How do you check a sum in a contract or a claim?", explanation: "1.5 percent of 200,000 is 3,000 a month. Two months make 6,000 rupees." },
    [["6,000 rupees", "worked out one month and multiplied by the months", "The claim is right and can be explained line by line."]],
    [
      ["3,000 rupees", "counted only one of the two months", "The company would give away half of what it may claim."],
      ["36,000 rupees", "took the monthly rate for a whole year", "An inflated claim would weaken the fair part of it."],
      ["300 rupees", "lost a place in the multiplication", "The other side would pay a small sum with a smile."],
    ]
  ),
  concept(
    { skill: CONTRACTS, topic: 0, prompt: "What is the difference between \"shall deliver\" and \"may deliver\"?", when: "asked what separates two small words in a contract", ask: "Tell us about a small word that made a large difference.", explanation: "\"Shall\" is a duty; \"may\" is a permission. Only a duty can be demanded." },
    [["\"Shall\" is a duty, and \"may\" leaves it open", "saw that one word binds and the other permits", "The company knows what it can insist on."]],
    [
      ["There is none; both mean that delivery will take place", "read both words as the same promise", "A delivery would be expected that nobody owes."],
      ["\"May\" is only the more polite form of the same thing", "took the open word for a polite one", "Politeness would hide the fact that nothing was promised."],
      ["\"Shall\" is about the future, and \"may\" is only about the month of May", "read the words by their everyday sound", "The clause would be explained to colleagues in a way that is wrong."],
    ]
  ),
  concept(
    { skill: RESEARCH, topic: 1, prompt: "You find a judgment that fits your case exactly. What do you check before you rely on it?", when: "asked what to check before relying on a judgment", ask: "How do you check a source before you build on it?", explanation: "A higher court may have overturned it, and its facts may differ in the one point that matters. The length of a judgment is no argument." },
    [
      ["Whether a higher court has overturned it", "checked whether it had been overturned", "The argument does not collapse at the first reply."],
      ["Whether its facts are really like yours", "compared the facts of both cases", "A difference is found at the desk and not in court."],
    ],
    [
      ["Whether it is long enough", "looked at the length of the judgment", "Some of the most important rulings fill only a few pages."],
      ["Whether the judge is well known", "looked at how well known the judge is", "It is the court that binds and not the fame of a name."],
    ]
  ),
  concept(
    { skill: "Confidentiality", topic: 2, prompt: "In the lift a colleague from another team asks, \"Is it true that we are buying Meridian?\" You are working on it. What do you say?", when: "asked in passing about a secret purchase", ask: "How do you answer when somebody asks about something you may not talk about?", explanation: "Neither a yes nor a no may leave the team. A friendly sentence that is always the same gives nothing away." },
    [["\"I never talk about what is on our desk, whatever it is.\"", "gave an answer that neither confirms nor denies", "The secret stays safe, and the colleague is not offended."]],
    [
      ["\"Yes, but please keep it to yourself.\"", "confirmed it and asked for silence", "By the evening the whole house would be keeping it to itself."],
      ["\"No, that is not true.\"", "denied something that is true", "The lie would come to light on the day of the announcement."],
      ["\"I cannot say anything about Meridian until the contract has been signed next week.\"", "refused and gave it away in the same sentence", "The name, the plan and the date would all be known."],
    ]
  ),
  concept(
    { skill: DEADLINES, topic: 3, prompt: "Which entry in the calendar protects best against a missed deadline?", when: "asked how to record a deadline that must not be missed", ask: "How do you make sure that no deadline is missed while you are away?", explanation: "A deadline is only safe if it is noticed early and if a second person sees it as well." },
    [["The date, a reminder two weeks before, and a second person who sees both", "entered an early reminder and a second person", "The date holds even if somebody falls ill."]],
    [
      ["The date in your own calendar", "kept the date in a private calendar", "On a sick day nobody else would know of it."],
      ["The day itself, with an alarm at nine in the morning", "set an alarm for the last day", "One missing signature would be enough to be too late."],
      ["A note in the file, in red, on the first page, so that everyone who opens it sees it at once", "wrote the date in the file", "A file that nobody opens reminds nobody."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 2, prompt: "Sales asks whether a customer may cancel early. Which answer helps most?", when: "asked by sales for a legal answer they can use", ask: "Show us how you would explain a legal point to somebody without legal training.", explanation: "It says no, names the exception and says what to do now. Nobody has to know the law to use it." },
    [["\"No, not before March. The only exception is if we deliver late twice. Please send me any complaint about delivery.\"", "answered clearly, named the exception and said what to do", "Sales can act on it without asking again."]],
    [
      ["\"Pursuant to clause 14.2 in conjunction with clause 3, termination is excluded, save as otherwise expressly provided herein.\"", "answered in the language of the contract", "Sales would have to ask what the answer means."],
      ["\"It depends.\"", "answered that it depends", "It is often true and never enough to go on."],
      ["\"Probably not.\"", "gave a guess without a reason", "Nobody could tell how much weight the word can bear."],
    ]
  ),
  concept(
    { skill: CONTRACTS, topic: 0, prompt: "Page 3 says that payment is due in 30 days, and page 11 says 45 days. What do you do?", when: "shown two different payment terms in one contract", ask: "What do you do when a document contradicts itself?", explanation: "Only the people who negotiated know what was meant. It has to be the same in both places before anybody signs." },
    [["Ask what was agreed, and have both places say the same before it is signed", "asked what was agreed and had both places aligned", "A dispute is settled before it can begin."]],
    [
      ["Take the 45 days, since that is better for us", "chose the more convenient of the two", "The other side would choose the other page."],
      ["Leave it, as the later page always counts", "relied on a rule that does not exist", "The first late payment would end up before a judge."],
      ["Write 37 days in both of the places, because that lies halfway between the two", "took the middle of both figures", "A term would be signed that nobody had agreed to."],
    ]
  ),
  concept(
    {
      skill: DEADLINES, topic: 3, prompt: "It is 3 June. What do you work on first?",
      code: { language: "plaintext", text: `Matter                      Due        Work needed
Reply to a court            6 June     2 days
Draft of a lease            20 June    3 days
New template for letters    none       1 day
Renewal of a trademark      30 June    1 hour` },
      when: "asked which of four matters to begin with",
      ask: "How do you plan a week with several deadlines?",
      explanation: "The reply takes two days and is due in three. All the others leave room, and a court does not wait.",
    },
    [["The reply to the court, since two days of work are due in three", "began with the matter that has the least room", "The reply is ready with a day to spare."]],
    [
      ["The trademark, since it takes only an hour", "began with the shortest task", "An hour is lost where hours are short, and weeks are left for the other."],
      ["The template, because it would help in all other matters", "began with something that has no date", "A useful tool would be ready, and the court would have no reply."],
      ["The lease, because it is the most work", "began with the largest task", "The court's date would pass in the middle of it."],
    ]
  ),
  concept(
    { skill: RESEARCH, topic: 0, prompt: "Where do you look first for the exact wording of a law?", when: "asked where to find the exact wording of a law", ask: "Where do you look things up, and how do you know that it is up to date?", explanation: "Only the official text in its present version counts. Everything else is somebody's reading of it." },
    [["In the official text, in the version now in force", "went to the official text in its present version", "The advice rests on what the law says today."]],
    [
      ["In a blog that explains it well", "relied on a blog", "A good explanation can be years out of date."],
      ["In the last memo that the team wrote about it, since it was checked at the time", "relied on an older memo of the team", "The law may have changed since the memo was checked."],
      ["In the answer of a chat program", "relied on the answer of a chat program", "It can invent a paragraph that sounds just right."],
    ]
  ),
  concept(
    { skill: CONTRACTS, topic: 1, prompt: "Your company buys software. Which clause deserves the closest look if the software holds customers' personal data?", when: "asked which clause matters most when personal data is involved", ask: "How do you decide which parts of a long contract to read twice?", explanation: "If data is lost, customers and the authorities turn to your company. The contract has to say where the data is kept and who answers for it." },
    [["The one on where data is stored and who answers for a loss", "looked at where the data is kept and who answers for it", "The company knows its risk before the first name is stored."]],
    [
      ["The one on the colours of the screens", "looked at the design of the screens", "Colours can be changed after the signature, and lost data cannot be brought back."],
      ["The one on the language of the invoices", "looked at the language of the invoices", "It is a small matter that a single email can settle."],
      ["None in particular, since software contracts are all more or less alike", "saw nothing special in the contract", "The one unusual clause would be found after the damage."],
    ]
  ),
  concept(
    { skill: "Knowing the limits", topic: 2, prompt: "A colleague asks you for advice in a private divorce. What do you say?", when: "asked by a colleague for advice in a private matter", ask: "When did you say that a question was not one for you?", explanation: "You work for the company, and family law is not your field. A kind no and a pointer to the right place help more than half an answer." },
    [["That you cannot advise on it, and where to find a family lawyer", "declined kindly and pointed to a family lawyer", "The colleague gets advice from somebody who can stand behind it."]],
    [
      ["What you still remember from your studies", "gave advice from memory", "A home could be lost over a half-remembered rule."],
      ["That private matters have no place in the office, and that you do not wish to hear about them", "turned the colleague away harshly", "Somebody in trouble would not ask for help a second time."],
      ["That it will surely turn out well", "comforted without knowing the facts", "Kind words would delay the call that is needed."],
    ]
  ),
  concept(
    { skill: DEADLINES, topic: 3, prompt: "A colleague will take over your files for three weeks. What does she need?", when: "asked what to leave for a colleague who takes over", ask: "What does your handover look like when you go on leave?", explanation: "The next dates and the open points tell her what to do and when. The history can be read if it is needed." },
    [
      ["The next dates in each matter", "left the next dates in each matter", "Nothing runs out while the desk is empty."],
      ["What is open and who is waiting for an answer", "left what is open and who is waiting", "Nobody has to call twice in three weeks."],
    ],
    [
      ["Your opinion of the other side's lawyers", "left an opinion of the lawyers on the other side", "It would make the first talk harder and no date safer."],
      ["Every email since the matter began, printed and in order", "left every email in print", "The two that matter would be somewhere in the pile."],
    ]
  ),
  concept(
    { skill: CONTRACTS, topic: 0, prompt: "Who can sign a contract for the company?", when: "asked who may sign for the company", ask: "How do you find out whether a signature really binds a company?", explanation: "Only people with the power to sign can bind the company. A title or a friendly face does not give that power." },
    [["Only someone who has been given the power to sign", "looked for the power to sign and not for the title", "The contract will hold when it is needed."]],
    [
      ["Whoever negotiated it", "took the negotiator for the signatory", "The one who talks well may have no right to sign."],
      ["Anybody with the word manager in the title", "went by the title on the business card", "Many managers may sign for a pencil and not for a building."],
      ["Anyone, as long as the company's stamp is placed next to the signature", "relied on the company stamp", "A stamp can be bought in any shop around the corner."],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-legal-lease",
    "The new office",
    "Your company wants to sign a lease for an office in Indore on Friday. The rent is 250,000 rupees a month for five years. On Tuesday you read the 38 pages and find three things: the rent rises by 12 percent every year, the company cannot leave before the five years are over, and the landlord may enter \"at any time\". The head of operations says, \"It is all agreed. Just check the spelling.\"",
    [
      {
        skill: CONTRACTS, topic: 1, prompt: "What do you do?",
        when: "with serious clauses in a lease that is said to be agreed",
        ask: "Tell us about a time when you found something in a document that nobody had asked about.",
        explanation: "He may know all three points or none of them. A short call tells which, and there are three days left.",
        options: [
          ["strongest", "Call him today, name the three points with what they mean, and ask whether they were agreed", "named the points in plain words and asked whether they were known", "The company decides with open eyes, while there is time to change something."],
          ["acceptable", "Send him the three points by email and ask for his comments by Thursday", "sent the points in writing with a date for a reply", "It is all on record, although an email is easily read too late."],
          ["weak", "Correct the spelling, and mention the three points after the signature", "checked the spelling and kept the points for later", "After Friday the points could be regretted and not changed."],
          ["harmful", "Strike out the three clauses, and send the lease to the landlord without telling anybody about it", "changed the lease without asking anybody", "The deal could fail, and nobody would know why."],
        ],
      },
      {
        skill: CONTRACTS, topic: 0, prompt: "The head of operations asks, \"What will the rent be in the third year?\" What do you answer?",
        when: "with a question on what a yearly increase leads to",
        ask: "How do you make a clause clear to somebody who thinks in money?",
        explanation: "After one year it is 280,000, and after two it is 313,600. Each increase is counted on the one before.",
        options: [
          ["strongest", "313,600 rupees a month, because each increase is counted on the last one", "worked out both increases one on the other and said why", "The budget can be made with the real figure."],
          ["acceptable", "A little more than 310,000 rupees; you will send the exact figure within the hour", "gave a close figure and promised the exact one", "The size is clear at once, though the budget has to wait."],
          ["weak", "280,000 rupees", "worked out the second year in place of the third", "The budget would be short by more than thirty thousand each month."],
          ["harmful", "250,000 rupees, since the rent is fixed for five years", "overlooked the increase and called the rent fixed", "The first increase would come as a shock in black and white."],
        ],
      },
      {
        skill: "Weighing risks", topic: 2, prompt: "The landlord will change only one of the three points. Which one do you recommend?",
        when: "with only one of three risky clauses open to change",
        ask: "How do you decide which risk matters most?",
        explanation: "Five years without a way out is the largest risk: if the team shrinks, the rent goes on. The increase can at least be planned.",
        options: [
          ["strongest", "A way to leave after three years, because five years are the greatest risk if plans change", "chose the way out as the largest risk and gave the reason", "The company can react if the business changes."],
          ["acceptable", "The yearly increase, because it costs money in every month", "chose the increase because it is certain", "It saves money for sure, though the door stays locked for years."],
          ["weak", "The spelling, since there are quite a few mistakes on the first pages of the document", "chose the spelling over the substance", "The errors are ugly and cost nothing."],
          ["harmful", "None. Tell the landlord that all three must change or there will be no deal.", "risked the whole deal without asking", "It is for the head of operations to walk away and not for the reviewer."],
        ],
      },
      {
        skill: DEADLINES, topic: 3, prompt: "The lease is signed. The way out after three years needs a letter six months before. What do you do now?",
        when: "with a signed lease and an important date years away",
        ask: "How do you look after a date that is years away?",
        explanation: "In two and a half years nobody will remember. The date belongs in the shared calendar today, with an owner by role.",
        options: [
          ["strongest", "Enter the date for the whole team with a reminder two months before, and tell operations", "entered the date for the team with an early reminder and told operations", "The right can still be used by people who join later."],
          ["acceptable", "Write the date on the first page of the file", "wrote the date on the front of the file", "It is easy to see for anybody who opens the file in time."],
          ["weak", "Remember it", "trusted in remembering it", "Few people remember a date over years and changes of job."],
          ["harmful", "Nothing, since the landlord will surely send a reminder", "relied on a reminder from the landlord", "The landlord earns from the date being forgotten."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-wrong-mail",
    "The wrong Sharma",
    "At 4:15 pm you send a draft with the salaries of 12 managers to R. Sharma. At 4:20 you see that it did not go to Rohit Sharma in your team, but to Rina Sharma at a supplier. She has not answered yet.",
    [
      {
        skill: "Confidentiality", topic: 2, prompt: "What do you do first?",
        when: "with confidential salaries sent to the wrong person",
        ask: "What would you do in the first ten minutes after sending something to the wrong person?",
        explanation: "Five minutes have passed. A call may reach her before she opens it, and your lead has to know now because the law sets short limits for reporting.",
        options: [
          ["strongest", "Call Rina Sharma, ask her to delete it unread, and tell your lead right after that", "called the recipient at once and then informed the lead", "The damage may stay small, and the company can meet its duties."],
          ["acceptable", "Tell your lead, and leave the next step to her", "informed the lead and waited for a decision", "The right person knows, while the email lies unopened for a little longer."],
          ["weak", "Try to recall the email and hope that it works", "tried to recall the email and told nobody", "A recall rarely works outside the own company."],
          ["harmful", "Write to Rina Sharma that the figures are invented and only an example", "called the real figures invented", "The lie would add a second problem to the first."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "She has deleted it and confirmed this in writing. Your lead asks for a short note for the file. What goes into it?",
        when: "with a mishap contained and a note to write about it",
        ask: "How do you write about your own mistake for the record?",
        explanation: "The note must let others judge the case: what happened when, whose data it was, what was done and what changes.",
        options: [
          ["strongest", "What was sent, when, to whom, whose data it was, what she confirmed, and what you will change", "recorded all facts, the confirmation and the change to come", "Anybody who asks later finds the full answer in one place."],
          ["acceptable", "What was sent to whom, and her confirmation", "recorded the core facts and the confirmation", "The main points are there, but nothing says how it will be avoided."],
          ["weak", "That there was a small problem with an email, which has been solved", "wrote of a small problem that was solved", "Nobody could tell from it whether a duty had been missed."],
          ["harmful", "That the email program chose the wrong address by itself", "blamed the email program", "A record that is not true is worse than none."],
        ],
      },
      {
        skill: "Working carefully", topic: 0, prompt: "What do you change in the way you send such files?",
        when: "with a habit of sending files that has just failed",
        ask: "Which small habit protects you from large mistakes?",
        explanation: "Sending a link to the internal folder means that a wrong address opens nothing. Care alone had already failed once.",
        options: [
          ["strongest", "Send a link to the protected folder in place of the file", "changed to links that open only for colleagues", "The next wrong address opens a locked door."],
          ["acceptable", "Protect each file with a password that is sent separately", "protected each file with a separate password", "It is safe as long as nobody sends both to the same person."],
          ["weak", "Read the address twice before sending", "decided to read each address twice", "On a busy afternoon the second look is the first thing to go."],
          ["harmful", "Send such files from your private address, where the program suggests no colleagues or suppliers", "moved confidential files to a private address", "The files would leave the company with every email."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-late-claim",
    "Is it too late?",
    "A customer owes the company 900,000 rupees. The invoice was due on 10 July three years ago. For this kind of claim the limit is three years. Today is 2 July. Finance writes, \"No hurry, we have reminded them every year.\" Your lead is on holiday until 15 July and can be reached by phone in urgent cases.",
    [
      {
        skill: DEADLINES, topic: 0, prompt: "What do you see?",
        when: "with an old debt and a limit about to run out",
        ask: "Which signs tell you that a matter is urgent although nobody says so?",
        explanation: "The three years end on 10 July, in eight days. Reminders from the creditor do not usually stop the clock.",
        options: [
          ["strongest", "The claim may be lost after 10 July, and reminders probably do not stop that", "saw that the limit runs out within days and that reminders do not help", "There is still time to save the claim."],
          ["acceptable", "The claim is old, so it should be looked at this week", "saw that the matter is old and wanted to look at it soon", "The week is just enough, if somebody notices the date in time."],
          ["weak", "Nothing urgent, since finance sends a reminder each year", "relied on the yearly reminders", "The company would lose its claim while feeling safe."],
          ["harmful", "The claim has already been lost, so it can be written off", "gave up a claim that was still alive", "A large sum would be given away with days to spare."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "What do you do today?",
        when: "with eight days left and the lead on holiday",
        ask: "When did you call somebody on holiday, and how did you decide to do it?",
        explanation: "This is what \"urgent cases\" means. A call with the facts and a proposal takes five minutes of a holiday and may save 900,000 rupees.",
        options: [
          ["strongest", "Call your lead today with the dates, and have the papers for a claim ready", "called the lead with the dates and prepared the papers", "The decision is made in time by the person who may make it."],
          ["acceptable", "Ask the lead's deputy to decide, and send your lead a short message", "asked the deputy to decide and informed the lead", "Somebody with the power to decide knows in time, though with less background."],
          ["weak", "Put it on the list for 15 July, with a red mark", "put it on the list for after the holiday", "The mark would be red and the claim gone."],
          ["harmful", "File the claim in the company's name yourself, so that nobody needs to be disturbed", "went to court without permission", "Only the company can decide to sue one of its customers."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-two-answers",
    "Your lead said something else",
    "You tell the marketing team that a prize draw needs a permit in one state. An hour later marketing writes, \"Your lead told us last month that we do not need one.\" You have the rule in front of you. It was changed six weeks ago. The draw starts in five days.",
    [
      {
        skill: RESEARCH, topic: 1, prompt: "What do you do?",
        when: "with two different answers from the same legal team",
        ask: "What do you do when you believe that somebody more senior is wrong?",
        explanation: "The lead's answer was right when it was given. Showing the change to her first gives marketing one answer from one team.",
        options: [
          ["strongest", "Show your lead the new wording, and give marketing one joint answer today", "showed the new rule to the lead first and then gave one answer", "Marketing can rely on the team, and the draw has its permit."],
          ["acceptable", "Send marketing and your lead the new rule with the date of the change", "sent the new rule to both at the same time", "The facts are clear at once, though the lead learns of it before others."],
          ["weak", "Say that your lead's answer counts, since she has more experience", "gave way to the lead's experience", "Experience does not help against a rule that has changed."],
          ["harmful", "Tell marketing that your lead does not know the present law", "spoke badly of the lead to another team", "The next time nobody would know whom to believe."],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "The permit takes ten days, and the draw starts in five. What do you write to marketing?",
        when: "with a permit that cannot arrive before the planned start",
        ask: "How do you give bad news and still help?",
        explanation: "It says what is not possible, and gives two ways that are. Marketing can decide in a minute.",
        options: [
          ["strongest", "\"In that state the draw cannot start before the 20th. You can start in the others on time, or everywhere on the 20th. Which do you prefer?\"", "said what is not possible and offered two ways to go on", "Marketing keeps the choice and most of its plan."],
          ["acceptable", "\"The draw needs a permit in that state. It takes ten days. Please move the start.\"", "named the obstacle and asked for a new date", "It is clear and right, though starting elsewhere on time was possible."],
          ["weak", "\"Please find the text of the new rule attached, for your information and further action.\"", "sent the text of the rule without a word on what follows", "Marketing would have to work out the law by itself."],
          ["harmful", "\"Start as planned. Nobody will check in the first five days.\"", "advised breaking the rule because nobody would check", "The company's own lawyers would have told it to break the law."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-friend",
    "An old friend on the other side",
    "You are given a dispute with a printing company. The owner is an old school friend, and you were at his wedding last year. Nobody in your team knows this. The claim is for 400,000 rupees.",
    [
      {
        skill: "Integrity", topic: 2, prompt: "What do you do?",
        when: "with a friend on the other side of a dispute",
        ask: "What would make you hand a matter to somebody else?",
        explanation: "It is not about whether you would be fair, but whether anybody could be sure of it. Saying so before the first page is read solves it.",
        options: [
          ["strongest", "Tell your lead before you open the file, and ask for a colleague to take it", "disclosed the friendship before reading the file", "Nobody can ever doubt the outcome."],
          ["acceptable", "Tell your lead, and offer to work on it if she sees no problem", "disclosed the friendship and left the decision to the lead", "The lead can decide, although a doubt may remain on the other side."],
          ["weak", "Work on it and be especially strict", "kept quiet and wanted to be extra strict", "Being harder than needed is unfair in the other direction."],
          ["harmful", "Call him and settle it quickly between friends", "wanted to settle it privately with the friend", "The company's money would be shared out over a cup of tea."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-backdate",
    "Just put last month",
    "A director brings a contract that was agreed by phone in March and never written down. Today is 14 April. He says, \"Please write 20 March as the date of signature. That is when we agreed on it.\" The auditors come next week.",
    [
      {
        skill: "Integrity", topic: 0, prompt: "What do you propose?",
        when: "with a director asking for an earlier date of signature",
        ask: "How do you say no to somebody far above you?",
        explanation: "The date of signature is today, and the agreement can still be said to apply from March. The document then tells exactly what happened.",
        options: [
          ["strongest", "Sign with today's date, and write in the contract that it applies from 20 March", "kept the true date and wrote from when the contract applies", "The director gets what is needed, and every line is true."],
          ["acceptable", "Say that the date must be today's, and ask your lead how to deal with March", "insisted on the true date and asked the lead about the rest", "Nothing false is signed, though the solution takes another day."],
          ["weak", "Leave the date open so that he can fill it in himself", "left the date blank for somebody else", "The false date would be written by another hand and with full knowledge."],
          ["harmful", "Write 20 March, since both sides did agree on that day and nobody is harmed", "wrote a date on which nobody had signed", "The auditors would find a forged date in a real contract."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-new-template",
    "Forty contracts a month",
    "Your team checks 40 supplier contracts a month. Each takes about three hours. You notice that 30 of them are small orders of less than 50,000 rupees, with nearly the same text each time. Suppliers complain that they wait two weeks.",
    [
      {
        skill: OWNERSHIP, topic: 3, prompt: "What do you propose to your lead?",
        when: "with most of the working time going into small, equal contracts",
        ask: "What have you made simpler for others in your work?",
        explanation: "Ninety hours a month go into contracts with little risk. A checked template frees that time for the ten that need it.",
        options: [
          ["strongest", "One checked template for small orders, and a full review only if somebody changes it", "proposed one checked template and a review only for changes", "Small orders leave the same day, and the large ones get the time they need."],
          ["acceptable", "Review the small orders first each week, as they are quick to finish", "proposed doing the small orders first", "Those suppliers wait less, while the hours stay the same."],
          ["weak", "Hire another person for the reviews", "proposed hiring another person", "Somebody would be paid to read the same page thirty times a month."],
          ["harmful", "Stop looking at contracts below 50,000 rupees, without telling anybody", "stopped the checks without telling anybody", "The first bad clause would be found by the supplier."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-legal-nda",
    "Only a formality",
    "A start-up wants to show your product team its invention tomorrow at 10 am. First it asks for a signature under its confidentiality agreement. One sentence reads: \"The recipient will not develop any similar product for ten years.\" Your product team has been working on something similar since spring. The product lead writes, \"Just a formality, please sign.\"",
    [
      {
        skill: CONTRACTS, topic: 1, prompt: "What do you do?",
        when: "with a harmless looking agreement that would block an own product",
        ask: "Tell us about one sentence that would have changed a whole deal.",
        explanation: "Keeping secrets is normal; giving up your own product for ten years is not. Without that sentence the meeting can take place as planned.",
        options: [
          ["strongest", "Tell the product lead what the sentence would stop, and send the start-up a version without it today", "explained the effect on the own product and sent a version without the sentence", "The meeting can take place, and the own work goes on."],
          ["acceptable", "Tell the product lead not to sign, and move the meeting until it has been settled", "stopped the signature and moved the meeting", "The company is safe, although a day or two would have been enough to lose."],
          ["weak", "Ask for five years in place of ten", "asked for a shorter ban", "The own product would still have to stop, only for less time."],
          ["harmful", "Sign it, since agreements of this kind are never enforced in practice", "had it signed in the hope that nobody would enforce it", "Months of work could be stopped by a single letter."],
        ],
      },
    ]
  ),
]);
