// Junior payroll: working out pay, the statutory payments that go with it,
// the sheet behind it and the people it reaches. Fifteen conceptual and
// fifteen case questions. Every rate a question needs is in the question.
import { buildPaper, caseStudy, concept } from "./types";

const PAYROLL = "Payroll";
const STATUTORY = "Statutory compliance";
const EXCEL = "Excel";
const WRITING = "Clear writing";
const PRIVACY = "Handling information";

// ── Conceptual ───────────────────────────────────────────────────────────

export const NET_PAY = concept(
  { skill: PAYROLL, topic: 0, prompt: "An employee earns 40,000 rupees gross. This month's deductions are 1,800 for provident fund, 200 for professional tax and 1,500 for income tax. The employer adds 1,800 to the provident fund. What reaches the employee's bank?", when: "asked what reaches the bank after the employee's own deductions", ask: "How would you explain to a new colleague why the net pay is lower than the gross?", explanation: "Only the employee's own deductions come off: 1,800, 200 and 1,500, which is 3,500. The employer's share is paid on top and never touches the net pay." },
  [["36,500 rupees", "took off only what the employee has to bear", "The payslip is right, and the employer's share stays a cost of the company."]],
  [
    ["34,700 rupees", "took the employer's share off the pay as well", "The employee would pay a contribution that the company owes."],
    ["38,300 rupees", "added the employer's share to the pay", "Money meant for the savings fund would go out as salary."],
    ["38,000 rupees", "left the income tax out of the deductions", "The shortfall would be taken from the employee later in one painful sum."],
  ]
);

export const UNPAID_LEAVE = concept(
  { skill: PAYROLL, topic: 0, prompt: "The company pays by a 30-day month. An employee on 45,000 rupees took three days of unpaid leave. What is the gross pay for the month?", when: "asked to take unpaid leave off a monthly salary", ask: "Explain how you work out a deduction for leave, step by step.", explanation: "A day is worth 45,000 divided by 30, which is 1,500. Three days are 4,500, so 40,500 is left." },
  [["40,500 rupees", "worked out the value of one day and took off each day of leave", "The deduction can be shown to the employee in a single line."]],
  [
    ["43,500 rupees", "took off one day in place of all of them", "The company would pay for days that were not worked."],
    ["42,000 rupees", "took off a round sum for every day", "The round sum fits no salary, so each payslip would be wrong in its own way."],
    ["39,808 rupees", "divided by working days against the company's rule", "Two people with equal leave could be treated differently by two clerks."],
  ]
);

export const MID_MONTH_JOINER = concept(
  { skill: PAYROLL, topic: 1, prompt: "A new colleague joins on 16 June at 60,000 rupees a month. Pay is by calendar days. What is June's gross pay?", when: "asked for the first pay of somebody joining in the middle of a month", ask: "Which cases in a pay run do you work out by hand to be sure, and why?", explanation: "From the 16th to the 30th, both included, is 15 days of 30. That is half of the month." },
  [["30,000 rupees", "counted the joining day and paid for exactly the days employed", "A new colleague's first payslip is right, which is a good first impression."]],
  [
    ["28,000 rupees", "left the joining day out of the count", "The very first payslip would be short by a day's pay."],
    ["32,000 rupees", "counted a day before the start", "The company would pay for a day before the contract began."],
    ["60,000 rupees", "paid the entire month in full", "The extra would have to be asked back from somebody who has only just arrived."],
  ]
);

export const TAX_HELD = concept(
  { skill: STATUTORY, topic: 1, prompt: "Income tax has been deducted from May's salaries and is in the company's bank account. How should this money be seen?", when: "asked how to regard income tax already taken from salaries", ask: "What would you do if you were asked to delay a tax payment to help the company's cash?", explanation: "It was the employees' money and is now owed to the government. It has a due date and is not there for the company to use." },
  [["As owed to the government and paid over by the due date", "regarded it as owed to the government by a fixed date", "Employees' tax arrives on time and the company risks no penalty."]],
  [
    ["As a reserve the company may use until the end of the year, when tax returns are due", "regarded it as a reserve for the company to use", "On the due date the money might be gone, and it was never the company's."],
    ["As income of the company for May", "regarded it as income of the month", "Profit would include money that has to be handed over."],
    ["As something each employee pays over on their own", "left it to every employee to pay over", "Employees would be chased for tax that was already taken from them."],
  ]
);

