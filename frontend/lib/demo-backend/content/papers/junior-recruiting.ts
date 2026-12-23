// Junior hiring: finding people, interviewing them fairly and keeping
// everyone informed. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const SOURCING = "Sourcing";
const INTERVIEWING = "Interviewing";
const UPDATES = "Stakeholder updates";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

// ── Conceptual ───────────────────────────────────────────────────────────

export const TWO_TITLES = concept(
  { skill: SOURCING, topic: 0, prompt: "You look for people who move data between systems and know Python. The job is called \"data engineer\" or \"ETL developer\". Which search finds them best?", when: "asked for a search that covers two job titles and one fixed skill", ask: "Show us a search you built. Whom did it find that a simple one would have missed?", explanation: "Either title will do, so they are joined with OR inside brackets. Python is needed in both cases, so it stands outside with AND." },
  [["`(\"data engineer\" OR \"ETL developer\") AND Python`", "accepted either title and always required the skill", "The list is short enough to read and holds people under both names."]],
  [
    ["`\"data engineer\" AND \"ETL developer\" AND Python`", "required both titles at the same time", "Hardly anybody carries two titles, so good people would never appear."],
    ["`\"data engineer\" OR \"ETL developer\" OR Python`", "accepted any one of the three words", "Thousands of people who once used the tool would bury the right ones."],
    ["`data engineer ETL developer Python`, with the first hundred results read one by one", "typed all words in a row and read the results one by one", "A day of reading would depend on the order the website happens to choose."],
  ]
);

export const STRONG_DEVELOPER = concept(
  { skill: SOURCING, topic: 1, prompt: "A manager wants \"a strong developer, quickly\". Which questions do you ask before you start to search?", when: "asked by a manager for a strong developer without further detail", ask: "What do you ask a hiring manager before you start a search?", explanation: "What the person has to achieve and what they must bring on the first day decide whom you look for. The other two can wait or lead nowhere." },
  [
    ["What should this person have achieved after six months?", "asked what the person should have achieved after some months", "The search follows the work to be done and not a list of wishes."],
    ["Which skills are needed on day one, and which can be learned?", "asked what is needed on the first day and what can be learned", "More good people qualify when only the real needs are fixed."],
  ],
  [
    ["Which colour should the job advertisement have?", "asked about the colour of the advertisement", "The look can be settled in a minute and brings nobody suitable."],
    ["Which of your former colleagues does this person have to be like?", "asked which former colleague the person should resemble", "The team would get a copy of somebody and miss better people."],
  ]
);

export const HOW_MANY = concept(
  { skill: SOURCING, topic: 0, prompt: "For the last role you wrote to 200 people. 40 answered, 10 were interviewed and 1 was hired. Now you need 3 people for the same role. About how many do you write to?", when: "asked how many people to contact for several hires", ask: "How do you plan how many people to approach for a role?", explanation: "One hire took 200 messages. Three take about three times as many, if nothing else changes." },
  [["About 600", "took the last search and multiplied its numbers", "The work can be planned, and the manager hears early how long it may take."]],
  [
    ["About 203", "added only the missing hires to the old number", "The search would stop after the first hire and leave seats empty."],
    ["About 30", "began from the interviews and forgot the messages before them", "The list would run dry within the first week."],
    ["About 120", "began from the answers and not from the messages", "Far too few people would be contacted to fill every seat."],
  ]
);

export const DISAGREEMENT = concept(
  { skill: INTERVIEWING, topic: 0, prompt: "You want to know how someone works when colleagues disagree. Which question gives the best evidence?", when: "asked how to learn about a person's behaviour in a disagreement", ask: "Which interview question has given you the most useful answers, and why?", explanation: "What a person did in a real situation says more than what they think they would do. Asking for their own part keeps the answer concrete." },
  [["\"Tell me about a time you disagreed with a colleague. What did you do?\"", "asked for a real disagreement and what the person did in it", "Past behaviour can be explored further and compared between people."]],
  [
    ["\"Are you a team player, and do you get on well with other people at work?\"", "asked whether the person is a team player", "Everybody says yes, so nobody could be told apart."],
    ["\"What would you do if a colleague disagreed with you?\"", "asked what the person would do in such a case", "A good imagination would score as well as real experience."],
    ["\"What is your greatest weakness?\"", "asked the person for the greatest weakness", "A rehearsed answer would fill the time that evidence needed."],
  ]
);

