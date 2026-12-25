// The Insights articles (owner, 2026-12-26: "Vivekium_Insights_Articles.docx"),
// word for word. The list page, each article page, the sitemap and the
// structured data all read this file, so a new article is one more entry here:
// its cover goes in public/brand/insights/<slug>.webp (1600x840) and
// <slug>-share.jpg (1200x630), and nothing else changes.
//
// In a paragraph, "[n]" is a citation of source n: the page draws it as a small
// link to the Sources list.

export type InsightBlock =
  | { type: "p"; text: string }
  | { type: "h2"; text: string }
  | { type: "ul"; items: readonly { lead?: string; text: string }[] }
  | { type: "table"; head: readonly string[]; rows: readonly (readonly string[])[] };

export interface Insight {
  slug: string;
  title: string;
  /** The topic line above the title. */
  topic: string;
  /** The line under the title. */
  dek: string;
  /** The card text and the search description. */
  summary: string;
  minutes: number;
  /** The day it went live, YYYY-MM-DD. */
  published: string;
  coverAlt: string;
  body: readonly InsightBlock[];
  sources: readonly { text: string; url: string }[];
}

/** Shown as plain text: no profile link and no share buttons (owner, 2026-12-26). */
export const INSIGHT_AUTHOR = {
  name: "Manjunath Sastry Madugula",
  role: "Founder and CEO, Varpitech",
  about:
    "Manjunath Sastry Madugula is the Founder and CEO of Varpitech Private Limited and heads Vivekium, the first product from Humalligence Lab. He has spent more than 25 years in HR and HR technology.",
} as const;

export const INSIGHT_PUBLISHER = "Varpitech Private Limited";

export const insightCover = (slug: string) => `/brand/insights/${slug}.webp`;
export const insightShareImage = (slug: string) => `/brand/insights/${slug}-share.jpg`;