export const OVERTIME_PAY = concept(
  { skill: STATUTORY, topic: 1, prompt: "Overtime must be paid at twice the ordinary hourly rate. A worker earns 120 rupees an hour and worked six extra hours. What is the overtime pay?", when: "asked to work out overtime at double the ordinary rate", ask: "Tell us how you make sure that overtime is paid at the right rate.", explanation: "Twice 120 is 240 for each hour. Six hours make 1,440." },
  [["1,440 rupees", "applied double the rate to the extra hours only", "The worker gets what the law promises, without a complaint or a correction."]],
  [
    ["720 rupees", "paid the extra hours at the ordinary rate", "Workers would receive half of what is due, and the company would break the rule."],
    ["2,160 rupees", "added the ordinary hour a second time on top", "Every extra hour would cost the company three times the rate."],
    ["1,080 rupees", "used a rate of one and a half", "A rule from somewhere else would leave these workers short."],
  ]
);

export const HOURS_FORMULA = concept(
  { skill: EXCEL, topic: 0, prompt: "Column B holds the plant, column C the month and column D the overtime hours. Which formula gives the hours for plant P2 in May?", when: "asked to total overtime hours for one plant in one month", ask: "Which formula in your sheets would be hardest to replace by hand?", explanation: "`SUMIFS` adds the hours in the rows where both conditions are met. `COUNTIFS` would only count those rows." },
  [["`=SUMIFS(D:D, B:B, \"P2\", C:C, \"May\")`", "added the hours where both plant and month matched", "The total can be set beside the plant's own figure within seconds."]],
  [
    ["`=COUNTIFS(B:B, \"P2\", C:C, \"May\")`", "counted the matching rows and not the hours", "A long night shift would count the same as a single hour."],
    ["`=SUMIF(B:B, \"P2\", D:D) + SUMIF(C:C, \"May\", D:D)`", "added a plant total to a month total", "Hours that fit both would be in twice, along with many that fit only one."],
    ["`=SUM(D:D)`", "added up the complete column of hours", "One plant would be billed for the hours of all of them."],
  ]
);

export const WRONG_ACCOUNT = concept(
  { skill: EXCEL, topic: 0, prompt: "You look up bank accounts by the employee's name, and one person gets somebody else's account. What are likely reasons?", when: "asked why a lookup by name returned another person's bank account", ask: "How do you make sure that a payment goes to the right person?", explanation: "A name is not unique, and a lookup that is allowed to find the nearest match returns a neighbour. The employee number and an exact match remove both." },
  [
    ["Two employees have the same name", "thought of two employees who share a name", "Using the employee number instead keeps a salary from going to a namesake."],
    ["The lookup may return the nearest match and not only an exact one", "thought of a lookup that accepts the nearest match", "Asking for exact matches turns a silent mistake into a visible gap."],
  ],
  [
    ["The sheet has more than 500 rows", "blamed the length of the list", "Lists of any length can be searched, so the wrong account would stay."],
    ["The account column is formatted as text, which it should be", "blamed the text format of the account column", "Changing it could remove leading zeros and spoil accounts that were right."],
  ]
);

export const BEFORE_RELEASE = concept(
  { skill: PAYROLL, topic: 1, prompt: "Which checks find the most serious mistakes before the salaries are released?", when: "asked which checks matter most before salaries are released", ask: "What is the last thing you check before money goes out?", explanation: "The total against last month shows whether something large is wrong. Joiners and leavers are where people are paid wrongly or not at all." },
  [
    ["Compare the net total with last month and explain the change", "compared the net total with last month and explained the change", "One figure reveals a large mistake while it can still be stopped."],
    ["Check that every joiner is paid and every leaver is stopped", "checked that joiners are paid and leavers are not", "The two groups that go wrong most often are settled before anybody is hurt."],
  ],
  [
    ["Check that the logo is printed on every payslip", "checked the logo on the payslips", "The payslips would look fine and could still carry wrong amounts."],
    ["Check your own payslip, since the same formula is used for everybody else", "took one simple payslip as proof for all", "A plain salary proves nothing about overtime, leave or arrears."],
  ]
);

