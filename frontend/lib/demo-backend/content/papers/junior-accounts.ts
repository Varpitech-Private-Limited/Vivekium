// Junior and entry level accounts: supplier invoices, the bank, GST and the
// month end. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const PAYABLE = "Accounts payable";
const RECON = "Reconciliation";
const GST = "GST";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_ACCOUNTS = buildPaper("junior-accounts", "Accounts, Junior", [
  "Invoices, bank lines and tax entries pass through this person's hands every day, and each one has to be right the first time.",
  "Suppliers, the bank and the tax portal all keep their own version of events, so the job is largely finding out why two versions differ.",
  "The money leaves the company on this person's word, which makes calm checks under pressure worth more than quick keystrokes.",
  "Controllers sign off figures they have not seen being made, so open points must be named early and in plain words.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: PAYABLE, topic: 0, prompt: "Before a supplier's invoice for goods is paid, which three documents should agree?", when: "asked which papers must agree before a supplier is paid", ask: "Tell us about an invoice you stopped before payment. What did not match?", explanation: "The order shows what was agreed, the receipt shows what arrived and the invoice shows what is charged. Paying needs all three to agree." },
    [["The purchase order, the goods receipt and the invoice", "matched the order, the goods receipt and the invoice", "Money leaves only for goods that were ordered and have arrived."]],
    [
      ["The invoice, the bank statement and the supplier's price list for the current year", "relied on the invoice, the bank statement and a price list", "Nothing in that set shows whether the goods were ever delivered."],
      ["The invoice, the payment voucher and the cheque", "named the voucher and the cheque beside the invoice", "Those papers come from the payment itself and cannot justify it."],
      ["The quotation, the invoice and the delivery person's name", "used the quotation and the name of the delivery person", "A delivery nobody had ordered could be paid without a question."],
    ]
  ),
  concept(
    { skill: PAYABLE, topic: 0, prompt: "You buy packing material for 1,00,000 rupees plus 18,000 rupees GST, on credit. The GST can be claimed. Which entry is right?", when: "asked to record a purchase on credit whose tax can be claimed", ask: "Explain how you record a purchase with tax, using one you have entered yourself.", explanation: "The tax is recoverable, so it is an asset and not part of the cost. The supplier is owed the whole 1,18,000." },
    [["Debit purchases 1,00,000 and input GST 18,000; credit the supplier 1,18,000", "kept the claimable tax apart from the cost and owed the supplier the full sum", "Costs stay true and the tax can be claimed back without a search."]],
    [
      ["Debit purchases 1,18,000; credit the supplier 1,18,000", "added the tax to the cost of the material", "Material would look dearer than it is, and the claim could be forgotten."],
      ["Debit purchases 1,00,000; credit the supplier 82,000 and output GST 18,000", "booked the tax as if it came from a sale", "The tax return would show tax owed where tax is due back."],
      ["Debit the supplier 1,18,000; credit purchases 1,00,000 and input GST 18,000", "entered both sides the wrong way round", "The books would say that the supplier owes the company money."],
    ]
  ),
  concept(
    { skill: RECON, topic: 0, prompt: "The bank statement shows 30,000 rupees more than your cash book. Which of these could explain it?", when: "asked why the bank might show more money than the cash book", ask: "Which difference between bank and books took you longest to explain, and what was it?", explanation: "Your book already took the cheque off and the bank has not. Until it is presented, the bank shows more." },
    [["A cheque for 30,000 sent to a supplier who has not yet banked it", "pointed to a cheque that the supplier has not banked yet", "Reading the direction of a gap correctly cuts the search to a few lines."]],
    [
      ["A deposit of 30,000 that you recorded today and the bank will show tomorrow", "pointed to a deposit that the bank has still to show", "A deposit on its way makes the bank show less, so the gap would stay open."],
      ["Bank charges of 30,000 that you have not recorded yet", "pointed to bank charges missing from the books", "Charges lower the bank's figure, and here the bank shows more."],
      ["A customer's cheque for 30,000 that bounced yesterday", "pointed to a customer's bounced cheque", "A bounced cheque takes money off the statement and cannot explain extra money."],
    ]
  ),
  concept(
    { skill: RECON, topic: 1, prompt: "While reconciling the bank, which items need a new entry in your own books?", when: "asked which differences with the bank call for an entry in the books", ask: "How do you decide whether a difference needs an entry or only some time?", explanation: "The bank already knows about charges and interest and your books do not. Cheques and deposits on their way are in your books and only need time." },
    [
      ["Bank charges shown only on the statement", "recorded the charges that only the statement showed", "The month carries its real banking cost and the balance agrees."],
      ["Interest the bank has added to the account", "recorded the interest that the bank had added", "Income the company has truly earned does not go missing."],
    ],
    [
      ["A supplier's cheque that has not been presented", "made an entry for a cheque that was still on its way", "The same payment would be in the books twice."],
      ["Cash deposited this evening that the bank will show tomorrow", "made an entry for cash that the bank will show next morning", "The deposit would be counted double until somebody found it."],
    ]
  ),
  concept(
    { skill: GST, topic: 0, prompt: "Your Bengaluru warehouse buys shelves from a supplier in Chennai, who delivers them to Bengaluru. Which tax should the invoice show?", when: "asked which tax belongs on a purchase from a supplier in another state", ask: "How do you check that a supplier has charged the right kind of tax?", explanation: "The goods move from one state to another, so integrated tax applies. Central and state tax together are for a sale within one state." },
    [["IGST", "named the integrated tax for goods that cross a state border", "A wrong invoice is sent back at once and not found at the time of the return."]],
    [
      ["CGST and SGST", "named the pair of taxes for a sale within one state", "The credit would sit under the wrong heading and be questioned later."],
      ["SGST for Tamil Nadu only", "named only the state tax of the supplier", "An invoice that no rule allows would be accepted and paid."],
      ["No GST, because the goods left the supplier's state", "took a sale across the border to be free of tax", "A real tax charge would be disputed with a supplier who is right."],
    ]
  ),
  concept(
    { skill: GST, topic: 1, prompt: "A supplier's invoice with 18,000 rupees GST is in your books. It does not appear in the credit statement on the GST portal. What do you do for this month's return?", when: "asked how to treat tax credit that the portal does not show yet", ask: "Describe a case where you had to wait for a supplier before you could claim something.", explanation: "Credit is available when the supplier has reported the invoice. Holding it costs a month; claiming it early can cost interest and a notice." },
    [["Hold the credit, ask the supplier to report the invoice, and claim it once it appears", "held the credit back and asked the supplier to report the invoice", "The return stands up to a check and the money is only delayed."]],
    [
      ["Claim it now, since the invoice is genuine and the goods have already reached the warehouse", "claimed at once because the goods had really come", "Interest and a notice could follow for a credit the portal does not support."],
      ["Write the 18,000 off as a cost this month", "wrote the amount off as a cost", "Money that a single request could bring back would be given up."],
      ["Take 18,000 off the amount you owe the supplier without telling them", "took the amount off the supplier's bill in silence", "A supplier who was only late with a form would become an opponent."],
    ]
  ),
  concept(
    { skill: PAYABLE, topic: 1, prompt: "Terms are 30 days from the receipt of goods. The invoice is dated 4 March and the goods arrived on 10 March. When is payment due?", when: "asked to work out a due date that runs from the receipt of goods", ask: "How do you keep track of due dates when suppliers have different terms?", explanation: "The count starts at the receipt, 10 March. Thirty days later is 9 April." },
    [["9 April", "counted from the day on which the goods arrived", "The supplier is paid on time and the company keeps its cash until then."]],
    [
      ["3 April", "counted from the date printed on the invoice", "Payment would leave the company days earlier than agreed."],
      ["10 March", "took the arrival of the goods as the due date", "The whole credit period agreed with the supplier would be given away."],
      ["30 April", "assumed the end of the following month", "The payment would be late, and a reminder would be on its way."],
    ]
  ),
  concept(
    { skill: RECON, topic: 0, prompt: "A supplier's statement says you owe 2,40,000 rupees. Your ledger says 1,95,000. What is the best first step?", when: "asked how to begin when a supplier's statement and the ledger disagree", ask: "Tell us about a supplier balance you had to sort out. Where did you begin?", explanation: "The two lists hold the same invoices. Ticking them off one by one shows which are on one side only, and that names the reason." },
    [["Tick the two lists against each other, invoice by invoice", "ticked the two lists against each other line by line", "The few invoices behind the gap stand out, and the talk with the supplier is short."]],
    [
      ["Pay 1,95,000, since your own ledger is the one that counts", "paid what the ledger showed without looking further", "An invoice missing from the ledger would stay unpaid and unnoticed."],
      ["Add an entry for 45,000 so that both figures agree, and look into it at the year end", "added an entry that made the figures equal", "The gap would vanish from sight and come back at the audit."],
      ["Ask the supplier to correct the statement", "asked the supplier to correct its statement first", "It would be awkward if the missing invoice then turned up on our own desk."],
    ]
  ),
  concept(
    { skill: PAYABLE, topic: 2, prompt: "Which of these suggest that an invoice may be a duplicate?", when: "asked which signs point to an invoice that was sent before", ask: "What makes you look twice at an invoice?", explanation: "A number changed slightly on the same amount and a second bill for an order already paid in full are the usual signs. Two orders in one month are ordinary." },
    [
      ["Same supplier, date and amount, with the number `1045` and then `1045-A`", "noticed an invoice number that differed only by an added letter", "That small change is how a double bill slips past the system's own check."],
      ["A second bill for an order that was received and paid in full", "noticed a new bill for an order already paid in full", "Comparing bills with their orders stops money from leaving a second time."],
    ],
    [
      ["The supplier sent two invoices this month for two different orders", "suspected two invoices for two separate orders", "An honest supplier would wait while ordinary business was investigated."],
      ["The invoice came by email instead of on paper, as last year's did", "suspected an invoice because it had come by email", "Most suppliers write by email now, so the real signs would be buried."],
    ]
  ),
  concept(
    { skill: "Month end", topic: 1, prompt: "March's electricity bill arrives in mid April and is usually about 80,000 rupees. The March books close on 3 April. What belongs in March?", when: "asked where a cost belongs when its bill comes after the close", ask: "How do you handle a cost when the bill has not arrived and the month is closing?", explanation: "The electricity was used in March, so its cost belongs there. An estimate is recorded and corrected when the bill comes." },
    [["An estimated expense of about 80,000, corrected when the bill arrives", "booked an estimate in the month that used the power", "The month shows its real cost and the later correction is small."]],
    [
      ["Nothing, because no bill has been received", "left the cost out because no bill was there", "One month would look too good and the next too bad."],
      ["The whole bill, once it comes, by reopening the March books in April", "planned to reopen the closed month for the bill", "Reports that were already sent out would change over an ordinary bill."],
      ["Half in March and half in April", "split the cost between two months", "Neither month would show what the power for it had cost."],
    ]
  ),
  concept(
    { skill: "Accounting basics", topic: 0, prompt: "Which of these is recorded as an asset and not as an expense of the month?", when: "asked to tell something of lasting value from a running cost", ask: "Explain to a colleague from the warehouse why one purchase is an asset and another is not.", explanation: "The forklift will be used for years, so its cost is spread over them. The other three are used up in the month." },
    [["A forklift for 6,00,000 rupees that will be used for ten years", "named the vehicle that will serve for years", "Its cost is spread over the years that benefit from it."]],
    [
      ["Repairs of 40,000 rupees that keep the old forklift running", "named repairs that keep an old vehicle going", "Profit would look higher than it is because upkeep was treated as wealth."],
      ["Diesel for the forklifts for the month of June, bought in one delivery", "named the fuel for one month", "Something burnt within weeks would stay in the books for years."],
      ["The driver's salary for June", "named the monthly pay of a driver", "Work already done cannot be sold or used again, so the asset would be empty."],
    ]
  ),
  concept(
    {
      skill: PAYABLE, topic: 2, prompt: "Today is 20 June, and you can pay 5,00,000 rupees this week. Which invoices do you put forward?",
      code: { language: "plaintext", text: `Supplier          Amount     Due       Note
Asha Packaging    2,60,000   18 June   Only supplier of cartons
Bharat Fuels      2,20,000   21 June   Stops supply when late
City Interiors    3,10,000   30 July   Office repainting
Delta Printers    1,90,000   12 July   2 other suppliers` },
      when: "asked whom to pay first with money for only some of the bills",
      ask: "Have you had to choose which supplier waits? How did you decide?",
      explanation: "Asha and Bharat are due now and stop the work if they are not paid. Together they need 4,80,000, and the other two are weeks away.",
    },
    [["Asha Packaging and Bharat Fuels", "chose the two that are due and could stop the work", "Cartons and fuel keep coming, and the rest are paid when they fall due."]],
    [
      ["City Interiors and Delta Printers", "chose two bills that were weeks away from their due date", "Deliveries could stop while cash went to people who were not waiting."],
      ["City Interiors, because it is the largest amount", "chose the largest bill of the four", "A repainted office would be paid for while the vans stood without fuel."],
      ["A quarter of each invoice, so that every supplier gets something this week", "paid a part of every bill", "Each supplier would still have an overdue account and a reason to call."],
    ]
  ),
  concept(
    { skill: RECON, topic: 1, prompt: "Column A of your sheet has your invoice numbers, and the sheet `Portal` has those on the GST portal. Which formula marks the ones the portal does not have?", when: "asked for a formula that finds invoices missing from the portal's list", ask: "How do you compare two long lists without reading them line by line?", explanation: "`COUNTIF` counts how often the number appears in the other list. A count of zero means that it is missing there." },
    [["`=COUNTIF(Portal!A:A, A2)=0`", "counted each number in the other list and looked for none", "Hundreds of lines are checked in seconds and only the gaps need a call."]],
    [
      ["`=SUM(Portal!A:A, A2)=0`", "added all the invoice numbers together", "The sum of such numbers means nothing, so no gap would be found."],
      ["`=A2=Portal!A2`", "compared the lists row against row", "One extra line would make every invoice below it look missing."],
      ["`=COUNTIF(A:A, A2)>1`", "looked for numbers that occur twice in the company's own list", "Doubles would be found, and the missing invoices would stay missing."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 3, prompt: "Four invoices cannot be paid because a plant head has not approved them. Which message is most likely to get an answer today?", when: "asked for a message that gets approvals from a busy plant head", ask: "Show us how you ask a senior person for something that is late.", explanation: "It names the invoices, says what waits for them and gives a time. The plant head can act from the message alone." },
    [["\"Please approve invoices 811, 812, 815 and 820 by 4 pm. The supplier holds Friday's delivery until they are paid.\"", "listed the invoices, the hour and the delivery that depends on them", "The plant head can approve within a minute and sees why it matters."]],
    [
      ["\"Several invoices are pending at your end. Kindly do the needful at the earliest so that we can process them without any further delay.\"", "wrote at length about pending items without naming them", "The plant head would have to ask which ones, and a day would pass."],
      ["\"Approvals are late again this month.\"", "complained that approvals were late again", "The mood would suffer and no invoice would be approved by it."],
      ["\"Please see the attached sheet and revert.\"", "sent a sheet and asked for a reply", "The request would sit unopened among many other files."],
    ]
  ),
  concept(
    { skill: "Month end", topic: 3, prompt: "The monthly close takes seven days, and the controller wants it in four. Which changes help without making the books less reliable?", when: "asked how to shorten the monthly close without weakening the books", ask: "What would you move out of the last days of a month, and why?", explanation: "Work that does not depend on the last day can be done before it. The other two make the close quicker by making it wrong." },
    [
      ["Ask for missing invoices in the last week of the month", "collected missing invoices before the month was over", "The waiting is done in advance, so the close can begin with complete papers."],
      ["Reconcile the bank every week instead of once at the end", "reconciled the bank account every week", "Differences are found while people still remember what they were."],
    ],
    [
      ["Leave differences under 50,000 rupees unexplained", "let unexplained differences pass below a limit", "Small gaps would add up, and nobody would know what they hide."],
      ["Close on day four whatever is missing and put it all right in the next month", "closed early and put errors right a month later", "Leadership would decide on figures that were known to be wrong."],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-accounts-bank-change",
    "New bank details",
    "At 11 am an email arrives from Kaveri Steels, a supplier you have paid for three years. It says that their bank account has changed and asks for today's payment of 8,40,000 rupees to go to the new one. The letterhead looks right. The email address ends in `kaveri-steels.co` and the older ones ended in `kaveristeels.com`.\n\nToday's payment file goes to the bank at 3 pm.",
    [
      {
        skill: PAYABLE, topic: 2, prompt: "What do you do first?",
        when: "with an email asking for a large payment to a new bank account",
        ask: "How would you check that a supplier's new bank details are real?",
        explanation: "A changed account in an email is the most common payment fraud. A call to a number you already hold reaches the real supplier; the email's own number may not.",
        options: [
          ["strongest", "Call Kaveri on the number in your supplier records and ask about the change", "called the supplier on the number already on file", "The real supplier answers, and a fraud ends before any money moves."],
          ["acceptable", "Take the payment out of today's file and ask the controller how to go on", "took the payment out of the file and asked the controller", "The money is safe, though the simple call that settles it is left to another person."],
          ["weak", "Reply to the email and ask for a signed letter that confirms the new account number", "answered the email and asked for a signed letter", "A fraudster would gladly sign one, and the doubt would seem settled."],
          ["harmful", "Change the account, since the letterhead and the amount are right", "changed the account because the letterhead looked right", "A large sum could be gone within the hour, with little hope of return."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "Nobody at Kaveri answers. At 2:15 pm a second email says that they will stop deliveries unless they are paid today. What do you do?",
        when: "with the supplier out of reach and a second email threatening to stop deliveries",
        ask: "Tell us about a time when somebody pressed you to hurry. What did you hold on to?",
        explanation: "Pressure and a deadline are part of the trick. A day's delay to a real supplier can be repaired and a payment to a wrong account usually cannot.",
        options: [
          ["strongest", "Leave the payment out of the file, tell the controller why, and keep calling", "kept the payment back, told the controller and went on calling", "Pressure does not move the money, and a real supplier loses only a day."],
          ["acceptable", "Pay to the old account that has worked for three years, and tell the controller", "paid into the old account and told the controller", "The trick would fail, although a real change of bank would send the money astray."],
          ["weak", "Send a small amount to the new account to see whether it arrives, and the rest tomorrow", "sent a small sum to test the new account", "It would arrive safely with the wrong person and look like proof."],
          ["harmful", "Pay to the new account to protect the deliveries", "paid into the new account to save the deliveries", "The threat would have worked exactly as its sender planned."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 2, prompt: "At 4 pm Kaveri's owner calls back. Nothing has changed at their bank. What matters most now?",
        when: "with the supplier confirming that its bank had never changed",
        ask: "Whom would you tell first after a fraud attempt, and what would you keep?",
        explanation: "Someone knows your supplier and the amount. Others in the team and other suppliers may get the same email today, so telling people quickly protects the most.",
        options: [
          ["strongest", "Tell the controller, IT and the payments team now, and keep both emails", "warned the controller, IT and the payments team and kept the emails", "The next target is prepared, and the attempt can be investigated."],
          ["acceptable", "Pay Kaveri to the old account and warn the colleague at the next desk about the emails", "paid the real account and warned one colleague", "This payment is right, but most of the team could still fall for the same email."],
          ["weak", "Delete both emails so that nobody acts on them by mistake", "deleted the emails to prevent a mistake", "The traces that lead to the sender would be destroyed."],
          ["harmful", "Write back to the sender that you know what they are doing", "wrote an angry reply to the sender", "A fraudster would learn that the trick was seen, and colleagues would learn nothing."],
        ],
      },
      {
        skill: PAYABLE, topic: 3, prompt: "The controller asks what should change so that this never depends on one careful person. What do you suggest?",
        when: "with the controller asking for a lasting protection against such emails",
        ask: "Which check in your work still depends on one person being careful?",
        explanation: "A rule that a second person confirms every change by phone works on a busy day and with a new colleague. Being careful does not.",
        options: [
          ["strongest", "Every change of bank details is confirmed by phone and approved by a second person", "proposed a phone call and a second approval for each change of account", "The protection holds on a hectic day and with a new colleague at the desk."],
          ["acceptable", "A list of the common tricks goes on the wall beside the payments desk for all to read", "proposed a list of common tricks beside the desk", "It sharpens the eye, though a tired person can still pay by mistake."],
          ["weak", "Only the most senior person in the team opens suppliers' emails", "proposed that only the most senior colleague opens such emails", "Work would pile up, and one deceived person would still be enough."],
          ["harmful", "Suppliers may never change their account", "proposed that suppliers may never change their bank", "Honest suppliers do change banks and could no longer be paid."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-accounts-close",
    "The difference on day three",
    "The books close in two days. The bank reconciliation for the main account shows a difference of 42,000 rupees that nobody can explain. The account has about 900 lines a month. Last month it agreed to the rupee.",
    [
      {
        skill: RECON, topic: 0, prompt: "Where do you look first?",
        when: "with an unexplained difference in an account that agreed a month earlier",
        ask: "Describe how you hunted down a difference close to a deadline.",
        explanation: "Last month agreed, so the reason is in this month. Lines of 42,000, or two that make 42,000, and half of it on the wrong side are quick to search for.",
        options: [
          ["strongest", "Search this month's unmatched lines for 42,000, and for 21,000 entered on the wrong side", "searched the new lines for the amount and for half of it on the wrong side", "The usual causes are tested in minutes, with two days still in hand."],
          ["acceptable", "Go through this month's lines from the first day to the last until it turns up", "read every line from the first day onwards", "The cause would be found in the end, perhaps after the close was due."],
          ["weak", "Check last year's reconciliations for similar differences", "went through the previous year's reconciliations", "The account agreed only a month ago, so the answer cannot be there."],
          ["harmful", "Book 42,000 to bank charges so that the account agrees", "booked the gap as bank charges", "The company would report a cost it never had, and the real cause would remain."],
        ],
      },
      {
        skill: RECON, topic: 1, prompt: "You find it: a customer's payment of 42,000 is on the bank statement and not in the books, because the bank shows no name. What do you do?",
        when: "with money in the bank from a payer nobody can name",
        ask: "What do you do with money when you do not know whom it belongs to?",
        explanation: "The money is in the bank, so the books must show it. Until the customer is known it sits in an account made for that, where it cannot be forgotten.",
        options: [
          ["strongest", "Record it as received from an unknown customer, and ask the bank and sales whose it is", "recorded it as received from an unknown payer and asked who had sent it", "The books match the bank, and the open question stays visible until solved."],
          ["acceptable", "Ask the bank who sent it and leave the reconciliation open until they answer", "asked the bank and left the reconciliation open", "The right question is asked, but the close now depends on the bank's reply."],
          ["weak", "Leave it out and write a note on the reconciliation that it is known", "left it out and explained it in a note", "The books would lack money that is plainly in the account."],
          ["harmful", "Credit it to the customer whose balance is closest to 42,000 so that the entry can be closed", "gave it to the customer with the nearest balance", "One customer would get a stranger's money, and the real payer a reminder."],
        ],
      },
      {
        skill: WRITING, topic: 3, prompt: "What do you tell the controller this evening?",
        when: "with the account settled and one name still to come from the bank",
        ask: "How do you report something that is almost finished?",
        explanation: "The controller needs to know whether the close is safe, what is still open and when it will be settled.",
        options: [
          ["strongest", "\"The bank agrees. 42,000 is from a customer the bank is identifying, and I expect the name tomorrow.\"", "said that the bank agrees, what is open and when it will be known", "The controller can go ahead with the close and has no surprise to fear."],
          ["acceptable", "\"The bank agrees now. I will send you the details of how it was found after the close.\"", "said that the bank agrees and promised details later", "It is good news in time, though the open name goes unmentioned."],
          ["weak", "Send the whole reconciliation file with 900 lines and no message", "sent the complete file without a word", "The controller would have to look for the one line that matters."],
          ["harmful", "\"All done, nothing open.\"", "said that nothing at all was open", "If the name never came, the controller would hear of it from an auditor."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-accounts-credit",
    "Twelve invoices the portal does not show",
    "The GST return is due in four days. Twelve invoices from one supplier, Mira Plastics, are in your books with 1,26,000 rupees of GST. None is in the portal's credit statement. You still owe Mira 5,10,000 rupees, due next week. Their accountant says, \"We will file soon.\"",
    [
      {
        skill: GST, topic: 1, prompt: "How do you prepare this month's return?",
        when: "with a return due and one supplier's invoices missing from the portal",
        ask: "Tell us about a deadline you met although something was still missing.",
        explanation: "The return must agree with the portal. The credit is not lost; it waits for the month in which the supplier reports the invoices.",
        options: [
          ["strongest", "File on time without the 1,26,000, and keep a list of the twelve to claim later", "filed in time without that credit and listed it for a later claim", "No penalty arises, and the money is only postponed."],
          ["acceptable", "Ask the controller whether the credit should be claimed or held back this month", "asked the controller whether to claim or to wait", "The decision reaches the right desk, but without a proposal to agree to."],
          ["weak", "Wait to file until the supplier has filed, even if the date passes", "waited with the whole return for the supplier", "A late fee would be paid because somebody else was slow."],
          ["harmful", "Claim it, since the accountant has said that they will file soon", "claimed the credit on the supplier's word", "A promise does not count in an inspection, and interest would be charged."],
        ],
      },
      {
        skill: GST, topic: 2, prompt: "The controller asks how to get Mira to file. What do you propose?",
        when: "with a supplier slow to file while its own bill is still unpaid",
        ask: "How have you got somebody outside your company to do something they kept putting off?",
        explanation: "You still owe them more than the tax, which gives a fair reason to ask. Holding back only the tax part, and saying so beforehand, keeps the relationship and the money.",
        options: [
          ["strongest", "Tell them now that the tax part, 1,26,000, will be paid once the invoices are on the portal", "announced that the tax part would be paid once the invoices were reported", "The supplier has a reason to act and was told openly beforehand."],
          ["acceptable", "Send their accountant the list of the twelve invoices every morning until they are filed", "sent the open list to the accountant every morning", "The request stays alive, though the supplier has nothing to lose by waiting."],
          ["weak", "Hope that the same thing does not happen next month", "hoped that the next month would go better", "The credit would hang on luck, month after month."],
          ["harmful", "Stop all payments to them without a word", "stopped every payment without telling the supplier", "Deliveries could stop over a form that one letter would have brought."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "Next month you want to know about such gaps earlier. What do you set up?",
        when: "with the wish to hear of missing invoices before the return is due",
        ask: "What do you check early in the month so that the end of it is calm?",
        explanation: "Comparing the books with the portal in the middle of the month leaves time to ask. After the return is due there is none.",
        options: [
          ["strongest", "Compare the books with the portal on the 10th, and write to every supplier with a gap the same day", "compared the books with the portal mid-month and wrote to suppliers that day", "Suppliers have time to file and the credit is there when it is needed."],
          ["acceptable", "Compare them on the day before the return is due, as now, but with a better sheet", "kept the check on the last day and improved the sheet", "The gaps would be listed neatly at a moment when nobody can close them."],
          ["weak", "Ask suppliers on the phone whether they file in time", "asked suppliers by phone whether they file on time", "Friendly answers would be collected while the gaps stayed unknown."],
          ["harmful", "Leave GST out of the books until it is on the portal, so that no gap shows", "kept the tax out of the books until it was reported", "Nobody could see how much credit the company was waiting for."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-accounts-paid-twice",
    "Paid twice",
    "While checking a supplier's statement you see that invoice 7731, for 2,36,000 rupees, was paid on 3 May and again on 17 May. You entered the second payment yourself. The supplier has not said anything.",
    [
      {
        skill: OWNERSHIP, topic: 2, prompt: "What do you do?",
        when: "with an own mistake discovered in a payment made to a supplier twice",
        ask: "Tell us about a mistake you found in your own work before anybody else did.",
        explanation: "The money comes back most easily when it is asked for quickly, and the controller can only help with what she knows.",
        options: [
          ["strongest", "Tell the controller now, and ask the supplier to return it or set it against the next invoice", "told the controller and asked the supplier for the money or a credit", "The money returns quickly, and the controller hears it from the right person."],
          ["acceptable", "Set the 2,36,000 against the supplier's next invoice yourself, and note it in the ledger", "set it off against the next bill and noted it", "The money comes back, but the weakness that allowed it stays unknown."],
          ["weak", "Wait for the supplier to notice it and send it back", "waited for the supplier to notice", "The company's cash would sit in another firm's account for an unknown time."],
          ["harmful", "Say nothing and hope it is taken for an advance payment", "hoped it would pass for an advance", "At the audit an honest slip would look like something hidden."],
        ],
      },
      {
        skill: PAYABLE, topic: 3, prompt: "Invoice 7731 had been entered once as `7731` and once as `INV-7731`. What would stop this?",
        when: "with the same invoice entered under two different spellings",
        ask: "Which rule for entering data has saved you from trouble?",
        explanation: "The system refuses a double only when the number is written the same way each time. One rule for how it is typed makes that check work.",
        options: [
          ["strongest", "One rule for typing invoice numbers, and a check for the same supplier and amount before paying", "set one way of writing numbers and a check on supplier and amount", "The system can recognise a double by itself, whoever does the typing."],
          ["acceptable", "A second person reads every payment list before it goes to the bank", "had a second person read every payment list", "A second pair of eyes helps, though a slight difference in spelling is easily missed."],
          ["weak", "Paying suppliers only once a month, so that there are fewer payments to look through", "cut the payment runs to one a month", "The list would be longer and the same double would still be on it."],
          ["harmful", "Asking suppliers to tell you when they are paid twice", "asked suppliers to report double payments", "The check would be in the hands of those who hold the money."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-accounts-no-order",
    "An invoice without an order",
    "A plant head forwards an invoice for 74,000 rupees for urgent pump repairs. There is no purchase order, because \"there was no time\". The repair is done, the pump runs, and he wants the mechanic paid today.",
    [
      {
        skill: PAYABLE, topic: 1, prompt: "What do you do?",
        when: "with urgent repairs done, no order, and a mechanic waiting for pay",
        ask: "What do you do when somebody needs a payment that skipped a step?",
        explanation: "The work was real and the mechanic should be paid. A short written approval after the event, from someone allowed to give it, puts the missing check in place.",
        options: [
          ["strongest", "Ask him for a written note of what was done, get it approved, and pay it in the next run", "asked for a written note and approval and paid in the next run", "The mechanic is paid soon, and the file explains why there was no order."],
          ["acceptable", "Return the invoice and ask him to raise an order for it now, dated today, before it can be paid", "sent the invoice back for an order to be raised afterwards", "The rule is respected, though a paper made later proves little and costs time."],
          ["weak", "Pay it today, since the plant head is senior to you", "paid the same day because a senior person had asked", "Anybody with a high title could then spend without approval."],
          ["harmful", "Raise an order with last week's date so that the file looks complete", "made out an order with an earlier date", "A false paper would be in the files, which is worse than a missing one."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-accounts-split",
    "Just under the limit",
    "Payments above 50,000 rupees need the controller's approval. In one week you get three invoices from the same painter for the same office: 48,000, 49,500 and 47,000 rupees. All three are approved by the same manager.",
    [
      {
        skill: "Integrity", topic: 2, prompt: "How do you handle them?",
        when: "with three bills for one job, each just below the approval limit",
        ask: "Have you noticed a pattern in payments that seemed odd? What did you do with it?",
        explanation: "Together they are one job of 1,44,500, which needed the controller. There may be a good reason, and asking is not accusing.",
        options: [
          ["strongest", "Hold the three, show the controller that they look like one job, and ask the manager about it", "held them, showed the controller the pattern and asked the manager about it", "A limit that protects the company is respected, and nobody is accused."],
          ["acceptable", "Ask the manager why there are three, and pay them if the answer sounds reasonable", "asked the manager and paid if the answer made sense", "It is a fair question, but the person who approved the bills would judge alone."],
          ["weak", "Pay them, because each one is under the limit and approved", "paid them because each was under the limit", "The limit would lose its meaning for anyone who can divide by three."],
          ["harmful", "Tell colleagues that the manager is taking money from the painter", "told colleagues that the manager was taking money", "A person's name would be damaged on the strength of three invoices."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-accounts-next-month",
    "Move it to next month",
    "It is 31 March. The sales head asks you to book a March advertising bill of 3,20,000 rupees in April, \"so that the quarter looks better\". He says that it is only a matter of days and that nobody will mind.",
    [
      {
        skill: "Integrity", topic: 3, prompt: "What do you answer?",
        when: "with the head of sales asking to move a cost into the next quarter",
        ask: "Has somebody senior asked you to record something in a way that was not right? What did you say?",
        explanation: "The advertising ran in March, so its cost belongs there. Moving it would make the quarter's result untrue for everyone who relies on it.",
        options: [
          ["strongest", "It belongs to March and you will book it there. The controller can talk it through with him.", "declined, booked it in the right month and offered a talk with the controller", "The quarter's result can be trusted, and the door to a discussion stays open."],
          ["acceptable", "You will ask the controller and do whatever she decides, without giving your own view", "promised to follow whatever the controller decides", "The right person decides, though the reason against it was never said."],
          ["weak", "The system does not let you change the date", "claimed that the system would not allow the change", "The excuse fails as soon as somebody shows that it does."],
          ["harmful", "You will do it this once, if he puts it in writing", "agreed on condition of a written request", "A signature would not make the result true for those who rely on it."],
        ],
      },
    ]
  ),
]);
