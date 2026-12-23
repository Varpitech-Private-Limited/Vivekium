// Junior customer support: understanding a problem, plain answers and keeping
// promises. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const TICKETS = "Ticket handling";
const TALKING = "Customer conversations";
const TROUBLE = "Troubleshooting";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_SUPPORT = buildPaper("junior-support", "Customer Support, Junior", [
  "A support agent turns a complaint into a solved problem, so asking, testing and sorting requests must be done with care.",
  "Every customer describes a problem differently, and the skill is to hear what is wrong behind the words that are used.",
  "For the customer the agent is the company, and one careless promise or shared detail can undo years of good service.",
  "A request counts once it stays solved, so lasting answers and honest records matter more than quickly closed tickets.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: TROUBLE, topic: 1, prompt: "A customer writes, \"Your app does not work.\" Which two questions help you most?", when: "faced with a complaint that names no detail", ask: "How do you get from a vague complaint to the real problem?", explanation: "What the customer was doing and what the screen showed lead to the cause. The other two lead away from it." },
    [
      ["\"What did you want to do when it happened?\"", "asked what the customer was trying to do", "The search is limited to one step of the app."],
      ["\"What does the screen show now?\"", "asked what the screen shows", "An exact message often names the cause by itself."],
    ],
    [
      ["\"Are you sure that you are using it correctly?\"", "asked whether the customer was using it correctly", "The customer would defend themselves and not describe the problem."],
      ["\"How satisfied are you with our app in general?\"", "asked for a general opinion of the app", "Somebody who cannot get in has no wish to fill in a survey."],
    ]
  ),
  concept(
    {
      skill: TICKETS, topic: 0, prompt: "Four requests are waiting. Which one do you take first?",
      code: { language: "plaintext", text: `Ticket  Waiting   Subject
A       3 hours   "How do I change my profile picture?"
B       10 min    "Nobody in our shop can take payments"
C       1 day     "It would be nice to have a dark mode"
D       40 min    "My invoice has the old address"` },
      when: "asked which of four waiting requests comes first",
      ask: "How do you decide which customer to help first?",
      explanation: "In B a whole shop is losing sales at this minute. The others are a nuisance or a wish and can wait a little.",
    },
    [["B, because a shop cannot do business right now", "chose the request with the greatest harm in every minute", "The shop is back at work before the smaller matters are answered."]],
    [
      ["C, because it has been waiting the longest", "chose the request that had waited longest", "A wish would be answered while a till stands still."],
      ["A, because it takes only a minute", "chose the quickest answer first", "One quick answer follows another, and the serious one goes on waiting."],
      ["D, because invoices are about money", "chose the request with the word invoice in it", "An old address is a nuisance and stops nobody from working."],
    ]
  ),
  concept(
    { skill: TALKING, topic: 2, prompt: "A customer shouts on the phone, \"This is the third time I am calling!\" What do you say first?", when: "shouted at by a customer who has called several times", ask: "Tell us about an angry customer. What did you say first?", explanation: "The anger is about not having been heard. Showing that you have understood, and that it ends with you, lets the talk begin." },
    [["\"Three calls for one problem is too many. I will stay on it until it is solved. What happened today?\"", "acknowledged the three calls and took the matter on", "The customer can stop fighting and start explaining."]],
    [
      ["\"Please calm down first.\"", "told the customer to calm down", "Hardly anybody has ever calmed down after that sentence."],
      ["\"I was not the one you spoke to the last time.\"", "pointed out that it had been somebody else", "To the customer it is one company, whoever picks up."],
      ["\"May I have your customer number, your date of birth and your full address, please?\"", "asked for data before showing any understanding", "The customer would feel like a file for the third time."],
    ]
  ),
  concept(
    { skill: TICKETS, topic: 0, prompt: "Your team gets 240 requests a day. One agent solves 6 an hour and works 8 hours. How many agents are needed?", when: "asked how many agents a day's requests need", ask: "How do you find out whether a team has enough people for its work?", explanation: "One agent solves 48 a day. 240 divided by 48 is 5." },
    [["5", "worked out what one agent solves in a day and divided", "The rota fits the work, and nobody waits until the next morning."]],
    [
      ["40", "divided by the requests of a single hour", "Most of the team would have nothing to do."],
      ["30", "divided by the hours of the shift", "The company would pay for many people it does not need."],
      ["4", "rounded the result down", "Dozens of customers would be left over every evening."],
    ]
  ),
  concept(
    { skill: TROUBLE, topic: 0, prompt: "The app does not load on a customer's phone. It works on your own. Which step tells you most?", when: "asked for the most useful step when an app fails on one phone only", ask: "How do you find out where a fault lies when you cannot see it yourself?", explanation: "The same phone on another network shows whether the fault is in the network or in the phone. One step rules out half of the causes." },
    [["Ask the customer to try it on mobile data and not on Wi-Fi", "changed one thing to see where the fault lies", "Half of the possible causes are ruled out within a minute."]],
    [
      ["Ask the customer to buy a newer phone", "advised buying a new phone", "An expensive step would be taken before a free one."],
      ["Tell the customer that it works for you", "said that it works on the own phone", "The customer still cannot use the app."],
      ["Ask the customer to delete the app, restart the phone, change the network and install the app again", "changed everything at the same time", "It might work again, and nobody would know why it had failed."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 0, prompt: "Which answer is best for a customer who cannot log in?", when: "asked for a reply to a customer who cannot log in", ask: "Show us how you would explain a small technical step in writing.", explanation: "It gives one step at a time in plain words and says what to do if it does not help. The customer needs no second message." },
    [["\"Tap 'Forgot password' and enter your email. A link arrives within 5 minutes. If it does not, reply here and I will send one.\"", "gave plain steps and said what to do if they fail", "The customer is back in without a second message."]],
    [
      ["\"Your session token has probably expired. Kindly re-authenticate your credentials.\"", "answered in technical terms", "The customer would need help with the answer as well."],
      ["\"Please see our help pages, where you will find detailed answers to all common questions.\"", "pointed to the help pages in general", "Somebody who asks for help would be sent away to search."],
      ["\"It works again now.\"", "claimed that the matter was settled without a check", "The customer would find the door still locked."],
    ]
  ),
  concept(
    { skill: "Data privacy", topic: 2, prompt: "A man calls and asks for his wife's delivery address, which she has changed. He knows her name and phone number. What do you do?", when: "asked for a customer's address by a member of the family", ask: "How do you make sure that you speak to the right person?", explanation: "Only the customer may get this address. Being married does not change that, and there can be a serious reason why he does not know it." },
    [["Say that you can only tell the customer herself, and offer to help her", "kept the address and offered to help the customer herself", "A person who moved for good reasons stays safe."]],
    [
      ["Give him the address, as he knows her phone number", "took a known number as proof of permission", "Everybody who knows the customer has that number."],
      ["Give him only the name of the street", "gave away a part of the address", "A street is quite enough to find somebody."],
      ["Ask him for his own date of birth, write it down in the ticket and then give him the address", "checked the caller and not the permission", "It would be known who had asked, and the harm would be done."],
    ]
  ),
  concept(
    { skill: TICKETS, topic: 3, prompt: "When is a request really solved?", when: "asked when a request may be closed", ask: "How do you know that a problem will not come back tomorrow?", explanation: "Only the customer can say whether it works again. An answer that was sent is not yet a solution." },
    [["When the customer can do again what did not work", "took the customer's success as the measure", "The same customer does not have to write again tomorrow."]],
    [
      ["When you have sent an answer", "took a sent answer for a solution", "The number of closed tickets would grow together with the number of calls."],
      ["When the customer no longer replies", "took silence for a solution", "Some customers stop writing because they have gone elsewhere."],
      ["When a day has passed and the ticket has been handed over to another department", "took handing over for solving", "The customer waits, only in a different queue."],
    ]
  ),
  concept(
    {
      skill: TICKETS, topic: 3, prompt: "You may propose one improvement this month. What does the list tell you?",
      code: { language: "plaintext", text: `Reason for contact        May    June    July
Password reset            310     320     330
Invoice hard to read       40      45      40
Delivery is late           90     210     400
Wish for new colours       15      10      20` },
      when: "asked what a list of contact reasons shows",
      ask: "What have you learned from the questions that customers ask again and again?",
      explanation: "Late deliveries have more than quadrupled in two months. Password questions are many as well, but they hardly change.",
    },
    [["Late deliveries are growing fast, so ask what has changed there", "noticed the reason that is growing fastest", "A cause is found before it fills the whole day."]],
    [
      ["Invoices should be improved, because 40 is a lot", "chose a small and steady reason", "A great effort would spare the team one call a day."],
      ["Nothing, as there are always complaints", "saw nothing unusual in the list", "The rise would be noticed when customers begin to cancel."],
      ["New colours are needed, since the wish has doubled between June and July", "followed a doubling of very small numbers", "Ten more wishes say little about thousands of customers."],
    ]
  ),
  concept(
    { skill: TALKING, topic: 1, prompt: "You do not know the answer to a customer's question. What do you say?", when: "asked something by a customer without knowing the answer", ask: "What do you do when a customer asks you something you do not know?", explanation: "An honest \"I will find out\" with a time is enough. A guess can cost the customer money." },
    [["\"I do not know that yet. I will ask and call you by 3 pm.\"", "admitted not knowing and named a time for the answer", "The customer can plan and gets an answer that is right."]],
    [
      ["\"That should be fine.\"", "gave a guess that sounded like an answer", "The customer would act on it and come back with the damage."],
      ["\"That is not my department.\"", "sent the customer away", "The customer would have to begin again somewhere else."],
      ["\"Could you please send us the question again by email so that it can be looked at?\"", "asked for the same question by email", "The work would go back to the person who asked for help."],
    ]
  ),
  concept(
    { skill: "Handing over", topic: 0, prompt: "You hand a request to the technicians. What do you write down for them?", when: "asked what to pass on to the technicians", ask: "What do you pass on so that nobody has to ask the customer again?", explanation: "They need to see the fault for themselves and to know what has been ruled out. An opinion about the customer helps nobody." },
    [
      ["The steps that lead to the fault", "described the steps that lead to the fault", "The technicians see it for themselves within minutes."],
      ["What you have already tried", "listed what had already been tried", "Nobody asks the customer to do the same thing twice."],
    ],
    [
      ["How unfriendly the customer was", "wrote down how unfriendly the customer had been", "It would colour the next talk and repair nothing."],
      ["That it is urgent, written in capital letters", "wrote in capital letters that it was urgent", "Every second ticket says so, and none says why."],
    ]
  ),
  concept(
    { skill: TALKING, topic: 1, prompt: "A customer asks how to export 200 addresses one at a time. What do you ask?", when: "asked how to do something slow and repetitive", ask: "When did a customer ask for one thing and need another?", explanation: "The question describes the customer's own way out. Knowing the goal may lead to one click in place of two hundred." },
    [["\"What do you need the addresses for?\"", "asked what the addresses are needed for", "The customer may get a much shorter way to the same goal."]],
    [
      ["\"Shall I send you the instructions for a single export?\"", "offered instructions for exactly what was asked", "The customer would spend an afternoon on something that takes a minute."],
      ["\"Why so many?\"", "questioned the number of addresses", "It sounds like a reproach and helps nobody."],
      ["\"Would you like to rate our service while you are waiting for the answer?\"", "asked for a rating in the middle of the request", "Nobody likes to praise help that has not arrived yet."],
    ]
  ),
  concept(
    { skill: TICKETS, topic: 0, prompt: "Last week 400 requests came in, and 360 were solved. On Monday morning 25 were already open. How many are open now?", when: "asked how many requests are open after a week", ask: "How do you notice that a queue is slowly growing?", explanation: "25 were open, 400 came and 360 went: 65 are left. The pile has grown by 40 in one week." },
    [["65", "added the new ones to those already open and took off the solved ones", "It becomes clear that the pile is growing week by week."]],
    [
      ["40", "forgot the ones that were already open", "The oldest customers of all would have dropped out of sight."],
      ["15", "took the open ones off in place of adding them", "The team would feel ahead while it falls behind."],
      ["425", "forgot the ones that had been solved", "The alarm would be raised about work that is done."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 2, prompt: "The payment service will be down tonight from 1 to 2 am. Which notice do you publish?", when: "asked to announce a short break in the service", ask: "How do you announce bad news to all customers at once?", explanation: "It says what does not work, from when until when, and what still does. That is all a customer needs for the night." },
    [["\"Tonight from 1 to 2 am you cannot pay by card. Orders are saved and can be paid from 2 am.\"", "wrote what does not work, for how long and what still does", "Shops can prepare, and the phones stay quiet."]],
    [
      ["\"Due to scheduled maintenance activities, certain services may be temporarily unavailable.\"", "wrote about certain services and maintenance", "Every reader would have to call and ask which ones."],
      ["\"We are working day and night to become even better for you, our valued customers.\"", "praised the work and left out the break", "The first failed payment would be the real announcement."],
      ["\"Problems tonight. Sorry.\"", "announced problems without a detail", "Two words would cause more questions than they answer."],
    ]
  ),
  concept(
    { skill: OWNERSHIP, topic: 3, prompt: "You solve the same question for the tenth time this week. What do you do besides answering?", when: "asked what to do about a question that keeps coming back", ask: "What have you written down so that others did not have to ask?", explanation: "A short article helps the next customer at once, and telling the product team may remove the question for good." },
    [
      ["Write a short help article", "wrote a help article on it", "The next customer finds the answer without waiting."],
      ["Tell the product team how often it comes up", "told the product team how often it happens", "The cause can be removed and not only its effect."],
    ],
    [
      ["Answer more briefly each time", "answered a little more briefly each time", "The tenth customer deserves the same help as the first."],
      ["Pass those customers on to a colleague", "passed these customers on to a colleague", "The question would stay and only change its desk."],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-support-outage",
    "The payments stop",
    "It is Saturday, 11:20 am. Within ten minutes 40 shops report that card payments fail. You are alone in support until 1 pm. A technician is on call and can be reached by phone. The page that shows the state of the service still says \"All systems working\".",
    [
      {
        skill: TROUBLE, topic: 1, prompt: "What do you do first?",
        when: "with dozens of shops reporting the same fault at once",
        ask: "Tell us about a day when everything came at once. What did you do first?",
        explanation: "Forty reports in ten minutes are one fault, not forty. Only the technician can repair it, so that call comes before everything else.",
        options: [
          ["strongest", "Call the technician with the time, the number of shops and the message they see", "called the technician at once with the facts", "The repair begins minutes after the first report."],
          ["acceptable", "Change the page to \"Card payments fail, we are looking into it\", and then call the technician", "warned all shops first and then called the technician", "The shops know what is happening, though the repair starts a little later."],
          ["weak", "Answer the 40 shops one after the other in the order in which they wrote", "answered each shop in turn", "By the last answer nobody would have begun the repair."],
          ["harmful", "Ask every shop to restart its card reader and to report back", "asked all shops to restart their devices", "Forty owners would search for a fault that is not theirs."],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "The technician has begun and does not know how long it will take. What do you write on the page?",
        when: "with a fault under repair and no end in sight",
        ask: "What do you tell customers when you do not know how long something will take?",
        explanation: "Nobody knows the end, so no time is promised. When the next news comes is something you can promise, and cash is a way to go on selling.",
        options: [
          ["strongest", "\"Card payments have failed since 11:10. We are repairing it. Cash works. Next news at 12:00.\"", "wrote what fails, what works and when the next news comes", "Shops can go on selling and know when to look again."],
          ["acceptable", "\"Card payments are failing. Our technicians are working on it.\"", "wrote what fails and that it is being repaired", "It is true and clear, but nobody knows when to look again."],
          ["weak", "\"We are aware of an issue and apologise for any inconvenience.\"", "wrote of an issue without naming it", "Each shop would call to ask whether its own problem is meant."],
          ["harmful", "\"Everything will be working again in 15 minutes.\"", "promised a time that nobody had given", "After a quarter of an hour the shops would stop believing anything."],
        ],
      },
      {
        skill: TICKETS, topic: 0, prompt: "The page is up to date, and 60 requests are waiting. 55 are about payments and 5 about other things. How do you go on?",
        when: "with many equal requests and a few different ones waiting",
        ask: "How do you answer many people quickly without sounding like a machine?",
        explanation: "The 55 have the same question and can have the same good answer. The other five need somebody who reads.",
        options: [
          ["strongest", "Send the 55 one message with a link to the page, then take the other 5 one by one", "answered the equal ones together and read the others one by one", "Everybody hears something, and the rare cases are not lost."],
          ["acceptable", "Answer the 5 others first, since the page already tells the rest what they need", "took the different ones first and relied on the page for the rest", "The few are helped, though many shops wait for a word."],
          ["weak", "Work through all 60 in the order they came in", "worked through all requests in order", "The same sentence would be typed dozens of times."],
          ["harmful", "Close the 55, because the page has the answer", "closed the requests without an answer", "People who asked for help would find their request ended."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "At 12:40 everything works again. What is left to do for you?",
        when: "with the fault repaired and many customers still unsure",
        ask: "What do you do after a crisis is over?",
        explanation: "The shops still take cash and do not know that it is over. And the page said that all was well for ten minutes; that should not happen again.",
        options: [
          ["strongest", "Tell all 55 shops, update the page, and note for Monday that the page reacted too late", "informed every shop and noted what should be better next time", "The day ends for the shops as well, and the next one starts sooner."],
          ["acceptable", "Update the page and close the requests with a short thank you", "updated the page and closed the requests politely", "The matter is closed in good order, but nothing is learned from it."],
          ["weak", "Nothing, since the shops will notice it by themselves", "left it to the shops to notice", "Some would go on turning away customers with cards."],
          ["harmful", "Change the start of the fault to 11:20 on the page, so that it looks shorter", "shortened the fault in the record", "The shops have receipts with the real time on them."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-refund",
    "A refund that did not arrive",
    "Mrs Iyer was promised a refund of 3,200 rupees \"within a week\". That was 24 days ago. She has written four times and got three different answers. In the system you see that the refund was never started, because a colleague forgot one click. You may start refunds of up to 5,000 rupees yourself.",
    [
      {
        skill: OWNERSHIP, topic: 0, prompt: "What do you do before you answer her?",
        when: "with a forgotten refund and a customer who has written four times",
        ask: "How do you make sure that a promise is kept this time?",
        explanation: "She has had enough answers. Starting the refund first means that this answer can report something that is done.",
        options: [
          ["strongest", "Start the refund now and note down its reference number", "started the refund first and noted its reference", "The next message can report a fact and not a promise."],
          ["acceptable", "Ask the colleague to start it today", "asked the colleague to start it the same day", "It will probably happen, though it depends on the same hands as before."],
          ["weak", "Read all of the four messages again to find out who said what to her and when", "studied the history in detail first", "The past would become clearer while the money still waits."],
          ["harmful", "Mark the request as solved, since the refund was approved long ago", "marked it as solved on the strength of an old approval", "An approved refund buys nothing until it has been sent."],
        ],
      },
      {
        skill: TALKING, topic: 2, prompt: "What do you write to her?",
        when: "with an apology owed after weeks of wrong answers",
        ask: "What do you write when the fault was clearly on your side?",
        explanation: "It names the fault, the amount, the date and a person. After three different answers she needs one that she can check.",
        options: [
          ["strongest", "\"We forgot to start your refund. I did it today: 3,200 rupees, reference 8841, in your account by Friday. I will check on Friday myself.\"", "admitted the fault and gave amount, reference, day and a person", "The customer can check it and need not write a fifth time."],
          ["acceptable", "\"I am sorry for the delay. Your refund was started today and will arrive by Friday.\"", "apologised and gave the day of arrival", "It is what the customer needs most, although the reason stays open."],
          ["weak", "\"We apologise for the inconvenience. Your refund is being processed.\"", "used the usual words about a refund in progress", "The customer has read the same sentence before and will not believe it."],
          ["harmful", "\"The bank has delayed your refund. We have reminded them.\"", "blamed the bank for the own mistake", "One call to the bank would show that it was not true."],
        ],
      },
      {
        skill: TICKETS, topic: 3, prompt: "You wonder whether others are waiting as well. What do you do?",
        when: "with one forgotten case that may not be the only one",
        ask: "Tell us about one mistake that led you to others.",
        explanation: "The same missing click can have hit anybody. A list of approved refunds that were never started shows it in minutes.",
        options: [
          ["strongest", "Look for all refunds that were approved but never started, and tell your team lead", "searched for all cases with the same gap and informed the lead", "Other customers get their money before they have to ask."],
          ["acceptable", "Mention in the team meeting that the click is easily forgotten", "reminded the team of the step that is easily forgotten", "Future cases are safer, while the forgotten ones stay forgotten."],
          ["weak", "Wait and see whether more customers write in about it", "waited for further complaints", "Those who do not complain would never see their money."],
          ["harmful", "Tell other customers in the forum what happened to Mrs Iyer", "told a customer's story in public", "The name and the money of a customer are nobody else's business."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-locked-out",
    "Let me in",
    "A caller says that he is the owner of a travel agency. He has a new phone and cannot get the login code. \"I have a group of 40 at the airport and need their tickets now!\" He knows the company's name and address, but not the answer to the security question. The number on file belongs to the old phone.",
    [
      {
        skill: "Data privacy", topic: 2, prompt: "What do you do?",
        when: "with an urgent caller whose identity cannot be proved",
        ask: "How do you stay firm with somebody who is in a hurry?",
        explanation: "The story may be true, and so may the opposite; thieves are always in a hurry. A call to a number on file, or a mail to the address on file, settles it in minutes.",
        options: [
          ["strongest", "Send a link to the email address on file, and stay on the line until he has opened it", "used the address on file and stayed on the line", "The real owner is in within minutes, and nobody else can be."],
          ["acceptable", "Explain that you may not do it, and what he needs in order to prove who he is", "declined and explained how to prove the identity", "The account is safe, though the caller has to manage alone."],
          ["weak", "Ask your team lead, who is in a meeting until 4 pm", "left the decision to a lead who could not be reached", "The flight would be gone before anybody had decided."],
          ["harmful", "Change the phone number, since he knows the address and is clearly in a great hurry", "changed the number on the strength of public details", "Forty passports would be open to anyone who can read a signboard."],
        ],
      },
      {
        skill: TROUBLE, topic: 1, prompt: "He is in again and calmer. How do you keep this from happening to him once more?",
        when: "with a customer back in and still open to the same trouble",
        ask: "What do you do for a customer beyond the question that was asked?",
        explanation: "The next new phone will come. Two minutes now for a second way in save him the same fright.",
        options: [
          ["strongest", "Set up the new number and a second way to log in with him, now", "set up the new number and a second way in during the call", "The next lost phone will be a small matter."],
          ["acceptable", "Send him the instructions for setting up a second way to log in", "sent instructions for a second way in", "The information is there, if a busy owner finds the time to use it."],
          ["weak", "Advise him to be more careful with his phone", "advised more care with the phone", "The phone was new, and nothing had been lost through carelessness."],
          ["harmful", "Switch off the login code for his account so that he is not bothered by it again", "switched off the protection of the account", "The next caller in a hurry might not be the owner."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-cancel",
    "Please cancel",
    "A customer writes, \"Please cancel my contract at the end of the month.\" The contract allows it. The page for cancelling exists, but customers often do not find it. Your team is measured by how many customers stay.",
    [
      {
        skill: TALKING, topic: 1, prompt: "What do you answer?",
        when: "with a clear wish to cancel and a team measured on staying",
        ask: "How do you deal with a customer who wants to leave?",
        explanation: "The wish is clear and allowed, so it is carried out. One question about the reason is fair, as long as nothing depends on the answer.",
        options: [
          ["strongest", "Cancel it, confirm the date, and ask in one sentence what the reason was", "carried out the wish, confirmed the date and asked one question", "The customer leaves on good terms, and the company learns why."],
          ["acceptable", "Cancel it and confirm the date", "carried out the wish and confirmed the date", "It is done properly, though nobody will know the reason."],
          ["weak", "Send the link to the page for cancelling", "sent a link in place of doing it", "The customer had already said clearly what was wanted."],
          ["harmful", "Ask the customer to call, since cancelling is only possible by phone after a talk", "invented a rule to make leaving harder", "The customer would leave anyway and tell others about it."],
        ],
      },
      {
        skill: TICKETS, topic: 3, prompt: "In a month 25 customers cancelled. 14 of them wrote that the monthly invoice was wrong. What do you do with that?",
        when: "with more than half of the leaving customers naming one cause",
        ask: "What have you done with something that several customers told you?",
        explanation: "More than half name the same cause, and it can be repaired. That is worth more to the company than any talk about staying.",
        options: [
          ["strongest", "Take the 14 cases to the invoicing team with the invoice numbers, and ask what they have in common", "brought the cases with their numbers to the team that can repair it", "The cause can be found in the invoices themselves."],
          ["acceptable", "Write in the monthly report that many leave because of wrong invoices", "wrote the finding into the monthly report", "It is known then, though nobody has been asked to act."],
          ["weak", "Offer the next ones who cancel a month for free", "offered a free month to those who leave", "A free month with a wrong invoice changes nobody's mind."],
          ["harmful", "Enter other reasons, since wrong invoices make the company look bad", "changed the reasons in the record", "The fault would go on driving customers away unseen."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-wrong-advice",
    "It was my advice",
    "Yesterday you told a customer to reset his device. Today he writes that all his saved recipes are gone. You did not know that a reset deletes them. There is a copy on the server, which is kept for 7 days.",
    [
      {
        skill: OWNERSHIP, topic: 2, prompt: "What do you do?",
        when: "with a loss caused by advice given the day before",
        ask: "Tell us about advice you gave that turned out to be wrong.",
        explanation: "The copy is there for six more days, so the damage can be undone. Saying whose mistake it was costs nothing and builds trust.",
        options: [
          ["strongest", "Tell him that the advice was yours and wrong, have the copy restored today, and warn the team", "owned the mistake, had the data restored and warned the colleagues", "The customer has everything back, and no other one loses anything."],
          ["acceptable", "Have the copy restored and tell him that his recipes are back", "had the data restored and told the customer", "The damage is undone, though colleagues may give the same advice tomorrow."],
          ["weak", "Say that a reset always carries a risk", "called it a normal risk", "Nobody had mentioned the risk when it still mattered."],
          ["harmful", "Say that the recipes cannot be recovered, so that the matter is closed quickly", "said that the data was lost although a copy existed", "The copy would be deleted a few days later, and the loss would be real."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-abuse",
    "That is enough",
    "A customer has a real problem with a late delivery. In the chat he has insulted your colleague Meena four times and has now written something about her religion. She asks you to take over.",
    [
      {
        skill: TALKING, topic: 2, prompt: "What do you do?",
        when: "with a justified complaint and an insulted colleague",
        ask: "Where does patience with a customer end for you?",
        explanation: "The late delivery deserves help, and the insults do not have to be borne. A clear line and an answer to the problem can stand in the same message.",
        options: [
          ["strongest", "Take over, tell him that the chat ends if he insults anybody again, and look for his parcel", "took over, drew a clear line and still worked on the problem", "The colleague is protected, and the parcel is found."],
          ["acceptable", "Take over and look for the parcel without a word about the insults", "took over and solved the problem without a word on the insults", "The parcel is found, though the next agent may meet the same tone."],
          ["weak", "Advise Meena not to take it personally", "advised the colleague to ignore it", "The colleague would be left alone with it and not ask a second time."],
          ["harmful", "Close the chat and block the customer without telling him anything or looking for his parcel", "blocked the customer without a word", "A real problem would stay unsolved and grow into a public complaint."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-friday",
    "Ten minutes before the end",
    "It is Friday, 5:50 pm, and your shift ends at 6. A bakery writes that its order for Sunday's flour is stuck. Orders for Sunday close tonight at 8 pm. The late shift begins at 6. The request needs about half an hour.",
    [
      {
        skill: "Handing over", topic: 3, prompt: "What do you do?",
        when: "with an urgent request shortly before the end of a shift",
        ask: "How do you hand over something urgent at the end of your day?",
        explanation: "The bakery needs an answer before 8 pm, not from a certain person. A spoken handover and one line to the customer make sure that it gets one.",
        options: [
          ["strongest", "Hand it to the late shift in person with the 8 pm limit, and tell the bakery who will take care of it", "handed it over in person and told the customer who takes over", "The flour is ordered in time, and the bakery is not left guessing."],
          ["acceptable", "Stay longer and solve it yourself", "stayed longer to solve it", "The bakery is helped, though a colleague was there to take it."],
          ["weak", "Leave a note in the ticket that it is urgent, and go home", "left a note in the ticket", "The note may be read when the time has already run out."],
          ["harmful", "Answer that you will look into it on Monday morning, first thing", "put it off until after the weekend", "There would be no bread on Sunday."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-support-limit",
    "More than you may decide",
    "A wedding hall received broken plates and asks for 14,000 rupees back. The photos leave no doubt. You may refund up to 5,000 rupees yourself; above that your team lead decides, and she is back at 2 pm. The wedding is tomorrow. It is 11 am, and the shop has the same plates in stock.",
    [
      {
        skill: TICKETS, topic: 1, prompt: "What do you do?",
        when: "with a fair claim that is above the own limit",
        ask: "What do you do when the right answer is more than you are allowed to decide?",
        explanation: "The hall needs plates more than money. Sending new ones today is within reach, and the refund can wait three hours for the person who decides.",
        options: [
          ["strongest", "Have new plates sent today, and tell the hall that the lead decides about any money at 2 pm", "looked after the plates at once and left the money to the lead", "The wedding is saved, and the limit is respected."],
          ["acceptable", "Prepare everything for the lead, and tell the hall that it will have an answer soon after 2 pm", "prepared the case and named a time for the answer", "The hall knows when to expect word, though plates are still missing."],
          ["weak", "Ask for more photos, to be on the safe side", "asked for further proof of a clear case", "Hours would pass over something that nobody doubts."],
          ["harmful", "Make three refunds of less than 5,000 rupees each", "split the amount to get around the limit", "A limit that can be split protects nobody."],
        ],
      },
    ]
  ),
]);
