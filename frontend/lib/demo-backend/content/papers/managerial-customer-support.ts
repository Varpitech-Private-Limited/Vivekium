// Customer support leads and heads of service. Ten conceptual and twenty case
// questions on coaching a team, handling escalations and writing calmly.
import { ELEVEN_PRIORITIES, HANDING_OVER_WORK, HARD_MANAGER, LARGE_CUSTOMER, OWN_WEEK, RISK_LIST, SIX_REQUESTS, SURVEY, TWO_CENTRES, TWO_RESIGN } from "./senior-business";
import { buildPaper, caseStudy, concept } from "./types";

const COACHING = "Coaching";
const ESCALATION = "Escalation handling";
const CALM = "Calm writing";

export const AFTER_A_HARD_TALK = concept(
  { skill: COACHING, topic: 1, prompt: "A colleague in your team has just had a conversation that went badly. You listened to it. How do you begin your talk about it?", when: "opening a talk with a colleague after a conversation that went badly", ask: "How do you begin when you have to talk with someone about a mistake?", explanation: "People change what they have noticed themselves. Asking first shows what the colleague already sees, and your own remark can then add what is missing." },
  [["Ask how it looked from the colleague's side, then add one thing you noticed", "asked how it had looked from the colleague's side and added one remark", "The colleague finds most of it alone, and what is found alone is kept."]],
  [
    ["List everything that went wrong, so that nothing is left out", "listed everything that had gone wrong", "Ten remarks at once leave a person with none to work on."],
    ["Say that it was fine, to keep the colleague's spirits up", "said that it had been fine", "The colleague would do the same again and be surprised by the next complaint."],
    ["Send the recording, with the times of all the mistakes marked in it for the colleague", "sent the recording with the mistakes marked", "A list without a talk feels like a verdict."],
  ]
);

export const COACHING_THAT_WORKS = concept(
  { skill: COACHING, topic: 3, prompt: "How can you tell after two months whether your coaching has worked?", when: "asked how to tell whether coaching has worked", ask: "Whom did you coach last year, and what can that person do now?", explanation: "Coaching aims at what a person does without you. What they now do alone, and whether they bring you harder questions, shows it. Hours and thanks do not." },
  [
    ["The person now does alone what they used to bring to you", "looked at what the person now does alone", "The help has turned into a skill that stays."],
    ["The questions they bring have become harder ones", "looked at whether the questions had become harder", "Easy matters are settled without help, and the talks go further each time."],
  ],
  [
    ["You have kept every one of the meetings in the calendar", "counted the meetings that were kept", "Time was spent, and nothing shows that anything was learned."],
    ["The person says that they enjoy the talks with you", "relied on the person enjoying the talks", "Pleasant talks may leave everything as it was."],
  ]
);

const WHICH_FIRST = concept(
  {
    skill: ESCALATION, topic: 0, prompt: "Four cases reach you at 10 am. Which one do you take up first?",
    code: { language: "plaintext", text: `Case   Customer         Problem                                Waiting
A      Clinic           Cannot see today's operating list      10 minutes
B      Hospital group   Wants a report in another format       2 days
C      Laboratory       Invoice shows a wrong address          1 day
D      Hospital         Asks for a new feature, third time     3 weeks` },
    when: "with four escalated cases arriving at once",
    ask: "How does your team decide which case is urgent when every customer says so?",
    explanation: "Case A stops care for patients right now. The others are annoying and can wait an hour without harm, however long they have been open.",
  },
  [["Case A, because patients are affected at this moment", "took up the case that affects patients first", "Harm decides the order, and not who has waited longest or writes the angriest words."]],
  [
    ["Case D, because it has waited longest", "took up the oldest case first", "A clinic would stand still while a wish for the future was discussed."],
    ["Case B, because it comes from the largest customer", "took up the largest customer's case first", "A format can wait an hour, and an operating list cannot."],
    ["Case C, because it can be finished in five minutes", "took up the quickest case first", "One case would be closed while a clinic was working blind."],
  ]
);