export const DOUBLED_PAY = concept(
  {
    skill: PAYROLL, topic: 2, prompt: "The table compares two months. Nobody has reported a change. Whose pay do you look into first?",
    code: { language: "plaintext", text: `Employee   May net   June net   Note
E-104       38,200     38,200
E-118       41,500     83,000
E-131       29,900     28,400    1 day unpaid leave
E-140       52,700     53,900    Overtime 4 hours` },
    when: "asked whose pay looks suspicious in a comparison of two months",
    ask: "Which change in a pay list would make you stop the run?",
    explanation: "E-118 has exactly twice the pay with no reason given, which looks like a double entry. The other changes are small and explained.",
  },
  [["E-118, because the pay doubled with no reason", "picked the pay that had doubled without a reason", "A double entry is caught before a large sum has to be asked back."]],
  [
    ["E-131, because the pay went down", "picked the pay that fell after a day of leave", "An explained change would get attention while a doubled salary went out."],
    ["E-104, because nothing changed from one month to the next", "picked the pay that had not changed at all", "A steady salary is the normal case, so the search would find nothing."],
    ["E-140, because overtime always needs a check", "picked the pay with a few hours of overtime", "A small, explained rise would hide the far larger one beside it."],
  ]
);

export const WHOLE_FILE = concept(
  { skill: PRIVACY, topic: 2, prompt: "A manager asks for the whole payroll file to check the overtime of his team of eight. What do you send?", when: "asked for the full payroll file by a manager checking overtime", ask: "Somebody senior asks for more data than the task needs. What do you say?", explanation: "He needs his team's hours and nothing else. The file holds everybody's pay and bank accounts." },
  [["The overtime hours of his eight people", "sent only the overtime hours of that team", "The manager can do the check, and no other salary is seen."]],
  [
    ["The whole file, with a request to look only at his own team's rows", "sent everything and asked the manager to look at one team", "Every salary in the company would depend on one person's restraint."],
    ["The whole file with a password", "sent the full file behind a password", "The password would keep strangers out and still show the manager everything."],
    ["Nothing, because payroll is confidential", "refused because payroll data is confidential", "The data is safe, but overtime would go unchecked by the person who knows it."],
  ]
);

export const LATE_RAISE = concept(
  { skill: PAYROLL, topic: 1, prompt: "A raise of 5,000 rupees a month applies from April and reaches payroll in June. April and May were paid at the old rate. How much more is June's gross than May's?", when: "asked for the effect of a raise that reaches payroll two months late", ask: "How do you explain arrears to somebody whose payslip suddenly looks different?", explanation: "June itself carries the raise, 5,000, and the arrears for April and May add 10,000." },
  [["15,000 rupees", "counted the raise for the month itself and the two before it", "The employee receives all that was promised, in one payment that can be explained."]],
  [
    ["10,000 rupees", "paid the arrears and forgot the current month", "The employee would be short again on the day the mistake was meant to end."],
    ["5,000 rupees", "paid the raise and forgot the arrears", "Two months of a promised raise would silently disappear."],
    ["20,000 rupees", "counted one month more than was owed", "The company would have to ask for money back after an apology."],
  ]
);

export const LAST_DAY = concept(
  { skill: PAYROLL, topic: 0, prompt: "An employee's last working day is 18 July. What belongs in the final settlement?", when: "asked what belongs in the final settlement of a person leaving", ask: "What do you go through when somebody leaves the company?", explanation: "The settlement covers what is owed on both sides up to the last day: worked days, leave that the policy pays out, and what the employee still owes." },
  [
    ["Salary up to 18 July", "included pay up to the last working day", "The person leaves with what was earned, and no dispute follows."],
    ["Unused leave that the policy pays out", "included the unused leave that the policy pays out", "A sum that is easily forgotten is paid without the person having to ask."],
  ],
  [
    ["Salary to 31 July, because the month has already begun", "included pay to the end of the month", "Days nobody worked would be paid and hard to recover from a former employee."],
    ["The raise planned for October", "included a raise planned for later in the year", "A promise for the future would be paid to somebody who will not be there."],
  ]
);

export const EARLY_CUT_OFF = concept(
  { skill: "Planning the month", topic: 3, prompt: "Salaries are paid on the last working day. Why does payroll ask for overtime and leave by the 22nd?", when: "asked why overtime and leave are due days before salaries go out", ask: "What happens in your week between the cut-off and the payday?", explanation: "The days between are for entering, checking, correcting and approving. Without them, the first mistake is found by the employee." },
  [["To have time to check and correct before the money leaves", "named the time needed to check and correct", "Errors are found at a desk and not on somebody's bank statement."]],
  [
    ["Because the bank needs nine days to move money from one account to another", "blamed the speed of bank transfers", "Colleagues would plan around a reason that is not true."],
    ["To discourage late requests for overtime", "saw it as a way to discourage late requests", "People would hear a punishment where there is only a need for time."],
    ["Because leave after the 22nd is never paid", "thought that later leave is never paid", "An employee could be told that a day's pay is lost when it only moves a month."],
  ]
);

