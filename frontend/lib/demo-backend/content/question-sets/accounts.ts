import { ask, part, type Paper } from "../types";
import { earlyCareer } from "./shared";

/** Accounts Executive, Entry Level. */
export const ACCOUNTS: Paper = {
  conceptual: [
    ask("Accounts payable", "What do you compare before you pass a supplier's bill?", "The bill, the order and the record of goods received", "The three together show that the goods were ordered, arrived and were charged correctly.", ["The bill and last month's bill"]),
    ask("Accounts payable", "The same bill number arrives twice from one supplier. What do you do?", "Hold the second and check whether the first was paid", "A double bill is common and easy to pay twice.", ["Pay both, because the supplier sent both"]),
    ask("Accounts payable", "What does net 30 mean?", "Payment is due thirty days after the date of the bill", "The days run from the date on the bill unless the contract says otherwise.", ["Thirty is taken off the total"]),
    ask("Accounts payable", "Which of these need a second person's approval? Choose every correct answer.", ["A change of a supplier's bank account", "A payment above your limit", "A new supplier"], "Each one is a common way in which money is lost.", ["A bill that matches its order"]),
    ask("Accounts payable", "Goods arrived in March and the bill came in April. In which month is the cost recorded?", "March, by an entry for the amount expected", "The cost belongs to the month in which the goods were received.", ["April, when the bill arrived"]),
    ask("Reconciliation", "The bank shows a payment that the books do not. What is the usual reason?", "A bank charge or a direct debit that nobody has entered yet", "The bank records these before anybody in the company does.", ["The bank has made an error"]),
    ask("Reconciliation", "Two totals differ by 450. What do you try early?", "Look for a figure of 450, and for one of 225 entered on the wrong side", "An entry on the wrong side makes a gap of twice its amount.", ["Check every entry from the start of the year"]),
    ask("Reconciliation", "A difference divides evenly by nine. What does that suggest?", "Two digits of a figure were swapped", "A swap of neighbouring digits always gives a multiple of nine.", ["A bill was entered twice"]),
    ask("Reconciliation", "Which of these belong in a finished bank reconciliation? Choose every correct answer.", ["The balance on the statement", "Each open item with its date", "The name of the person who checked it"], "Another person can then follow it from the bank to the books.", ["A list of all suppliers"]),
    ask("Reconciliation", "A cheque from January is still not cashed in June. What do you do?", "Contact the supplier, and follow the company's rule for old cheques", "The money is still owed, so it cannot simply be written back.", ["Remove it from the books"]),
    ask("GST", "Goods go from Karnataka to Tamil Nadu. Which tax applies?", "IGST", "A sale between two states carries the integrated tax.", ["CGST and SGST"]),
    ask("GST", "What must be on a tax bill for the buyer to claim credit? Choose every correct answer.", ["The GSTIN of the seller", "The GSTIN of the buyer", "The tax shown on its own"], "Without these the credit can be refused.", ["The signature of the driver"]),
    ask("GST", "A supplier has not filed its return. What happens to your credit?", "It may be held until the supplier's return shows the bill", "The credit depends on what the supplier reports.", ["Nothing, because you have paid the supplier"]),
    ask("GST", "Which record do you compare with your purchase register before you claim?", "The statement of inward supplies on the portal", "It shows what the suppliers have reported against your number.", ["The bank statement"]),
    ask("GST", "Goods are returned after the bill was filed. What corrects the tax?", "A credit note that names the first bill", "It changes the tax in the month in which it is issued.", ["A new bill with a lower amount in place of the old one"]),
  ],
  cases: [
    {
      title: "New bank details by email",
      situation:
        "A supplier you have paid for years sends an email with a new bank account. A bill of nine lakh is due today. The email looks right and carries the supplier's logo. The supplier's contact is not answering the phone.",
      parts: [
        part("Accounts payable", "execution", "Protecting a payment", "What do you do?", [
          "Hold the payment, call the number already on file and not the one in the email, and tell your controller",
          "Reply to the email and ask for a confirmation",
          "Pay half today to the new account",
        ], "Only a number known before the email can confirm the change."),
        part("Clear writing", "stakeholders", "Standing firm under pressure", "The supplier's sales person calls and says that goods will stop. What do you say?", [
          "Say that payment will go out as soon as the change is confirmed on the known number, and offer to do that now",
          "Say that it is in the controller's hands",
          "Pay to the old account at once",
        ], "It is firm on the check and helpful with the delay."),
        part("Reconciliation", "sustain", "Making the check routine", "What should change afterwards?", [
          "Write one rule for every change of bank details, with a call and a second approval",
          "Warn colleagues to be careful with emails",
        ], "A rule works on a busy day, and a warning may not."),
      ],
    },
    {
      title: "The bank does not agree at month end",
      situation:
        "It is the third working day. The bank reconciliation is out by 18,000. You have looked for two hours. The controller needs the accounts by the fifth day, and six other tasks are waiting.",
      parts: [
        part("Reconciliation", "depth", "Searching in the right order", "How do you go on?", [
          "Mark off everything that agrees, look at half of 18,000 and at swapped digits, and then go by date",
          "Start again from the first day of the month",
          "Ask the bank for a new statement",
        ], "Each step removes a common cause before the slow search begins."),
        part("Ownership", "delivery", "Keeping the close on time", "After one more hour it is still open. What do you do?", [
          "Tell the controller what has been ruled out and what is left, and go on with the other tasks in the meantime",
          "Stay late until it is found",
          "Enter the difference as a bank charge",
        ], "The controller can help or decide, and the close does not stop."),
        part("Reconciliation", "impact", "Learning from the cause", "The cause was a receipt entered twice. What do you do with that?", [
          "Correct it, look for the same case in the last three months, and suggest a check on receipt numbers",
          "Correct it and finish the close",
        ], "One double entry is often not the only one."),
      ],
    },
    {
      title: "Credit that will be lost on Friday",
      situation:
        "The return is due on Friday. Fourteen purchase bills are not on the portal, with tax of about two lakh. Nine are from one transport supplier who files late every month. The others are from small vendors.",
      parts: [
        part("GST", "leadership", "Getting others to act", "What do you do on Tuesday?", [
          "Call the transport supplier with the list of nine bills and the date, and write to the small vendors with one line each",
          "Send all of them a reminder",
          "Claim the credit and correct it later",
        ], "One call settles most of the amount while there is time."),
        part("GST", "sector", "Working inside the tax rules", "On Friday two bills are still missing. What do you claim?", [
          "Claim only what the portal shows, and list the two for next month",
          "Claim all fourteen, because the goods arrived",
        ], "A claim without support has to be paid back with interest."),
        part("GST", "model", "Seeing what it costs the company", "The transport supplier is late every month. What do you suggest to the controller?", [
          "Show how much credit waits each month, and propose to hold the tax part of the payment until it files",
          "Suggest that the company changes the supplier",
        ], "The supplier gets a reason to file, and the company keeps its cash."),
      ],
    },
    {
      title: "Three hundred bills more each month",
      situation:
        "Northwind will open new depots and expects three hundred more supplier bills each month. Today two people enter bills by hand. The controller asks you what you would change.",
      parts: [
        part("Accounts payable", "scale", "Finding where the time goes", "What do you look at first?", [
          "Follow twenty bills from arrival to payment, and note where each one waits",
          "Count how many bills each person enters in an hour",
          "Ask for a third person",
        ], "Most of the time is often in waiting and not in typing."),
        part("Accounts payable", "stage", "Growing without losing control", "Most bills wait for a depot to confirm goods. What do you propose?", [
          "Have depots confirm goods on the day they arrive, and pay bills that match without a further question",
          "Pay small bills without a check",
          "Remind the depots every week",
        ], "The check stays and the waiting goes."),
        part("GST", "agenda", "Choosing with the controller's goal in mind", "The controller's aim is a faster close. Which change comes first?", [
          "Put the daily confirmation of goods first, because it removes most of the month end questions",
          "Put a new accounting system first",
        ], "The close is slow because questions are asked late."),
      ],
    },
    ...earlyCareer("Reconciliation", "Accounts payable", { owns: "Ownership", writes: "Clear writing" }),
  ],
  coding: [],
};
