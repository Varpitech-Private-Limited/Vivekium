// Junior hiring: finding people, interviewing them fairly and keeping
// everyone informed. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const SOURCING = "Sourcing";
const INTERVIEWING = "Interviewing";
const UPDATES = "Stakeholder updates";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_RECRUITING = buildPaper("junior-recruiting", "Talent and Hiring, Junior", [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: SOURCING, topic: 0, prompt: "You look for people who move data between systems and know Python. The job is called \"data engineer\" or \"ETL developer\". Which search finds them best?", explanation: "Either title will do, so they are joined with OR inside brackets. Python is needed in both cases, so it stands outside with AND." },
    [["`(\"data engineer\" OR \"ETL developer\") AND Python`", "Can say \"either of these, and always that\""]],
    [
      ["`\"data engineer\" AND \"ETL developer\" AND Python`", "Asks for people who hold both titles"],
      ["`\"data engineer\" OR \"ETL developer\" OR Python`", "Finds everybody who has ever used Python"],
      ["`data engineer ETL developer Python`, with the first hundred results read one by one", "Leaves the search to chance"],
    ]
  ),
  concept(
    { skill: SOURCING, topic: 1, prompt: "A manager wants \"a strong developer, quickly\". Which questions do you ask before you start to search?", explanation: "What the person has to achieve and what they must bring on the first day decide whom you look for. The other two can wait or lead nowhere." },
    [
      ["What should this person have achieved after six months?", "Asks for the result the job is there for"],
      ["Which skills are needed on day one, and which can be learned?", "Separates what is needed from what is nice"],
    ],
    [
      ["Which colour should the job advertisement have?", "Asks about the look first"],
      ["Which of your former colleagues does this person have to be like?", "Looks for a copy and not for the skill"],
    ]
  ),
  concept(
    { skill: SOURCING, topic: 0, prompt: "For the last role you wrote to 200 people. 40 answered, 10 were interviewed and 1 was hired. Now you need 3 people for the same role. About how many do you write to?", explanation: "One hire took 200 messages. Three take about three times as many, if nothing else changes." },
    [["About 600", "Plans from what happened last time"]],
    [
      ["About 203", "Adds the people who are missing"],
      ["About 30", "Starts from the interviews and forgets the steps before"],
      ["About 120", "Starts from the answers and not from the messages"],
    ]
  ),
  concept(
    { skill: INTERVIEWING, topic: 0, prompt: "You want to know how someone works when colleagues disagree. Which question gives the best evidence?", explanation: "What a person did in a real situation says more than what they think they would do. Asking for their own part keeps the answer concrete." },
    [["\"Tell me about a time you disagreed with a colleague. What did you do?\"", "Asks for something that happened"]],
    [
      ["\"Are you a team player, and do you get on well with other people at work?\"", "Has only one possible answer"],
      ["\"What would you do if a colleague disagreed with you?\"", "Gets the ideal and not the habit"],
      ["\"What is your greatest weakness?\"", "Asks for a prepared answer"],
    ]
  ),
  concept(
    { skill: INTERVIEWING, topic: 0, prompt: "Why ask every candidate for a role the same main questions?", explanation: "Answers can only be compared when the questions were the same. Different questions measure the interviewer's mood as much as the candidate." },
    [["So that their answers can be compared fairly", "Knows what makes a comparison fair"]],
    [
      ["So that each interview takes less preparation and the day can hold more of them", "Sees the convenience and not the reason"],
      ["So that candidates can tell each other what to expect", "Names a risk as a purpose"],
      ["Because the law gives the exact questions", "Invents a rule"],
    ]
  ),
  concept(
    { skill: INTERVIEWING, topic: 2, prompt: "Which questions have no place in an interview?", explanation: "Family plans and religion say nothing about the work, and they open the door to unfair treatment. Notice period and shifts are part of the job." },
    [
      ["\"Do you plan to have children soon?\"", "Knows that family plans are not the employer's business"],
      ["\"Which festivals does your family celebrate?\"", "Hears a question about religion in a friendly form"],
    ],
    [
      ["\"How long is your notice period?\"", "Refuses a question that the job needs"],
      ["\"This role has a night shift once a month. Does that work for you?\"", "Refuses a question that the job needs"],
    ]
  ),
  concept(
    {
      skill: SOURCING, topic: 2, prompt: "The table shows the last six months. You can put more time into one source. Which one?",
      code: { language: "plaintext", text: `Source              Applications   Interviews   Hired   Still here
Job board                    900           30       2            1
Referrals                     40           16       5            5
Career fair                  220           12       1            1
Own search                   150           20       3            3` },
      explanation: "Referrals gave the most hires from the fewest applications, and all five stayed. The job board gave the most applications and the fewest lasting hires for the effort.",
    },
    [["Referrals: five hires from forty applications, and all of them stayed", "Judges a source by its result"]],
    [
      ["The job board, because it brings by far the most applications every month", "Judges a source by its noise"],
      ["The career fair, because it brings more applications than your own search", "Compares the wrong column"],
      ["None, because the numbers are too small to use", "Throws away a clear pattern"],
    ]
  ),
  concept(
    { skill: UPDATES, topic: 1, prompt: "A hiring manager gets an update every Friday. Which one serves her best?", explanation: "It says where the search stands, what the difficulty is and what she has to do. She can answer in a minute." },
    [["\"Three in interviews, one offer next week. Two said no because of the shift. Can we talk about the shift on Monday?\"", "Gives the state, the difficulty and the request"]],
    [
      ["\"The search is going well and we are confident that we will find the right candidate for you in the near future.\"", "Sounds good and says nothing"],
      ["\"Attached is the list of all 84 applications.\"", "Hands over the work of reading it"],
      ["\"No news this week.\"", "Leaves out that two people said no"],
    ]
  ),
  concept(
    { skill: "Planning a start date", topic: 1, prompt: "A candidate accepts on 1 June and hands in her notice on 2 June. Her notice period is 60 days, counted from the next day. When is her last day with her old employer?", explanation: "June has 30 days, so 28 are left after the 2nd. With the 31 days of July that is 59, and the sixtieth day is 1 August." },
    [["1 August", "Counts the days and not the months"]],
    [
      ["2 July", "Counts one month"],
      ["1 September", "Counts three months"],
      ["30 June", "Stops at the end of the month"],
    ]
  ),
  concept(
    { skill: "Handling information", topic: 2, prompt: "A friend who recruits for another company asks for the resumes of good people you did not hire. What is right?", explanation: "They gave their details to your company for your jobs. Only they can decide whether somebody else may have them." },
    [["Do not send them. Offer to tell the candidates about her job.", "Leaves the decision with the people it concerns"]],
    [
      ["Send them, because it may help people who are still looking for a job to find one", "Means well and gives away what is not yours"],
      ["Send them without phone numbers", "Shares part of what should not be shared"],
      ["Send them if she promises to delete them later", "Relies on a promise in place of consent"],
    ]
  ),
  concept(
    { skill: INTERVIEWING, topic: 1, prompt: "Four interviewers meet to discuss a candidate. What should each have done before the meeting?", explanation: "The first or loudest opinion pulls the others along. Notes written beforehand keep four views where there would soon be one." },
    [["Written down their own rating with the evidence for it", "Protects independent judgement"]],
    [
      ["Agreed on a common view in the chat, so that the meeting is short", "Removes the differences the meeting is for"],
      ["Waited to hear what the most senior interviewer thinks", "Lets rank decide"],
      ["Looked up the candidate's private profiles to see what kind of person it is", "Looks for what does not belong there"],
    ]
  ),
  concept(
    { skill: SOURCING, topic: 1, prompt: "Half of the good candidates drop out between the last interview and the offer. That step takes 19 days on average. What do you try first?", explanation: "They leave while they wait. Shortening the wait works on the cause; more candidates would only feed the same leak." },
    [["Find out what takes 19 days, and shorten it", "Works on the place where people are lost"]],
    [
      ["Invite twice as many people to the first interview, so that enough are left at the end", "Pours more into a leak"],
      ["Offer everybody a higher salary", "Pays for a problem nobody has understood"],
      ["Ask candidates to promise that they will wait", "Moves the problem to the candidate"],
    ]
  ),
  concept(
    { skill: WRITING, topic: 2, prompt: "Which line in a job advertisement is most likely to bring in people who can do the work and would otherwise not apply?", explanation: "It names what is really needed and says what can be learned. Long lists and slogans keep good people away." },
    [["\"You need SQL. We teach our own tools in the first month.\"", "Asks for what is needed and nothing more"]],
    [
      ["\"We want a rock star with 10 years of experience in 12 tools, who thrives under pressure and never gives up.\"", "Frightens off everybody who is honest"],
      ["\"Only candidates from the top five universities.\"", "Asks for a name and not for a skill"],
      ["\"Competitive salary, dynamic team.\"", "Could stand in any advertisement"],
    ]
  ),
  concept(
    { skill: "Measuring hiring", topic: 3, prompt: "Which figures tell you whether you hired well, and not only quickly?", explanation: "Whether people stay and whether they do what the job needs show the quality. The other two show how busy you were." },
    [
      ["How many of the people hired are still here after a year", "Looks at what lasts"],
      ["What their managers say about their work after six months", "Looks at the work itself"],
    ],
    [
      ["How many resumes you read each week", "Counts the effort"],
      ["How many days passed until the offer was signed", "Measures speed, which is something else"],
    ]
  ),
  concept(
    { skill: WRITING, topic: 3, prompt: "A candidate has had three interviews and will not get the job. Which message is best?", explanation: "It gives the answer in the first line, one true reason that helps, and thanks. Nobody has to read it twice to understand it." },
    [["\"We have chosen someone else, who has led a team before. Your case study was among the best. Thank you for your time.\"", "Is clear, honest and kind"]],
    [
      ["\"We regret to inform you that after careful consideration of all profiles we are unable to take your application further at this point of time.\"", "Uses many words to give no reason"],
      ["\"We will keep you posted.\"", "Leaves the person waiting for nothing"],
      ["No message, since silence says it as well", "Treats three interviews as nothing"],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-recruiting-stuck",
    "Eleven candidates, eleven refusals",
    "You have been looking for a warehouse systems engineer for five weeks. Dev, the hiring manager, has met eleven people and turned all of them down. His reasons: \"not quite right\", \"too junior\", \"too senior\", \"no spark\". The team has had to put off a project. Dev says, \"Just send me better people.\"",
    [
      {
        skill: UPDATES, topic: 1, prompt: "What do you do first?",
        explanation: "The reasons contradict each other, so nobody knows what he is looking for, perhaps not even he. Going through real people together brings it out.",
        options: [
          ["strongest", "Go through three of the eleven with Dev and ask what each would have needed to get a yes", "Finds the standard behind the refusals"],
          ["acceptable", "Ask Dev to write down exactly what he is looking for and send it to you by the end of the week", "Asks for clarity and leaves him alone with it"],
          ["weak", "Search on another platform to find different people", "Works harder on the wrong end"],
          ["harmful", "Send him the best of the eleven again under a new heading", "Tries to trick the person you work for"],
        ],
      },
      {
        skill: SOURCING, topic: 0, prompt: "It turns out that he wants someone who knows your exact warehouse program, runs networks and has led a team. In the whole city you find six such people. What do you show him?",
        explanation: "He is free to keep all three wishes if he knows the price. The numbers for each wish let him choose with open eyes.",
        options: [
          ["strongest", "How many people there are with all three, with two of them, and with one", "Turns a wish into a choice he can make"],
          ["acceptable", "The six, with a word on how likely each of them is to change jobs", "Honest work on a very small list"],
          ["weak", "Fifty resumes, so that he sees for himself what the market looks like", "Makes him do the reading"],
          ["harmful", "The six and another ten whose resumes you have adjusted a little so that they fit", "Changes other people's facts"],
        ],
      },
      {
        skill: INTERVIEWING, topic: 1, prompt: "Dev agrees: the program can be learned. How do you make the next interviews different?",
        explanation: "\"No spark\" cannot be compared. Agreed points and the same questions make the next decision one that can be explained.",
        options: [
          ["strongest", "Agree on four things to judge and the questions for each, and use them for everybody", "Gives the decision a basis"],
          ["acceptable", "Sit in on the next interviews yourself and talk with Dev after each", "Helps, as long as you are there"],
          ["weak", "Let a second manager meet the candidates as well, so that there are two opinions on each of them", "Adds an opinion without a standard"],
          ["harmful", "Tell candidates beforehand what Dev likes to hear", "Spoils the interview"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "Two weeks later an offer is accepted. What do you do so that the next search does not begin in the same way?",
        explanation: "The five weeks were lost before the first interview. An hour at the start, with real profiles, costs little and saves most of them.",
        options: [
          ["strongest", "Start each search with an hour with the manager, going through five real profiles", "Moves the lesson to the start of the next search"],
          ["acceptable", "Write down what went wrong with this search and share it with the other recruiters", "Shares it, and hopes that it is used"],
          ["weak", "Keep Dev's searches for the end of the year", "Avoids the person and not the problem"],
          ["harmful", "Set a limit of five candidates for each manager", "Forces a decision without making it better"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-recruiting-two-offers",
    "Until Friday",
    "It is Tuesday. Sana is your best candidate for an analyst role. She has one interview left, planned for next Monday. She calls: another company has made her an offer and wants an answer by Friday. \"I would rather come to you,\" she says.",
    [
      {
        skill: OWNERSHIP, topic: 2, prompt: "What do you do first?",
        explanation: "The last interview can move, and three days are enough for it. The manager can only help if he hears about it today.",
        options: [
          ["strongest", "Tell the manager today, and ask to hold the last interview by Thursday", "Uses the days that are left"],
          ["acceptable", "Ask Sana whether the other company would give her until next Tuesday to decide", "Fair to ask, and leaves the work to her"],
          ["weak", "Tell her that the process is the same for everybody", "Protects the calendar and loses the person"],
          ["harmful", "Tell her that the job is hers, and settle the rest later", "Promises what has not been decided"],
        ],
      },
      {
        skill: UPDATES, topic: 1, prompt: "On Wednesday Sana asks what salary she can expect. The range is approved and has not been published. What do you tell her?",
        explanation: "She has to compare two offers by Friday. An approved range that you may share helps her decide, and a made-up number would hurt both sides.",
        options: [
          ["strongest", "Ask the manager whether you may share the range today, and tell her when she will hear", "Gets her a true answer in time"],
          ["acceptable", "Tell her that the salary will be in the written offer, which comes after the last interview", "Correct, and late for her decision"],
          ["weak", "Ask her what the other company pays, and say nothing else", "Takes and does not give"],
          ["harmful", "Name a figure above the range so that she stays interested", "Starts with something that is not true"],
        ],
      },
      {
        skill: WRITING, topic: 3, prompt: "On Thursday evening the team decides for another candidate. What do you do about Sana?",
        explanation: "She has to answer the other company tomorrow. Hearing it tonight, from a person, lets her take the other offer in time.",
        options: [
          ["strongest", "Call her this evening, tell her, and thank her for having been open", "Gives her the answer while it still helps"],
          ["acceptable", "Send her a clear and friendly message first thing on Friday morning", "In time, though only just"],
          ["weak", "Wait until the other candidate has signed", "Keeps her as a reserve without telling her"],
          ["harmful", "Tell her that nothing has been decided, in case the other candidate says no in the end", "Lets her turn down an offer for nothing"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-recruiting-question",
    "A question that should not be asked",
    "After an interview a candidate, Farah, writes to you. One of the interviewers, a senior manager, asked her whether she planned to have children, \"because the role involves travel\". She still wants the job. The other two interviewers have not mentioned it.",
    [
      {
        skill: INTERVIEWING, topic: 2, prompt: "What do you do first?",
        explanation: "She has raised something serious and should know that it was heard. HR has to know, because it is not yours to settle alone.",
        options: [
          ["strongest", "Thank her, say that the question was wrong, and take it to HR today", "Takes her seriously and brings in the right people"],
          ["acceptable", "Pass her message on to HR and wait for them to tell you what to answer", "Goes the right way and leaves her without a word"],
          ["weak", "Explain to her that he surely only meant the travelling and did not want to offend her", "Defends the question"],
          ["harmful", "Advise her not to mention it if she wants the job", "Puts pressure on the person who was wronged"],
        ],
      },
      {
        skill: INTERVIEWING, topic: 1, prompt: "The decision about Farah is due tomorrow. How should her interview with this manager be used?",
        explanation: "An answer to a question that should not have been asked must not play a part. What the others saw, and a fresh talk about the skills, can.",
        options: [
          ["strongest", "Leave his rating out, and let someone else ask her the questions he was meant to cover", "Keeps the decision fair and complete"],
          ["acceptable", "Decide with the ratings of the two other interviewers alone", "Fair, with a part of the picture missing"],
          ["weak", "Use his rating, but ask him to write a line that explains it", "Gives a spoiled view a reason"],
          ["harmful", "Turn her down, to avoid any trouble with the manager later", "Punishes her for what was done to her"],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "HR asks what would prevent this. What do you suggest?",
        explanation: "The manager needed to learn about travel. A question every candidate gets, about the travel itself, covers it without touching anybody's family.",
        options: [
          ["strongest", "Agreed questions for each interview, such as \"The role has six trips a year. Does that work for you?\"", "Gives people the right question to ask"],
          ["acceptable", "A short training for everybody who holds interviews, repeated once a year", "Good, and soon forgotten without the questions"],
          ["weak", "A line about fairness in the invitation", "Says it where nobody will look"],
          ["harmful", "Only women should interview women", "Answers one unfairness with another"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-recruiting-numbers",
    "Numbers for Monday",
    "On Monday you present hiring to the management team. Last quarter's goal was 20 people. 14 have joined. Another 5 have signed and start next month. One of the 14 left after three weeks.",
    [
      {
        skill: UPDATES, topic: 1, prompt: "Which line opens your report?",
        explanation: "It gives the goal, what was reached and what is on its way, and it does not leave out the person who left.",
        options: [
          ["strongest", "\"14 of 20 joined and one has left again. 5 more have signed and start next month.\"", "Tells it whole, the good and the bad"],
          ["acceptable", "\"14 of 20 people have joined, which is 6 fewer than the goal for the quarter.\"", "True, and leaves out what is on its way"],
          ["weak", "\"It was a difficult quarter for hiring in the whole industry.\"", "Begins with an excuse"],
          ["harmful", "\"19 of 20 people were hired.\"", "Counts so that the gap disappears"],
        ],
      },
      {
        skill: UPDATES, topic: 3, prompt: "The first question will be why one person left after three weeks. What do you do before Monday?",
        explanation: "The person knows the reason best, and the manager has another part of it. One talk with each gives you an answer in place of a guess.",
        options: [
          ["strongest", "Speak with the person who left and with the manager, and bring what you may share", "Finds out before being asked"],
          ["acceptable", "Read the notes from the interviews again to see whether there was a sign", "Looks at one half of the story"],
          ["weak", "Prepare the answer that one person does not mean anything", "Prepares a defence"],
          ["harmful", "Say on Monday that the person was not a good fit, since nobody is likely to check it", "Blames somebody who is not there"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-recruiting-referral",
    "The director's nephew",
    "A director sends you his nephew's resume for a junior role: \"Please make sure he gets an interview.\" Eighty people have applied. By the points you agreed for the role, the nephew would be somewhere in the middle. Eight will be invited.",
    [
      {
        skill: "Integrity", topic: 2, prompt: "What do you do?",
        explanation: "The same rule for all eighty protects the others, the nephew and the director too. Telling the director how it works is part of it.",
        options: [
          ["strongest", "Judge him by the same points as the rest, and tell the director that this is what you are doing", "Applies one rule and says so"],
          ["acceptable", "Invite him as a ninth person, so that nobody loses a place because of him", "Harms nobody directly, and still bends the rule"],
          ["weak", "Put the resume aside and hope that the director forgets about it", "Avoids the conversation"],
          ["harmful", "Invite him in place of the eighth and move his points up so that it looks right on paper", "Makes a favour look like a result"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-recruiting-waiting",
    "Twenty-three people waiting",
    "You take over the open roles of a colleague who has left. In the list you find 23 candidates who had an interview between three and seven weeks ago and never got an answer. For 9 of them the job is still open.",
    [
      {
        skill: OWNERSHIP, topic: 3, prompt: "How do you go about it?",
        explanation: "All 23 are owed an answer, and for nine it can still be a good one. A message this week, with an apology, is worth more than a perfect one next month.",
        options: [
          ["strongest", "Write to all 23 this week with an apology, and call the 9 to ask if they are still interested", "Answers everybody and saves what can be saved"],
          ["acceptable", "Call the 9 for the open jobs now, and write to the other 14 as soon as there is time", "Helps where it pays, and lets the rest wait on"],
          ["weak", "Begin with new candidates, since the old ones will have found something by now", "Writes 23 people off"],
          ["harmful", "Close all 23 in the system so that the list is clean", "Tidies the list and forgets the people"],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-recruiting-secret",
    "What the candidate brought along",
    "In an interview for a sales role a candidate offers to bring the customer list of his present employer. \"That would save you a year,\" he says. The sales manager is delighted and wants to make an offer the same day.",
    [
      {
        skill: "Integrity", topic: 2, prompt: "What do you say to the sales manager?",
        explanation: "The list belongs to someone else, and using it would harm your company too. It also shows what he may one day do with yours.",
        options: [
          ["strongest", "We cannot take the list, and the offer itself should make us ask how he would treat ours", "Sees the wrong and what it says about him"],
          ["acceptable", "We can make him an offer, provided he leaves the list where it is", "Refuses the list and overlooks the sign"],
          ["weak", "That is for the lawyers to decide, once he has started in the job", "Moves the question to where it is too late"],
          ["harmful", "Make the offer today, before another company gets the list", "Pays for something that was stolen"],
        ],
      },
    ]
  ),
]);