export const WHY_LESS = concept(
  { skill: WRITING, topic: 3, prompt: "Riya writes, \"My salary is 3,000 less this month. Why?\" Which reply helps her most?", when: "asked by an employee why the salary is lower than usual", ask: "Tell us how you answered somebody who was upset about their pay.", explanation: "It names the reason and the figures, shows where to see them and says what to do if the reason is wrong." },
  [["\"Two days in June were unpaid leave, 1,500 each. If the 12th and 13th should be paid leave, tell me and I will correct it.\"", "gave the reason, the sum and a way to correct it", "The matter is settled in one message, even if the leave was entered wrongly."]],
  [
    ["\"Your salary has been processed as per the attendance data that was received from your department for the relevant period and duly checked.\"", "answered in official words without a reason", "The employee would write again, and with less patience."],
    ["\"Please check with your manager.\"", "sent the employee to the manager", "The manager cannot see the calculation and would send the question back."],
    ["\"It is correct.\"", "answered only that the pay was correct", "The worry about the missing money would remain."],
  ]
);

export const FUND_NUMBERS = concept(
  { skill: STATUTORY, topic: 2, prompt: "The provident fund payment is due on the 15th. On the 14th you see that three new joiners have no fund account number yet. What protects the company and the three best?", when: "asked how to pay the fund in time with three account numbers missing", ask: "Tell us about a deadline you kept although not everything was ready.", explanation: "The payment for everybody else must not be late because of three people. Theirs follows as soon as the numbers are there, and the delay is known." },
  [["Pay on time for the rest, and get the three numbers today for a separate payment", "paid for everybody else in time and chased the three numbers that day", "Nearly all savings arrive on the due date, and three follow within days."]],
  [
    ["Hold the whole payment until all three numbers are there, so that it is complete and correct", "held the full payment until it was complete", "The company would pay a penalty for all because of three."],
    ["Leave the three out and take it up again next year", "left the three for the next year", "Three new colleagues would lose a year of savings and interest."],
    ["Enter the three under another employee's number", "used another employee's number for the three", "Untangling mixed savings can take months, and it looks like fraud."],
  ]
);

// ── Case studies ─────────────────────────────────────────────────────────