/** In the owner's order. The first is the large card at the top of /insights. */
export const INSIGHTS: readonly Insight[] = [
  {
    slug: "a-person-is-not-a-score",
    title: "A Person Is Not a Score",
    topic: "Decision quality",
    dek: "Leaders need reasons, not one number, before they choose someone.",
    summary: "Two people can have the same score and need very different decisions. Here is what a leader should ask for instead of one number.",
    minutes: 3,
    published: "2026-12-26",
    coverAlt: "A bare number on the left, and a report with reasons read by a leader on the right",
    body: [
      {
        type: "p",
        text: "Imagine two candidates for the same role. An AI tool gives both of them a score of 82. One has done this work before, but in a much smaller company. The other has handled the size, but has never led a team."
      },
      {
        type: "p",
        text: "The number is the same. The decision is very different."
      },
      {
        type: "p",
        text: "This is the trouble with a single score. It looks like an answer, but it hides the question a leader really has to settle: can this person deliver what our business needs next?"
      },
      {
        type: "h2",
        text: "What one number leaves out"
      },
      {
        type: "p",
        text: "A score mixes many things into one figure. Once they are mixed, three simple questions become hard to answer."
      },
      {
        type: "ul",
        items: [
          {
            lead: "What was strong, and what was weak?",
            text: "A strong result in one area can cover a serious gap in another."
          },
          {
            lead: "Strong compared with what?",
            text: "Matching a job description is not the same as matching where the business is going."
          },
          {
            lead: "How sure are we?",
            text: "Something a past employer confirmed should not carry the same weight as something the AI only assumed."
          }
        ]
      },
      {
        type: "h2",
        text: "People tend to follow the machine"
      },
      {
        type: "p",
        text: "Many companies say, “A person always checks the result.” That is right, but it is not enough."
      },
      {
        type: "p",
        text: "In a 2025 University of Washington study, 528 people chose candidates with help from a simulated AI. When the AI was strongly biased, people followed it about 90% of the time. Without AI, or with a neutral AI, they picked equally qualified candidates from different groups at equal rates. [1]"
      },
      {
        type: "p",
        text: "It was a controlled study with participants in the United States, so the exact figure will not fit every company. The lesson still travels well. A person can check a result only when there is something to check. A bare number gives them nothing to question."
      },
      {
        type: "h2",
        text: "Candidates notice it too"
      },
      {
        type: "p",
        text: "In a 2025 Gartner survey of 2,918 candidates, only 26% trusted AI to evaluate them fairly. One in four said they trust an employer less if it uses AI to evaluate their information. [2]"
      },
      {
        type: "p",
        text: "It is easy to see why. If a company cannot explain its decision to its own leader, it cannot explain it to the candidate either."
      },
      {
        type: "h2",
        text: "But are scores not more consistent?"
      },
      {
        type: "p",
        text: "This is a fair point. Without a common method, every interviewer judges in a different way. Consistency matters."
      },
      {
        type: "p",
        text: "Research supports it. A 2022 review led by Paul Sackett compared many ways of choosing people. Structured interviews, where the questions and the standards are planned in advance, came out as the strongest predictor of job performance on average. The results also varied widely, so a good method still needs care. [3]"
      },
      {
        type: "p",
        text: "So keep the structure. Read every candidate against the same role and the same standards. Just do not throw away the reasons at the end and keep only a number."
      },
      {
        type: "h2",
        text: "What a leader should ask for"
      },
      {
        type: "table",
        head: [
          "Ask for",
          "Why it helps"
        ],
        rows: [
          [
            "The business need, written first",
            "Everyone is read against the same need, agreed before the first conversation."
          ],
          [
            "Separate views of the person",
            "The work, the function, the business and the results each get their own answer, so one cannot hide another."
          ],
          [
            "A clear grade with its reason",
            "A leader can agree with a reason, or question it."
          ],
          [
            "What was said, what was confirmed and what the AI read into it",
            "The leader can see how much weight each point deserves."
          ],
          [
            "The questions still open",
            "The next meeting begins with what matters most."
          ]
        ]
      },
      {
        type: "h2",
        text: "How we are building Vivekium"
      },
      {
        type: "p",
        text: "This thinking shaped our V-HINT Analysis. It grades a person in words, from Very High to Low, and gives the reason behind each grade. It is made for one person, one job and one company, because the same person can suit one business well and another less well."
      },
      {
        type: "p",
        text: "We hold ourselves to the same rule. The word “High” without a reason is only a score in another form. So the grade never stands alone, and the final decision stays with people."
      },
      {
        type: "h2",
        text: "One question to start with"
      },
      {
        type: "p",
        text: "The next time a tool gives you a number about a person, ask it one question: “Why?”"
      },
      {
        type: "p",
        text: "If the answer does not come in words you can understand and question, it is not ready to help you decide."
      }
    ],
    sources: [
      {
        text: "University of Washington, “People mirror AI systems’ hiring biases, study finds”, 10 November 2025",
        url: "https://washington.edu/news/2025/11/10/people-mirror-ai-systems-hiring-biases-study-finds"
      },
      {
        text: "Gartner, “Gartner Survey Shows Just 26% of Job Applicants Trust AI Will Fairly Evaluate Them”, 31 July 2025",
        url: "https://www.gartner.com/en/newsroom/press-releases/2025-07-31-gartner-survey-shows-just-26-percent-of-job-applicants-trust-ai-will-fairly-evaluate-them"
      },
      {
        text: "Society for Industrial and Organizational Psychology, article on Sackett, Zhang, Berry and Lievens (2022), Journal of Applied Psychology",
        url: "https://www.siop.org/tip-article/is-cognitive-ability-the-best-predictor-of-job-performance-new-research-says-its-time-to-think-again/"
      }
    ]
  },
  {
    slug: "tell-the-candidate-how-you-decide",
    title: "Tell the Candidate How You Decide",
    topic: "Candidate trust",
    dek: "Trust begins with plain answers: what you collect, why, who sees it and who decides.",
    summary: "Only one in four candidates trusts AI to be fair. A few plain answers from the employer can change that conversation.",
    minutes: 2,
    published: "2026-12-26",
    coverAlt: "A candidate reads a clear list of what is collected and who decides",
    body: [
      {
        type: "p",
        text: "Put yourself in the candidate’s place. You share your CV, your pay and the names of your past employers. You answer questions from an AI. Then you hear nothing for two weeks."
      },
      {
        type: "p",
        text: "What would you think? Most people would assume that a machine rejected them, and that nobody looked."
      },
      {
        type: "h2",
        text: "Trust is already low"
      },
      {
        type: "p",
        text: "In a 2025 Gartner survey, only 26% of candidates trusted AI to evaluate them fairly, while 52% believed that AI was already screening their applications. One in four said they trust an employer less if it uses AI to evaluate their information. [1]"
      },
      {
        type: "p",
        text: "So a good candidate may arrive with a doubt before your first question. If you say nothing about how you use AI, that doubt grows."
      },
      {
        type: "h2",
        text: "The law is moving the same way"
      },
      {
        type: "p",
        text: "India’s new data protection rules ask organisations for a separate consent notice that is clear and easy to understand. It must explain the specific purpose for collecting a person’s data. People can also withdraw their consent. [2] The main duties apply from May 2027, and your lawyer can tell you how they apply to your company."
      },
      {
        type: "p",
        text: "But a legal notice alone does not build trust. Plain answers do."
      },
      {
        type: "h2",
        text: "Six questions every candidate should get answered"
      },
      {
        type: "table",
        head: [
          "The candidate’s question",
          "What a good answer covers"
        ],
        rows: [
          [
            "What do you collect about me?",
            "A short list, in everyday words."
          ],
          [
            "Why do you need it?",
            "The link between each item and this job."
          ],
          [
            "What does the AI do?",
            "Whether it asks questions, reads answers or writes a report."
          ],
          [
            "Who takes the decision?",
            "The role of the person who decides, not “the system”."
          ],
          [
            "Who else will see this?",
            "Which people inside the company, and whether anyone outside."
          ],
          [
            "What happens to it later?",
            "When it is deleted, and how to withdraw consent."
          ]
        ]
      },
      {
        type: "p",
        text: "Answer these before the conversation begins, not after someone complains."
      },
      {
        type: "h2",
        text: "Will openness make candidates leave?"
      },
      {
        type: "p",
        text: "A few may choose not to continue. That is their right, and it is better to know early than after you have made an offer. The others will speak more freely, because they know what is happening and why."
      },
      {
        type: "h2",
        text: "How we are building Vivekium"
      },
      {
        type: "p",
        text: "In Vivekium, each candidate is told what the conversation is for and agrees before it begins. Past employers are contacted only with the candidate’s consent. A V-HINT Analysis is made for one job and is never shown to another company. The final decision is always taken by people."
      },
      {
        type: "h2",
        text: "A simple test"
      },
      {
        type: "p",
        text: "Take the message your company sends to candidates today. Read it aloud to someone in your family who does not work in HR."
      },
      {
        type: "p",
        text: "If they cannot tell you what is collected, why, and who decides, write it again."
      }
    ],
    sources: [
      {
        text: "Gartner, “Gartner Survey Shows Just 26% of Job Applicants Trust AI Will Fairly Evaluate Them”, 31 July 2025",
        url: "https://www.gartner.com/en/newsroom/press-releases/2025-07-31-gartner-survey-shows-just-26-percent-of-job-applicants-trust-ai-will-fairly-evaluate-them"
      },
      {
        text: "Press Information Bureau, Government of India, note on the Digital Personal Data Protection Rules, 2025",
        url: "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190655"
      }
    ]
  },
  {
    slug: "ai-can-ask-the-leader-must-decide",
    title: "AI Can Ask. The Leader Must Decide.",
    topic: "Better interviews",
    dek: "What an experiment with 70,000 applicants teaches us about AI in interviews.",
    summary: "A study of 70,000 applicants shows where AI helps in an interview, and where a leader still matters most.",
    minutes: 2,
    published: "2026-12-26",
    coverAlt: "An AI conversation on the left leads to a prepared leader on the right",
    body: [
      {
        type: "p",
        text: "Ask two managers to interview the same person and then compare their notes. One has written about projects. The other has written about attitude. Both are honest, but they did not ask the same things, so their views are hard to compare."
      },
      {
        type: "p",
        text: "This is where AI can help. It is also where leaders worry most: will the machine take over the interview?"
      },
      {
        type: "h2",
        text: "What a large experiment found"
      },
      {
        type: "p",
        text: "Researchers Brian Jabarian and Luca Henkel studied 70,000 people applying for real jobs. They were randomly divided into groups. Some were interviewed by a human recruiter and others by an AI voice agent. In both groups, human recruiters then studied the interviews and took the decision. [1]"
      },
      {
        type: "p",
        text: "Applicants interviewed by the AI were 12% more likely to get an offer. More of them started the job and stayed, and the people hired were just as productive. [1]"
      },
      {
        type: "p",
        text: "One caution: these were entry-level customer service jobs in the Philippines. We should not assume the same result for a plant head or a CFO."
      },
      {
        type: "h2",
        text: "The real lesson"
      },
      {
        type: "p",
        text: "The AI did not choose anyone. It collected information in a steady way, and people used that information to decide."
      },
      {
        type: "p",
        text: "That is a sensible way to divide the work. Let AI ask with patience, every time, for every person. Let leaders do what only they can do: judge, explain and convince."
      },
      {
        type: "h2",
        text: "What the leader’s time is for"
      },
      {
        type: "table",
        head: [
          "Instead of",
          "Use the meeting to"
        ],
        rows: [
          [
            "“Tell me about yourself”",
            "Discuss the one or two questions that are still open."
          ],
          [
            "Going through the CV again",
            "Share where the business is going, including the hard parts."
          ],
          [
            "Testing basic skills again",
            "Work through a real problem from your team."
          ],
          [
            "Selling the company",
            "Listen to what worries the person about this role."
          ]
        ]
      },
      {
        type: "h2",
        text: "Will people miss the human touch?"
      },
      {
        type: "p",
        text: "Some will. In the same study, when applicants could choose, about 78% chose the AI interviewer and the others preferred a person. [1] That is why the AI conversation should not be the only conversation. People should know in advance that they will speak to an AI, and they should meet a leader before any final decision."
      },
      {
        type: "h2",
        text: "How we are building Vivekium"
      },
      {
        type: "p",
        text: "Vivekium holds one natural conversation with each candidate, shaped to the role and to the person. The leader then receives a V-HINT Analysis with the strengths, the gaps and the questions still open. The leader walks into the meeting prepared, and people take the decision."
      },
      {
        type: "h2",
        text: "Before your next interview"
      },
      {
        type: "p",
        text: "Write down three questions that only this candidate needs to answer, for this role."
      },
      {
        type: "p",
        text: "If you cannot write them, you are not ready for the meeting yet."
      }
    ],
    sources: [
      {
        text: "Brian Jabarian and Luca Henkel, “Voice AI in Firms: A Natural Field Experiment on Automated Job Interviews”, working paper",
        url: "https://arxiv.org/abs/2607.28222v1"
      }
    ]
  },
  {
    slug: "people-decisions-are-business-decisions",
    title: "People Decisions Are Business Decisions",
    topic: "Business and people",
    dek: "The right place to start is the business plan, not an old job description.",
    summary: "Most roles start with an old job description. They should start with one question to the business: what must this person change?",
    minutes: 2,
    published: "2026-12-26",
    coverAlt: "Business leaders and HR agree on what a role must achieve before looking for a person",
    body: [
      {
        type: "p",
        text: "Imagine a company that plans to enter a new city next year. The plan covers the money, the customers and the dates. Everyone has checked the numbers."
      },
      {
        type: "p",
        text: "Then someone asks, “Who will lead it?” An old job description comes out of a folder, the date is changed and the search begins."
      },
      {
        type: "p",
        text: "The business has moved ahead. The role has not."
      },
      {
        type: "h2",
        text: "Skills are now a business risk"
      },
      {
        type: "p",
        text: "The World Economic Forum asked more than 1,000 employers what will hold back their business change between 2025 and 2030. The top answer was not money or technology. It was skill gaps, named by 63% of them. [1]"
      },
      {
        type: "p",
        text: "If the biggest barrier to the plan is people, then choosing people is part of the plan. It cannot be left to HR alone, and it cannot begin after everything else is settled."
      },
      {
        type: "h2",
        text: "Four people, four questions"
      },
      {
        type: "p",
        text: "A role becomes clear when four people answer one question each, before any candidate is contacted."
      },
      {
        type: "table",
        head: [
          "Who",
          "The question to answer"
        ],
        rows: [
          [
            "CEO or business head",
            "Where are we going, and what must this role change?"
          ],
          [
            "Function head",
            "What does good work look like in this function?"
          ],
          [
            "Hiring manager",
            "Which five results will we judge this person on in the first year?"
          ],
          [
            "HR leader",
            "Is the role clear, fair and consistent with the rest of the company?"
          ]
        ]
      },
      {
        type: "p",
        text: "If the answers do not agree, that is useful. It is far cheaper to find out now than six months after someone has joined."
      },
      {
        type: "h2",
        text: "“Our leaders do not have time”"
      },
      {
        type: "p",
        text: "This is a real problem. But count the hours leaders spend meeting people who were never right for the role. One focused hour at the start can save many of those meetings."
      },
      {
        type: "h2",
        text: "Measure what the business cares about"
      },
      {
        type: "p",
        text: "Many companies measure how many days it took to fill a role. That number matters, but it says nothing about whether the choice was right. Add two more questions a year later:"
      },
      {
        type: "ul",
        items: [
          {
            text: "Did the person deliver the results we agreed?"
          },
          {
            text: "Is the person still here, and still growing?"
          }
        ]
      },
      {
        type: "h2",
        text: "How we are building Vivekium"
      },
      {
        type: "p",
        text: "Vivekium begins with the leaders, not with a pile of CVs. They say where the business is going and agree what the role must deliver. The role is then locked, so that every candidate is read against the same business need."
      },
      {
        type: "h2",
        text: "Try this with one open role"
      },
      {
        type: "p",
        text: "Ask the business head, the function head and HR, separately: “What must this person achieve in the first year?”"
      },
      {
        type: "p",
        text: "If you get three different answers, do not start looking for a person yet. Finish the role first."
      }
    ],
    sources: [
      {
        text: "World Economic Forum, The Future of Jobs Report 2025",
        url: "https://www.weforum.org/publications/the-future-of-jobs-report-2025"
      }
    ]
  },
  {
    slug: "a-yes-is-only-the-beginning",
    title: "A Yes Is Only the Beginning",
    topic: "Joining and staying",
    dek: "Will they join, and will they stay? These are two different questions, and both need attention.",
    summary: "An accepted offer is not the end of the decision. Here is what to ask before the offer, before day one and in the first 90 days.",
    minutes: 2,
    published: "2026-12-26",
    coverAlt: "A person moves from an accepted offer to the first day and then to the years that follow",
    body: [
      {
        type: "p",
        text: "The offer is accepted. Everyone is relieved, and the search is closed. Then the notice period begins, and nobody calls the candidate for six weeks."
      },
      {
        type: "p",
        text: "On the joining day, the chair is empty. Or the person joins, and leaves within the year."
      },
      {
        type: "p",
        text: "A yes is a good moment. It is not the end of the decision."
      },
      {
        type: "h2",
        text: "Staying cannot be taken for granted"
      },
      {
        type: "p",
        text: "Attrition is the share of employees who leave in a year. Aon’s survey of more than 1,200 organisations found that it rose to 18% in India in 2026, from 16.2% in 2025. [1]"
      },
      {
        type: "p",
        text: "Some of this will always happen. People grow, families move and better chances come. But some of it could have been seen earlier, if someone had asked."
      },
      {
        type: "h2",
        text: "Two different questions"
      },
      {
        type: "ul",
        items: [
          {
            lead: "Will this person join?",
            text: "This depends on the reason for the change, the other options, the pay and the notice period."
          },
          {
            lead: "Will this person stay?",
            text: "This depends on the work itself, the manager, the chance to grow and how honest the company was at the start."
          }
        ]
      },
      {
        type: "p",
        text: "A person can be very likely to join and not likely to stay. The opposite is also true. One answer cannot cover both."
      },
      {
        type: "h2",
        text: "What research can and cannot tell us"
      },
      {
        type: "p",
        text: "A large review of 172 studies looked at how well people suit their job and their company. Those who felt well suited to the job were much less likely to say they wanted to leave. The link with who actually left was far weaker. [2]"
      },
      {
        type: "p",
        text: "That is an honest lesson for all of us. We can understand what may keep a person. Nobody can be certain what they will do."
      },
      {
        type: "h2",
        text: "What to ask, and when"
      },
      {
        type: "table",
        head: [
          "When",
          "What to ask"
        ],
        rows: [
          [
            "Before the offer",
            "Why do you want to change now? What would make you say no to us?"
          ],
          [
            "Between the yes and the first day",
            "Has anything changed? Has your present employer made a new offer? What do you still want to know?"
          ],
          [
            "In the first 90 days",
            "Is the role what we described? What is getting in your way?"
          ]
        ]
      },
      {
        type: "p",
        text: "Ask only about the work and the move. Questions about marriage, children or health have no place here."
      },
      {
        type: "p",
        text: "And do not punish an honest answer. If a candidate tells you about another offer, that is trust. Use it to have a better conversation."
      },
      {
        type: "h2",
        text: "How we are building Vivekium"
      },
      {
        type: "p",
        text: "Join and Stay is part of the V-HINT Analysis. It looks at what the person told us, and says in words how likely they are to join, and to stay for the 2, 3 or 5 years the employer chooses. It also gives the reasons, so that a leader can act early."
      },
      {
        type: "h2",
        text: "One call to make this week"
      },
      {
        type: "p",
        text: "Think of someone who has accepted your offer but has not joined yet. Call them today. Do not ask for a document. Ask, “Is there anything you are still unsure about?”"
      },
      {
        type: "p",
        text: "That call may be worth more than the offer letter."
      }
    ],
    sources: [
      {
        text: "Aon, “Aon Study Finds Salaries in India Projected to Rise 9.1% in 2027 as Employers Balance Growth and Cost Pressures”, 14 October 2026",
        url: "https://www.aon.com/apac/in-the-press/asia-newsroom/2026/aon-study-finds-salaries-in-india-projected-to-fise-9-1-in-2027-employers-balance-growth-and-cost-pressures"
      },
      {
        text: "Kristof-Brown, Zimmerman and Johnson, “Consequences of Individuals’ Fit at Work”, Personnel Psychology, 2005",
        url: "https://doi.org/10.1111/j.1744-6570.2005.00672.x"
      }
    ]
  }
];

export function findInsight(slug: string): Insight | undefined {
  return INSIGHTS.find((insight) => insight.slug === slug);
}

/** The next two articles in the list, starting again from the first after the last. */
export function readNext(slug: string): Insight[] {
  const at = INSIGHTS.findIndex((insight) => insight.slug === slug);
  return [1, 2].map((step) => INSIGHTS[(at + step) % INSIGHTS.length]);
}

/** "26 December 2026", the way the rest of the site writes a date. */
export function insightDate(published: string): string {
  return new Date(`${published}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}