const WHEN_TO_PASS_ON = concept(
  { skill: ESCALATION, topic: 1, prompt: "Which rules help a support team to pass a case on at the right moment?", when: "asked which rules help a team to pass cases on in time", ask: "What does your team have to do before a case is passed on to somebody else?", explanation: "A time limit and a clear sign of harm can be seen by everyone, at night as well. Feelings and rank differ from person to person." },
  [
    ["After 30 minutes without progress, a second person joins in", "set a time after which a second person joins", "No case can sit with one person who does not like to ask."],
    ["Any case in which patients or their data are at risk goes on at once", "sent on at once whatever touches patients or their data", "The serious cases move without anybody having to judge under pressure."],
  ],
  [
    ["Cases are passed on when the customer raises their voice", "passed cases on when a customer became loud", "Quiet customers with serious trouble would wait the longest."],
    ["Only the team lead may decide that a case is passed on", "kept the decision with the team lead", "At two in the morning, everything would wait for one telephone."],
  ]
);

const ANGRY_MESSAGE = concept(
  { skill: CALM, topic: 2, prompt: "A ward manager writes: \"This is the THIRD time this week. Does anybody there even read what I send?\" Which first sentence serves best?", when: "answering a customer who is angry after a third failure", ask: "Show us an answer you wrote to an angry customer. Which words did you take out?", explanation: "She wants to know that it was read and that somebody has it in hand. Naming the third failure and the person responsible does both, without arguing or grovelling." },
  [["\"You are right, this is the third failure since Monday, and I am dealing with it myself today.\"", "named the third failure and took the matter in hand", "The customer sees that the message was read and that one person now answers for it."]],
  [
    ["\"We are extremely sorry for any inconvenience that this may possibly have caused to you and your team.\"", "sent a general apology", "Words that fit every case tell an angry reader that nobody has read this one."],
    ["\"Please note that we do read every message we receive.\"", "defended the team against the reproach", "The answer would win a small point and lose the customer."],
    ["\"Kindly send us your ticket numbers so that we can look into the matter.\"", "asked the customer to send the details again", "Someone who has written three times would be asked to do so once more."],
  ]
);

