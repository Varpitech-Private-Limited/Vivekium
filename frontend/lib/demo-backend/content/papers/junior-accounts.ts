// Junior and entry level accounts: supplier invoices, the bank, GST and the
// month end. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const PAYABLE = "Accounts payable";
const RECON = "Reconciliation";
const GST = "GST";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_ACCOUNTS = buildPaper("junior-accounts", "Accounts, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: PAYABLE, topic: 0, prompt: "Before a supplier's invoice for goods is paid, which three documents should agree?", explanation: "The order shows what was agreed, the receipt shows what arrived and the invoice shows what is charged. Paying needs all three to agree." },
    [["The purchase order, the goods receipt and the invoice", "Knows what proves that a payment is due"]],
    [
      ["The invoice, the bank statement and the supplier's price list for the current year", "Checks the payment and not what was received"],
      ["The invoice, the payment voucher and the cheque", "Lists what the payment itself produces"],
      ["The quotation, the invoice and the delivery person's name", "Leaves out what was ordered"],
    ]
  ),
  concept(
    { skill: PAYABLE, topic: 0, prompt: "You buy packing material for 1,00,000 rupees plus 18,000 rupees GST, on credit. The GST can be claimed. Which entry is right?", explanation: "The tax is recoverable, so it is an asset and not part of the cost. The supplier is owed the whole 1,18,000." },
    [["Debit purchases 1,00,000 and input GST 18,000; credit the supplier 1,18,000", "Separates cost from recoverable tax"]],
    [
      ["Debit purchases 1,18,000; credit the supplier 1,18,000", "Counts recoverable tax as a cost"],
      ["Debit purchases 1,00,000; credit the supplier 82,000 and output GST 18,000", "Mixes up tax on buying with tax on selling"],
      ["Debit the supplier 1,18,000; credit purchases 1,00,000 and input GST 18,000", "Turns the entry round"],
    ]
  ),
  concept(
    { skill: RECON, topic: 0, prompt: "The bank statement shows 30,000 rupees more than your cash book. Which of these could explain it?", explanation: "Your book already took the cheque off and the bank has not. Until it is presented, the bank shows more." },
    [["A cheque for 30,000 sent to a supplier who has not yet banked it", "Reads the direction of a difference"]],
    [
      ["A deposit of 30,000 that you recorded today and the bank will show tomorrow", "Would make the bank show less"],
      ["Bank charges of 30,000 that you have not recorded yet", "Would make the bank show less"],
      ["A customer's cheque for 30,000 that bounced yesterday", "Would make the bank show less"],
    ]
  ),
  concept(
    { skill: RECON, topic: 1, prompt: "While reconciling the bank, which items need a new entry in your own books?", explanation: "The bank already knows about charges and interest and your books do not. Cheques and deposits on their way are in your books and only need time." },
    [
      ["Bank charges shown only on the statement", "Records what only the bank knew"],
      ["Interest the bank has added to the account", "Records what only the bank knew"],
    ],
    [
      ["A supplier's cheque that has not been presented", "Would record the same payment twice"],
      ["Cash deposited this evening that the bank will show tomorrow", "Would record the same deposit twice"],
    ]
  ),
  concept(
    { skill: GST, topic: 0, prompt: "Your Bengaluru warehouse buys shelves from a supplier in Chennai, who delivers them to Bengaluru. Which tax should the invoice show?", explanation: "The goods move from one state to another, so integrated tax applies. Central and state tax together are for a sale within one state." },
    [["IGST", "Knows the rule for a sale between states"]],
    [
      ["CGST and SGST", "Applies the rule for a sale within one state"],
      ["SGST for Tamil Nadu only", "Splits a tax that belongs together"],
      ["No GST, because the goods left the supplier's state", "Treats a sale between states as free of tax"],
    ]
  ),
  concept(
    { skill: GST, topic: 1, prompt: "A supplier's invoice with 18,000 rupees GST is in your books. It does not appear in the credit statement on the GST portal. What do you do for this month's return?", explanation: "Credit is available when the supplier has reported the invoice. Holding it costs a month; claiming it early can cost interest and a notice." },
    [["Hold the credit, ask the supplier to report the invoice, and claim it once it appears", "Follows the portal and works on the cause"]],
    [
      ["Claim it now, since the invoice is genuine and the goods have already reached the warehouse", "Claims what the portal does not support"],
      ["Write the 18,000 off as a cost this month", "Gives up money that can still be recovered"],
      ["Take 18,000 off the amount you owe the supplier without telling them", "Starts a dispute in place of a request"],
    ]
  ),
  concept(
    { skill: PAYABLE, topic: 1, prompt: "Terms are 30 days from the receipt of goods. The invoice is dated 4 March and the goods arrived on 10 March. When is payment due?", explanation: "The count starts at the receipt, 10 March. Thirty days later is 9 April." },
    [["9 April", "Counts from the date the terms name"]],
    [
      ["3 April", "Counts from the date on the invoice"],
      ["10 March", "Takes the start of the period for its end"],
      ["30 April", "Assumes the end of the next month"],
    ]
  ),
  concept(
    { skill: RECON, topic: 0, prompt: "A supplier's statement says you owe 2,40,000 rupees. Your ledger says 1,95,000. What is the best first step?", explanation: "The two lists hold the same invoices. Ticking them off one by one shows which are on one side only, and that names the reason." },
    [["Tick the two lists against each other, invoice by invoice", "Looks for the difference where it lies"]],
    [
      ["Pay 1,95,000, since your own ledger is the one that counts", "Decides before finding out"],
      ["Add an entry for 45,000 so that both figures agree, and look into it at the year end", "Hides the difference"],
      ["Ask the supplier to correct the statement", "Assumes the mistake is theirs"],
    ]
  ),
  concept(
    { skill: PAYABLE, topic: 2, prompt: "Which of these suggest that an invoice may be a duplicate?", explanation: "A number changed slightly on the same amount and a second bill for an order already paid in full are the usual signs. Two orders in one month are ordinary." },
    [
      ["Same supplier, date and amount, with the number `1045` and then `1045-A`", "Notices a number that was changed slightly"],
      ["A second bill for an order that was received and paid in full", "Checks an invoice against its order"],
    ],
    [
      ["The supplier sent two invoices this month for two different orders", "Suspects ordinary trade"],
      ["The invoice came by email instead of on paper, as last year's did", "Judges by how it arrived"],
    ]
  ),
  concept(
    { skill: "Month end", topic: 1, prompt: "March's electricity bill arrives in mid April and is usually about 80,000 rupees. The March books close on 3 April. What belongs in March?", explanation: "The electricity was used in March, so its cost belongs there. An estimate is recorded and corrected when the bill comes." },
    [["An estimated expense of about 80,000, corrected when the bill arrives", "Puts a cost in the month that used it"]],
    [
      ["Nothing, because no bill has been received", "Waits for paper and understates the month"],
      ["The whole bill, once it comes, by reopening the March books in April", "Undoes a closed month for something that could be estimated"],
      ["Half in March and half in April", "Splits a cost that belongs to one month"],
    ]
  ),
  concept(
    { skill: "Accounting basics", topic: 0, prompt: "Which of these is recorded as an asset and not as an expense of the month?", explanation: "The forklift will be used for years, so its cost is spread over them. The other three are used up in the month." },
    [["A forklift for 6,00,000 rupees that will be used for ten years", "Separates what lasts from what is used up"]],
    [
      ["Repairs of 40,000 rupees that keep the old forklift running", "Mixes up keeping a thing going with buying one"],
      ["Diesel for the forklifts for the month of June, bought in one delivery", "Counts something that is used up as lasting"],
      ["The driver's salary for June", "Counts work already done as an asset"],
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
      explanation: "Asha and Bharat are due now and stop the work if they are not paid. Together they need 4,80,000, and the other two are weeks away.",
    },
    [["Asha Packaging and Bharat Fuels", "Weighs the due date and what a delay would stop"]],
    [
      ["City Interiors and Delta Printers", "Pays what is not yet due"],
      ["City Interiors, because it is the largest amount", "Lets the size decide"],
      ["A quarter of each invoice, so that every supplier gets something this week", "Leaves everybody partly unpaid"],
    ]
  ),
  concept(
    { skill: RECON, topic: 1, prompt: "Column A of your sheet has your invoice numbers, and the sheet `Portal` has those on the GST portal. Which formula marks the ones the portal does not have?", explanation: "`COUNTIF` counts how often the number appears in the other list. A count of zero means that it is missing there." },
    [["`=COUNTIF(Portal!A:A, A2)=0`", "Can compare two lists without reading them by eye"]],
    [
      ["`=SUM(Portal!A:A, A2)=0`", "Adds invoice numbers up"],
      ["`=A2=Portal!A2`", "Works only if both lists have the same order"],
      ["`=COUNTIF(A:A, A2)>1`", "Finds doubles in your own list instead"],
    ]
  ),
  concept(
    { skill: WRITING, topic: 3, prompt: "Four invoices cannot be paid because a plant head has not approved them. Which message is most likely to get an answer today?", explanation: "It names the invoices, says what waits for them and gives a time. The plant head can act from the message alone." },
    [["\"Please approve invoices 811, 812, 815 and 820 by 4 pm. The supplier holds Friday's delivery until they are paid.\"", "Says what, by when and why it matters"]],
    [
      ["\"Several invoices are pending at your end. Kindly do the needful at the earliest so that we can process them without any further delay.\"", "Leaves the reader to find out which and when"],
      ["\"Approvals are late again this month.\"", "Complains without asking for anything"],
      ["\"Please see the attached sheet and revert.\"", "Hides the request in a file"],
    ]
  ),
  concept(
    { skill: "Month end", topic: 3, prompt: "The monthly close takes seven days, and the controller wants it in four. Which changes help without making the books less reliable?", explanation: "Work that does not depend on the last day can be done before it. The other two make the close quicker by making it wrong." },
    [
      ["Ask for missing invoices in the last week of the month", "Moves waiting time out of the close"],
      ["Reconcile the bank every week instead of once at the end", "Finds differences while they are small"],
    ],
    [
      ["Leave differences under 50,000 rupees unexplained", "Buys speed with errors"],
      ["Close on day four whatever is missing and put it all right in the next month", "Moves the errors instead of removing them"],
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
        explanation: "A changed account in an email is the most common payment fraud. A call to a number you already hold reaches the real supplier; the email's own number may not.",
        options: [
          ["strongest", "Call Kaveri on the number in your supplier records and ask about the change", "Checks through a route the sender does not control"],
          ["acceptable", "Take the payment out of today's file and ask the controller how to go on", "Keeps the money safe and passes the check to somebody else"],
          ["weak", "Reply to the email and ask for a signed letter that confirms the new account number", "Asks the possible fraudster to confirm it"],
          ["harmful", "Change the account, since the letterhead and the amount are right", "Sends 8,40,000 rupees on the strength of a picture"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "Nobody at Kaveri answers. At 2:15 pm a second email says that they will stop deliveries unless they are paid today. What do you do?",
        explanation: "Pressure and a deadline are part of the trick. A day's delay to a real supplier can be repaired and a payment to a wrong account usually cannot.",
        options: [
          ["strongest", "Leave the payment out of the file, tell the controller why, and keep calling", "Holds firm, and lets the person in charge know"],
          ["acceptable", "Pay to the old account that has worked for three years, and tell the controller", "Safe from the fraud, and may miss a real change"],
          ["weak", "Send a small amount to the new account to see whether it arrives, and the rest tomorrow", "Proves that the account exists and not whose it is"],
          ["harmful", "Pay to the new account to protect the deliveries", "Lets pressure replace the check"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 2, prompt: "At 4 pm Kaveri's owner calls back. Nothing has changed at their bank. What matters most now?",
        explanation: "Someone knows your supplier and the amount. Others in the team and other suppliers may get the same email today, so telling people quickly protects the most.",
        options: [
          ["strongest", "Tell the controller, IT and the payments team now, and keep both emails", "Protects others and keeps the evidence"],
          ["acceptable", "Pay Kaveri to the old account and warn the colleague at the next desk about the emails", "Puts this payment right and warns only one"],
          ["weak", "Delete both emails so that nobody acts on them by mistake", "Removes what an investigation needs"],
          ["harmful", "Write back to the sender that you know what they are doing", "Warns the fraudster and nobody else"],
        ],
      },
      {
        skill: PAYABLE, topic: 3, prompt: "The controller asks what should change so that this never depends on one careful person. What do you suggest?",
        explanation: "A rule that a second person confirms every change by phone works on a busy day and with a new colleague. Being careful does not.",
        options: [
          ["strongest", "Every change of bank details is confirmed by phone and approved by a second person", "Builds the check into the process"],
          ["acceptable", "A list of the common tricks goes on the wall beside the payments desk for all to read", "Helps people notice, and stops nothing"],
          ["weak", "Only the most senior person in the team opens suppliers' emails", "Moves the risk and slows the work"],
          ["harmful", "Suppliers may never change their account", "Makes a rule that real suppliers cannot keep"],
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
        explanation: "Last month agreed, so the reason is in this month. Lines of 42,000, or two that make 42,000, and half of it on the wrong side are quick to search for.",
        options: [
          ["strongest", "Search this month's unmatched lines for 42,000, and for 21,000 entered on the wrong side", "Uses what is known to narrow the search"],
          ["acceptable", "Go through this month's lines from the first day to the last until it turns up", "Will find it, and may take both days"],
          ["weak", "Check last year's reconciliations for similar differences", "Looks where the difference cannot be"],
          ["harmful", "Book 42,000 to bank charges so that the account agrees", "Invents an expense"],
        ],
      },
      {
        skill: RECON, topic: 1, prompt: "You find it: a customer's payment of 42,000 is on the bank statement and not in the books, because the bank shows no name. What do you do?",
        explanation: "The money is in the bank, so the books must show it. Until the customer is known it sits in an account made for that, where it cannot be forgotten.",
        options: [
          ["strongest", "Record it as received from an unknown customer, and ask the bank and sales whose it is", "Keeps the books true while the question is open"],
          ["acceptable", "Ask the bank who sent it and leave the reconciliation open until they answer", "Right question, with the close waiting for it"],
          ["weak", "Leave it out and write a note on the reconciliation that it is known", "Explains the difference and leaves it there"],
          ["harmful", "Credit it to the customer whose balance is closest to 42,000 so that the entry can be closed", "Guesses with a customer's account"],
        ],
      },
      {
        skill: WRITING, topic: 3, prompt: "What do you tell the controller this evening?",
        explanation: "The controller needs to know whether the close is safe, what is still open and when it will be settled.",
        options: [
          ["strongest", "\"The bank agrees. 42,000 is from a customer the bank is identifying, and I expect the name tomorrow.\"", "Gives the state, the open point and the time"],
          ["acceptable", "\"The bank agrees now. I will send you the details of how it was found after the close.\"", "Good news with the open point left out"],
          ["weak", "Send the whole reconciliation file with 900 lines and no message", "Leaves the reader to find the point"],
          ["harmful", "\"All done, nothing open.\"", "Says something that is not so"],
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
        explanation: "The return must agree with the portal. The credit is not lost; it waits for the month in which the supplier reports the invoices.",
        options: [
          ["strongest", "File on time without the 1,26,000, and keep a list of the twelve to claim later", "Follows the rule and keeps track of the money"],
          ["acceptable", "Ask the controller whether the credit should be claimed or held back this month", "Brings the question to the right person without an answer of your own"],
          ["weak", "Wait to file until the supplier has filed, even if the date passes", "Exchanges a delay in credit for a late return"],
          ["harmful", "Claim it, since the accountant has said that they will file soon", "Claims on the strength of a promise"],
        ],
      },
      {
        skill: GST, topic: 2, prompt: "The controller asks how to get Mira to file. What do you propose?",
        explanation: "You still owe them more than the tax, which gives a fair reason to ask. Holding back only the tax part, and saying so beforehand, keeps the relationship and the money.",
        options: [
          ["strongest", "Tell them now that the tax part, 1,26,000, will be paid once the invoices are on the portal", "Uses a fair lever openly"],
          ["acceptable", "Send their accountant the list of the twelve invoices every morning until they are filed", "Keeps asking, with no reason for them to hurry"],
          ["weak", "Hope that the same thing does not happen next month", "Leaves the money to chance"],
          ["harmful", "Stop all payments to them without a word", "Turns a late filing into a dispute"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "Next month you want to know about such gaps earlier. What do you set up?",
        explanation: "Comparing the books with the portal in the middle of the month leaves time to ask. After the return is due there is none.",
        options: [
          ["strongest", "Compare the books with the portal on the 10th, and write to every supplier with a gap the same day", "Finds gaps while there is time to close them"],
          ["acceptable", "Compare them on the day before the return is due, as now, but with a better sheet", "Finds the same gaps with no time left"],
          ["weak", "Ask suppliers on the phone whether they file in time", "Collects promises in place of facts"],
          ["harmful", "Leave GST out of the books until it is on the portal, so that no gap shows", "Makes the problem invisible"],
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
        explanation: "The money comes back most easily when it is asked for quickly, and the controller can only help with what she knows.",
        options: [
          ["strongest", "Tell the controller now, and ask the supplier to return it or set it against the next invoice", "Is open about it and gets the money back"],
          ["acceptable", "Set the 2,36,000 against the supplier's next invoice yourself, and note it in the ledger", "Recovers the money, and nobody hears how it happened"],
          ["weak", "Wait for the supplier to notice it and send it back", "Leaves the company's money to somebody else's care"],
          ["harmful", "Say nothing and hope it is taken for an advance payment", "Hides a mistake that will be found"],
        ],
      },
      {
        skill: PAYABLE, topic: 3, prompt: "Invoice 7731 had been entered once as `7731` and once as `INV-7731`. What would stop this?",
        explanation: "The system refuses a double only when the number is written the same way each time. One rule for how it is typed makes that check work.",
        options: [
          ["strongest", "One rule for typing invoice numbers, and a check for the same supplier and amount before paying", "Makes the system able to see a double"],
          ["acceptable", "A second person reads every payment list before it goes to the bank", "Might notice it among hundreds of lines"],
          ["weak", "Paying suppliers only once a month, so that there are fewer payments to look through", "Makes the list longer and the check no better"],
          ["harmful", "Asking suppliers to tell you when they are paid twice", "Relies on the one who gains from it"],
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
        explanation: "The work was real and the mechanic should be paid. A short written approval after the event, from someone allowed to give it, puts the missing check in place.",
        options: [
          ["strongest", "Ask him for a written note of what was done, get it approved, and pay it in the next run", "Pays what is due with the check in place"],
          ["acceptable", "Return the invoice and ask him to raise an order for it now, dated today, before it can be paid", "Keeps the rule, with an order that came after the work"],
          ["weak", "Pay it today, since the plant head is senior to you", "Lets seniority stand in for approval"],
          ["harmful", "Raise an order with last week's date so that the file looks complete", "Makes a false record"],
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
        explanation: "Together they are one job of 1,44,500, which needed the controller. There may be a good reason, and asking is not accusing.",
        options: [
          ["strongest", "Hold the three, show the controller that they look like one job, and ask the manager about it", "Sees the pattern and raises it fairly"],
          ["acceptable", "Ask the manager why there are three, and pay them if the answer sounds reasonable", "Asks the right question of the wrong person alone"],
          ["weak", "Pay them, because each one is under the limit and approved", "Follows the letter of the rule and misses its purpose"],
          ["harmful", "Tell colleagues that the manager is taking money from the painter", "Spreads an accusation without a fact"],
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
        explanation: "The advertising ran in March, so its cost belongs there. Moving it would make the quarter's result untrue for everyone who relies on it.",
        options: [
          ["strongest", "It belongs to March and you will book it there. The controller can talk it through with him.", "Says no clearly and offers a way to raise it"],
          ["acceptable", "You will ask the controller and do whatever she decides, without giving your own view", "Goes to the right person without saying what is right"],
          ["weak", "The system does not let you change the date", "Avoids the answer with an excuse"],
          ["harmful", "You will do it this once, if he puts it in writing", "Lets a request in writing excuse a false entry"],
        ],
      },
    ]
  ),
]);
