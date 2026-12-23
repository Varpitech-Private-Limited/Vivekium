// Junior payroll: working out pay, the statutory payments that go with it,
// the sheet behind it and the people it reaches. Fifteen conceptual and
// fifteen case questions. Every rate a question needs is in the question.
import { buildPaper, caseStudy, concept } from "./types";

const PAYROLL = "Payroll";
const STATUTORY = "Statutory compliance";
const EXCEL = "Excel";
const WRITING = "Clear writing";
const PRIVACY = "Handling information";

export const JUNIOR_PAYROLL = buildPaper("junior-payroll", "Payroll, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: PAYROLL, topic: 0, prompt: "An employee earns 40,000 rupees gross. This month's deductions are 1,800 for provident fund, 200 for professional tax and 1,500 for income tax. The employer adds 1,800 to the provident fund. What reaches the employee's bank?", explanation: "Only the employee's own deductions come off: 1,800, 200 and 1,500, which is 3,500. The employer's share is paid on top and never touches the net pay." },
    [["36,500 rupees", "Separates the employee's share from the employer's"]],
    [
      ["34,700 rupees", "Takes the employer's share from the employee as well"],
      ["38,300 rupees", "Adds the employer's share to the pay"],
      ["38,000 rupees", "Leaves the income tax out"],
    ]
  ),
  concept(
    { skill: PAYROLL, topic: 0, prompt: "The company pays by a 30-day month. An employee on 45,000 rupees took three days of unpaid leave. What is the gross pay for the month?", explanation: "A day is worth 45,000 divided by 30, which is 1,500. Three days are 4,500, so 40,500 is left." },
    [["40,500 rupees", "Works from the value of a day"]],
    [
      ["43,500 rupees", "Takes off one day"],
      ["42,000 rupees", "Takes off a thousand for each day"],
      ["39,808 rupees", "Divides by 26 days, which is not this company's rule"],
    ]
  ),
  concept(
    { skill: PAYROLL, topic: 1, prompt: "A new colleague joins on 16 June at 60,000 rupees a month. Pay is by calendar days. What is June's gross pay?", explanation: "From the 16th to the 30th, both included, is 15 days of 30. That is half of the month." },
    [["30,000 rupees", "Counts both the first and the last day"]],
    [
      ["28,000 rupees", "Leaves the joining day out"],
      ["32,000 rupees", "Counts the day before joining"],
      ["60,000 rupees", "Pays the whole month to somebody who joined in the middle"],
    ]
  ),
  concept(
    { skill: STATUTORY, topic: 1, prompt: "Income tax has been deducted from May's salaries and is in the company's bank account. How should this money be seen?", explanation: "It was the employees' money and is now owed to the government. It has a due date and is not there for the company to use." },
    [["As owed to the government and paid over by the due date", "Knows whose money it is"]],
    [
      ["As a reserve the company may use until the end of the year, when tax returns are due", "Treats other people's money as a loan"],
      ["As income of the company for May", "Counts a debt as income"],
      ["As something each employee pays over on their own", "Moves the employer's duty to the employee"],
    ]
  ),
  concept(
    { skill: STATUTORY, topic: 1, prompt: "Overtime must be paid at twice the ordinary hourly rate. A worker earns 120 rupees an hour and worked six extra hours. What is the overtime pay?", explanation: "Twice 120 is 240 for each hour. Six hours make 1,440." },
    [["1,440 rupees", "Applies the rate to the extra hours only"]],
    [
      ["720 rupees", "Pays overtime at the ordinary rate"],
      ["2,160 rupees", "Adds the ordinary hour a second time"],
      ["1,080 rupees", "Uses one and a half times the rate"],
    ]
  ),
  concept(
    { skill: EXCEL, topic: 0, prompt: "Column B holds the plant, column C the month and column D the overtime hours. Which formula gives the hours for plant P2 in May?", explanation: "`SUMIFS` adds the hours in the rows where both conditions are met. `COUNTIFS` would only count those rows." },
    [["`=SUMIFS(D:D, B:B, \"P2\", C:C, \"May\")`", "Can total by two conditions at once"]],
    [
      ["`=COUNTIFS(B:B, \"P2\", C:C, \"May\")`", "Counts the entries instead of adding the hours"],
      ["`=SUMIF(B:B, \"P2\", D:D) + SUMIF(C:C, \"May\", D:D)`", "Adds two totals that overlap"],
      ["`=SUM(D:D)`", "Adds every plant and every month"],
    ]
  ),
  concept(
    { skill: EXCEL, topic: 0, prompt: "You look up bank accounts by the employee's name, and one person gets somebody else's account. What are likely reasons?", explanation: "A name is not unique, and a lookup that is allowed to find the nearest match returns a neighbour. The employee number and an exact match remove both." },
    [
      ["Two employees have the same name", "Knows that a name does not identify a person"],
      ["The lookup may return the nearest match and not only an exact one", "Knows how a lookup goes wrong without an error"],
    ],
    [
      ["The sheet has more than 500 rows", "Blames the size of the list"],
      ["The account column is formatted as text, which it should be", "Suspects the one thing that is right"],
    ]
  ),
  concept(
    { skill: PAYROLL, topic: 1, prompt: "Which checks find the most serious mistakes before the salaries are released?", explanation: "The total against last month shows whether something large is wrong. Joiners and leavers are where people are paid wrongly or not at all." },
    [
      ["Compare the net total with last month and explain the change", "Starts with the figure that shows large mistakes"],
      ["Check that every joiner is paid and every leaver is stopped", "Looks where payroll most often goes wrong"],
    ],
    [
      ["Check that the logo is printed on every payslip", "Checks how it looks"],
      ["Check your own payslip, since the same formula is used for everybody else", "Takes one simple case as proof for all"],
    ]
  ),
  concept(
    {
      skill: PAYROLL, topic: 2, prompt: "The table compares two months. Nobody has reported a change. Whose pay do you look into first?",
      code: { language: "plaintext", text: `Employee   May net   June net   Note
E-104       38,200     38,200
E-118       41,500     83,000
E-131       29,900     28,400    1 day unpaid leave
E-140       52,700     53,900    Overtime 4 hours` },
      explanation: "E-118 has exactly twice the pay with no reason given, which looks like a double entry. The other changes are small and explained.",
    },
    [["E-118, because the pay doubled with no reason", "Sees both the size of a change and the missing reason"]],
    [
      ["E-131, because the pay went down", "Follows a change that is explained"],
      ["E-104, because nothing changed from one month to the next", "Suspects what is normal"],
      ["E-140, because overtime always needs a check", "Applies a habit and misses the larger sign"],
    ]
  ),
  concept(
    { skill: PRIVACY, topic: 2, prompt: "A manager asks for the whole payroll file to check the overtime of his team of eight. What do you send?", explanation: "He needs his team's hours and nothing else. The file holds everybody's pay and bank accounts." },
    [["The overtime hours of his eight people", "Gives what is needed and no more"]],
    [
      ["The whole file, with a request to look only at his own team's rows", "Hands over what he should not see and hopes"],
      ["The whole file with a password", "Protects the way there and not the contents"],
      ["Nothing, because payroll is confidential", "Is safe and stops his proper work"],
    ]
  ),
  concept(
    { skill: PAYROLL, topic: 1, prompt: "A raise of 5,000 rupees a month applies from April and reaches payroll in June. April and May were paid at the old rate. How much more is June's gross than May's?", explanation: "June itself carries the raise, 5,000, and the arrears for April and May add 10,000." },
    [["15,000 rupees", "Remembers the month itself and the two behind it"]],
    [
      ["10,000 rupees", "Pays the arrears and forgets June"],
      ["5,000 rupees", "Forgets the arrears"],
      ["20,000 rupees", "Counts a month too many"],
    ]
  ),
  concept(
    { skill: PAYROLL, topic: 0, prompt: "An employee's last working day is 18 July. What belongs in the final settlement?", explanation: "The settlement covers what is owed on both sides up to the last day: worked days, leave that the policy pays out, and what the employee still owes." },
    [
      ["Salary up to 18 July", "Pays the days worked"],
      ["Unused leave that the policy pays out", "Knows that owed leave is part of it"],
    ],
    [
      ["Salary to 31 July, because the month has already begun", "Pays days that were not worked"],
      ["The raise planned for October", "Pays something that never came due"],
    ]
  ),
  concept(
    { skill: "Planning the month", topic: 3, prompt: "Salaries are paid on the last working day. Why does payroll ask for overtime and leave by the 22nd?", explanation: "The days between are for entering, checking, correcting and approving. Without them, the first mistake is found by the employee." },
    [["To have time to check and correct before the money leaves", "Understands what the days in between are for"]],
    [
      ["Because the bank needs nine days to move money from one account to another", "Gives a reason that is not so"],
      ["To discourage late requests for overtime", "Sees a rule as a punishment"],
      ["Because leave after the 22nd is never paid", "Turns a cut-off into a loss for the employee"],
    ]
  ),
  concept(
    { skill: WRITING, topic: 3, prompt: "Riya writes, \"My salary is 3,000 less this month. Why?\" Which reply helps her most?", explanation: "It names the reason and the figures, shows where to see them and says what to do if the reason is wrong." },
    [["\"Two days in June were unpaid leave, 1,500 each. If the 12th and 13th should be paid leave, tell me and I will correct it.\"", "Gives the reason, the sum and the way to put it right"]],
    [
      ["\"Your salary has been processed as per the attendance data that was received from your department for the relevant period and duly verified.\"", "Sounds official and explains nothing"],
      ["\"Please check with your manager.\"", "Sends her away with the question"],
      ["\"It is correct.\"", "Answers without a reason"],
    ]
  ),
  concept(
    { skill: STATUTORY, topic: 2, prompt: "The provident fund payment is due on the 15th. On the 14th you see that three new joiners have no fund account number yet. What protects the company and the three best?", explanation: "The payment for everybody else must not be late because of three people. Theirs follows as soon as the numbers are there, and the delay is known." },
    [["Pay on time for the rest, and get the three numbers today for a separate payment", "Limits the delay to the three"]],
    [
      ["Hold the whole payment until all three numbers are there, so that it is complete and correct", "Makes everybody late for three"],
      ["Leave the three out and take it up again next year", "Lets their savings go missing"],
      ["Enter the three under another employee's number", "Puts one person's money in another's account"],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-payroll-overtime",
    "Thirty-seven people without overtime",
    "Salaries are paid tomorrow. The bank file must be sent by 5 pm today. At 1 pm the Hosur plant calls: the overtime of 37 workers was never sent to you. It comes to about 1,900 rupees each. The other 412 employees are checked and ready.\n\nThe plant can send the hours by 3 pm. Entering and checking them takes about an hour and a half.",
    [
      {
        skill: PAYROLL, topic: 1, prompt: "It is 1:10 pm. What do you decide?",
        explanation: "There is time if the hours come by 3 pm. Planning for the case that they do not protects the 412 others.",
        options: [
          ["strongest", "Ask for the hours by 3 pm, and send the file without them at 5 pm if they come later", "Uses the time there is and protects everybody else"],
          ["acceptable", "Send the file as it is now, and pay the 37 their overtime in a separate file next week", "Safe for everybody else, and gives up a chance to be right"],
          ["weak", "Wait for the hours, however long that takes", "Puts 449 salaries at risk for 37"],
          ["harmful", "Enter 1,900 for each of the 37, since that is the average", "Pays wages that nobody worked out"],
        ],
      },
      {
        skill: EXCEL, topic: 0, prompt: "The hours arrive at 2:50 pm. You enter them. Which check do you make before you send the file?",
        explanation: "The plant's own total is a second route to the same figure. If the two agree, a missing row or a wrong digit is unlikely.",
        options: [
          ["strongest", "Compare the total hours and the number of people with the plant's own totals", "Checks with a figure from a second source"],
          ["acceptable", "Read your entries once more against the plant's sheet, from the first line to the last", "Finds most slips and takes longer"],
          ["weak", "Look at whether the file opens without an error", "Checks the file and not the pay"],
          ["harmful", "Send it, since the plant is sure to complain if something is wrong", "Leaves the check to the people who are paid"],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "At 4:30 pm it is clear that two of the 37 have hours that cannot be right, such as 31 hours in one day. What do you do about the two?",
        explanation: "Paying a figure you know is wrong creates a second correction. Telling the two and the plant today means that nobody finds out from the payslip.",
        options: [
          ["strongest", "Pay their salary without overtime, tell both today, and pay it once the plant has corrected the hours", "Pays what is sure and warns them beforehand"],
          ["acceptable", "Leave the two without overtime and tell the plant to expect questions from them", "Right in the pay, and the two hear nothing"],
          ["weak", "Change 31 hours to 3, which is probably what was meant", "Corrects somebody's wages by a guess"],
          ["harmful", "Pay 31 hours, because that is what the plant sent", "Passes on what cannot be true"],
        ],
      },
      {
        skill: "Improving the work", topic: 3, prompt: "How do you make sure that a whole plant cannot be missing again?",
        explanation: "A list of what is expected shows a gap on the 22nd. A reminder to everyone does not show who has not answered.",
        options: [
          ["strongest", "Tick off each plant on the 22nd, and call the ones that have sent nothing", "Sees what is missing while there is time"],
          ["acceptable", "Send every plant a reminder on the 20th of each month to hand in overtime and leave on time", "Helps, and does not show who forgot"],
          ["weak", "Ask Hosur to be more careful next month", "Asks for care from one plant only"],
          ["harmful", "Pay no overtime to plants that are late", "Punishes the workers for the office"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-payroll-overpaid",
    "A raise entered twice",
    "In August you find that eight people have had the same raise entered twice since June. Each was paid 4,000 rupees too much for two months, 8,000 in all. None of them has asked about it. One of them, Joseph, is on sick leave and his wife is not working.",
    [
      {
        skill: PAYROLL, topic: 1, prompt: "What do you do first?",
        explanation: "Correcting the rate stops the error from growing. The recovery needs a decision from the person responsible, and that person needs the full picture.",
        options: [
          ["strongest", "Correct the rate for August, and tell your lead who was overpaid, by how much and why", "Stops it and reports it whole"],
          ["acceptable", "Tell your lead about it and wait for a decision before you change anything in the sheet", "Reports it, while August may go wrong as well"],
          ["weak", "Correct August and mention June and July if somebody asks", "Repairs the future and hides the past"],
          ["harmful", "Take 8,000 from each of the eight in August", "Cuts pay without a word or a decision"],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "Your lead decides that the money is to be returned. How should the eight hear about it?",
        explanation: "The mistake was the company's. A personal message with the figures, an apology and a choice of how to repay is fair and is likely to work.",
        options: [
          ["strongest", "A message to each with the amount, an apology and a choice of paying it back over some months", "Is clear, owns the mistake and leaves room"],
          ["acceptable", "A message to each with the amount and the date on which it will be taken from the salary", "Clear, and leaves them no say"],
          ["weak", "A line on the August payslip that reads \"Adjustment\"", "Lets them find out for themselves"],
          ["harmful", "One email to all eight with every name and amount in a table", "Shows eight people each other's pay"],
        ],
      },
      {
        skill: "Judgement", topic: 3, prompt: "Joseph writes that he cannot spare 8,000 rupees this year. What do you do?",
        explanation: "You cannot waive the money, and you can bring his case to someone who can. Doing it quickly and telling him so takes the worry out of it.",
        options: [
          ["strongest", "Pause his recovery, take his case to your lead and HR, and tell him when he will hear", "Uses the room you have and brings in who decides"],
          ["acceptable", "Offer him the longest period the company allows for repayments and enter it", "Helps within the rules and misses that more may be possible"],
          ["weak", "Explain that the same rule has to apply to all eight people, whatever their situation may be", "Hides behind equal treatment"],
          ["harmful", "Promise him that he can keep the money", "Gives away what is not yours to give"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-payroll-notice",
    "A letter from the fund office",
    "A letter from the provident fund office says that the payment for March was 61,000 rupees short. It asks for an answer in ten days. Your sheet for March shows the right total. The bank statement shows two payments that together are 61,000 less than the sheet.",
    [
      {
        skill: STATUTORY, topic: 1, prompt: "What does this tell you, and what do you check?",
        explanation: "The amount was worked out correctly and not all of it was paid. A third payment that failed or was never sent is the thing to look for.",
        options: [
          ["strongest", "The sum was right and part was not paid. Look for a third payment that failed in March.", "Reads the evidence and follows it"],
          ["acceptable", "Something went wrong in March. Work out the whole month again from the attendance.", "Will not find an error in the sheet, and rules it out"],
          ["weak", "The fund office has made a mistake. Send them the sheet.", "Ignores what the bank statement shows"],
          ["harmful", "Change the March sheet so that it shows what was paid, and send that as the explanation", "Alters the record to fit the error"],
        ],
      },
      {
        skill: STATUTORY, topic: 2, prompt: "You find it: a payment of 61,000 was returned by the bank in April and nobody noticed. What happens next?",
        explanation: "The money is owed to the employees' accounts and a late payment costs more each day. Paying and answering at the same time closes it.",
        options: [
          ["strongest", "Tell your lead today, pay the 61,000 with any interest due, and answer the letter with proof", "Repairs it, and answers with evidence"],
          ["acceptable", "Tell your lead, and prepare an answer to the letter that explains in detail what happened in April", "Open about it, with the money still unpaid"],
          ["weak", "Add the 61,000 to next month's payment without a comment", "Pays it and leaves the letter unanswered"],
          ["harmful", "Wait until the tenth day, since that is what the letter allows", "Uses the time to let the cost grow"],
        ],
      },
      {
        skill: "Improving the work", topic: 3, prompt: "What would have shown the returned payment in April?",
        explanation: "The bank already knew. Comparing what was meant to be paid with what stayed paid, a few days after each payment, brings it to light.",
        options: [
          ["strongest", "Checking the bank statement three days after each statutory payment and ticking it off", "Checks the result and not only the instruction"],
          ["acceptable", "Asking the bank to send an email to the team whenever a payment is returned", "Good, if somebody reads the email"],
          ["weak", "Making the payment two days earlier", "Gives time and still nobody looks"],
          ["harmful", "Keeping the fund office's letters in a separate folder", "Files the problem away"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-payroll-wrong-list",
    "Sent to the wrong list",
    "At 5:40 pm you send the July pay register to `payroll-team`. A minute later you see that the address was `plant-team`, a list of 60 people. The file holds names, salaries and bank accounts of 449 employees and has no password.",
    [
      {
        skill: PRIVACY, topic: 2, prompt: "What do you do in the next ten minutes?",
        explanation: "Every minute more people may open it. IT can take the message back from the mailboxes and your lead has to know at once.",
        options: [
          ["strongest", "Call IT to remove it from the mailboxes, and tell your lead at once", "Acts on the harm and does not carry it alone"],
          ["acceptable", "Write to the list and ask all 60 people to delete the message without opening the file", "Tries to stop it, and also points to it"],
          ["weak", "Use the recall button and see tomorrow whether it worked", "Trusts a function that often fails"],
          ["harmful", "Say nothing and hope that nobody opens it", "Leaves 449 people exposed without knowing"],
        ],
      },
      {
        skill: PRIVACY, topic: 3, prompt: "IT removed the message. Nine people had opened it. What should change?",
        explanation: "A file that never travels by email cannot go to the wrong list. A password and a pause help only when somebody remembers them.",
        options: [
          ["strongest", "Keep the register in a folder that only payroll can open, and send a link", "Removes the way the mistake can happen"],
          ["acceptable", "Put a password on every register before it is sent, and send the password separately", "Makes the same slip less harmful"],
          ["weak", "Read the address twice before sending", "Relies on the care that just failed"],
          ["harmful", "Rename the list so that it looks less like yours, and tell nobody about the nine", "Treats the name and hides the rest"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-payroll-left",
    "Still on the list",
    "While checking June's bank file you see Anil Rao, who left in March. He was paid in April and May, 34,000 rupees each time. His bank account was changed on 2 April. His old supervisor sends the attendance for that team and has marked him present every day.",
    [
      {
        skill: "Integrity", topic: 2, prompt: "What do you do?",
        explanation: "The new account and the attendance suggest that this may not be a slip. It has to be looked into by someone outside the team, before those involved are warned.",
        options: [
          ["strongest", "Stop his June pay and tell only your lead, with the dates and the change of account", "Stops the loss and keeps it quiet and factual"],
          ["acceptable", "Stop his June pay and ask HR to confirm when he left", "Stops the loss and leaves out the worrying part"],
          ["weak", "Ask the supervisor why Anil is still marked as present before you do anything else", "Warns the person who may be involved"],
          ["harmful", "Take him off the list and leave April and May as they are", "Makes 68,000 rupees disappear from view"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-payroll-favour",
    "A favour for a friend",
    "A colleague from sales asks you to show his bonus as \"travel refund\" on the July payslip, so that he pays less tax. He says that the company pays the same amount either way and that others have done it before.",
    [
      {
        skill: STATUTORY, topic: 3, prompt: "What do you answer?",
        explanation: "A bonus is pay and is taxed as pay. Calling it a refund makes a false record in the company's name and his.",
        options: [
          ["strongest", "No, it is a bonus and must be shown as one. You can show him how the tax on it is worked out.", "Refuses clearly and stays helpful"],
          ["acceptable", "No, and he should ask his manager if he has any questions about how his bonus is paid or taxed", "Refuses and leaves him with the question"],
          ["weak", "You will think about it and let him know", "Leaves a door open that should be closed"],
          ["harmful", "Yes, if he brings some travel receipts that add up to the same amount as the bonus", "Helps to make a false claim look real"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-payroll-formula",
    "The sheet nobody understands",
    "The salary sheet was built by someone who left. One column, `Adj2`, changes the net pay of 23 people by small amounts. Nobody knows why. Your lead asks you to simplify the sheet before August.",
    [
      {
        skill: EXCEL, topic: 3, prompt: "How do you deal with `Adj2`?",
        explanation: "It may be a mistake or something people are owed. Finding out what the 23 have in common answers that without touching anyone's pay.",
        options: [
          ["strongest", "Find out what the 23 have in common, ask HR about it, and change it only then", "Understands first and changes second"],
          ["acceptable", "Leave the column as it is and write a note beside it that says nobody knows its purpose", "Harms nobody and leaves the question open"],
          ["weak", "Ask the 23 people whether they know why their pay is adjusted", "Worries people with a question they cannot answer"],
          ["harmful", "Delete it, since a sheet should have nothing in it that cannot be explained", "Changes 23 people's pay to tidy a sheet"],
        ],
      },
    ]
  ),
]);