export const MISSING_PLANT = caseStudy(
  "junior-payroll-overtime",
  "Thirty-seven people without overtime",
  "Salaries are paid tomorrow. The bank file must be sent by 5 pm today. At 1 pm the Hosur plant calls: the overtime of 37 workers was never sent to you. It comes to about 1,900 rupees each. The other 412 employees are checked and ready.\n\nThe plant can send the hours by 3 pm. Entering and checking them takes about an hour and a half.",
  [
    {
      skill: PAYROLL, topic: 1, prompt: "It is 1:10 pm. What do you decide?",
      when: "with one plant's overtime missing hours before the bank file is due",
      ask: "How do you decide between waiting for data and going ahead without it?",
      explanation: "There is time if the hours come by 3 pm. Planning for the case that they do not protects the 412 others.",
      options: [
        ["strongest", "Ask for the hours by 3 pm, and send the file without them at 5 pm if they come later", "set a time for the hours and planned to send the file regardless", "The workers have a fair chance of full pay, and nobody else is put at risk."],
        ["acceptable", "Send the file as it is now, and pay the 37 their overtime in a separate file next week", "sent the file at once and planned a second one for the overtime", "Most people are safe, but the workers wait although there was still time."],
        ["weak", "Wait for the hours, however long that takes", "waited for the hours without a limit", "Every salary in the company could be late because of one plant."],
        ["harmful", "Enter 1,900 for each of the 37, since that is the average", "entered an average for each worker", "Some would be paid too much and some too little, with no record to explain it."],
      ],
    },
    {
      skill: EXCEL, topic: 0, prompt: "The hours arrive at 2:50 pm. You enter them. Which check do you make before you send the file?",
      when: "with late hours entered by hand and little time before the bank deadline",
      ask: "Which second source do you use to check your own entries?",
      explanation: "The plant's own total is a second route to the same figure. If the two agree, a missing row or a wrong digit is unlikely.",
      options: [
        ["strongest", "Compare the total hours and the number of people with the plant's own totals", "compared hours and people with the plant's own totals", "A skipped line or a wrong digit shows at once, and time remains to correct it."],
        ["acceptable", "Read your entries once more against the plant's sheet, from the first line to the last", "read all entries again from top to bottom", "Most slips would be found, though the clock runs and tired eyes miss some."],
        ["weak", "Look at whether the file opens without an error", "checked only that the file opened", "A file full of wrong amounts opens just as well."],
        ["harmful", "Send it, since the plant is sure to complain if something is wrong", "trusted the plant to complain if needed", "The workers would be the ones to discover the mistake on payday."],
      ],
    },
    {
      skill: WRITING, topic: 2, prompt: "At 4:30 pm it is clear that two of the 37 have hours that cannot be right, such as 31 hours in one day. What do you do about the two?",
      when: "with two workers' hours that cannot possibly be right",
      ask: "What do you do with a figure you know is wrong when time is short?",
      explanation: "Paying a figure you know is wrong creates a second correction. Telling the two and the plant today means that nobody finds out from the payslip.",
      options: [
        ["strongest", "Pay their salary without overtime, tell both today, and pay it once the plant has corrected the hours", "paid their salary, told both that day and left the overtime for a correction", "Their basic pay is safe, and the missing part comes as no surprise."],
        ["acceptable", "Leave the two without overtime and tell the plant to expect questions from them", "left out the overtime and asked the plant to expect questions", "The amount is sound, but the two would learn of it from the bank."],
        ["weak", "Change 31 hours to 3, which is probably what was meant", "shortened the hours to a likelier number", "Wages would rest on a guess that nobody at the plant had confirmed."],
        ["harmful", "Pay 31 hours, because that is what the plant sent", "paid the impossible hours as they were sent", "The company would pay for a day longer than a day and have to reclaim it."],
      ],
    },
    {
      skill: "Ownership", topic: 3, prompt: "How do you make sure that a whole plant cannot be missing again?",
      when: "with the question of how a whole plant could be overlooked",
      ask: "How do you notice that something has not arrived?",
      explanation: "A list of what is expected shows a gap on the 22nd. A reminder to everyone does not show who has not answered.",
      options: [
        ["strongest", "Tick off each plant on the 22nd, and call the ones that have sent nothing", "ticked off each plant on the cut-off day and called the missing ones", "Silence from a plant is noticed a week before payday."],
        ["acceptable", "Send every plant a reminder on the 20th of each month to hand in overtime and leave on time", "sent every plant a reminder beforehand", "Fewer will forget, but nobody would see which one still had."],
        ["weak", "Ask Hosur to be more careful next month", "asked the one plant to take more care", "The next plant to forget would cause the same afternoon again."],
        ["harmful", "Pay no overtime to plants that are late", "refused overtime to plants that report late", "Workers would lose wages for a form their office had forgotten."],
      ],
    },
  ]
);

