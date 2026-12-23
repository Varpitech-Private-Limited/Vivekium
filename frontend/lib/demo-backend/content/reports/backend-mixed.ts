import type { Dossier } from "../types";

export const GRACE: Dossier = {
  marks: { conceptual: "WRPRRPRWRV", cases: "KAASSAKKKAKKAKAKKKKK" },
  grades: { overall: "P", job: "P", functional: "P", business: "P", outcomes: "P" },
  narrative:
    "Grace has built services in Go for several years and owns the databases behind them. That experience shows. She found the right cause for blocked transactions, chose a sound index and made a repeated payment harmless. The ideas carry over to this job even though the language does not: she misread a common trap in Python and would need some months to be fluent.\n\nThe wider role is further away. She tends to meet a problem with people by asking someone else to decide, and a new customer or rule by building at once. She may be a better match for a senior engineering post without the lead duties, and it is worth asking which of the two she wants.",
  strengths: ["Practical knowledge of PostgreSQL under load", "Makes repeated requests safe", "Tests one region before a wider release"],
  gaps: ["Little evidence of Python in real work", "Leaves decisions about people and priorities to others"],
  focus: ["How quickly she has learned a language before", "Whether she wants to lead"],
  skills: {
    Python: ["P", "Handles large files sensibly, and did not see that a default list is shared between calls. Her resume shows no Python in a job.", "Lists Go, not Python, as her working language."],
    PostgreSQL: ["M", "Prevents blocked transactions by a fixed order of rows and picks a fitting index. She missed one safe step for a large table.", "Owns the PostgreSQL schemas of her services at Cypress Sample Cloud."],
    "System design": ["P", "Stores a key to make a repeat harmless. For a slow service she would make the whole page wait, and she left a design argument to a senior colleague.", "Lists system design among her skills, without an example."],
    "Event queues": ["P", "Knows that messages may arrive twice, and would leave their order to each worker.", undefined],
    Ownership: ["P", "Takes care of her own service. Problems between people or teams are passed on.", undefined],
    "Clear writing": ["P", "Gave other teams a date where they needed a contract.", undefined],
  },
  job: {
    remarks:
      "Two of the three must-have skills are partly in place, and the third is strong for her experience. Grace thinks clearly about databases and can say why one order of rows prevents a block. System design is sound for a single service and less so where several services meet. Python is the open question. She reasoned well about memory, which is the same in any language, and stumbled over a feature that every daily user of Python has met. Her resume names Go throughout, so this is a real change of tools and not a formality.",
    aligned: ["Databases under real load", "Safe repetition of requests"],
    partial: ["Design across several services", "Testing a payment call"],
    gaps: ["Working fluency in Python"],
    probes: [
      "What have you written in Python, and who used it?",
      "How did you learn Go, and how long was it before you reviewed other people's code?",
      "What should a page show when one of three services does not answer?",
    ],
    groups: {
      must: ["P", "PostgreSQL is good, system design is partly there and Python still has to be shown."],
      nice: ["P", "The first half of queue handling is clear and the second is not."],
      capabilities: ["P", "Dependable within her own service. Little was shown beyond it."],
    },
  },
  functional: {
    remarks:
      "Grace is at her best when a problem has a technical answer. She looked for the cause of the Monday slowdown in a sensible way and kept a run's progress so that it could continue. In matters that need someone to lead, she waited: for the next run to show whether the fault was gone, for the head of engineering to settle a review, for an overloaded colleague to find time. A lead in this team has to move first in such moments. She may never have been asked to, and that is worth finding out.",
    aligned: ["Methodical work on a technical fault"],
    partial: ["Setting an order of work between two teams"],
    gaps: ["Taking the decision when a group cannot", "Building a second person who can step in"],
    probes: [
      "When did you last decide something your team disagreed about?",
      "What would you do in the first ten minutes of a failed payment run?",
      "Would you like to lead people? What do you expect to be difficult?",
    ],
    groups: {
      depth: ["M", "Good technical reasoning about failure and about slow queries."],
      leadership: ["P", "Prefers that others settle disagreements."],
      execution: ["P", "Waited where a failed run needed a decision."],
      stakeholders: ["P", "Told other teams what they wanted to hear and not what they needed."],
    },
  },
  business: {
    remarks:
      "Grace shows good technical instincts about growth and less interest in what lies behind it. For the large customer she suggested spreading the orders, and asked whether the contract could start later instead of what it promised. She would have stored every event for five years to be safe under the new rule. In the plan for the quarter she wanted to begin everything and see what moved. None of this is unusual for an engineer who has worked inside one service. It does mean that somebody else would have to supply the business view at first.",
    aligned: ["Sees early that a burst needs special handling"],
    partial: ["Choosing between requests"],
    gaps: ["Asking what a rule or a contract requires"],
    probes: [
      "Who uses your present service, and what do they pay for?",
      "Tell me about a request you turned down. What was the reason?",
      "What would you want to know about this customer before you design anything?",
    ],
    groups: {
      sector: ["P", "Would keep everything, without asking what has to be kept."],
      model: ["P", "Looked for more time where the promise was the point."],
      stage: ["M", "Recognised the burst as the problem and proposed to spread it."],
      agenda: ["P", "Started all work at once in place of a choice."],
    },
  },
  outcomes: {
    remarks:
      "There are good signs here and not yet a pattern. Grace reduced the risk of a double payment and tried a faster search in one place before releasing it to all, which is how lasting improvement starts. Elsewhere the follow-through was missing. A new service would replace the old prices in a single step, a purchase would be judged by whether it arrived on time and upkeep would wait for the next fault. Her resume describes what she owns and not what changed because of her. The next round should ask for one result, told from beginning to end.",
    aligned: ["Limits the size of a first release"],
    partial: ["Planning ahead for larger tables"],
    gaps: ["Measuring the value of a decision", "Time set aside for upkeep"],
    probes: [
      "What is better at Cypress Sample Cloud because you were there?",
      "How did you know that your last large change had worked?",
      "Which fault in your service keeps coming back?",
    ],
    groups: {
      impact: ["M", "Tries a change in one region first, and seldom asks what a purchase was worth."],
      delivery: ["P", "Would switch four teams to a new service in one evening."],
      scale: ["M", "Takes growth seriously and starts early."],
      sustain: ["P", "Repairs well, and leaves upkeep to chance."],
    },
    results: [
      ["P", "Saves the progress of a run, but would wait to see whether the next one succeeds."],
      ["P", "Would keep the one expert free for calls, where written steps are needed."],
      ["P", "Would call a further meeting to settle a review."],
      ["M", "Reduced the cause of a double message, at the cost of speed."],
      ["P", "No sign yet of how she would bring new people in."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Grace could join quickly if she wants a role in another language.",
    rationale: "Her notice is no longer than thirty days and she is looking actively. She lives in Pune, and the working arrangement still has to be agreed. The question that matters more is whether she wants to leave Go behind.",
    unknowns: ["Interest in working mainly in Python", "Expected pay", "Willingness to move"],
    probes: ["Why this role, when your experience is in Go?", "Which working arrangement would suit you?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "Grace may stay, depending on how the change of language and duties suits her.",
    rationale: "She has been with her present employer since 2019, which speaks for steadiness. A role with new tools and lead duties at the same time is a large change. Without support in the first months the fit could wear thin.",
    unknowns: ["Her own wish for the next few years"],
    probes: ["What do you want to be known for in three years?", "What would make you regret the move?"],
  },
};

export const HARSH: Dossier = {
  marks: { conceptual: "RRRRWPWWRW", cases: "SKASAKAAAASAAASAAKSK" },
  grades: { overall: "P", job: "P", functional: "M", business: "M", outcomes: "P" },
  narrative:
    "Harsh has good instincts and an incomplete toolkit. He stopped a failing payment run before he touched anything else, met a struggling colleague alone and with facts, and told his team honestly about a decision he had argued against. People would trust him.\n\nSystem design is a must-have for this job and it is not there yet. He could not say what makes a repeated payment harmless, and he would split a run in two where each payment needs a state of its own. His resume does not claim the skill either. With a strong designer beside him he could grow into the role. Without one, the first months would carry real risk.",
  strengths: ["Stops the damage before he looks for the cause", "Honest and direct with people", "Asks what was promised to the customer"],
  gaps: ["System design for payments and for several services", "Checking whether a purchase or change paid off"],
  focus: ["A design exercise on a repeated payment", "Who could support him in design in the first half year"],
  skills: {
    Python: ["H", "Accurate on every Python problem, including the cases a payment test has to cover.", "Builds Django and Python services at Willow Example Apps."],
    PostgreSQL: ["P", "Chose the right index. He was unsure about blocked transactions and left out a safe step for a large table.", "Works with PostgreSQL behind his Django services."],
    "System design": ["N", "Would wait a moment before each payment instead of recognising a repeat, and would let one slow service hold the whole page.", undefined],
    "Event queues": ["P", "Knows that a message can come twice, and would reduce the workers instead of making the handler safe.", undefined],
    Ownership: ["M", "Acts early, informs people and stays with the problem until the service runs.", undefined],
    "Clear writing": ["M", "Chooses plain and honest messages, to his team as well as to others.", undefined],
  },
  job: {
    remarks:
      "The three must-have skills give an uneven picture. Python is a clear strength, down to details that take real use to learn. PostgreSQL is good for everyday work and thin under pressure. System design is missing, and this is the skill the job leans on when settlement fails at night. Harsh does not hide it: his resume lists Django and not design. The gap is specific, which helps. He has not yet had to build something where the same request may arrive twice or where several services must agree, and those are the cases this team meets every week.",
    aligned: ["Python in daily use", "Finding a fitting index"],
    partial: ["Transactions and large tables in PostgreSQL"],
    gaps: ["Designing for repeated requests", "Designing for a slow or missing service"],
    probes: [
      "A customer presses pay twice. Walk me through what your system does.",
      "Which parts of your present system did you design, and which were given to you?",
      "What would you like to learn first from a senior designer?",
    ],
    groups: {
      must: ["P", "Python is strong, PostgreSQL is partial and system design is missing."],
      nice: ["P", "Has the first idea about queues and not yet the practice."],
      capabilities: ["M", "Takes responsibility and speaks plainly."],
    },
  },
  functional: {
    remarks:
      "Harsh leads better than he designs. When the settlement run stopped, he held the next one, found out what had been paid and only then thought about how to go on. With an engineer who had missed three dates he chose a private talk and named what each delay had caused. He explained an unpopular decision without pretending to like it. In a technical disagreement he went with the majority, probably because he could not weigh the designs himself. That is the link between his strong and his weak side.",
    aligned: ["Clear first steps in an incident", "Private and factual talks about performance"],
    partial: ["Agreeing technical contracts with other teams"],
    gaps: ["Settling a design question on its merits"],
    probes: [
      "Tell me about the hardest conversation you have had with a colleague.",
      "How do you decide when you do not know enough about the subject?",
      "Which decision of yours did your team accept without liking it?",
    ],
    groups: {
      depth: ["M", "Finds the cause of a slow query, and goes less deep where design is needed."],
      leadership: ["M", "Speaks to people early and with respect."],
      execution: ["M", "Protects the payments first and informs those affected."],
      stakeholders: ["M", "Open with his team about decisions from above."],
    },
  },
  business: {
    remarks:
      "Harsh thinks about customers. For the very large contract he asked what had been promised about each order and what a late one would cost, which is the question that matters most. On the transport rule he was quick to build, though his idea of a signature in the driver app was close to what may be needed. He would let the customer's promise and a leader's request fill the plan and move upkeep to the following quarter. His sense for the business is ahead of his experience, and a manager can build on that.",
    aligned: ["Begins with the promise to the customer"],
    partial: ["Reading a rule before acting on it", "Defending time for upkeep"],
    gaps: [],
    probes: [
      "What do customers of your present product complain about most?",
      "How would you explain to a sales colleague that a date cannot be kept?",
      "Which of your features made the most difference to a customer?",
    ],
    groups: {
      sector: ["M", "Practical about drivers' work, and early to build."],
      model: ["H", "Asked for the promise behind the volume."],
      stage: ["M", "Would work with the customer to spread the load."],
      agenda: ["M", "Puts the company's promises first."],
    },
  },
  outcomes: {
    remarks:
      "Harsh limits damage well and does not yet prevent it. He released a faster search and waited to hear whether the calls stopped. The cause of the double message was met with fewer workers, which hides it. For next year's growth he would delete old shipments, a step the operations team is unlikely to accept. Missed dates would be met with daily written reports. These answers show somebody who has had to cope with results and has not been taught how to plan for them. Several of the job's results rest on design, so they depend on the same gap.",
    aligned: ["Protects people from the effect of a failure"],
    partial: ["Moving one team at a time to a new service"],
    gaps: ["Removing the cause of a fault", "Planning for growth"],
    probes: [
      "Which fault did you solve for good, and how do you know?",
      "What would you do if the table doubled again and nothing could be deleted?",
      "How do you find out that a project is late without asking for daily reports?",
    ],
    groups: {
      impact: ["P", "Waits for complaints to stop instead of measuring."],
      delivery: ["M", "Sensible steps for a release, heavy control for late work."],
      scale: ["P", "Would remove old data to gain time."],
      sustain: ["P", "Treats the effect more often than the cause."],
    },
    results: [
      ["P", "Protects a failed run well, and does not yet know how to make it repeatable."],
      ["M", "Would write the steps down and keep people informed."],
      ["P", "Supports reviews and cannot yet lead one."],
      ["P", "Reduced the workers where the handler needed the fix."],
      ["M", "Patient with colleagues, which helps new people to begin."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Harsh can join at once and is looking actively.",
    rationale: "He has no notice to serve. He lives in Noida and we do not know whether he would move to Bengaluru. His pay expectations are open. An immediate start usually means that other talks are close to a result, so a quick answer matters.",
    unknowns: ["Willingness to move", "Why he can start immediately, although his resume shows a current job"],
    probes: ["Your resume shows a current role and an immediate start. How do the two fit together?", "Would you move to Bengaluru?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "Harsh may stay if he is taught the parts he lacks.",
    rationale: "He has been in his present job since 2020. This role would ask for a skill that he does not have yet, and people leave when they feel that they are failing. A named mentor and a smaller first task would change the outlook clearly.",
    unknowns: ["What he hopes to learn"],
    probes: ["What do you want to be able to do in two years that you cannot do now?", "What support has helped you most in the past?"],
  },
};

export const MANAV: Dossier = {
  marks: { conceptual: "WRPRWPWWNV", cases: "KKXAAXKAKKAXAAKKAKAA" },
  grades: { overall: "P", job: "P", functional: "P", business: "P", outcomes: "P" },
  narrative:
    "Manav is a business analyst who writes SQL every day and uses Python for his reports. He brings something useful from that side: he asks what a change is worth, speaks to other teams in their own words and accepts that a decision once taken has to be made to work.\n\nThe job is for a senior backend engineer, and his experience stops short of it. He has not built a service, did not answer on what happens when a worker stops half way and would answer a slow search with more indexes. We suggest a hold. If a role opens between planning and engineering, he would be a more natural candidate for it, and he may prefer it too.",
  strengths: ["Explains a change through its value", "Comfortable with other departments", "Works with SQL every day"],
  gaps: ["No experience in building or running services", "System design for payments"],
  focus: ["Whether he wants to become an engineer or to work beside engineers"],
  skills: {
    Python: ["P", "Uses Python for reports. He handled a large file sensibly and missed how a default list behaves.", "Lists Python beside SQL and Excel. No services are described."],
    PostgreSQL: ["P", "Knows which index fits a query he can see. Blocked transactions and safe changes to live tables are new to him.", "Builds SQL reports for a sales team."],
    "System design": ["N", "Could not say how a repeated payment is recognised, and would have the page wait for its slowest part.", undefined],
    "Event queues": ["N", "Did not answer what happens when a worker stops, and would leave the order of messages to each worker.", undefined],
    Ownership: ["P", "Takes care of agreements. In a technical failure he looks to others.", undefined],
    "Clear writing": ["M", "Puts matters in words that a manager or a customer can use.", undefined],
  },
  job: {
    remarks:
      "Manav meets this job at its edge and not at its centre. His SQL is real and he can choose an index for a query in front of him. Python serves his reports. The work described here is of another kind: services that run all day, payments that may arrive twice and tables that change while people use them. He has not had to do these things, and his answers show it without pretending otherwise. Two of the skills the job needs are close to missing. That is a matter of several years of practice and not of a short course.",
    aligned: ["Choosing an index for a known query"],
    partial: ["Python for reports", "Handling large files"],
    gaps: ["Designing and running services", "Working with queues"],
    probes: [
      "What is the largest thing you have built that ran without you?",
      "What draws you from analysis to backend engineering?",
      "How would you prepare for a role like this over the next year?",
    ],
    groups: {
      must: ["P", "SQL and some Python are in place. System design is not."],
      nice: ["N", "Queues have not been part of his work."],
      capabilities: ["P", "Clear in words, cautious when a system fails."],
    },
  },
  functional: {
    remarks:
      "In situations between people Manav did well. He gave two teams an order of work, kept his own team informed and gave other teams a place at the table. In situations with a technical core he fell back on activity: more indexes for a slow search, a second look from the head of engineering for a design he could not weigh. He would lead with the help of others, and a senior engineer has to be that help. For a role that joins planning and engineering, the same result would read much better.",
    aligned: ["Working with other teams"],
    partial: ["Order of work under pressure", "Sharing knowledge in the team"],
    gaps: ["Judging a technical design", "First steps in a system failure"],
    probes: [
      "How do you decide when two experts disagree and you cannot check the facts?",
      "Tell me about a time when an analysis of yours changed a decision.",
      "What would you do at midnight if the run you own had stopped?",
    ],
    groups: {
      depth: ["P", "Adds measures to a problem before looking for its cause."],
      leadership: ["P", "Friendly and fair, and dependent on others for technical decisions."],
      execution: ["P", "Orders the work of others well, and waits when a system fails."],
      stakeholders: ["M", "Includes other teams and speaks their language."],
    },
  },
  business: {
    remarks:
      "One might expect the business side to be the strength of an analyst, and in part it is. Manav asked about volume and planned the quarter around what the company had promised. On the transport rule he wanted to wait for the first request and collect the records then, which a regulator would not accept. For the evening burst he would run enough machines all day to cover the peak, a costly answer to a problem of one hour. He sees the value of a decision more easily than its cost. That is useful, and it is half of what this role needs.",
    aligned: ["Plans around the company's promises"],
    partial: ["Understanding what drives volume"],
    gaps: ["Weighing the cost of a solution", "Acting on a rule before it applies"],
    probes: [
      "What does your sales team do differently because of your reports?",
      "How would you compare the cost of two technical solutions?",
      "Which rule or audit has affected your work?",
    ],
    groups: {
      sector: ["N", "Would wait for the first request, which comes too late."],
      model: ["M", "Asks about volume and what it means for the plan."],
      stage: ["P", "Would pay for a peak all day long."],
      agenda: ["M", "Keeps the company's promises in view."],
    },
  },
  outcomes: {
    remarks:
      "Manav cares whether something worked, which not everybody in the engineering candidates did. He wanted to hear from the regions after a release and asked the team for its view of a purchase half a year later. The results this job names are out of reach for now, because each depends on building or running a service: a settlement run that continues by itself, a fault that is removed at its root, a safe first release for a new engineer. His own results are in reporting. They are described in one line, and more detail there would help him.",
    aligned: ["Interest in whether a change had an effect"],
    partial: ["Asking users after a release"],
    gaps: ["Results from a running service", "Preventing a fault from returning"],
    probes: [
      "Which of your reports is used every day, and by whom?",
      "What happened after a report of yours turned out to be wrong?",
      "What result would you want to show after your first year?",
    ],
    groups: {
      impact: ["M", "Follows up with the people affected."],
      delivery: ["P", "Would move every team to a new service at once."],
      scale: ["N", "Would look at growth when it becomes a problem."],
      sustain: ["P", "Relies on people to watch where a system should."],
    },
    results: [
      ["N", "Has not worked on a run of this kind and would wait for the next one."],
      ["P", "Could write a readable runbook with an engineer beside him."],
      ["P", "Would invite others to a review and could not yet lead it."],
      ["P", "Would ask someone to watch the queue instead of repairing it."],
      ["N", "Would need this support himself at first."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Manav may join, though his notice uses all of the time available.",
    rationale: "His notice runs up to sixty days, the full joining window. He lives in Chennai and has not said whether he would move. For him this would be a change of profession, so he may weigh it longer than others.",
    unknowns: ["Willingness to move", "Expected pay", "How serious the wish to change profession is"],
    probes: ["What have you done so far to move into engineering?", "Could you leave earlier than your notice says?"],
  },
  stay: {
    likelihood: "Low",
    statement: "Manav is unlikely to stay long in this role as it is written.",
    rationale: "He has been with one employer since 2020 and is not somebody who moves quickly. The risk lies in the fit: most days would be spent on work he has not done before, and little on the work he does well.",
    unknowns: ["Whether a role in planning would interest him"],
    probes: ["Which part of your present work would you miss?", "What would tell you after six months that the move was right?"],
  },
};

export const KIRAN: Dossier = {
  marks: { conceptual: "WVPRWPVRNW", cases: "XKXAXXASXXKNSAKXKXAX" },
  grades: { overall: "N", job: "N", functional: "P", business: "N", outcomes: "N" },
  narrative:
    "Kiran is early in his career and has done honest, useful work: a billing portal that about forty distributors rely on, a faster invoice search and releases that no longer go out by hand. He is thoughtful with colleagues and wants to learn.\n\nThis job is several steps ahead of him. It asks for Python, PostgreSQL and design at a level that others build on, and his experience is in PHP and MySQL. He would have sent a bank file again after a failed run, which could have paid drivers twice, and he left a question on a legal duty unanswered. He also wants to work fully remote, which this role does not offer. We recommend not to proceed, and to keep him in mind for a junior post.",
  strengths: ["Improves what he is given to look after", "Asks for contracts and reviews between teams", "Open about what he wants to learn"],
  gaps: ["All three must-have skills are below the level of the job", "Takes risky shortcuts when payments are at stake", "Wants to work fully remote"],
  focus: ["A junior backend role with a mentor would suit him better"],
  skills: {
    Python: ["N", "Expected each call to start with a new list, and would give a worker more memory instead of reading a file in parts.", "Wrote a price import and a reconciliation script in Python."],
    PostgreSQL: ["P", "Chose the right index, which matches his work on MySQL. Blocked transactions and safe table changes are new to him.", "Has used MySQL. No PostgreSQL is listed."],
    "System design": ["N", "Compared amounts to spot a repeated payment, which would stop two honest payments of the same size.", undefined],
    "Event queues": ["N", "Left one basic question about queues unanswered and misjudged the other.", undefined],
    Ownership: ["P", "Looks after his portal with care. In a failure with money he reached for the quickest way out.", "Took over the billing portal and improved its releases."],
    "Clear writing": ["P", "Asks other teams for agreement, and shares bad news late.", undefined],
  },
  job: {
    remarks:
      "None of the three must-have skills reaches the level this job needs. Kiran's strongest answer was on an index, and it fits the slow invoice search he repaired at work. Python so far means two scripts, and he misread how the language behaves in a common case. Payments were the most serious point: his way of recognising a repeated payment would also refuse a real one. He is learning, and his resume says plainly what he has done. The distance to a senior post that others rely on is too large for training on the job.",
    aligned: ["Choosing an index for a slow search"],
    partial: ["Knowing which cases a payment test needs"],
    gaps: ["Python beyond scripts", "Design for repeated payments", "Queues"],
    probes: [
      "What did you change in the invoice search, and how did you know it was faster?",
      "What does your reconciliation script do when a row is missing?",
      "Which kind of mentor has helped you most?",
    ],
    groups: {
      must: ["N", "PostgreSQL is partly there through MySQL. Python and system design are not."],
      nice: ["N", "Queues have not been part of his work."],
      capabilities: ["P", "Careful with what he knows, hasty where he is unsure."],
    },
  },
  functional: {
    remarks:
      "Kiran works well beside others. He agreed a written contract with the teams that call his service, compared two urgent requests before choosing and asked for a guide so that knowledge is shared. Those are good habits for somebody with three years behind him. Leading is a different matter. He wanted to raise one engineer's problem in front of the team indirectly, by taking work away without a word, and he looked for agreement in a design question that needed a decision. The role expects a person others turn to, and he is still looking for such a person himself.",
    aligned: ["Clear agreements between teams"],
    partial: ["Order of work between two requests", "Sharing knowledge"],
    gaps: ["Leading a decision", "Speaking openly about a problem"],
    probes: [
      "When did a colleague teach you something that changed how you work?",
      "Tell me about a mistake of yours that others had to deal with.",
      "What would you want from your first team lead here?",
    ],
    groups: {
      depth: ["P", "Finds a technical cause when it is close to what he has seen before."],
      leadership: ["P", "Helps others learn, and avoids open talks."],
      execution: ["P", "Good at ordering work, risky when a payment run fails."],
      stakeholders: ["M", "Asks for a written contract, and passes on decisions without the reasons."],
    },
  },
  business: {
    remarks:
      "There is little here yet to build on. Kiran would have turned away orders above the present limit from the company's largest future customer and left it to them to try again. He gave no answer on a legal duty to keep records. When three requests competed he wanted to begin them all. His present job gives him forty distributors to learn from, and he does know what they need from the portal. That awareness has not yet carried over to a larger business with contracts, rules and competing promises, which this position deals with every week.",
    aligned: [],
    partial: ["Sees that a very large customer needs preparation"],
    gaps: ["Protecting a customer relationship under load", "Awareness of legal duties", "Choosing between requests"],
    probes: [
      "What do the distributors ask you for most often?",
      "What would happen to a customer whose orders are refused at six in the evening?",
      "Who decides what you work on, and how do they choose?",
    ],
    groups: {
      sector: ["N", "Gave no answer on a new duty to keep records."],
      model: ["P", "Asked whether the contract could wait, and not what it promised."],
      stage: ["N", "Would refuse orders from a new customer at the busiest hour."],
      agenda: ["P", "Would start everything and see what moves."],
    },
  },
  outcomes: {
    remarks:
      "The results of this job rest on careful handling of money and on changes that last, and Kiran's choices point the other way. He would have announced a repair before Monday showed whether it worked, replaced the price service in one step and told a colleague that the next missed date would go on his record. His own work shows more care than that: the portal's releases and its search did get better. At this size of system the same shortcuts would reach thousands of deliveries. We see a junior engineer with promise and not a senior one.",
    aligned: ["Real improvements to a small portal"],
    partial: [],
    gaps: ["Proving that a change worked", "Removing the cause of a fault", "Planning for growth"],
    probes: [
      "How long did a release take before and after you moved it to git?",
      "Which of your changes had to be taken back?",
      "What would you do differently in the portal today?",
    ],
    groups: {
      impact: ["N", "Speaks of success before it is known."],
      delivery: ["N", "Would switch everything in one step and answer delays with pressure."],
      scale: ["N", "Would look at growth when it hurts."],
      sustain: ["N", "Leaves upkeep to spare hours."],
    },
    results: [
      ["N", "Would send the bank file again without knowing who had been paid."],
      ["P", "Writes things down when asked, as with the releases of his portal."],
      ["N", "Has not yet taken part in design reviews."],
      ["P", "Watches for a fault where it should be removed."],
      ["N", "Would need this support himself."],
    ],
  },
  joining: {
    likelihood: "Low",
    statement: "Kiran is unlikely to join this role as it stands.",
    rationale: "He will not move from Pune and wants to work fully remote. His notice of ninety days is longer than the sixty this job allows. He is also talking to a product company in his own city.",
    unknowns: ["Whether his employer would release him early"],
    probes: ["Is there any arrangement other than fully remote that you would accept?", "How far along is the other process?"],
  },
  stay: {
    likelihood: "Low",
    statement: "Kiran is unlikely to stay long in this role.",
    rationale: "He looks for code reviews and a mentor who explains decisions. In this role he would be the person who gives that to others. The distance between what he wants and what the job asks for would show within months.",
    unknowns: [],
    probes: ["What would the right team look like for you?", "What are you missing in your present job?"],
  },
};