export const SAME_QUESTIONS = concept(
  { skill: INTERVIEWING, topic: 0, prompt: "Why ask every candidate for a role the same main questions?", when: "asked why all candidates should hear the same main questions", ask: "How do you make sure that two candidates are compared fairly?", explanation: "Answers can only be compared when the questions were the same. Different questions measure the interviewer's mood as much as the candidate." },
  [["So that their answers can be compared fairly", "explained that only like answers can be compared", "The decision rests on the answers and can be explained to anybody."]],
  [
    ["So that each interview takes less preparation and the day can hold more of them", "named the saving in preparation time", "Comfort for the interviewer would come before fairness to the person."],
    ["So that candidates can tell each other what to expect", "saw it as help for candidates to warn each other", "Later candidates would know the questions and look better than they are."],
    ["Because the law gives the exact questions", "believed that a law sets the exact wording", "Useful follow-up questions would be dropped out of a mistaken fear."],
  ]
);

export const NO_PLACE = concept(
  { skill: INTERVIEWING, topic: 2, prompt: "Which questions have no place in an interview?", when: "asked which subjects must stay out of an interview", ask: "What would you do if a colleague asked a candidate something private?", explanation: "Family plans and religion say nothing about the work, and they open the door to unfair treatment. Notice period and shifts are part of the job." },
  [
    ["\"Do you plan to have children soon?\"", "ruled out the question about having children", "Nobody loses a job over plans that concern only the family."],
    ["\"Which festivals does your family celebrate?\"", "ruled out the question about family festivals", "A friendly tone does not hide a question about religion, and it is stopped."],
  ],
  [
    ["\"How long is your notice period?\"", "ruled out the question about the notice period", "The team could not plan a start date without knowing it."],
    ["\"This role has a night shift once a month. Does that work for you?\"", "ruled out the question about night shifts", "A new colleague would learn of the shifts only after signing."],
  ]
);

export const SOURCES = concept(
  {
    skill: SOURCING, topic: 2, prompt: "The table shows the last six months. You can put more time into one source. Which one?",
    code: { language: "plaintext", text: `Source              Applications   Interviews   Hired   Still here
Job board                    900           30       2            1
Referrals                     40           16       5            5
Career fair                  220           12       1            1
Own search                   150           20       3            3` },
    when: "asked where more recruiting time would bring the best results",
    ask: "Which source has brought you the best people? How do you know?",
    explanation: "Referrals gave the most hires from the fewest applications, and all five stayed. The job board gave the most applications and the fewest lasting hires for the effort.",
  },
  [["Referrals: five hires from forty applications, and all of them stayed", "chose recommendations by staff, which brought hires who stayed", "Time goes where few applications lead to lasting colleagues."]],
  [
    ["The job board, because it brings by far the most applications every month", "chose the job board with its many applications", "Many hours of reading would bring people who soon leave again."],
    ["The career fair, because it brings more applications than your own search", "chose the career fair with its middling pile of applications", "Its larger pile of applications led to fewer hires."],
    ["None, because the numbers are too small to use", "set the figures aside as too few to use", "The time would be spread by habit while the figures show a clear winner."],
  ]
);

export const FRIDAY_UPDATE = concept(
  { skill: UPDATES, topic: 1, prompt: "A hiring manager gets an update every Friday. Which one serves her best?", when: "asked which weekly message helps a hiring manager most", ask: "What did your last update to a manager say, and what happened after it?", explanation: "It says where the search stands, what the difficulty is and what she has to do. She can answer in a minute." },
  [["\"Three in interviews, one offer next week. Two said no because of the shift. Can we talk about the shift on Monday?\"", "chose the one with the state, the obstacle and a request", "The manager can remove the obstacle the same week."]],
  [
    ["\"The search is going well and we are confident that we will find the right candidate for you in the near future.\"", "chose the one full of confidence and without facts", "The manager would be calm until the day no candidate was there."],
    ["\"Attached is the list of all 84 applications.\"", "chose the complete list of applications", "The manager would do the sorting that recruiting is there for."],
    ["\"No news this week.\"", "chose the note saying that there was no news", "Two refusals for the same reason are news, and they would be lost."],
  ]
);