const OPERATING_LISTS = caseStudy(
  "managerial-support-lists",
  "The lists that stay empty",
  "At 7:40 am three hospitals report that their operating lists are empty. The first operations begin at 8:30. Your engineer on duty suspects last night's update and needs an hour or more to repair it. Yesterday's lists can be printed from a copy in ten minutes, but changes made after 10 pm are missing from them. Two of your five colleagues are new.",
  [
    {
      skill: ESCALATION, topic: 0, prompt: "What do you do in the first ten minutes?",
      when: "with operating lists empty less than an hour before the first operations",
      ask: "Tell us about a morning when everything failed at once. What did you do first?",
      explanation: "The hospitals need something to work with by 8:30. Yesterday's list helps if everybody knows what is missing from it, and the repair goes on beside it.",
      options: [
        ["strongest", "Send yesterday's lists, say clearly what is missing, and wake the head of engineering", "sent the older lists with a clear warning and called in the head of engineering", "Doctors can begin with open eyes, and the repair has all the help it can get."],
        ["acceptable", "Wake the head of engineering and wait for his advice before writing to the hospitals", "called in the head of engineering before writing to anyone", "The right person is on the case, while three hospitals lose minutes they do not have."],
        ["weak", "Ask the engineer to work faster, and tell the hospitals that it will be repaired soon", "pressed the engineer and promised a quick repair", "Soon is a word no operating theatre can plan with."],
        ["harmful", "Send yesterday's lists without mentioning that changes are missing", "sent the older lists without a warning", "A patient could be prepared for the wrong operation."],
      ],
    },
    {
      skill: CALM, topic: 2, prompt: "At 8:05 am you write to all three hospitals. Which message do you send?",
      when: "writing to three hospitals in the middle of a failure",
      ask: "What do you always write in the first message during a failure, and what do you leave out?",
      explanation: "People under pressure need what to do now, what to beware of and when they hear more. The cause can wait until it is known.",
      options: [
        ["strongest", "\"Use the attached list. Changes made after 10 pm are missing. Next news at 8:30.\"", "said what to use, what is missing and when the next news comes", "A nurse can act on it within seconds."],
        ["acceptable", "\"We are working on a fault and have attached yesterday's list. More as soon as we can.\"", "named the fault and attached the older list", "It helps, and it hides the one warning that matters behind a general sentence."],
        ["weak", "\"Last night's update changed how lists are stored, which our engineers are now examining.\"", "explained what the engineers were examining", "The reader learns about the software and not what to do about the first patient."],
        ["harmful", "\"There is no reason to worry. Everything will be back in a few minutes.\"", "promised that everything would be back within minutes", "The promise would be broken before the first operation began."],
      ],
    },
    {
      skill: ESCALATION, topic: 1, prompt: "At 9:20 am the lists are back. One hospital's medical director demands to speak to \"somebody who can decide\". What do you do?",
      when: "with a medical director asking for someone who can decide",
      ask: "How do you decide whether to take a difficult call yourself or to bring in your manager?",
      explanation: "The director wants to be taken seriously. Calling at once, with the facts and one thing you can decide, usually does that. Your own management should hear it from you.",
      options: [
        ["strongest", "Call within ten minutes with the facts and what you can promise, and inform your director", "called at once with the facts and informed the company's own director", "The hospital hears from somebody who knows the case, and nobody in the company is taken by surprise."],
        ["acceptable", "Ask your director to make the call, and prepare the facts for it", "had the director make the call with prepared facts", "Rank is met with rank, at the price of another hour of waiting."],
        ["weak", "Send the full written report of the morning first, and offer a call after it has been read", "sent a report and offered a call for later", "Someone who asked to speak to a person would receive a paper."],
        ["harmful", "Explain that the fault was made by engineering and not by your team", "passed the blame to engineering", "To the customer it is one company, and it would now look like a divided one."],
      ],
    },
    {
      skill: "Clear writing", topic: 3, prompt: "It is the second faulty update in six weeks. What do you give the product team?",
      when: "reporting a repeated fault to the product team",
      ask: "Which report of yours led to a change in the product? What was in it?",
      explanation: "The product team decides between many wishes. What happened, how often, what it did to customers and one request make this one easy to decide.",
      options: [
        ["strongest", "One page: both failures, what hospitals could not do, and one request about updates", "wrote one page with both failures, their effect and a single request", "The people who can change something see the pattern and know what is asked of them."],
        ["acceptable", "All messages from the three hospitals, sorted by time, with a short summary", "handed over all messages with a short summary", "Nothing is lost, and the reader has to find the point without help."],
        ["weak", "A request to be more careful with updates from now on", "asked for more care with updates", "Everybody would agree, and the next update would go out in the same way."],
        ["harmful", "A message to the whole company about what engineering has done again", "blamed engineering before the entire company", "The next fault would be reported later, or not at all."],
      ],
    },
  ]
);