export const PAID_TOO_MUCH = caseStudy(
  "junior-payroll-overpaid",
  "A raise entered twice",
  "In August you find that eight people have had the same raise entered twice since June. Each was paid 4,000 rupees too much for two months, 8,000 in all. None of them has asked about it. One of them, Joseph, is on sick leave and his wife is not working.",
  [
    {
      skill: PAYROLL, topic: 1, prompt: "What do you do first?",
      when: "with eight people overpaid for two months because of a double entry",
      ask: "Tell us about an error of yours that touched other people's money. What came first?",
      explanation: "Correcting the rate stops the error from growing. The recovery needs a decision from the person responsible, and that person needs the full picture.",
      options: [
        ["strongest", "Correct the rate for August, and tell your lead who was overpaid, by how much and why", "corrected the rate and gave the lead the names, amounts and cause", "The error stops growing, and the lead can decide with everything at hand."],
        ["acceptable", "Tell your lead about it and wait for a decision before you change anything in the sheet", "informed the lead and changed nothing until a decision", "It is open and careful, but the next salary may carry the same error."],
        ["weak", "Correct August and mention June and July if somebody asks", "corrected the coming month and kept the past for later", "Sooner or later somebody would find it and ask why it had been known."],
        ["harmful", "Take 8,000 from each of the eight in August", "took the money back in one go", "Eight households would be short of money without having been told."],
      ],
    },
    {
      skill: WRITING, topic: 2, prompt: "Your lead decides that the money is to be returned. How should the eight hear about it?",
      when: "with money to be asked back from people who had done nothing wrong",
      ask: "How would you tell somebody that they have been paid too much?",
      explanation: "The mistake was the company's. A personal message with the figures, an apology and a choice of how to repay is fair and is likely to work.",
      options: [
        ["strongest", "A message to each with the amount, an apology and a choice of paying it back over some months", "wrote to each with the sum, an apology and a choice of instalments", "People are treated fairly, and the money is likely to come back without a fight."],
        ["acceptable", "A message to each with the amount and the date on which it will be taken from the salary", "wrote to each with the sum and the date of the deduction", "Everybody is warned in time, but nobody is asked whether it can be managed."],
        ["weak", "A line on the August payslip that reads \"Adjustment\"", "put a vague line on the next payslip", "Eight worried people would call to ask what had happened to their pay."],
        ["harmful", "One email to all eight with every name and amount in a table", "sent one email with all names and amounts", "Private pay details would be shared among eight people at once."],
      ],
    },
    {
      skill: "Judgement", topic: 3, prompt: "Joseph writes that he cannot spare 8,000 rupees this year. What do you do?",
      when: "with an employee on sick leave unable to pay the money back",
      ask: "Describe a case where the rule did not fit the person. What did you do?",
      explanation: "You cannot waive the money, and you can bring his case to someone who can. Doing it quickly and telling him so takes the worry out of it.",
      options: [
        ["strongest", "Pause his recovery, take his case to your lead and HR, and tell him when he will hear", "paused the recovery, took the case to the lead and HR and promised a date", "The pressure is off, and those who may decide have what they need."],
        ["acceptable", "Offer him the longest period the company allows for repayments and enter it", "offered the longest repayment period in the rules", "Help comes quickly, though an exception that HR could grant is never asked for."],
        ["weak", "Explain that the same rule has to apply to all eight people, whatever their situation may be", "insisted on the same rule for all eight", "A sick colleague would be pushed into debt for the company's own error."],
        ["harmful", "Promise him that he can keep the money", "promised that the money could be kept", "The promise might have to be broken, which would hurt more than the debt."],
      ],
    },
  ]
);

export const RETURNED_PAYMENT = caseStudy(
  "junior-payroll-notice",
  "A letter from the fund office",
  "A letter from the provident fund office says that the payment for March was 61,000 rupees short. It asks for an answer in ten days. Your sheet for March shows the right total. The bank statement shows two payments that together are 61,000 less than the sheet.",
  [
    {
      skill: STATUTORY, topic: 1, prompt: "What does this tell you, and what do you check?",
      when: "with a correct sheet and a bank statement that shows too little paid",
      ask: "How do you tell a wrong calculation from a payment that went wrong?",
      explanation: "The amount was worked out correctly and not all of it was paid. A third payment that failed or was never sent is the thing to look for.",
      options: [
        ["strongest", "The sum was right and part was not paid. Look for a third payment that failed in March.", "concluded that part was never paid and looked for a failed payment", "The search starts at the bank, where the evidence already points."],
        ["acceptable", "Something went wrong in March. Work out the whole month again from the attendance.", "worked out the month again from the attendance", "The sheet would be proven right, and part of the ten days would be spent."],
        ["weak", "The fund office has made a mistake. Send them the sheet.", "sent the sheet and blamed the fund office", "The office would answer with its own records, and the company would look careless."],
        ["harmful", "Change the March sheet so that it shows what was paid, and send that as the explanation", "changed the sheet to match what had been paid", "A true record would be spoiled, and the employees would still miss their money."],
      ],
    },
    {
      skill: STATUTORY, topic: 2, prompt: "You find it: a payment of 61,000 was returned by the bank in April and nobody noticed. What happens next?",
      when: "with a returned payment that had gone unnoticed for weeks",
      ask: "How do you answer an authority when the mistake was on your side?",
      explanation: "The money is owed to the employees' accounts and a late payment costs more each day. Paying and answering at the same time closes it.",
      options: [
        ["strongest", "Tell your lead today, pay the 61,000 with any interest due, and answer the letter with proof", "informed the lead, paid with interest and answered with proof", "The employees' accounts are made whole, and the letter is closed in one step."],
        ["acceptable", "Tell your lead, and prepare an answer to the letter that explains in detail what happened in April", "informed the lead and drafted an explanation", "The answer is honest, but the debt goes on growing until somebody pays."],
        ["weak", "Add the 61,000 to next month's payment without a comment", "added the sum to the next payment without a word", "The office could not tell what the money was for and would write again."],
        ["harmful", "Wait until the tenth day, since that is what the letter allows", "used up all the days the letter allowed", "Interest would rise daily for no benefit at all."],
      ],
    },
    {
      skill: "Ownership", topic: 3, prompt: "What would have shown the returned payment in April?",
      when: "with the question of how a returned payment could have been seen sooner",
      ask: "How do you know that a payment you sent has really arrived?",
      explanation: "The bank already knew. Comparing what was meant to be paid with what stayed paid, a few days after each payment, brings it to light.",
      options: [
        ["strongest", "Checking the bank statement three days after each statutory payment and ticking it off", "checked the statement days after each payment and ticked it off", "A returned payment is found within the week and not through an official letter."],
        ["acceptable", "Asking the bank to send an email to the team whenever a payment is returned", "asked the bank for an email about each return", "The news would come by itself, provided that somebody reads that mailbox."],
        ["weak", "Making the payment two days earlier", "moved each payment two days earlier", "There would be more time to correct a failure that still nobody sees."],
        ["harmful", "Keeping the fund office's letters in a separate folder", "collected the office's letters in a folder", "The letters come when it is already too late."],
      ],
    },
  ]
);