export const NOTICE_PERIOD = concept(
  { skill: "Planning a start date", topic: 1, prompt: "A candidate accepts on 1 June and hands in her notice on 2 June. Her notice period is 60 days, counted from the next day. When is her last day with her old employer?", when: "asked to work out a last working day from a notice period", ask: "How do you plan the time between a signed offer and the first day?", explanation: "June has 30 days, so 28 are left after the 2nd. With the 31 days of July that is 59, and the sixtieth day is 1 August." },
  [["1 August", "counted the days one by one through the calendar", "The team gets a start date it can rely on."]],
  [
    ["2 July", "counted a single month from the notice", "A desk would be ready weeks before the person is free."],
    ["1 September", "counted three months from the notice", "The team would wait for somebody who could have started already."],
    ["30 June", "stopped at the end of the first month", "The old employer could rightly insist on the remaining weeks."],
  ]
);

export const FRIENDS_REQUEST = concept(
  { skill: "Handling information", topic: 2, prompt: "A friend who recruits for another company asks for the resumes of good people you did not hire. What is right?", when: "asked by a friend at another company for resumes of rejected people", ask: "How do you treat the details of people you did not hire?", explanation: "They gave their details to your company for your jobs. Only they can decide whether somebody else may have them." },
  [["Do not send them. Offer to tell the candidates about her job.", "kept the resumes and offered to tell the candidates about the job", "The people themselves decide who sees their details, and may still gain a job."]],
  [
    ["Send them, because it may help people who are still looking for a job to find one", "sent them because it might help the people", "A current employer could learn of the job search from a stranger."],
    ["Send them without phone numbers", "sent them without the phone numbers", "A name and a career are enough to recognise somebody."],
    ["Send them if she promises to delete them later", "sent them against a promise to delete them", "Once sent, nobody here can check what happens to them."],
  ]
);

export const FOUR_INTERVIEWERS = concept(
  { skill: INTERVIEWING, topic: 1, prompt: "Four interviewers meet to discuss a candidate. What should each have done before the meeting?", when: "asked how interviewers should prepare for a joint decision", ask: "How do you keep the first opinion in a room from deciding everything?", explanation: "The first or loudest opinion pulls the others along. Notes written beforehand keep four views where there would soon be one." },
  [["Written down their own rating with the evidence for it", "had each write a rating with evidence beforehand", "Quiet interviewers are heard, and doubts are not swept aside."]],
  [
    ["Agreed on a common view in the chat, so that the meeting is short", "had them agree in the chat before the meeting", "The meeting would only confirm what the quickest writer thought."],
    ["Waited to hear what the most senior interviewer thinks", "had them wait for the most senior view", "Four interviews would have been held to hear one opinion."],
    ["Looked up the candidate's private profiles to see what kind of person it is", "had them look at private profiles", "Things that have nothing to do with the work would colour the decision."],
  ]
);

export const SLOW_OFFER = concept(
  { skill: SOURCING, topic: 1, prompt: "Half of the good candidates drop out between the last interview and the offer. That step takes 19 days on average. What do you try first?", when: "asked what to do about candidates leaving before the offer", ask: "Where have you lost good candidates, and what did you change?", explanation: "They leave while they wait. Shortening the wait works on the cause; more candidates would only feed the same leak." },
  [["Find out what takes 19 days, and shorten it", "looked for the cause of the long wait and shortened it", "Good people are still there when the offer is ready."]],
  [
    ["Invite twice as many people to the first interview, so that enough are left at the end", "invited twice as many people at the start", "Interviewers would work twice as much and the best would still leave."],
    ["Offer everybody a higher salary", "offered more money to every new hire", "Higher pay does not reach somebody who has signed elsewhere."],
    ["Ask candidates to promise that they will wait", "asked candidates to promise to wait", "A promise does not pay the rent when another offer is on the table."],
  ]
);

export const ADVERTISEMENT = concept(
  { skill: WRITING, topic: 2, prompt: "Which line in a job advertisement is most likely to bring in people who can do the work and would otherwise not apply?", when: "asked which advertisement reaches capable people who would hesitate", ask: "Tell us about an advertisement you rewrote. What did you take out?", explanation: "It names what is really needed and says what can be learned. Long lists and slogans keep good people away." },
  [["\"You need SQL. We teach our own tools in the first month.\"", "chose the one that names the need and offers to teach the rest", "Capable people who lack one tool feel invited to apply."]],
  [
    ["\"We want a rock star with 10 years of experience in 12 tools, who thrives under pressure and never gives up.\"", "chose the one looking for a star with many tools", "Modest and honest people would read it and move on."],
    ["\"Only candidates from the top five universities.\"", "chose the one that accepts only famous universities", "Skilled people would be shut out because of an address."],
    ["\"Competitive salary, dynamic team.\"", "chose the one with general praise for the company", "Readers would learn nothing about the job and scroll past."],
  ]
);

