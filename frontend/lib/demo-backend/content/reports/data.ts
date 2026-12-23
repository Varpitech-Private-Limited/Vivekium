import type { Dossier } from "../types";

export const MEENA: Dossier = {
  marks: { conceptual: "RRRRRRRRRRRRRWR", cases: "ASSSSASASSSSSAA" },
  grades: { overall: "H", job: "H", functional: "M", business: "H", outcomes: "H" },
  narrative:
    "Meena is the kind of analyst planners come back to. She tests two explanations against the data before she believes either, and then looks at a few real addresses by hand. When a forecast was ignored she wanted to sit with a planner through one round, because a correct figure that nobody uses changes nothing.\n\nHer SQL is excellent and her dashboards start from the decision and not from the data. For a junior post she is experienced, and that is the real topic for the next talk. She has led clients and coached colleagues. The company should be clear about what this role can become, or somebody else will be.",
  strengths: ["Tests an explanation before she reports it", "Builds reports around the decision a planner has to take", "Writes definitions that others can use"],
  gaps: ["Looks for the cause before she warns the people affected", "Softens a finding that is uncomfortable for her own team"],
  focus: ["Whether a junior post is large enough for her", "Pay, which is near the top of the range"],
  skills: {
    SQL: ["H", "Every problem was solved, including totals inflated by a join and rows lost by a filter. She checks real cases after the query.", "Senior analyst for three retail clients. Traced a regional rise in claims to a date field at Harbour Insurance."],
    Dashboards: ["H", "Shows a figure beside its usual range, joins reports that overlap and gives two dashboards one definition.", "Moved client reporting into tested models and shortened the nightly build."],
    "Clear writing": ["H", "Begins with what will happen and where. Her account of an error in her own team was more careful than it was clear.", "Lists reports for stakeholders among her skills."],
    Python: ["M", "Reads large files in parts. She would let a library guess between two date formats, which can change dates without a warning.", "Lists Python. The resume gives no example."],
    Ownership: ["H", "Told both teams about a wrong figure while they could still change their plan.", "Leads three client accounts and coaches two junior analysts."],
  },
  job: {
    remarks:
      "Meena meets every must-have skill of this job with room to spare. Her SQL holds up where analysts often slip: rows counted twice, empty values that vanish in a filter, a join that turns into another kind of join by accident. In her dashboards a planner sees first what needs attention and what is normal for that weekday. Her writing puts the consequence in the first sentence. Python is the one skill with a visible gap, and it is not essential here. What she says about her work and what she did in the assessment agree with each other.",
    aligned: ["Reliable SQL in awkward cases", "Dashboards that lead to a decision", "Definitions that hold for everybody"],
    partial: ["Reading mixed date formats in Python"],
    gaps: [],
    probes: [
      "Show us a dashboard of yours. Which decision does it serve, and which figures did you leave out?",
      "Two teams use different definitions of a late delivery. How do you bring them together?",
      "What did you use Python for in the last three months?",
    ],
    groups: {
      must: ["H", "SQL, dashboards and clear writing were all shown at a level above this role."],
      nice: ["M", "Python is good enough for daily work, with care needed on dates."],
      capabilities: ["H", "Owns her mistakes and tells people in time."],
    },
  },
  functional: {
    remarks:
      "Meena has a clear method. She sets two explanations against each other, asks what each would predict and looks at the pattern. Her messages to planners say what is missing, which decision it touches and when the figure will be there. Twice she was slower to speak than to work. When a depot was missing from the morning report she wanted to find the cause before telling anybody, with the meeting half an hour away. When her own team had caused an error she described it as a technical change. A good manager will help her to trust the early message.",
    aligned: ["Compares explanations before choosing one", "Writes for the decision at hand"],
    partial: ["Warning people before the cause is known", "Saying plainly that her own team was at fault"],
    gaps: [],
    probes: [
      "When did you last tell people about a problem before you understood it?",
      "Tell me about a finding that somebody important did not like.",
      "What have your two junior colleagues learned from you?",
    ],
    groups: {
      depth: ["H", "Lets the data choose between explanations."],
      leadership: ["M", "Coaches others, and is cautious with uncomfortable findings."],
      execution: ["M", "Thorough, and a little late with the first warning."],
      stakeholders: ["H", "Gives planners what they need to decide."],
    },
  },
  business: {
    remarks:
      "Meena measures her own work by whether a plan changed because of it. That is rare in an analyst and just what the head of planning is asking for. She would sit with the planners before she defends the forecast, and she would agree one list of depot codes before the first data from the new depots arrives. For festival weeks she would leave the weeks out of the forecast, although these are the weeks in which planners need it most. She knows retail and insurance well and spent a year in logistics early on. The trade will come back to her quickly.",
    aligned: ["Judges analysis by the plan it changed", "Prepares definitions before growth arrives"],
    partial: ["Forecasts for festival weeks"],
    gaps: [],
    probes: [
      "Which decision of a client changed because of your pricing experiment?",
      "How would you forecast a week that is unlike the weeks before it?",
      "What do you remember of depot work from your first job?",
    ],
    groups: {
      sector: ["M", "Knows that festival weeks are different, and would leave them out."],
      model: ["H", "Learns how planners work before she improves the tool."],
      stage: ["H", "Settles one list of codes before two depots join."],
      agenda: ["H", "Asks which plan changed, and what it saved."],
    },
  },
  outcomes: {
    remarks:
      "The results this job is measured on describe what Meena already does. A missing load would be caught by the report itself before it goes out. Twelve weekly reports would become fewer, each with a known reader, and somebody else would have run them once before she goes on leave. She followed a rise in failed deliveries to the customer whose file had changed and checked it by hand. Her resume adds two results with figures, a shorter nightly build and a pricing experiment valued by the client. Both are her own account, and the current employer has confirmed her period of work and her pay.",
    aligned: ["Reports that check themselves", "Same day answers to unusual movements", "Fewer reports with clear readers"],
    partial: ["Preventing a repeat through the process and not through care alone"],
    gaps: [],
    assumptions: ["The value of the pricing experiment is the client's estimate as she reports it."],
    probes: [
      "How did the client arrive at the value of the pricing experiment?",
      "What happened to the nightly build after you handed it over?",
      "Which report did you stop, and who noticed?",
    ],
    groups: {
      impact: ["H", "Finds the cause and warns the teams while it still matters."],
      delivery: ["H", "Leaves work that another person has already run."],
      scale: ["H", "Removes unneeded reports before she automates the rest."],
      sustain: ["H", "Builds the check into the report."],
    },
    results: [
      ["H", "The report would name a missing depot before it is sent."],
      ["H", "Compared drivers, addresses and days, and found the change on the same day."],
      ["H", "Says what is missing, what it affects and when it will be there."],
      ["H", "One definition used by every report. She has moved reporting into tested models before."],
      ["M", "Has changed a client's prices through an experiment. A planning decision would be new."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Meena is likely to join if the pay and the scope are right.",
    rationale: "Her notice is thirty days, which fits the joining window, and she is willing to move from Bengaluru to Chennai. She expects 20 LPA in a range that ends at 21. She has two other applications at an early stage and names pay as the only thing that could stop her.",
    unknowns: ["How far the other two applications have moved"],
    probes: ["What would the role need to offer besides pay?", "When would you move to Chennai, and what would you need for it?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "Meena may stay if the role grows with her.",
    rationale: "She wants to own one business's data long enough to see what her work changed. She has stayed three years and more with her last two employers. The post is junior and she is already senior in what she does, so a wider role should be planned before the end of the first year.",
    unknowns: ["Whether a senior post will open in the planning team"],
    probes: ["How would you feel about a junior title?", "What would you want to own after one year?"],
  },
};

export const LATA: Dossier = {
  marks: { conceptual: "RWRPRRRRRRRRWWR", cases: "SKSAKAASKKKAAKA" },
  grades: { overall: "M", job: "M", functional: "M", business: "M", outcomes: "P" },
  narrative:
    "Lata knows this work from the inside. She writes the queries behind daily depot dashboards at a logistics company and explains them in plain words. When a depot was missing from the report she told the planners at once and gave them the last good figure, marked as such. She was the only one of the data candidates to treat festival weeks properly.\n\nShe keeps things running and seldom changes how they run. If data is missing she asks the depots to call, and if nobody reads a report she stops it and waits for complaints. With a lead who asks for a lasting repair each time, she can become very good in this role.",
  strengths: ["Warns people at once and in useful words", "Knows how volume behaves in a logistics company", "Steady in dashboards and definitions"],
  gaps: ["Relies on people where a check would do", "Python for data work"],
  focus: ["One process she has improved for good", "How she would learn Python"],
  skills: {
    SQL: ["M", "Finds double counting and latest records. She did not see that a filter removed the shipments without a delivery record.", "Writes the SQL behind daily depot dashboards since 2021."],
    Dashboards: ["M", "Good on fair scales, usual ranges and shared definitions. Judges a tool by how many people open it.", "Maintains the depot dashboards at Rowan Example Logistics."],
    "Clear writing": ["H", "Tells planners what is missing, what it affects and when it will be there.", "Explains her dashboards in plain words, according to her resume."],
    Python: ["N", "Unsure how to read a large file or a column with two date formats.", undefined],
    Ownership: ["M", "Speaks up early. The repair that prevents a repeat is often left out.", undefined],
  },
  job: {
    remarks:
      "Lata covers what the job needs from its first day. Her writing is the best part: short, concrete and aimed at the person who has to decide. Her dashboards follow good habits, with fair scales and the normal range beside today's figure. In SQL she is dependable, apart from a filter that quietly removed the very shipments a planner would want to see. That kind of error deserves attention, because nobody notices it. Python is not in place yet. The job lists it as useful and not as necessary, so it can be learned alongside the work.",
    aligned: ["Messages that planners can act on", "Dashboards with fair scales and shared definitions"],
    partial: ["Filters that remove rows without a warning"],
    gaps: ["Python"],
    probes: [
      "A planner says that some shipments are missing from your report. Where do you look?",
      "Which definition on your dashboards caused the most discussion?",
      "What would you like to automate if you knew Python?",
    ],
    groups: {
      must: ["M", "Clear writing is strong. SQL and dashboards are sound."],
      nice: ["N", "Python has to be learned."],
      capabilities: ["M", "Takes responsibility for telling people early."],
    },
  },
  functional: {
    remarks:
      "Lata acts quickly when others depend on her. Within minutes the planners knew which depot was missing and what they could use in its place. When two teams blamed each other for failed deliveries she started from the depot's view, since the depot is closest to the work. The data later pointed elsewhere, and testing both views would have saved a step. In reporting an error of her own team she spoke of a technical change and left the reader to guess. She is reliable and friendly in her dealings with others, and could be a little bolder.",
    aligned: ["Fast and honest first message"],
    partial: ["Testing both sides of a disagreement", "Naming an error of her own team"],
    gaps: [],
    probes: [
      "Tell me about a time when the data did not support a colleague's explanation.",
      "How do you tell people that your own team made the mistake?",
      "What do planners ask you after they have read your report?",
    ],
    groups: {
      depth: ["M", "Starts from experience and checks it against the data afterwards."],
      leadership: ["M", "Speaks with care. Plain words would serve better."],
      execution: ["H", "Informs people first and then repairs."],
      stakeholders: ["M", "Good messages to planners. Waited for her lead when two requests did not agree."],
    },
  },
  business: {
    remarks:
      "Lata has worked in logistics for years and it helps. She would mark festival weeks, forecast them from earlier festivals and show a wider range, exactly as an experienced planner would. When the planners ignored a good forecast she would have sent them the comparison that proves it better. That is correct and unlikely to change a habit. For its value she counted how many people opened it. With the new depots she would translate their codes inside each report, which works until a third depot arrives. She understands the business well and can still learn to connect her work to its results.",
    aligned: ["Festival weeks and their pattern"],
    partial: ["Winning people over to a new tool", "Preparing for new depots"],
    gaps: ["Measuring the value of an analysis"],
    probes: [
      "Which decision at Rowan depends on your dashboard?",
      "Why do people go on using an old figure when a better one exists?",
      "What would change in your reports if two depots were added tomorrow?",
    ],
    groups: {
      sector: ["H", "Handles the calendar of the trade like a planner."],
      model: ["M", "Argues with evidence, and could begin by listening."],
      stage: ["M", "Finds a workable answer for each report and not one for all."],
      agenda: ["P", "Counts readers where changed plans would count."],
    },
  },
  outcomes: {
    remarks:
      "The daily report would be in safe hands with Lata, and it would stay about as it is today. She asks depots to call when their data is missing, asks a colleague to look over her work and leaves her phone number for the time she is away. Each of these keeps things going and depends on a person remembering. The job asks for a report that is trusted before the meeting without anybody watching it. She has the knowledge to build that. She has not yet been in a place where it was expected of her, as far as her resume shows.",
    aligned: ["Keeps planners able to work when data is missing"],
    partial: ["Telling teams about an error in good time"],
    gaps: ["Checks that run without a person", "Handing over work that others can run"],
    probes: [
      "Which check of yours runs without you?",
      "Who takes over your reports when you are on leave, and how does it go?",
      "Which report would you stop, and how would you find out whether it is missed?",
    ],
    groups: {
      impact: ["P", "Looks at other places before she follows the change that matters."],
      delivery: ["P", "Offers her phone number where instructions are needed."],
      scale: ["P", "Stops reports to see who complains."],
      sustain: ["P", "Asks people to watch in place of the report."],
    },
    results: [
      ["M", "The report is on time and its gaps are named, by hand."],
      ["P", "Would find the cause, and later than the same day."],
      ["H", "Her messages leave little to ask."],
      ["P", "Knows good definitions. Writing them down has not been her habit."],
      ["P", "No example yet of a plan that changed through her work."],
    ],
  },
  joining: {
    likelihood: "High",
    statement: "Lata is likely to join.",
    rationale: "She lives in Chennai, where the job is, and her notice is no more than thirty days. The work is close to what she does now. Only her expected pay is open.",
    unknowns: ["Expected pay", "What she hopes to gain from the change"],
    probes: ["What would be better here than in your present job?", "Which pay are you looking for?"],
  },
  stay: {
    likelihood: "High",
    statement: "Lata is likely to stay.",
    rationale: "She has been with one employer since 2021 and knows the trade. The job is in her own city. Time to learn and a wider task in the second year would give her a reason to stay beyond comfort.",
    unknowns: ["Her plans for the next years"],
    probes: ["What do you want to have learned in two years?", "What has kept you at Rowan Example Logistics?"],
  },
};