export const SENT_TO_ALL = caseStudy(
  "junior-payroll-wrong-list",
  "Sent to the wrong list",
  "At 5:40 pm you send the July pay register to `payroll-team`. A minute later you see that the address was `plant-team`, a list of 60 people. The file holds names, salaries and bank accounts of 449 employees and has no password.",
  [
    {
      skill: PRIVACY, topic: 2, prompt: "What do you do in the next ten minutes?",
      when: "with a full pay register sent to sixty people by mistake",
      ask: "What would you do in the first minutes after sending something to the wrong person?",
      explanation: "Every minute more people may open it. IT can take the message back from the mailboxes and your lead has to know at once.",
      options: [
        ["strongest", "Call IT to remove it from the mailboxes, and tell your lead at once", "had IT pull the message back and told the lead at once", "Fewer people see the salaries, and the company can meet its duties."],
        ["acceptable", "Write to the list and ask all 60 people to delete the message without opening the file", "wrote to all recipients and asked for the message to be deleted", "Most would obey, though the curious would now know what to open."],
        ["weak", "Use the recall button and see tomorrow whether it worked", "pressed recall and planned to look the next day", "Recall often fails, and a whole evening would be lost."],
        ["harmful", "Say nothing and hope that nobody opens it", "kept quiet and hoped for the best", "Colleagues with exposed bank details could not protect themselves."],
      ],
    },
    {
      skill: PRIVACY, topic: 3, prompt: "IT removed the message. Nine people had opened it. What should change?",
      when: "with some recipients having opened the salaries before they were removed",
      ask: "What have you changed after a slip so that it could not happen the same way?",
      explanation: "A file that never travels by email cannot go to the wrong list. A password and a pause help only when somebody remembers them.",
      options: [
        ["strongest", "Keep the register in a folder that only payroll can open, and send a link", "kept the register in a closed folder and shared only a link", "A wrong address then opens nothing for the person who receives it."],
        ["acceptable", "Put a password on every register before it is sent, and send the password separately", "put a password on each register", "A wrong recipient would be stopped, as long as nobody forgets to set it."],
        ["weak", "Read the address twice before sending", "read each address twice before sending", "On a rushed evening the second look is the first thing to go."],
        ["harmful", "Rename the list so that it looks less like yours, and tell nobody about the nine", "renamed the mailing list and kept the readers secret", "The lead would not know that nine people had seen everybody's pay."],
      ],
    },
  ]
);

export const STILL_ON_THE_LIST = caseStudy(
  "junior-payroll-left",
  "Still on the list",
  "While checking June's bank file you see Anil Rao, who left in March. He was paid in April and May, 34,000 rupees each time. His bank account was changed on 2 April. His old supervisor sends the attendance for that team and has marked him present every day.",
  [
    {
      skill: "Integrity", topic: 2, prompt: "What do you do?",
      when: "with a former employee still paid into an account changed after leaving",
      ask: "What would you do if you suspected fraud and knew the people involved?",
      explanation: "The new account and the attendance suggest that this may not be a slip. It has to be looked into by someone outside the team, before those involved are warned.",
      options: [
        ["strongest", "Stop his June pay and tell only your lead, with the dates and the change of account", "stopped the pay and gave only the lead the dates and the account change", "No more money is lost, and an inquiry can start without a warning."],
        ["acceptable", "Stop his June pay and ask HR to confirm when he left", "stopped the pay and asked HR for the leaving date", "The loss ends, though the changed account is the part that needs telling."],
        ["weak", "Ask the supervisor why Anil is still marked as present before you do anything else", "asked the supervisor for an explanation first", "Anybody involved would have time to clear up the traces."],
        ["harmful", "Take him off the list and leave April and May as they are", "removed the name and left the past payments unmentioned", "Two months of pay would be gone, and whoever took them would be safe."],
      ],
    },
  ]
);