export const HIRED_WELL = concept(
  { skill: "Measuring hiring", topic: 3, prompt: "Which figures tell you whether you hired well, and not only quickly?", when: "asked how to tell good hiring from quick hiring", ask: "How do you find out, months later, whether a hire was a good one?", explanation: "Whether people stay and whether they do what the job needs show the quality. The other two show how busy you were." },
  [
    ["How many of the people hired are still here after a year", "counted the people who are still here after a year", "A search that has to be repeated is seen for what it costs."],
    ["What their managers say about their work after six months", "asked managers about the work after some months", "The interview can be improved by what really mattered later."],
  ],
  [
    ["How many resumes you read each week", "counted the resumes read each week", "A busy week would look like a good one, whatever came of it."],
    ["How many days passed until the offer was signed", "counted the days until the signature", "A quick signature says nothing about the months that follow."],
  ]
);

export const REFUSAL = concept(
  { skill: WRITING, topic: 3, prompt: "A candidate has had three interviews and will not get the job. Which message is best?", when: "asked for the best way to turn down somebody after several interviews", ask: "Tell us how you gave somebody a refusal that was hard to write.", explanation: "It gives the answer in the first line, one true reason that helps, and thanks. Nobody has to read it twice to understand it." },
  [["\"We have chosen someone else, who has led a team before. Your case study was among the best. Thank you for your time.\"", "chose a clear answer with a true reason and thanks", "The person can move on and may gladly apply again."]],
  [
    ["\"We regret to inform you that after careful consideration of all profiles we are unable to take your application further at this point of time.\"", "chose long official regret without a reason", "After so many hours the person would be left wondering what was wrong."],
    ["\"We will keep you posted.\"", "chose a promise to stay in touch", "Other offers might be turned down for an answer that never comes."],
    ["No message, since silence says it as well", "chose silence in place of any message", "The person would tell friends how the company treats people."],
  ]
);

// ── Case studies ─────────────────────────────────────────────────────────

