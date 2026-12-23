// Junior sales: finding out what a customer needs, honest offers and a
// pipeline that can be believed. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const DISCOVERY = "Discovery calls";
const PIPELINE = "Pipeline management";
const NEGOTIATION = "Negotiation";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_SALES = buildPaper("junior-sales", "Sales, Junior", [
  "A sales person turns interest into signed orders, so the questions, the offers, the discounts and the sums behind them have to be right.",
  "Every customer buys for a reason of its own, and the skill is to find that reason before talking about the product.",
  "A promise made to win an order is kept by other teams, so an honest no protects the company more than a quick yes.",
  "The company plans people and money on the forecast, which makes a truthful pipeline as valuable as a signed order.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: DISCOVERY, topic: 0, prompt: "You have 30 minutes with a new customer. Which question do you ask first?", when: "asked how to open a first call with a new customer", ask: "How do you open a first conversation with a customer, and why that way?", explanation: "The customer's own words about the problem decide what is worth showing. Everything else can follow from that answer." },
    [["\"What made you agree to talk to us today?\"", "asked for the reason behind the meeting", "The rest of the call can turn on what the customer cares about."]],
    [
      ["\"May I show you all the features of our product, one after the other?\"", "offered a tour of every feature", "Half an hour would pass before the customer had said a word."],
      ["\"What is your budget?\"", "asked for the budget before anything else", "A figure given before the need is clear is only a guess."],
      ["\"Can you sign this month?\"", "asked for a signature at the first meeting", "The customer would feel hunted and stop telling anything useful."],
    ]
  ),
  concept(
    { skill: DISCOVERY, topic: 1, prompt: "A customer says, \"We need reports.\" Which two questions help you understand the need?", when: "told by a customer that reports are needed", ask: "Tell us about a request that meant something else than it first seemed.", explanation: "Who reads the report and what is decided with it show what it must contain. The other two are about taste or about your own work." },
    [
      ["Who reads these reports?", "asked who reads the reports", "The offer can be shaped for the person who will really use it."],
      ["What do you decide with them?", "asked which decisions depend on the reports", "It becomes clear which figures matter and which only fill a page."],
    ],
    [
      ["Which colour should the charts have?", "asked about the colour of the charts", "Looks can be changed at any time and tell nothing about the need."],
      ["Do you know that our reports have won a prize?", "spoke of a prize instead of asking", "The customer would learn about the seller and not the other way round."],
    ]
  ),
  concept(
    { skill: PIPELINE, topic: 0, prompt: "Last quarter 80 first calls led to 20 offers, and the offers to 5 orders. You need 8 orders this quarter. How many first calls do you plan, if nothing else changes?", when: "asked how many first calls are needed for a target", ask: "How do you work out how much activity a target needs?", explanation: "One order took 16 first calls. Eight orders take 8 times 16, which is 128." },
    [["128 calls", "worked back from the orders to the calls", "The week can be planned, and a shortfall shows up early."]],
    [
      ["83 calls", "added the missing orders to the old number of calls", "The quarter would end with barely more orders than the last one."],
      ["32 calls", "counted from the offers and left out the calls before them", "The pipeline would be empty by the middle of the quarter."],
      ["160 calls", "doubled the calls without working it out", "Many hours would go into calls that could have gone to customers."],
    ]
  ),
  concept(
    { skill: NEGOTIATION, topic: 0, prompt: "A licence costs 2,000 rupees a month for each user. A customer takes 50 users and gets 10 percent off. What does the customer pay in a month?", when: "asked for the monthly price of an order with a discount", ask: "How do you check an offer before it leaves your desk?", explanation: "50 times 2,000 is 100,000. Ten percent of that is 10,000, which leaves 90,000." },
    [["90,000 rupees", "worked out the full price and took the discount off", "The offer and the invoice will show the same amount."]],
    [
      ["99,990 rupees", "took the percentage for an amount in rupees", "The customer would ask where the promised discount had gone."],
      ["110,000 rupees", "added the discount instead of taking it off", "A customer who was promised less would be asked for more."],
      ["80,000 rupees", "gave twice the discount that was agreed", "The mistake would cost the company money in every month of the contract."],
    ]
  ),
  concept(
    { skill: NEGOTIATION, topic: 0, prompt: "The product costs the company 700 rupees and sells for 1,000. You give a 20 percent discount. What happens to the profit on each piece?", when: "asked what a discount does to the profit on each piece", ask: "How do you explain to a colleague what a small discount really costs?", explanation: "The price falls by 200 to 800, and the cost stays 700. The profit falls from 300 to 100, which is two thirds." },
    [["It falls from 300 to 100 rupees", "saw that the discount comes out of the profit alone", "Discounts are given for a return and not out of habit."]],
    [
      ["It falls by 20 percent, to 240 rupees", "took the percentage from the profit and not from the price", "Discounts would look far cheaper than they are."],
      ["It stays the same, since more customers will buy", "expected more orders to make up for it", "Three times as many orders would be needed only to stand still."],
      ["It falls to nothing", "believed that the whole profit was gone", "A sensible offer would be turned down for a wrong reason."],
    ]
  ),
  concept(
    {
      skill: PIPELINE, topic: 3, prompt: "It is the last week of the quarter. Which deal do you name as certain in the forecast?",
      code: { language: "plaintext", text: `Customer    Stage         Last contact    Next step
Lakshmi     Offer sent    yesterday       Signature on Thursday, contract checked by their lawyer
Nandi       Offer sent    5 weeks ago     none
Coral       First call    today           Demonstration next month
Banyan      Offer sent    last week       "Will get back to you"` },
      when: "asked which open deal can be promised for the quarter",
      ask: "What has to be true before you call a deal certain?",
      explanation: "Lakshmi has a date, a person and a checked contract. The others have hope, silence or a first conversation.",
    },
    [["Lakshmi, because the next step has a date and the contract is checked", "chose the deal with a dated next step and a checked contract", "The company can plan on the figure it was given."]],
    [
      ["Nandi, because the offer has been with them for the longest time of all", "chose the offer that had been out the longest", "Weeks of silence usually mean that nobody is working on it."],
      ["Coral, because you spoke to them today", "chose the customer spoken to most recently", "A pleasant first call is a long way from an order."],
      ["Banyan, because they said they would get back", "relied on a promise to get back", "A polite sentence would stand in the forecast as if it were money."],
    ]
  ),
  concept(
    { skill: PIPELINE, topic: 3, prompt: "Why write down after each call what was said and what comes next?", when: "asked why calls should be recorded each time", ask: "How do you keep track of what you have promised to whom?", explanation: "The next conversation starts where the last one ended, also when a colleague has to lead it." },
    [["So that you or a colleague can go on from there", "wanted the next conversation to begin where the last one ended", "A customer never has to tell the same story twice."]],
    [
      ["So that your manager can count how many calls you have made in the week", "saw the notes as a proof of effort", "The records would be full of calls and empty of content."],
      ["So that you have proof if the customer complains", "wrote notes as a defence against complaints", "The useful part, what the customer needs, would be left out."],
      ["There is no need if you have a good memory", "trusted memory in place of notes", "During a holiday nobody could tell what had been agreed."],
    ]
  ),
  concept(
    { skill: DISCOVERY, topic: 1, prompt: "Your contact likes the product. What do you need to know before you write the offer?", when: "asked what to find out before writing an offer", ask: "How do you find out who really decides at a customer?", explanation: "Who decides and by when they need it determine what the offer says and when it has to arrive." },
    [
      ["Who else decides about the purchase", "asked who else has a say in the purchase", "Nobody turns up in the last week with a veto."],
      ["By when the customer needs it to work", "asked by when it has to be in use", "The offer can name a date that delivery can meet."],
    ],
    [
      ["Which football team your contact supports", "asked about the contact's favourite team", "Small talk is pleasant and decides nothing about an order."],
      ["How many people work in your own company", "looked up the size of the own company", "The customer asked for a solution and not for a portrait."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 2, prompt: "Which message do you send after a good first call?", when: "asked for a message to follow up on a first call", ask: "Show us a follow-up message you were happy with.", explanation: "It repeats the customer's problem, names the next step and gives a date. The customer only has to say yes." },
    [["\"You lose two days a month on stock counts. On Tuesday at 11 I will show you how to do it in an hour. Does that suit you?\"", "repeated the customer's problem and proposed a dated next step", "One word from the customer is enough to go on."]],
    [
      ["\"Thank you for your valuable time. Please find attached our company profile, our brochure and our price list for your kind perusal.\"", "sent the company's brochures with polite words", "The customer would have to find the useful page without help."],
      ["\"Any news?\"", "asked for news in two words", "The customer would have to remember who is writing and why."],
      ["\"I look forward to a long partnership between our companies.\"", "spoke of a long partnership", "Kind words without a next step leave the matter where it was."],
    ]
  ),
  concept(
    { skill: NEGOTIATION, topic: 2, prompt: "A customer says, \"Your competitor is cheaper.\" What is the best first reply?", when: "told by a customer that a competitor is cheaper", ask: "How do you answer when a customer says that you are too expensive?", explanation: "Until you know what is being compared, any answer is a guess. Often the cheaper offer leaves something out." },
    [["\"What does their offer include?\"", "asked what the cheaper offer contains", "Both offers can be laid side by side before anybody talks about money."]],
    [
      ["\"Then we will match their price.\"", "gave in on the price at once", "The customer would learn that the first price was never meant seriously."],
      ["\"Their product is known to be bad.\"", "spoke badly of the competitor", "It would sound like fear and cost the customer's trust."],
      ["\"Our price is fixed and there is nothing I can do about it.\"", "closed the subject with a fixed price", "A misunderstanding about the scope would end the talks."],
    ]
  ),
  concept(
    { skill: "Honest selling", topic: 2, prompt: "A customer asks whether the product works without internet. It does not. What do you say?", when: "asked by a customer about something the product cannot do", ask: "Tell us about a time when you told a customer that something was not possible.", explanation: "The customer will find out on the first day. Saying it now, and asking why it matters, may even lead to a way that works." },
    [["\"No, it needs a connection. When would you have to work without one?\"", "said no plainly and asked when it matters", "The customer can decide on facts, and a way around may be found."]],
    [
      ["\"That has not been a problem for anybody so far.\"", "avoided the question with a soothing sentence", "The customer would take it as a yes and be angry later."],
      ["\"Yes, it does.\"", "confirmed something that is not true", "The order would come back with a complaint and a lawyer."],
      ["\"That is a technical matter, and somebody from our technical team will get back to you on it in due course.\"", "passed a simple question on to somebody else", "The customer waits for days for a word that was known already."],
    ]
  ),
  concept(
    {
      skill: PIPELINE, topic: 0, prompt: "You have two free hours today. Which customer do you call first?",
      code: { language: "plaintext", text: `Customer    Value       What is open
Tulsi       900,000     Decides tomorrow, has asked a question about delivery
Mohan     1,200,000     Budget planned for next year
Kaveri      150,000     Wants to hear about new products from time to time` },
      when: "asked which customer to call first with little time",
      ask: "How do you decide what to do first when several customers wait?",
      explanation: "Tulsi decides tomorrow and is waiting for an answer from you. Mohan's budget comes next year, and Kaveri has no open question.",
    },
    [["Tulsi, because an open question stands before a decision tomorrow", "chose the customer whose open question stands before a decision", "The answer arrives while it can still change something."]],
    [
      ["Mohan, because the value is highest", "chose the customer with the largest amount", "Money that is planned for next year does not need a call today."],
      ["Kaveri, because the call is easy and quick", "began with the easiest call", "The free hours would be gone before the urgent call was made."],
      ["All three at once, with one and the same friendly message to each of them", "sent one message to everybody", "The customer with a real question would get a circular."],
    ]
  ),
  concept(
    { skill: "Handing over", topic: 3, prompt: "The contract is signed. What do the colleagues who deliver need from you?", when: "asked what to pass on after a contract is signed", ask: "What do you hand over after a sale so that the customer is not disappointed?", explanation: "They have to keep what was promised, and they need the person to speak to. How the sale was won does not help them." },
    [
      ["What was promised, with the dates", "passed on every promise with its date", "Nobody hears from the customer about a promise they never knew of."],
      ["Who the contact is and what matters to that person", "passed on the contact and what matters to that person", "The first talk after the sale builds on the ones before it."],
    ],
    [
      ["How many calls the sale has taken", "passed on how many calls it had taken", "The effort behind a sale helps nobody to deliver it."],
      ["The list of competitors who lost", "passed on which competitors had lost", "The race is over, and the customer now wants a working product."],
    ]
  ),
  concept(
    { skill: PIPELINE, topic: 1, prompt: "A customer has not answered three messages in four weeks. What do you do?", when: "asked what to do about a customer who no longer answers", ask: "When do you stop following up, and how do you do it?", explanation: "A clear last message makes it easy to say no, and a no is worth more than silence. The deal should not stay in the forecast." },
    [["Ask once more whether to close the matter, and take it out of the forecast", "sent a last clear question and took the deal out of the forecast", "Many customers answer at that point, and the forecast stays honest."]],
    [
      ["Write every day until there is an answer", "wrote again every day", "The address would soon be blocked, and the name remembered for it."],
      ["Leave it in the forecast, since nobody has said no", "kept the deal because nobody had refused", "The quarter would be planned on an order that nobody is working on."],
      ["Call the head of the company and complain about the silence of the contact person", "complained about the contact to the head of the company", "The one friend inside the company would be lost."],
    ]
  ),
  concept(
    { skill: "Data privacy", topic: 2, prompt: "A friend at another company offers you a list with 5,000 private phone numbers. What do you do?", when: "offered a list of private phone numbers", ask: "Where do your contacts come from, and how do you know that you may use them?", explanation: "These people never agreed to be called by you. Using the list breaks the law and the trust the company needs." },
    [["Decline it and use contacts who agreed to hear from us", "declined the list and kept to people who had agreed", "The calls reach people who want them, and the company stays within the law."]],
    [
      ["Take it but call only during office hours", "accepted the list and limited the hours", "A polite hour does not turn a stolen number into a permitted one."],
      ["Take it, since others would do the same", "accepted the list because others would", "The complaints would arrive with the company's name on them."],
      ["Pass it on to the marketing team, who know better what can be done with such lists", "passed the list on to marketing", "The same numbers would be misused by somebody else in the house."],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-sales-hospital",
    "The hospital group",
    "A hospital group in Kochi wants to replace its appointment system. Your contact, the head of administration, is enthusiastic. The offer is for 1,800,000 rupees a year. In the third call she mentions that the head of IT \"will also have a look\". You have never spoken to him. She wants to start on 1 April, ten weeks from now, and your delivery team usually needs eight.",
    [
      {
        skill: DISCOVERY, topic: 1, prompt: "What do you do about the head of IT?",
        when: "with an unknown person who can still stop the purchase",
        ask: "Tell us about a decision maker who turned up late. What did you do?",
        explanation: "Whoever checks the system can also stop it. A talk now shows the concerns while there is time to answer them.",
        options: [
          ["strongest", "Ask her to bring him into a call this week, and ask what he has to check", "asked for an early call with the head of IT and for the points to be checked", "Concerns come up while there is still time to answer them."],
          ["acceptable", "Send her the technical documents so that she can pass them on to him", "sent the technical documents through the contact", "The facts reach the right desk, although no question comes back."],
          ["weak", "Wait until he gets in touch, since she is the one who decides", "waited for the head of IT to get in touch", "The first sign of a problem would come in the last week."],
          ["harmful", "Ask her to keep him out of it so that things do not take longer", "tried to keep the head of IT out of the decision", "A person who was passed over would look for reasons to refuse."],
        ],
      },
      {
        skill: NEGOTIATION, topic: 0, prompt: "The head of IT asks for a test with real patient data before the contract. What do you answer?",
        when: "with a request to test on real patient data before a contract",
        ask: "How do you react to a request that you cannot fulfil as it was asked?",
        explanation: "The wish to test is fair, and patient data without a contract is not allowed. Invented data shows the same thing.",
        options: [
          ["strongest", "Offer the test next week with invented patients, and explain why real ones need a contract", "offered a quick test with invented data and gave the reason", "The system can be judged and no patient's file is put at risk."],
          ["acceptable", "Say that tests are possible only after the signature, and offer a visit to another hospital", "declined the test and offered a visit to another hospital", "The rule is kept and something is shown, though not on their own cases."],
          ["weak", "Say that nobody else has asked for a test so far", "pointed out that no other customer had asked", "A fair concern would be treated as if it were a nuisance."],
          ["harmful", "Agree, as long as it stays between the two of you", "agreed to use real patient data in secret", "Files of sick people would leave the hospital without any permission."],
        ],
      },
      {
        skill: "Honest selling", topic: 2, prompt: "Two weeks have passed. She asks you to promise 1 April in writing. What do you do?",
        when: "with a start date that has become just barely possible",
        ask: "How do you handle a date that you do not control yourself?",
        explanation: "Eight weeks are left and eight are needed, so there is no room at all. Only the people who deliver can say whether it holds.",
        options: [
          ["strongest", "Ask the delivery team today what they need for that date, and promise only what they confirm", "asked the delivery team first and promised only what it confirmed", "The date in the contract is one that the company can keep."],
          ["acceptable", "Write 1 April as a target, and name 15 April as the date that is certain", "wrote a hoped-for date and a certain one", "The customer can plan safely, although nobody has checked the second date either."],
          ["weak", "Write that you will do your best to be ready by then", "promised to do the best without a date", "The hospital could not plan its staff around such a sentence."],
          ["harmful", "Promise it in writing, since the contract is what counts now and the rest can be sorted out later", "promised the date to get the signature", "Patients would stand before a system that does not work yet."],
        ],
      },
      {
        skill: PIPELINE, topic: 3, prompt: "The quarter ends before the hospital's board meets. How do you enter the deal in the forecast?",
        when: "with a likely order whose decision falls into the next quarter",
        ask: "Describe a deal that you moved out of a forecast. How did your manager take it?",
        explanation: "The board decides after the quarter ends, so the order cannot come before that. An early word lets others fill the gap.",
        options: [
          ["strongest", "In the next quarter, with the date of the board meeting, and tell your manager today", "moved the deal to the next quarter and told the manager at once", "The gap is known while there is still time to fill it."],
          ["acceptable", "In the next quarter, with a note", "moved the deal to the next quarter with a note", "The entry is right, while the manager may only find it at the end."],
          ["weak", "In this quarter, marked as likely", "left it in the current quarter as likely", "An order that cannot come would still be counted on."],
          ["harmful", "In this quarter as certain, because everybody at the hospital wants it", "reported it as certain for the current quarter", "The company would spend money that is not there."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-discount",
    "Forty percent or nothing",
    "It is the 28th of the month. A chain of 30 pharmacies wants your ordering software for 600,000 rupees a year. The buyer says, \"40 percent off, or we sign with the others tomorrow.\" You may give up to 10 percent yourself, and your manager up to 20. You are 500,000 rupees short of your target.",
    [
      {
        skill: NEGOTIATION, topic: 0, prompt: "What do you say on the phone?",
        when: "with a buyer demanding a discount far above every limit",
        ask: "Tell us about a hard price negotiation. What did you ask for in return?",
        explanation: "A demand like this often hides a budget or a comparison. Asking for it, and tying any discount to something in return, keeps the price worth something.",
        options: [
          ["strongest", "Ask what budget is behind the 40 percent, and offer 10 percent for a two-year contract", "asked for the reason and tied a permitted discount to a longer contract", "Both sides get something, and the price keeps its meaning."],
          ["acceptable", "Say that 40 percent is not possible, and offer the 10 percent you may give", "refused the demand and offered the permitted discount", "The limit is kept, but the reason behind the demand stays unknown."],
          ["weak", "Say that you will think about it and call back next week", "put the answer off until the next week", "The buyer named a day, and silence would decide the matter."],
          ["harmful", "Agree to the 40 percent, because the month is almost over, and sort it out with your manager afterwards", "agreed to a discount beyond every limit", "The company would have to break its word or lose money each month."],
        ],
      },
      {
        skill: NEGOTIATION, topic: 2, prompt: "It turns out that the budget is 500,000 rupees. What do you propose?",
        when: "with a real budget somewhat below the price",
        ask: "How do you make an offer fit a budget without giving the product away?",
        explanation: "500,000 is about 17 percent less. Taking something out keeps the price fair, and more shops can be added when there is money.",
        options: [
          ["strongest", "Start with 25 of the 30 pharmacies for 500,000, and add the others next year", "offered a smaller start that fits the budget at the full price", "The customer can begin now and grow, and the price stays what it was."],
          ["acceptable", "Ask your manager for 17 percent off, in return for a two-year contract", "asked the manager for a larger discount against a longer contract", "It is within the rules, although every renewal will begin from the lower price."],
          ["weak", "Offer to talk again when next year's budget has been agreed", "put the matter off until the next budget", "The pharmacies would go to somebody who has an answer today."],
          ["harmful", "Take 500,000 for all 30, and write 600,000 in the contract with a credit note that nobody mentions", "hid the lower price behind a secret credit note", "The books would show money that never arrives."],
        ],
      },
      {
        skill: PIPELINE, topic: 3, prompt: "The chain takes 25 pharmacies, but signs on the 3rd of next month. You miss this month's target. What do you tell your manager?",
        when: "with an order that arrives a few days too late for the target",
        ask: "How did you report a target that you missed?",
        explanation: "The order is real and it is late. Saying both, together with what is planned to make up for it, is all that a manager needs.",
        options: [
          ["strongest", "The target is missed, the order comes on the 3rd, and here is what else is open for next month", "reported the miss, the later date and what comes next", "The manager can plan and need not ask twice."],
          ["acceptable", "The target is missed because the customer needs a few more days", "reported the miss with its reason", "It is honest, but it leaves open what happens now."],
          ["weak", "Nothing until you are asked", "waited to be asked about the target", "The surprise would come in a meeting with everybody present."],
          ["harmful", "Ask the customer to put the 30th of this month on the contract", "asked the customer to write an earlier date", "A false date turns a missed target into a forged document."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-wrong-product",
    "It does not fit",
    "A small bakery with one shop asks for your largest package at 25,000 rupees a month. The owner has read about it and is ready to sign. After ten minutes you know that the smallest package at 4,000 rupees does everything the bakery needs.",
    [
      {
        skill: "Honest selling", topic: 2, prompt: "What do you do?",
        when: "with a small customer about to buy far more than it needs",
        ask: "Have you ever sold somebody less than they asked for? What came of it?",
        explanation: "The owner would find out within months. A customer who was advised well stays, grows and tells others.",
        options: [
          ["strongest", "Recommend the smallest package, and explain when the larger one would start to pay off", "recommended the small package and said when a larger one would pay off", "The bakery saves money now and knows whom to trust later."],
          ["acceptable", "Show both packages with prices and let the owner choose", "showed both packages and left the choice to the owner", "The facts are on the table, though the advice was held back."],
          ["weak", "Sell the middle one for 12,000 rupees, as a compromise", "sold a middle package as a compromise", "The bakery would still pay for things it never opens."],
          ["harmful", "Sell the largest package, since the owner has asked for it by name and can easily afford it", "sold the largest package because it was asked for", "The first invoice after a quiet month would end the contract."],
        ],
      },
      {
        skill: DISCOVERY, topic: 1, prompt: "The owner asks, \"What would I miss with the small one?\" What do you do?",
        when: "with a customer asking what the small package leaves out",
        ask: "How do you compare two products for somebody who knows neither?",
        explanation: "The answer depends on the owner's plans. Going through the few differences with the bakery in mind makes the choice easy.",
        options: [
          ["strongest", "Name the three differences, and ask for each whether the bakery would use it", "named the differences and asked whether each would be used", "The owner sees the choice through the bakery's own day."],
          ["acceptable", "Send the full table that compares all packages", "sent the complete comparison table", "Everything is in it, but the owner has to find the lines that matter."],
          ["weak", "Say that it would not miss anything important", "said that nothing important was missing", "The owner would have to take it on trust and might wonder later."],
          ["harmful", "Say that the small one is not really made for serious businesses", "made the small package sound unfit for a serious business", "Pride would sell what the need does not support."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-two-calls",
    "Two of you at one customer",
    "You have been in touch with a school network for six weeks. Today your contact says that a colleague of yours, Farhan, offered her the same product yesterday for 8 percent less. Farhan did not know about your talks, because you had not entered them in the system.",
    [
      {
        skill: OWNERSHIP, topic: 3, prompt: "What do you tell the customer?",
        when: "with two different prices from one company at the same customer",
        ask: "Tell us about a mistake that a customer noticed before you did.",
        explanation: "The mistake is yours and the company's, not the customer's. One name and one price, soon, is what she needs.",
        options: [
          ["strongest", "Apologise for the confusion, and promise one offer from one person by tomorrow", "apologised and promised a single offer by the next day", "The customer deals with one company again and knows when to expect the answer."],
          ["acceptable", "Say that you will clear it up with your colleague and be in touch", "promised to clear it up and to be in touch", "It is the right step, although the customer does not know when."],
          ["weak", "Say that your colleague made a mistake", "blamed the colleague in front of the customer", "The cause was a missing entry, and the customer would see a quarrel."],
          ["harmful", "Offer 10 percent less than Farhan's price so that the order comes to you", "undercut the own colleague to win the order", "The company would compete with itself and lose money twice."],
        ],
      },
      {
        skill: PIPELINE, topic: 1, prompt: "What do you change so that it does not happen again?",
        when: "with the cause found in talks that were never entered",
        ask: "What have you changed in your own way of working after a mistake?",
        explanation: "Farhan had looked and found nothing. An entry on the day of the first call is what would have prevented it.",
        options: [
          ["strongest", "Enter every customer on the day of the first call, beginning with those still missing", "decided to enter each customer on the first day and filled in the missing ones", "Colleagues can see who is already talking to whom."],
          ["acceptable", "Tell the team each Monday whom you are talking to", "told the team each week about open talks", "It helps those who are present and remember it."],
          ["weak", "Ask Farhan to check with you before he calls anybody", "asked the colleague to check before each call", "The gap would be closed for one person and stay open for all others."],
          ["harmful", "Mark all schools in the state as yours", "claimed a whole group of customers", "Colleagues would lose customers whom nobody is looking after."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-gift",
    "Something for the holidays",
    "Shortly before Diwali the buyer of a large customer says on the phone, \"My son needs a new laptop. If you could help with that, the renewal will not be a problem.\" The renewal is worth 2,400,000 rupees and is due in three weeks.",
    [
      {
        skill: "Integrity", topic: 2, prompt: "What do you do?",
        when: "with a buyer hinting at a private gift before a renewal",
        ask: "What would you do if a customer asked you for a personal favour?",
        explanation: "It is a bribe, however kindly it is put. Declining and reporting it on the same day protects you, the company and the renewal itself.",
        options: [
          ["strongest", "Decline politely, talk only about the renewal, and tell your manager the same day", "declined, stayed with the renewal and informed the manager the same day", "The company can act, and nobody has to face it alone."],
          ["acceptable", "Decline politely and carry on with the renewal", "declined and went on with the renewal", "The answer is right, though nobody else knows what was asked."],
          ["weak", "Pretend that you did not understand and change the subject", "acted as if the hint had not been understood", "The question would come back closer to the deadline."],
          ["harmful", "Send a laptop and book it under customer events", "bought the gift and hid it in the accounts", "One order would be saved, and the company would be open to blackmail."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-price-error",
    "One zero too few",
    "Yesterday you sent an offer to a hotel. This morning you notice that it says 48,000 rupees a year in place of 480,000. The customer has already replied, \"Great, we accept!\"",
    [
      {
        skill: OWNERSHIP, topic: 3, prompt: "What do you do first?",
        when: "with an accepted offer that holds a serious price error",
        ask: "Tell us about an error in something you had sent out. How did you put it right?",
        explanation: "Every hour makes it harder to correct. A call explains it better than a letter, and the manager has to know about an accepted offer.",
        options: [
          ["strongest", "Tell your manager, then call the hotel this morning, explain the error and send the right offer", "informed the manager and called the customer the same morning", "The customer hears it from a person, before anything has been planned on it."],
          ["acceptable", "Write to the hotel at once with an apology and the right offer", "wrote at once with an apology and a new offer", "It is quick and honest, though such news is easier to take by phone."],
          ["weak", "Wait for the signed copy and see whether the hotel notices it by itself", "waited to see whether the customer would notice", "Each day of waiting would make the error look like intent."],
          ["harmful", "Send the right invoice later, without a word", "planned to send a higher invoice without a word", "The hotel would feel cheated, and rightly so."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-silent-renewal",
    "Nobody logs in any more",
    "A customer's contract is renewed in 60 days, for 300,000 rupees. You see that only 4 of its 40 users have opened the software in the last month. Your contact has not complained.",
    [
      {
        skill: DISCOVERY, topic: 1, prompt: "What do you do?",
        when: "with a customer that hardly uses what it is about to renew",
        ask: "How do you notice that a customer is about to leave, and what do you do then?",
        explanation: "Software that nobody opens is not renewed for long. Sixty days are enough to find the reason and help.",
        options: [
          ["strongest", "Call the contact this week, tell what you see, and ask what keeps people from using it", "called soon, spoke openly about the low use and asked for the reason", "There are weeks left to remove what stands in the way."],
          ["acceptable", "Offer a free training for all 40 users", "offered training for all users", "It may help, if missing knowledge is what keeps them away."],
          ["weak", "Say nothing, since the customer has not complained", "kept quiet because nobody had complained", "The cancellation would arrive as a surprise that was plain to see."],
          ["harmful", "Send the renewal early, before anybody looks at the numbers", "sent the renewal early to avoid questions", "A customer who notices it later will not trust the next offer."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-sales-feature",
    "Only this one function",
    "A logistics company will sign if your product can also print labels for its old printers. It cannot. A colleague says, \"Just say yes. The developers will build it somehow.\" The customer wants an answer today.",
    [
      {
        skill: "Working with other teams", topic: 2, prompt: "What do you answer the customer?",
        when: "with an order that hangs on a function which does not exist",
        ask: "How do you deal with a wish that another team would have to fulfil?",
        explanation: "The truth today and a checked answer soon is all that can be promised. What the developers can do, only they can say.",
        options: [
          ["strongest", "It cannot do that today. You will ask the developers and give a firm answer by Friday.", "said that it is missing and promised a checked answer by a set day", "The customer can wait or decide, and nobody is bound by a guess."],
          ["acceptable", "It cannot do that, and there are printing programs that could fill the gap", "said that it is missing and pointed to other programs", "The customer has a way forward, though the developers were never asked."],
          ["weak", "You are not sure and will have a look", "gave an uncertain answer to a clear question", "It would sound like a yes to somebody who hopes for one."],
          ["harmful", "Yes, that will be possible", "promised a function that nobody had agreed to build", "The developers would learn of it from an angry customer."],
        ],
      },
    ]
  ),
]);