const SHARP_TONE = caseStudy(
  "managerial-support-tone",
  "Always right, never kind",
  "Prakash solves more cases than anybody else in your team, and his answers are correct. In the last month, four customers complained about his tone. One had asked the same question twice and got the answer: \"As already explained on Tuesday.\" Prakash thinks that customers should read more carefully. Two new colleagues have begun to write like him.",
  [
    {
      skill: COACHING, topic: 1, prompt: "How do you begin?",
      when: "with the team's best solver answering customers sharply",
      ask: "How have you helped a strong colleague to see something they did not want to see?",
      explanation: "He is proud of being right, and he is. Reading one exchange together from the customer's side lets him see what his words did without having his skill questioned.",
      options: [
        ["strongest", "Read one of the four exchanges with him, and ask what the customer felt and still needed", "read one exchange together and asked what the customer still needed", "The colleague sees the effect at first hand, and nobody has questioned the skill behind the answers."],
        ["acceptable", "Tell him what the four customers wrote about his answers, and ask him to be friendlier from now on", "passed on the complaints and asked for more kindness", "The message is clear, and the colleague is left to guess what friendlier looks like."],
        ["weak", "Send the team a reminder about tone without naming anyone", "sent a general reminder to the team", "Everyone would wonder who was meant, except Prakash."],
        ["harmful", "Move him to cases without customers, and tell him nothing about why", "moved him away without giving the reason", "The team would lose its best solver, who would never learn the reason."],
      ],
    },
    {
      skill: CALM, topic: 0, prompt: "He asks how you would have answered the customer who asked twice. What do you suggest?",
      when: "suggesting a better answer for a customer who asked twice",
      ask: "Rewrite a sharp answer for us. What do you change first?",
      explanation: "Someone who asks twice did not understand the first answer. Saying it differently, in steps, helps. Pointing at Tuesday does not.",
      options: [
        ["strongest", "\"Let me put it another way. There are three steps, and the second is easy to miss.\"", "gave the answer again in other words and in clear steps", "The customer gets help where the first answer failed, and keeps their dignity."],
        ["acceptable", "\"Here is Tuesday's answer again, in case it did not reach you.\"", "sent the first answer again in a friendly way", "It is polite, and the words that were not understood come back unchanged."],
        ["weak", "\"Sorry about that! Please read the attached manual, everything is described in it :)\"", "sent the manual with an apology", "A smile does not make thirty pages an answer."],
        ["harmful", "No answer, since the question has been answered before", "left the second question without an answer", "The third message would go to the hospital's management."],
      ],
    },
    {
      skill: COACHING, topic: 3, prompt: "Four weeks later his answers have become kinder. What do you do about the two new colleagues?",
      when: "with new colleagues who had copied a sharp tone",
      ask: "How do you make sure that new people learn the right habits, and from whom?",
      explanation: "They copy the person they admire. Letting Prakash teach what he has just learned helps them, and it makes his own change last.",
      options: [
        ["strongest", "Ask Prakash to go through two answers a week with each of them, and join in at first", "had the best solver go through answers with the new colleagues", "The team's best solver passes on both halves of the work, and has a reason to keep it up."],
        ["acceptable", "Go through all of their answers yourself every week until the tone is right in each", "went through the new colleagues' answers every week", "They will learn it, and everything depends on the lead finding the time."],
        ["weak", "Give them a list of sentences that may be used", "gave them a list of approved sentences", "Set phrases sound kind once and hollow the second time."],
        ["harmful", "Wait and see, since they will follow Prakash in this as well", "left it to chance", "What was learned from him in a month may take a year to go away by itself."],
      ],
    },
  ]
);

export const MANAGERIAL_SUPPORT = buildPaper("managerial-customer-support", "Customer support leadership, Managerial and above", [
  "When a hospital calls, somebody has to know within minutes how serious it is and who must hear of it, so that skill cannot be missing in the person who leads the desk.",
  "A support team is as good as its newest member on a bad day, which makes teaching and listening the larger half of the lead's work.",
  "Customers judge the company by a few sentences written under pressure, and they decide on their next contract with those sentences in mind.",
  "The best result of a support team is a problem that does not come back, and that takes patience with product, engineering and habits.",
], [
  WHICH_FIRST, WHEN_TO_PASS_ON, AFTER_A_HARD_TALK, ANGRY_MESSAGE, COACHING_THAT_WORKS, TWO_RESIGN, ELEVEN_PRIORITIES, RISK_LIST, SURVEY, HANDING_OVER_WORK,
  OPERATING_LISTS, SHARP_TONE, TWO_CENTRES, LARGE_CUSTOMER, HARD_MANAGER, SIX_REQUESTS, OWN_WEEK,
]);