export const STUCK = caseStudy(
  "junior-recruiting-stuck",
  "Eleven candidates, eleven refusals",
  "You have been looking for a warehouse systems engineer for five weeks. Dev, the hiring manager, has met eleven people and turned all of them down. His reasons: \"not quite right\", \"too junior\", \"too senior\", \"no spark\". The team has had to put off a project. Dev says, \"Just send me better people.\"",
  [
    {
      skill: UPDATES, topic: 1, prompt: "What do you do first?",
      when: "with a manager who refuses everybody for reasons that contradict each other",
      ask: "How do you find out what a manager really wants when the reasons keep changing?",
      explanation: "The reasons contradict each other, so nobody knows what he is looking for, perhaps not even he. Going through real people together brings it out.",
      options: [
        ["strongest", "Go through three of the eleven with Dev and ask what each would have needed to get a yes", "went through some refused candidates with the manager to find the missing points", "The hidden standard comes to light, and the next search can aim at it."],
        ["acceptable", "Ask Dev to write down exactly what he is looking for and send it to you by the end of the week", "asked the manager for a written description", "It asks the right question, though the manager may not know the answer alone."],
        ["weak", "Search on another platform to find different people", "searched for different people on another website", "New people would be measured against the same unknown standard."],
        ["harmful", "Send him the best of the eleven again under a new heading", "sent an earlier candidate again under another title", "The manager's trust would be gone, and with it the search."],
      ],
    },
    {
      skill: SOURCING, topic: 0, prompt: "It turns out that he wants someone who knows your exact warehouse program, runs networks and has led a team. In the whole city you find six such people. What do you show him?",
      when: "with a wish list that hardly anybody in the city can meet",
      ask: "How have you shown somebody that a wish was not realistic?",
      explanation: "He is free to keep all three wishes if he knows the price. The numbers for each wish let him choose with open eyes.",
      options: [
        ["strongest", "How many people there are with all three, with two of them, and with one", "showed how many people exist for all, two or one of the wishes", "The manager can give up a wish knowingly and not under pressure."],
        ["acceptable", "The six, with a word on how likely each of them is to change jobs", "presented the few who fit and how likely each is to move", "It is honest work, but one or two refusals would end the search."],
        ["weak", "Fifty resumes, so that he sees for himself what the market looks like", "handed over a pile of resumes to show the market", "The manager would lose an evening and still lack the conclusion."],
        ["harmful", "The six and another ten whose resumes you have adjusted a little so that they fit", "adjusted some resumes so that they fit", "False claims would come out in the first interview and shame everybody."],
      ],
    },
    {
      skill: INTERVIEWING, topic: 1, prompt: "Dev agrees: the program can be learned. How do you make the next interviews different?",
      when: "with the needs settled and new interviews about to begin",
      ask: "What do you agree with interviewers before the first candidate comes in?",
      explanation: "\"No spark\" cannot be compared. Agreed points and the same questions make the next decision one that can be explained.",
      options: [
        ["strongest", "Agree on four things to judge and the questions for each, and use them for everybody", "agreed on the points to judge and the same questions for all", "Each refusal now has a reason that can be named and discussed."],
        ["acceptable", "Sit in on the next interviews yourself and talk with Dev after each", "sat in on the interviews and talked after each", "It brings clarity, but only for as long as the recruiter can attend."],
        ["weak", "Let a second manager meet the candidates as well, so that there are two opinions on each of them", "added a second manager to meet everybody", "Two people without a standard would disagree more often than one."],
        ["harmful", "Tell candidates beforehand what Dev likes to hear", "told candidates what the manager likes to hear", "The team would hire whoever had learned the lines."],
      ],
    },
    {
      skill: OWNERSHIP, topic: 3, prompt: "Two weeks later an offer is accepted. What do you do so that the next search does not begin in the same way?",
      when: "with the seat filled after several lost weeks",
      ask: "What do you do differently at the start of a search because of an earlier one?",
      explanation: "The five weeks were lost before the first interview. An hour at the start, with real profiles, costs little and saves most of them.",
      options: [
        ["strongest", "Start each search with an hour with the manager, going through five real profiles", "planned an hour with real profiles at the start of each search", "Misunderstandings surface on the first day and not in the fifth week."],
        ["acceptable", "Write down what went wrong with this search and share it with the other recruiters", "wrote the lessons down for the other recruiters", "The knowledge is shared, though a document is quickly forgotten."],
        ["weak", "Keep Dev's searches for the end of the year", "moved this manager's searches to the end of the year", "An empty seat would cost the team more the longer it stayed open."],
        ["harmful", "Set a limit of five candidates for each manager", "limited every manager to a handful of candidates", "A tired choice would replace a good one."],
      ],
    },
  ]
);