export const A_FAVOUR = caseStudy(
  "junior-payroll-favour",
  "A favour for a friend",
  "A colleague from sales asks you to show his bonus as \"travel refund\" on the July payslip, so that he pays less tax. He says that the company pays the same amount either way and that others have done it before.",
  [
    {
      skill: STATUTORY, topic: 3, prompt: "What do you answer?",
      when: "with a colleague asking to hide a bonus as a travel refund",
      ask: "How do you say no to a colleague you like?",
      explanation: "A bonus is pay and is taxed as pay. Calling it a refund makes a false record in the company's name and his.",
      options: [
        ["strongest", "No, it is a bonus and must be shown as one. You can show him how the tax on it is worked out.", "refused and offered to explain how the bonus is taxed", "The record stays true, and the colleague leaves with an answer that helps."],
        ["acceptable", "No, and he should ask his manager if he has any questions about how his bonus is paid or taxed", "refused and pointed to the manager for questions", "The answer is right, though the colleague is left alone with the tax question."],
        ["weak", "You will think about it and let him know", "asked for time to think about it", "The colleague would count on a yes and ask again before payday."],
        ["harmful", "Yes, if he brings some travel receipts that add up to the same amount as the bonus", "agreed if receipts for the amount were brought", "Two people would be part of a false claim made in the company's name."],
      ],
    },
  ]
);

export const STRANGE_COLUMN = caseStudy(
  "junior-payroll-formula",
  "The sheet nobody understands",
  "The salary sheet was built by someone who left. One column, `Adj2`, changes the net pay of 23 people by small amounts. Nobody knows why. Your lead asks you to simplify the sheet before August.",
  [
    {
      skill: EXCEL, topic: 3, prompt: "How do you deal with `Adj2`?",
      when: "with an unexplained column that changes the pay of some employees",
      ask: "Tell us about something in an old file that nobody understood. How did you approach it?",
      explanation: "It may be a mistake or something people are owed. Finding out what the 23 have in common answers that without touching anyone's pay.",
      options: [
        ["strongest", "Find out what the 23 have in common, ask HR about it, and change it only then", "looked for what those employees share and asked HR before any change", "If the sums are owed, people keep them, and the sheet is explained at last."],
        ["acceptable", "Leave the column as it is and write a note beside it that says nobody knows its purpose", "kept the column and noted that its purpose was unknown", "Nobody loses money, but the next person inherits the same riddle."],
        ["weak", "Ask the 23 people whether they know why their pay is adjusted", "asked the employees whether they knew the reason", "They would start to fear for their pay and could hardly know the answer."],
        ["harmful", "Delete it, since a sheet should have nothing in it that cannot be explained", "deleted the column to tidy the sheet", "Pay that may have been agreed would be cut without any decision."],
      ],
    },
  ]
);

export const JUNIOR_PAYROLL = buildPaper("junior-payroll", "Payroll, Junior", [
  "Everybody in the company notices a wrong payslip, so gross, deductions and net pay must be worked out correctly without help.",
  "The figures come from many places at the last minute, and the skill lies in seeing which one cannot be true before money moves.",
  "Pay decides whether people can cover their rent, and the records show what each one earns, so care and silence both matter.",
  "A payroll that runs smoothly every month rests on early lists, clear answers and checks that do not depend on memory.",
], [
  NET_PAY, UNPAID_LEAVE, MID_MONTH_JOINER, TAX_HELD, OVERTIME_PAY, HOURS_FORMULA, WRONG_ACCOUNT, BEFORE_RELEASE, DOUBLED_PAY, WHOLE_FILE, LATE_RAISE, LAST_DAY, EARLY_CUT_OFF, WHY_LESS, FUND_NUMBERS,
  MISSING_PLANT, PAID_TOO_MUCH, RETURNED_PAYMENT, SENT_TO_ALL, STILL_ON_THE_LIST, A_FAVOUR, STRANGE_COLUMN,
]);