export const UNTIL_FRIDAY = caseStudy(
  "junior-recruiting-two-offers",
  "Until Friday",
  "It is Tuesday. Sana is your best candidate for an analyst role. She has one interview left, planned for next Monday. She calls: another company has made her an offer and wants an answer by Friday. \"I would rather come to you,\" she says.",
  [
    {
      skill: OWNERSHIP, topic: 2, prompt: "What do you do first?",
      when: "with the best candidate holding another offer that ends in days",
      ask: "Tell us about a candidate you nearly lost. What did you do that day?",
      explanation: "The last interview can move, and three days are enough for it. The manager can only help if he hears about it today.",
      options: [
        ["strongest", "Tell the manager today, and ask to hold the last interview by Thursday", "told the manager at once and asked for an earlier interview", "The candidate gets a fair decision before the other offer runs out."],
        ["acceptable", "Ask Sana whether the other company would give her until next Tuesday to decide", "asked whether the other company would wait longer", "It might bring a few days, but the candidate has to ask for them."],
        ["weak", "Tell her that the process is the same for everybody", "insisted on the usual process and its dates", "The process would run on perfectly without its best candidate."],
        ["harmful", "Tell her that the job is hers, and settle the rest later", "promised the job before the decision", "If the team chose differently, somebody would have given up a real offer."],
      ],
    },
    {
      skill: UPDATES, topic: 1, prompt: "On Wednesday Sana asks what salary she can expect. The range is approved and has not been published. What do you tell her?",
      when: "with a candidate asking about pay before the range is public",
      ask: "How do you handle a question about salary that you may not answer yet?",
      explanation: "She has to compare two offers by Friday. An approved range that you may share helps her decide, and a made-up number would hurt both sides.",
      options: [
        ["strongest", "Ask the manager whether you may share the range today, and tell her when she will hear", "asked for leave to share the range and said when an answer would come", "The candidate can compare two offers in time and with true figures."],
        ["acceptable", "Tell her that the salary will be in the written offer, which comes after the last interview", "pointed to the written offer that would follow", "It is correct, although the other offer will have run out by then."],
        ["weak", "Ask her what the other company pays, and say nothing else", "asked only what the other company pays", "The candidate would give away an advantage and receive nothing for it."],
        ["harmful", "Name a figure above the range so that she stays interested", "named a figure above the range", "The real offer would then feel like a broken promise."],
      ],
    },
    {
      skill: WRITING, topic: 3, prompt: "On Thursday evening the team decides for another candidate. What do you do about Sana?",
      when: "with the team choosing somebody else on the eve of another deadline",
      ask: "How soon do you tell people that they were not chosen, and in what way?",
      explanation: "She has to answer the other company tomorrow. Hearing it tonight, from a person, lets her take the other offer in time.",
      options: [
        ["strongest", "Call her this evening, tell her, and thank her for having been open", "called the same evening with the decision and thanks", "The other offer can still be accepted, and the person was treated with respect."],
        ["acceptable", "Send her a clear and friendly message first thing on Friday morning", "wrote a kind message early the next morning", "The news comes in time, but with only hours left to act on it."],
        ["weak", "Wait until the other candidate has signed", "waited for the chosen person to sign", "Somebody would be kept on hold without knowing it."],
        ["harmful", "Tell her that nothing has been decided, in case the other candidate says no in the end", "said that nothing had been decided", "A real job could be refused for one that no longer exists."],
      ],
    },
  ]
);

export const WRONG_QUESTION = caseStudy(
  "junior-recruiting-question",
  "A question that should not be asked",
  "After an interview a candidate, Farah, writes to you. One of the interviewers, a senior manager, asked her whether she planned to have children, \"because the role involves travel\". She still wants the job. The other two interviewers have not mentioned it.",
  [
    {
      skill: INTERVIEWING, topic: 2, prompt: "What do you do first?",
      when: "with a candidate reporting a question about having children",
      ask: "Somebody tells you about unfair treatment. What are your first steps?",
      explanation: "She has raised something serious and should know that it was heard. HR has to know, because it is not yours to settle alone.",
      options: [
        ["strongest", "Thank her, say that the question was wrong, and take it to HR today", "thanked the candidate, called the question wrong and informed HR that day", "The candidate feels heard, and the matter lies with people who can act."],
        ["acceptable", "Pass her message on to HR and wait for them to tell you what to answer", "passed the message to HR and waited for instructions", "HR is involved as it should be, but the candidate hears nothing meanwhile."],
        ["weak", "Explain to her that he surely only meant the travelling and did not want to offend her", "explained that the interviewer had meant well", "The candidate would learn that complaints are answered with excuses."],
        ["harmful", "Advise her not to mention it if she wants the job", "advised the candidate to stay silent", "The company would add pressure to an injury and could face a claim."],
      ],
    },
    {
      skill: INTERVIEWING, topic: 1, prompt: "The decision about Farah is due tomorrow. How should her interview with this manager be used?",
      when: "with one interviewer's rating spoiled by an unlawful question",
      ask: "How do you repair a selection process when one step has gone wrong?",
      explanation: "An answer to a question that should not have been asked must not play a part. What the others saw, and a fresh talk about the skills, can.",
      options: [
        ["strongest", "Leave his rating out, and let someone else ask her the questions he was meant to cover", "left that rating out and had somebody else cover its subjects", "The decision is complete again, and only the work counts in it."],
        ["acceptable", "Decide with the ratings of the two other interviewers alone", "decided with the remaining ratings alone", "It is fair, though part of the needed skills would stay unexamined."],
        ["weak", "Use his rating, but ask him to write a line that explains it", "kept the rating and asked for an explanation", "An opinion formed on family plans would still influence the result."],
        ["harmful", "Turn her down, to avoid any trouble with the manager later", "turned the candidate down to avoid trouble", "The person who spoke up would lose the job for it."],
      ],
    },
    {
      skill: OWNERSHIP, topic: 3, prompt: "HR asks what would prevent this. What do you suggest?",
      when: "with HR asking how to keep private questions out of interviews",
      ask: "Which question about a job's demands can you put to every candidate without harm?",
      explanation: "The manager needed to learn about travel. A question every candidate gets, about the travel itself, covers it without touching anybody's family.",
      options: [
        ["strongest", "Agreed questions for each interview, such as \"The role has six trips a year. Does that work for you?\"", "proposed agreed questions about the demands of the job itself", "Interviewers learn what they need to know without touching private life."],
        ["acceptable", "A short training for everybody who holds interviews, repeated once a year", "proposed a yearly training for interviewers", "It raises awareness, but months later the old habits come back."],
        ["weak", "A line about fairness in the invitation", "proposed a sentence on fairness in the invitation", "Candidates would read it, and the interviewers would not."],
        ["harmful", "Only women should interview women", "proposed that only women interview women", "People would be sorted by sex where they should be treated alike."],
      ],
    },
  ]
);

export const NUMBERS = caseStudy(
  "junior-recruiting-numbers",
  "Numbers for Monday",
  "On Monday you present hiring to the management team. Last quarter's goal was 20 people. 14 have joined. Another 5 have signed and start next month. One of the 14 left after three weeks.",
  [
    {
      skill: UPDATES, topic: 1, prompt: "Which line opens your report?",
      when: "with a hiring goal missed and more people about to start",
      ask: "How do you open a report when the goal was not reached?",
      explanation: "It gives the goal, what was reached and what is on its way, and it does not leave out the person who left.",
      options: [
        ["strongest", "\"14 of 20 joined and one has left again. 5 more have signed and start next month.\"", "opened with goal, result, the early leaver and those still to come", "Leadership sees the true position in a line and can plan with it."],
        ["acceptable", "\"14 of 20 people have joined, which is 6 fewer than the goal for the quarter.\"", "opened with the number that joined and the gap", "The gap is stated honestly, but the people already signed are left out."],
        ["weak", "\"It was a difficult quarter for hiring in the whole industry.\"", "opened with how hard the market had been", "It would sound like an excuse before any fact was given."],
        ["harmful", "\"19 of 20 people were hired.\"", "opened with a total that hides the gap", "Somebody would count the empty desks and stop trusting the report."],
      ],
    },
    {
      skill: UPDATES, topic: 3, prompt: "The first question will be why one person left after three weeks. What do you do before Monday?",
      when: "with an early departure that leadership is sure to ask about",
      ask: "Somebody left soon after joining. How did you find out why?",
      explanation: "The person knows the reason best, and the manager has another part of it. One talk with each gives you an answer in place of a guess.",
      options: [
        ["strongest", "Speak with the person who left and with the manager, and bring what you may share", "talked to the person who left and to the manager", "Two views together show whether the job, the team or the hiring was at fault."],
        ["acceptable", "Read the notes from the interviews again to see whether there was a sign", "read the notes from the interviews again", "A warning sign may be found there, but not what happened after the first day."],
        ["weak", "Prepare the answer that one person does not mean anything", "prepared to say that a single case means nothing", "The same reason could drive out the next person as well."],
        ["harmful", "Say on Monday that the person was not a good fit, since nobody is likely to check it", "blamed the person who had left", "Leadership would learn nothing, and an absent person would be wronged."],
      ],
    },
  ]
);

export const NEPHEW = caseStudy(
  "junior-recruiting-referral",
  "The director's nephew",
  "A director sends you his nephew's resume for a junior role: \"Please make sure he gets an interview.\" Eighty people have applied. By the points you agreed for the role, the nephew would be somewhere in the middle. Eight will be invited.",
  [
    {
      skill: "Integrity", topic: 2, prompt: "What do you do?",
      when: "with a director asking for an interview for a relative",
      ask: "Has somebody with influence asked you for a favour in hiring? What did you say?",
      explanation: "The same rule for all eighty protects the others, the nephew and the director too. Telling the director how it works is part of it.",
      options: [
        ["strongest", "Judge him by the same points as the rest, and tell the director that this is what you are doing", "judged the relative by the same points and told the director so", "Every applicant can trust the process, and the director knows where it stands."],
        ["acceptable", "Invite him as a ninth person, so that nobody loses a place because of him", "added the relative as an extra interview", "Nobody loses a place, but others in the middle of the list had no such chance."],
        ["weak", "Put the resume aside and hope that the director forgets about it", "put the resume away and said nothing", "The director would ask again, and the matter would be more awkward."],
        ["harmful", "Invite him in place of the eighth and move his points up so that it looks right on paper", "gave the relative another person's place and raised the points", "Somebody better would be left out by a false record."],
      ],
    },
  ]
);

export const WAITING = caseStudy(
  "junior-recruiting-waiting",
  "Twenty-three people waiting",
  "You take over the open roles of a colleague who has left. In the list you find 23 candidates who had an interview between three and seven weeks ago and never got an answer. For 9 of them the job is still open.",
  [
    {
      skill: OWNERSHIP, topic: 3, prompt: "How do you go about it?",
      when: "with interviewed people found waiting for an answer for weeks",
      ask: "You find that people have been waiting for a reply from your team. What do you do first?",
      explanation: "All 23 are owed an answer, and for nine it can still be a good one. A message this week, with an apology, is worth more than a perfect one next month.",
      options: [
        ["strongest", "Write to all 23 this week with an apology, and call the 9 to ask if they are still interested", "wrote to everybody that week and called those whose job was still open", "Each person gets an answer, and some good candidates may still say yes."],
        ["acceptable", "Call the 9 for the open jobs now, and write to the other 14 as soon as there is time", "called the few for open jobs and postponed the others", "The open jobs gain, while most people go on waiting without a word."],
        ["weak", "Begin with new candidates, since the old ones will have found something by now", "started with new candidates for the open jobs", "Work already paid for would be thrown away, and the old ones stay ignored."],
        ["harmful", "Close all 23 in the system so that the list is clean", "closed all the cases in the system", "A clean screen would hide people who had given their time."],
      ],
    },
  ]
);

export const SECRET = caseStudy(
  "junior-recruiting-secret",
  "What the candidate brought along",
  "In an interview for a sales role a candidate offers to bring the customer list of his present employer. \"That would save you a year,\" he says. The sales manager is delighted and wants to make an offer the same day.",
  [
    {
      skill: "Integrity", topic: 2, prompt: "What do you say to the sales manager?",
      when: "with a candidate offering a present employer's customer list",
      ask: "What would make you doubt a candidate whom everybody else likes?",
      explanation: "The list belongs to someone else, and using it would harm your company too. It also shows what he may one day do with yours.",
      options: [
        ["strongest", "We cannot take the list, and the offer itself should make us ask how he would treat ours", "refused the list and questioned how the person would treat our own data", "The company avoids a legal case and sees the risk behind the charm."],
        ["acceptable", "We can make him an offer, provided he leaves the list where it is", "agreed to an offer without the list", "The list stays away, but the warning about the person goes unheard."],
        ["weak", "That is for the lawyers to decide, once he has started in the job", "left it for the lawyers to settle after the start", "By then the list could already be in use."],
        ["harmful", "Make the offer today, before another company gets the list", "supported a quick offer because of the list", "The company would profit from a theft and invite one of its own."],
      ],
    },
  ]
);

export const JUNIOR_RECRUITING = buildPaper("junior-recruiting", "Talent and Hiring, Junior", [
  "A recruiter is asked to find a few suitable people among very many, so clear needs and precise searches save weeks.",
  "Hiring managers rarely say at once what they need, and the recruiter brings it out through questions, figures and fair interviews.",
  "For a candidate the recruiter is the company, and one careless question or shared resume can harm a person and the firm's name.",
  "A hire counts once the person stays and does good work, so honest reports and answers matter as much as signed offers.",
], [
  TWO_TITLES, STRONG_DEVELOPER, HOW_MANY, DISAGREEMENT, SAME_QUESTIONS, NO_PLACE, SOURCES, FRIDAY_UPDATE, NOTICE_PERIOD, FRIENDS_REQUEST, FOUR_INTERVIEWERS, SLOW_OFFER, ADVERTISEMENT, HIRED_WELL, REFUSAL,
  STUCK, UNTIL_FRIDAY, WRONG_QUESTION, NUMBERS, NEPHEW, WAITING, SECRET,
]);
