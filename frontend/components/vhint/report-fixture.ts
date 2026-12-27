// The owner's Version 14 sample report (Priya N., fictional) in the V-HINT
// Analysis 5.0 shape: the fixture the report screen is built and tested
// against. Converted from Vivekium_V-HINT_Sample_Report_V14.html; keep the
// words as they are there.
import type { VHintReport } from "@/lib/vhint-report-v14";

export const SAMPLE_REPORT: VHintReport = {
  "report_version": "5.0",
  "earlier_format": false,
  "header": {
    "title": "V-HINT Analysis",
    "company": "Vivekium",
    "legal_name": "Varpitech Private Limited",
    "confidentiality": "Strictly confidential. Not to be copied, shared or used without written consent.",
    "report_date": "27 December 2026",
    "candidate_reference": "VH-SAMPLE-014",
    "job_reference": "SCL-RSM-01"
  },
  "candidate": {
    "name": "Priya N.",
    "headline": "Regional Sales Manager. Managerial level. 11 years in sales."
  },
  "job": {
    "employer": "Sample Consumer Ltd",
    "title": "Regional Sales Manager",
    "level": "Managerial",
    "assessed_at": null,
    "location": "Pune",
    "reporting_to": "National Sales Head",
    "pay": "₹20 lakh a year",
    "joining": "Within 30 days"
  },
  "scale": {
    "note": "Agreed before the first candidate. The same meaning is used for everyone in this job. Beside each grade you will see the proof level: Shown, Only stated or Not shown.",
    "rows": [
      {
        "grade": "Very High",
        "meaning": "Has done this alone, at this size, with a clear result."
      },
      {
        "grade": "High",
        "meaning": "Has done this with a clear result, with some support or at a smaller size."
      },
      {
        "grade": "Medium",
        "meaning": "Has done part of it, or gave a sound plan without having done it."
      },
      {
        "grade": "Low",
        "meaning": "Asked clearly, with follow-ups, and still little or no proof."
      },
      {
        "grade": "Not enough information",
        "meaning": "Not asked, or the system had a problem. This is not a negative finding."
      }
    ]
  },
  "summary": {
    "overall": "High",
    "parts": [
      {
        "key": "job_requirements",
        "label": "Job-based requirements",
        "grade": "Very High"
      },
      {
        "key": "functional_alignment",
        "label": "Functional alignment",
        "grade": "High"
      },
      {
        "key": "business_match",
        "label": "Business match",
        "grade": "Very High"
      },
      {
        "key": "performance_outcomes",
        "label": "Performance outcomes",
        "grade": "High"
      }
    ],
    "remark": "Priya has built a sales territory through dealers, which is what this business needs next. In Nashik she moved from three dealers to nine in a year, and she says sales grew by about 40%. She leads by going to the field with her managers, and two of them now run their own reviews. Her knowledge of low-margin selling in smaller cities suits the CEO’s plan. Two points need discussion before you decide: she has not taken the final price decision for a large account, and her influence outside sales is less clear.",
    "strengths": [
      "Took Nashik from three dealers to nine in a year. Sales grew by about 40%.",
      "Coached two new managers who now run their own reviews.",
      "Knows low-margin selling through dealers in smaller cities."
    ],
    "confirm": [
      "Can she decide the price of a large account alone?",
      "Will 12 days of travel a month work for her?",
      "Is the 40% growth in Nashik supported by sales figures?"
    ],
    "missing_note": null,
    "coverage_note": null
  },
  "parts": [
    {
      "key": "job_requirements",
      "label": "Job requirements",
      "purpose": "What the role must have, what is nice to have, what the person can do, and how she uses AI.",
      "grade": "Very High",
      "groups": [
        {
          "key": "must_have",
          "label": "Must have",
          "grade": "Very High"
        },
        {
          "key": "nice_to_have",
          "label": "Nice to have",
          "grade": "Medium"
        },
        {
          "key": "capabilities",
          "label": "Capabilities",
          "grade": "High"
        },
        {
          "key": "ai_skills",
          "label": "AI skills",
          "grade": "High"
        }
      ],
      "remark": "All four must-have requirements are supported by examples from her own work. She leads a field team, manages dealers, owns a regional target and has opened two cities in a clear order. Coaching is a strong capability, because she works beside a new manager and changes one habit at a time. Among the nice-to-have points, she prepared large-account pricing but her head took the final decision. She uses digital sales tools, but a senior officer prepares the reports. With AI, she would plan visits, check the list with her field person, and keep dealer payment details private.",
      "quote": "I met every shopkeeper on two main routes before I appointed anyone.",
      "note": null,
      "items": [
        {
          "key": "leading_a_field_sales_team",
          "name": "Leading a field sales team",
          "kind": "Must-have",
          "group": "must_have",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Resume, Q4, Q5",
          "remark": "She leads 14 people in five cities and explained how she does it. When a manager struggles, she goes to the field for a week, stays quiet, and then agrees on one habit to change. This shows a leader who watches before she corrects. It matters here because your managers will work far from the office and learn mostly in the field. Her resume mentions 16 people and she said 14, so the present size is not settled. Ask her how many report to her directly and how many through others.",
          "reason": null
        },
        {
          "key": "managing_dealers",
          "name": "Managing dealers",
          "kind": "Must-have",
          "group": "must_have",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Q1, Q2",
          "remark": "She met every shopkeeper on two main routes before appointing a dealer, and chose only those who already delivered twice a week. In a year three dealers became nine. When one could not collect on time, she gave him a weekly plan for two months and then ended it politely. This shows care in choosing and courage in closing. Your growth depends on dealers, so this is close to the daily work of the role. She did not explain how she divides areas between dealers. Ask how she handles two dealers who want the same shops.",
          "reason": null
        },
        {
          "key": "owning_a_regional_target",
          "name": "Owning a regional target",
          "kind": "Must-have",
          "group": "must_have",
          "grade": "High",
          "proof": "Shown",
          "source": "Resume, Q10, Q11",
          "remark": "She owns the regional target and spoke openly about missing collection for two months. She said she had trusted the numbers and not the visits. She now meets the three slowest dealers every week, and late dealers came down from four to one. This shows honesty and a clear correction. Your margins are low, so late payment quickly becomes a loss. She did not say how far below the target the region was in those two months. Ask for the target, the result and the time taken to come back.",
          "reason": null
        },
        {
          "key": "planning_a_new_territory",
          "name": "Planning a new territory",
          "kind": "Must-have",
          "group": "must_have",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Q7",
          "remark": "She has opened two cities, one after the other. Her order is clear: open one city, get collection right, and only then open the second. She gave the reason too: in a small city, one bad dealer spoils the company’s name quickly. This is a plan based on experience, not theory. It matches your aim to enter smaller cities with a small team. She did not say how long each city took or what it cost to open. Ask for the time, the cost and the first sign that a city was ready.",
          "reason": null
        },
        {
          "key": "coaching_a_team",
          "name": "Coaching a team",
          "kind": "Capability",
          "group": "capabilities",
          "grade": "High",
          "proof": "Shown",
          "source": "Q4, Q5",
          "remark": "She helped a new manager who was visiting only the friendly shops. Every Monday they chose five difficult shops together, and after six weeks he was choosing them himself. This shows that she builds a habit and then steps back. Your region will need new managers as it grows, so this capability saves hiring time later. She has shown it with new managers, but not with an experienced person who resists change. Ask about a senior team member who did not accept her advice, and what she did next.",
          "reason": null
        },
        {
          "key": "pricing_for_large_accounts",
          "name": "Pricing for large accounts",
          "kind": "Nice-to-have",
          "group": "nice_to_have",
          "grade": "Medium",
          "proof": "Shown",
          "source": "Q8, Q9",
          "remark": "She prepared the numbers and joined the meetings, but her head took the final decision. When asked what she would change, she said she would lower the price only on the two products the client buys most, not on everything. This is sound thinking that protects margin. Large accounts are a small part of this role today, but they are in your plan. She has not yet carried the risk of the decision herself. Give her a real account from your business and ask for the price she would offer, and why.",
          "reason": null
        },
        {
          "key": "digital_sales_tools",
          "name": "Digital sales tools",
          "kind": "Nice-to-have",
          "group": "nice_to_have",
          "grade": "Medium",
          "proof": "Only stated",
          "source": "Resume, Q12",
          "remark": "She said her team enters orders in a mobile application every day and that she checks the daily sheet before calling them. A senior officer prepares the detailed reports. This shows that she uses the information, but does not build it herself. It is enough to manage a region, though your small team may not have a person only for reports. We could not see which reports she can prepare without help. Ask her to open a simple sales sheet, find the slowest dealer, and explain what she would do that week.",
          "reason": null
        },
        {
          "key": "ai_skills",
          "name": "AI skills",
          "kind": "AI skills",
          "group": "ai_skills",
          "grade": "High",
          "proof": "Shown",
          "source": "Q3",
          "remark": "Given a list of ten shops suggested by an AI tool, she would first call her field person about the top three, because the tool may not know that a shop is closed. She would use it to plan the route, and would not put dealer payment details into a public tool. This shows sensible use, checking and care with private information. Your team will start using such tools this year. She described what she would do, not a result she has already seen. Ask where AI has saved time in her work, and how she knew.",
          "reason": null
        }
      ],
      "resume_claims": [
        {
          "claim": "Led a team of 16",
          "answers": "She said 14 people in five cities",
          "result": "To be checked"
        },
        {
          "claim": "Built the Nashik region",
          "answers": "Explained step by step",
          "result": "Supported"
        },
        {
          "claim": "Opened new cities",
          "answers": "Two cities, with a clear order",
          "result": "Supported"
        },
        {
          "claim": "Managed large accounts",
          "answers": "Prepared the price. Did not decide",
          "result": "Partly supported"
        },
        {
          "claim": "Uses digital sales tools",
          "answers": "Uses the daily sheet. Others make reports",
          "result": "Partly supported"
        }
      ],
      "after_joining": null,
      "questions": [
        "Which large account would you price differently today, and why?",
        "Your resume says 16 people and you told us 14. Can you explain the difference?",
        "Which digital sales tool do you use every day, and what do you do with it?",
        "Tell us about a time an AI suggestion was wrong. How did you find out?"
      ],
      "proof": "Shown"
    },
    {
      "key": "functional_alignment",
      "label": "Functional alignment",
      "purpose": "How well she fits the way this sales function really works.",
      "grade": "High",
      "groups": [
        {
          "key": "depth",
          "label": "Depth",
          "grade": "Very High"
        },
        {
          "key": "leadership",
          "label": "Leadership",
          "grade": "High"
        },
        {
          "key": "execution",
          "label": "Execution",
          "grade": "High"
        },
        {
          "key": "influence",
          "label": "Influence",
          "grade": "Medium"
        }
      ],
      "remark": "Her selling experience is close to how this function works: dealers first, with weekly field visits. She leads by going to the field with a manager, staying quiet for a week, and then changing one habit. This shows patience and a clear method. She also acts when something does not work, as she did with the dealer who could not collect on time. She changed one delivery plan with the supply team and started one small trial with marketing. The trial was not measured, so her influence outside sales is less clear and is worth discussing.",
      "quote": "We choose one habit to change, not five.",
      "note": null,
      "items": [
        {
          "key": "depth",
          "name": "Depth",
          "kind": "Area",
          "group": "depth",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Q1, Q2, Q7",
          "remark": "Her knowledge of this function comes from doing it: choosing dealers, planning routes, collecting on time and opening cities. She explained the reason behind each step and not only the step. For example, she looked for dealers who already delivered twice a week, because regular delivery matters more than a large shop. This suits your function, where the field decides the result. She spoke less about planning the yearly budget for a region. Ask her to explain how she builds a yearly sales plan, city by city, and what she does when it changes.",
          "reason": null
        },
        {
          "key": "leadership",
          "name": "Leadership",
          "kind": "Area",
          "group": "leadership",
          "grade": "High",
          "proof": "Shown",
          "source": "Q4, Q5",
          "remark": "She leads by being present. Her two newest managers now run their own reviews, which means the team does not depend on her for every decision. She prefers one change at a time, so people are not confused. This will help in a region where managers are new and spread out. We did not hear about a difficult people decision, such as moving or releasing someone. That is part of this role. Ask about the hardest decision she has taken about a team member, how she told the person, and what happened to the team.",
          "reason": null
        },
        {
          "key": "execution",
          "name": "Execution",
          "kind": "Area",
          "group": "execution",
          "grade": "High",
          "proof": "Shown",
          "source": "Q2, Q10, Q11",
          "remark": "She sets a rhythm and follows it. Difficult shops are chosen on Monday, slow dealers are met every week, and a weak dealer gets a fixed time to improve. When collection slipped, she changed the routine and the number of late dealers came down. This steady working style suits a business where small delays cost money. The examples are from a region she already knew well. We do not yet know how fast she can build the same rhythm in a new place. Ask what she would put in place during her first 30 days here.",
          "reason": null
        },
        {
          "key": "influence",
          "name": "Influence",
          "kind": "Area",
          "group": "influence",
          "grade": "Medium",
          "proof": "Shown",
          "source": "Q6, Q13",
          "remark": "She convinced the supply team to give two deliveries a week on a busy route by showing them two shops that ran out by Thursday. With marketing, she asked for shop boards in place of a mall event, and they agreed to try ten shops. Both show that she uses facts and starts small. Your role needs regular work with both teams. The marketing trial was not measured, so we cannot say whether it worked. Ask how she would prove the value of such a trial, and how she handles a department that still says no.",
          "reason": null
        }
      ],
      "resume_claims": [],
      "after_joining": null,
      "questions": [
        "Tell us about a time you changed the mind of another department.",
        "How do you divide your week between the field and planning?",
        "What do you do when a good salesperson does not follow the process?",
        "How would you work with a marketing team that does not know your cities?"
      ],
      "proof": "Shown"
    },
    {
      "key": "business_match",
      "label": "Business match",
      "purpose": "How her experience relates to where this business is going.",
      "grade": "Very High",
      "groups": [
        {
          "key": "sector",
          "label": "Sector",
          "grade": "Very High"
        },
        {
          "key": "business_model",
          "label": "Business model",
          "grade": "Very High"
        },
        {
          "key": "stage_of_growth",
          "label": "Stage of growth",
          "grade": "High"
        },
        {
          "key": "direction",
          "label": "Direction",
          "grade": "Very High"
        }
      ],
      "remark": "The CEO wants to grow in smaller cities through dealers. She has done this in the same sector, in cities of a similar size. She would open one city, get collection right, and only then open the second, which suits low-margin selling. She also understands that one weak dealer can harm the company’s name in a small city. Her past companies were larger, so she will have fewer support staff here at the start. Please discuss which work she is ready to do herself in the first six months.",
      "quote": "I would open one city, get collection right, and only then open the second.",
      "note": null,
      "items": [
        {
          "key": "sector",
          "name": "Sector",
          "kind": "Area",
          "group": "sector",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Resume, Q1, Q14",
          "remark": "She has worked for 11 years in products that shops order every week, which is the same kind of market as yours. She understands that a shopkeeper cares more about how fast stock moves than about the margin on one packet. This will shorten her learning time with your dealers. Your brand is less known in Maharashtra than the brands she has sold so far, and that is a real difference. She did not speak about building trust for a new name. Ask how she would convince a shopkeeper who has never heard of your brand.",
          "reason": null
        },
        {
          "key": "business_model",
          "name": "Business model",
          "kind": "Area",
          "group": "business_model",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Q14",
          "remark": "You sell through dealers at a low margin. She explained how she keeps a dealer interested in such a business: she shows him how often his stock turns in a month, and keeps his stock near ten days so that his money is not blocked. This is exactly the conversation your team must have every week. It shows that she thinks about the dealer’s money and not only her own target. She did not mention schemes or credit limits. Ask when she would give credit to a new dealer, and when she would refuse it.",
          "reason": null
        },
        {
          "key": "stage_of_growth",
          "name": "Stage of growth",
          "kind": "Area",
          "group": "stage_of_growth",
          "grade": "High",
          "proof": "Only stated",
          "source": "Q15",
          "remark": "Your company is smaller than the ones she has worked for, and she will have two people in support instead of a full office. She said she would visit dealers and follow collection herself in the first six months. She also admitted that she has not worked without a back office and would need help with billing. This honesty is useful. It also shows the one real change she must make. Her plan is stated, not yet proven. Ask which tasks she would stop if both support people were away for a week.",
          "reason": null
        },
        {
          "key": "direction",
          "name": "Direction",
          "kind": "Area",
          "group": "direction",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Q7, J8",
          "remark": "The CEO wants to grow in smaller cities, one after another, without losing control of collection. Her own way of opening cities follows the same order. She also hopes to lead a zone in two or three years, which fits a company that will need zone leaders if this plan works. So her direction and yours meet at the same point. We have not discussed what happens if growth is slower than planned. Ask how she would feel if the region stayed the same size for two years, and what she would want in return.",
          "reason": null
        }
      ],
      "resume_claims": [],
      "after_joining": null,
      "questions": [
        "What will be harder here than in your present company?",
        "Which two cities would you open first, and why?",
        "With fewer support staff, what would you do yourself and what would you stop?",
        "How would you choose a dealer in a city where nobody knows our brand?"
      ],
      "proof": "Shown"
    },
    {
      "key": "performance_outcomes",
      "label": "Performance outcomes",
      "purpose": "The five results agreed by the leaders before the first candidate.",
      "grade": "High",
      "groups": [
        {
          "key": "impact",
          "label": "Impact",
          "grade": "High"
        },
        {
          "key": "delivery",
          "label": "Delivery",
          "grade": "Very High"
        },
        {
          "key": "scale",
          "label": "Scale",
          "grade": "High"
        },
        {
          "key": "consistency",
          "label": "Consistency",
          "grade": "Medium"
        }
      ],
      "remark": "Her answers show clear results in four of the five agreed areas. She explained the starting point, her own part and the outcome. Nashik grew by about 40% in a year, and eight of nine dealers are still active. She openly described two months of missed collection, and how weekly visits reduced the slow dealers from four to one. Growth from large accounts is not clear, because the work was shared with her head. These results come from her own answers. Past employers confirm employment details, not sales figures.",
      "quote": "We missed collection for two months because I trusted the numbers and not the visits.",
      "note": "The company’s KRAs and appraisal sheet for this role gave the five agreed results below. The four areas above are taken from them. Reached, Not reached or Not clear is based on her own answers.",
      "items": [
        {
          "key": "territory_sales_growth",
          "name": "Territory sales growth",
          "kind": "Agreed result",
          "group": "impact",
          "grade": "High",
          "proof": "Only stated",
          "source": "Q1",
          "remark": "She said that sales in Nashik grew by about 40% in the year in which dealers increased from three to nine. She explained the work behind it: meeting shopkeepers first, choosing dealers who deliver regularly, and correcting one who could not collect. The result and the method support each other. You expect the region to grow in its first year, so this is important proof. The figure is her own and is not confirmed by anyone else. Ask for the sales value at the start and at the end, and how much came from new dealers.",
          "reason": null,
          "reached": "Reached"
        },
        {
          "key": "new_dealers_who_stay_active",
          "name": "New dealers who stay active",
          "kind": "Agreed result",
          "group": "delivery",
          "grade": "Very High",
          "proof": "Shown",
          "source": "Q1, Q2",
          "remark": "Of the nine dealers in Nashik, eight are still active. She also described the ninth, who was strong in the city but could not collect on time. His shops were moved to another dealer, so the customers were not lost. This shows that she measures dealers by whether they last, not only by how many are appointed. Your past losses came from dealers who closed within a year. We do not know how long the eight have been active. Ask for the year each one started, and which one worries her most today.",
          "reason": null,
          "reached": "Reached"
        },
        {
          "key": "on_time_collection_from_dealers",
          "name": "On-time collection from dealers",
          "kind": "Agreed result",
          "group": "scale",
          "grade": "High",
          "proof": "Shown",
          "source": "Q10, Q11",
          "remark": "Four dealers were paying late during a difficult period of two months. After she began meeting the slowest ones every week, only one was late by the third month. She gave the number before and after, and took responsibility for the mistake. This is the kind of control your low-margin business needs. It happened in one region and over a short time, so we cannot yet say that it always works. Ask whether the number stayed low for the rest of the year, and what she does when a large dealer pays late.",
          "reason": null,
          "reached": "Reached"
        },
        {
          "key": "developing_new_managers",
          "name": "Developing new managers",
          "kind": "Agreed result",
          "group": "consistency",
          "grade": "High",
          "proof": "Shown",
          "source": "Q4, Q5",
          "remark": "Two new managers in her team now run their own reviews without her. She described how one of them changed in six weeks, from visiting only friendly shops to choosing the difficult ones himself. The change is clear and can be checked. You plan to add managers as new cities open, so a leader who can prepare them will reduce outside hiring. We did not hear whether either of them has been promoted or has taken a larger area. Ask what each manager is responsible for today, and what they still need from her.",
          "reason": null,
          "reached": "Reached"
        },
        {
          "key": "growth_from_large_accounts",
          "name": "Growth from large accounts",
          "kind": "Agreed result",
          "group": "impact",
          "grade": "Medium",
          "proof": "Shown",
          "source": "Q8, Q9",
          "remark": "Her part was to prepare the price and join the meetings, and her head took the decision. She has a clear opinion on what should have been different, and she wants to own this work next. So the thinking is present, but the result cannot be called hers. Large accounts are the fifth of your agreed results, and they need someone who can close alone. She may grow into it with regular support. Ask her to take you through one large account, from the first meeting to the final price, and mark her own part.",
          "reason": null,
          "reached": "Not clear"
        }
      ],
      "resume_claims": [],
      "after_joining": {
        "grade": "High",
        "proof": "Only stated",
        "source": "Q1, Q8 to Q11, Q15",
        "remark": "Your appraisal sheet for this role reviews sales growth, active dealers, collection, team development and large accounts. Her answers support the first four, so she is likely to perform well by the same measures you use for your own managers. The strongest sign is that she notices a problem, changes her routine and checks the result. Two things can slow her down: working without a back office, and deciding large-account prices alone. This view rests on her own answers and is not a promise. Ask which of your five measures she would find hardest here, and what support she would need.",
        "reason": null
      },
      "questions": [
        "What was your own part in the largest account your team won?",
        "How much of the 40% growth in Nashik came from new dealers, and how much from old ones?",
        "How would you grow large accounts here?",
        "What will you check every week so that collection does not slip again?"
      ],
      "proof": "Shown"
    }
  ],
  "join_stay": {
    "note": "Based on what she told us. The employer chooses the number of years.",
    "join": {
      "label": "Likely to join",
      "grade": "High",
      "remark": "She wants a larger region that she can own, and this role offers it. The pay is within the range she expects, she already lives in Pune, and her notice period of 30 days meets your need. These points support an early joining. Two points can still affect her decision. She has one other conversation in progress, and she can travel up to 10 days a month while the role needs 12. An early meeting, a clear answer on travel and a quick decision from your side will help.",
      "checks": [
        {
          "label": "Fit with the job and company",
          "grade": "High",
          "reason": "Sees a larger region that she can own"
        },
        {
          "label": "Real interest",
          "grade": "High",
          "reason": "Waiting for the right role. Does not need to move soon"
        },
        {
          "label": "Pay and offer",
          "grade": "High",
          "reason": "₹19 to 21 lakh a year, within your range"
        },
        {
          "label": "Other choices",
          "grade": "Medium",
          "reason": "One other conversation. Region size will decide"
        },
        {
          "label": "Notice and timing",
          "grade": "High",
          "reason": "30 days"
        },
        {
          "label": "Family and location",
          "grade": "High",
          "reason": "Lives in Pune. Raised no concern"
        },
        {
          "label": "Hiring experience",
          "grade": "High",
          "reason": "Clear so far. Wants a quick reply"
        }
      ],
      "survey": "In a Gartner survey in early 2025, 35% of candidates said they had withdrawn after accepting an offer. This does not affect her grade.",
      "proof": "Only stated"
    },
    "stay": {
      "label": "Likely to stay for 3 years",
      "grade": "Medium",
      "remark": "She has stayed two to four years in each role and moved each time for growth. This suggests that the next step in her career matters to her when she decides to stay or leave. She hopes to lead a zone in two or three years, which falls inside your three-year period. She also asked for an honest talk every year about what comes next. If your company can show her a path from region to zone, she is more likely to stay for the full three years.",
      "checks": [
        {
          "label": "Past pattern",
          "grade": "Medium",
          "reason": "Two to four years in each role. Moved for growth"
        },
        {
          "label": "Fit with the work",
          "grade": "High",
          "reason": "Enjoys field work with dealers"
        },
        {
          "label": "Career growth",
          "grade": "Medium",
          "reason": "Hopes to lead a zone in two or three years"
        },
        {
          "label": "Manager and leadership",
          "grade": "High",
          "reason": "Wants freedom and an honest talk every year"
        },
        {
          "label": "True picture of the job",
          "grade": "Medium",
          "reason": "Knows the team is small. Travel is not settled"
        },
        {
          "label": "Ties and what she would give up",
          "grade": "High",
          "reason": "Family home in Pune. No contact in the company"
        },
        {
          "label": "Early leaving reasons",
          "grade": "Medium",
          "reason": "Would leave if the region became smaller"
        }
      ],
      "survey": "In India, 62% of employees expect to look for a new job within a year (Ipsos, 2026). This does not affect her grade.",
      "proof": "Only stated"
    },
    "questions": [
      "What must happen in the first two years for you to stay for the third?",
      "The role needs 12 days of travel a month. You told us up to 10. How would you manage it?",
      "What would make you choose the other company you are speaking to?",
      "What made you leave your last two roles?"
    ]
  },
  "expects_offers": [
    {
      "point": "Pay",
      "expects": "₹19 to 21 lakh a year",
      "offers": "₹20 lakh a year",
      "result": "Meets the need"
    },
    {
      "point": "Authority",
      "expects": "To own the region and its prices",
      "offers": "Region yes. Large-account prices with the National Head",
      "result": "Please discuss"
    },
    {
      "point": "Growth",
      "expects": "To lead a zone in two or three years",
      "offers": "No date given",
      "result": "Please discuss"
    },
    {
      "point": "Manager",
      "expects": "Freedom, and an honest talk every year",
      "offers": "Monthly review with the National Sales Head",
      "result": "Meets the need"
    },
    {
      "point": "Location and work mode",
      "expects": "Pune, field and office",
      "offers": "Pune, field and office",
      "result": "Meets the need"
    },
    {
      "point": "Travel",
      "expects": "Up to 10 days a month",
      "offers": "12 days a month",
      "result": "Please discuss"
    },
    {
      "point": "Joining",
      "expects": "30 days",
      "offers": "Within 30 days",
      "result": "Meets the need"
    },
    {
      "point": "Other offers",
      "expects": "One conversation in progress",
      "offers": "Not applicable",
      "result": "Please discuss"
    }
  ],
  "first_90_days": [
    {
      "period": "First 30 days",
      "support": "Help with billing and daily reports",
      "agree": "Travel days, and who does what in a small team"
    },
    {
      "period": "Days 31 to 60",
      "support": "Introduction to marketing and supply heads",
      "agree": "The first city, its target and its collection limit"
    },
    {
      "period": "Days 61 to 90",
      "support": "One large account, with the National Head beside her",
      "agree": "When she can decide a price alone"
    },
    {
      "period": "By day 90",
      "support": "An honest talk about the next step",
      "agree": "What must happen before a zone role is possible"
    }
  ],
  "background": {
    "status": "3 of 3 replied",
    "employers": [
      {
        "employer": "Sample Home Care Ltd",
        "present": true,
        "reply": "Waiting",
        "period": "Apr 2023 to now",
        "title": "Area Sales Manager",
        "pay": "Asked later",
        "education": "After reply",
        "address": "After reply",
        "identity": "After reply"
      },
      {
        "employer": "Sample Beverages Ltd",
        "present": false,
        "reply": "Replied",
        "period": "May 2019 to Mar 2023",
        "title": "Senior Sales Officer",
        "pay": "Confirmed",
        "education": "Checked",
        "address": "Checked",
        "identity": "Checked",
        "period_note": "Confirmed",
        "title_note": "Confirmed"
      },
      {
        "employer": "Sample Foods Ltd",
        "present": false,
        "reply": "Replied",
        "period": "Jul 2017 to Apr 2019",
        "title": "Sales Officer",
        "pay": "Confirmed",
        "education": "Checked",
        "address": "Checked",
        "identity": "Checked",
        "period_note": "Confirmed",
        "title_note": "Confirmed"
      },
      {
        "employer": "Sample Retail Ltd",
        "present": false,
        "reply": "Replied",
        "period": "Jun 2015 to Jun 2017",
        "title": "Sales Trainee",
        "pay": "Confirmed",
        "education": "Checked",
        "address": "Not reported",
        "identity": "Checked",
        "period_note": "Confirmed",
        "title_note": "Confirmed"
      }
    ],
    "remark": "All three previous employers replied. Each one confirmed her period of work, job title and pay, and nothing they reported differs from her resume. Education and identity had been checked by all three. Address had been checked by two, and Sample Retail Ltd did not report on it. This is not a problem by itself, and your team can check the address separately. Her present employer has not been contacted, because she has not yet agreed. Please ask for her consent before the offer, and complete this last check before she joins.",
    "note": "“Not reported” means the employer gave no answer. It does not mean a problem."
  },
  "conversation_notes": {
    "note": "Facts only. They do not change any grade, and they are not proof of anything by themselves.",
    "facts": [
      {
        "label": "Answered by voice",
        "value": "15"
      },
      {
        "label": "Answered by typing",
        "value": "8"
      },
      {
        "label": "Time taken",
        "value": "58 minutes"
      },
      {
        "label": "Breaks",
        "value": "None"
      },
      {
        "label": "Left the screen",
        "value": "Once, 8 seconds"
      },
      {
        "label": "Paste attempts",
        "value": "None"
      },
      {
        "label": "Second voice",
        "value": "None noticed"
      },
      {
        "label": "Differs from the resume",
        "value": "Team size"
      },
      {
        "label": "Identity",
        "value": "Employer to check"
      }
    ],
    "remark": "The conversation was completed in one sitting of 58 minutes, without a break. She answered 15 questions by voice and 8 by typing. She left the screen once, for eight seconds, and did not try to paste any text. No second voice was noticed. One fact differs from her resume: the resume mentions a team of 16, and she spoke of 14. We do not know the reason, and it may be a simple one, so it is best to ask her directly. None of these points changed any grade in this report. Identity is to be checked by the employer at the first meeting.",
    "identity": "Identity: to be checked by the employer at the first meeting"
  },
  "clarity": {
    "grade": "High",
    "remark": "She answers the question that was asked, and usually begins with the situation before explaining what she did. Her examples are specific, with places, numbers and time periods, so they are easy to follow and to check. She keeps to the point and does not repeat herself. When the question was about a mistake, she answered it directly. On working with other departments her answer was shorter, and a follow-up in the meeting will help. This is shown because the job needs clear speaking with dealers. Accent and grammar are not graded.",
    "proof": "Shown"
  },
  "questions_answers": {
    "note": "Every question was prepared for Priya. Her answers are shown as she gave them. Q and J numbers in this report refer to these questions. The exact words of private answers are not shown.",
    "items": [
      {
        "ref": "Q1",
        "kind": "Must-have",
        "mode": "Voice",
        "question": "You built the Nashik region almost from the start. What did you do first?",
        "answer": "“Nashik had three dealers when I took it. I met every shopkeeper on two main routes before I appointed anyone. We chose dealers who already delivered twice a week. In a year we had nine, and eight are still active. Sales grew by about 40% that year.”",
        "private_topic": null
      },
      {
        "ref": "Q2",
        "kind": "Follow-up",
        "mode": "Voice",
        "question": "One of those dealers did not stay. What happened?",
        "answer": "“He was strong in the city but could not collect on time. I gave him a weekly plan for two months. It did not work, so we ended it politely and moved the shops to another dealer.”",
        "private_topic": null
      },
      {
        "ref": "Q3",
        "kind": "AI skills",
        "mode": "Voice",
        "question": "An AI tool suggests ten shops to visit tomorrow. How do you decide where to go first?",
        "answer": "“I will look at the list, but I will call my field person for the top three. The tool may not know that a shop is closed or that the owner is away. It can plan the route. I will not put our dealers’ payment details into a public tool.”",
        "private_topic": null
      },
      {
        "ref": "Q4",
        "kind": "Functional",
        "mode": "Voice",
        "question": "You have trained new managers. How do you help one who is struggling?",
        "answer": "“I have 14 people in five cities. When a manager struggles, I go to the field with them for a week and stay quiet. Then we choose one habit to change, not five. My two newest managers now run their own reviews.”",
        "private_topic": null
      },
      {
        "ref": "Q5",
        "kind": "Follow-up",
        "mode": "Voice",
        "question": "Which habit did you change with the last one?",
        "answer": "“He was visiting only the friendly shops. So every Monday we chose five difficult ones together. After six weeks he was choosing them himself.”",
        "private_topic": null
      },
      {
        "ref": "Q6",
        "kind": "Functional",
        "mode": "Typed",
        "question": "Your dealers depend on the supply team. When did you last disagree with them, and what did you do?",
        "answer": "“They wanted one delivery a week to save cost. I showed them two shops that ran out by Thursday. They agreed to two deliveries for the busy route only.”",
        "private_topic": null
      },
      {
        "ref": "Q7",
        "kind": "Business match",
        "mode": "Voice",
        "question": "This company wants to enter smaller cities with a small team. How would you begin?",
        "answer": "“I would open one city, get collection right, and only then open the second. In a small city, one bad dealer spoils your name quickly. I have opened two cities this way.”",
        "private_topic": null
      },
      {
        "ref": "Q8",
        "kind": "Performance",
        "mode": "Voice",
        "question": "What part did you play in pricing for large accounts?",
        "answer": "“I prepared the numbers and joined the meetings. My head took the final decision. I would like to own that next.”",
        "private_topic": null
      },
      {
        "ref": "Q9",
        "kind": "Follow-up",
        "mode": "Voice",
        "question": "If the decision had been yours, what would you have changed?",
        "answer": "“I would have given a lower price only on the two products they buy most. We gave it on everything.”",
        "private_topic": null
      },
      {
        "ref": "Q10",
        "kind": "Performance",
        "mode": "Voice",
        "question": "Which target did you miss, and what did you change after it?",
        "answer": "“We missed collection for two months because I trusted the numbers and not the visits. Now I meet the three slowest dealers every week.”",
        "private_topic": null
      },
      {
        "ref": "Q11",
        "kind": "Follow-up",
        "mode": "Voice",
        "question": "How did you know the change worked?",
        "answer": "“By the third month, only one dealer was late. Before that it was four.”",
        "private_topic": null
      },
      {
        "ref": "Q12",
        "kind": "Nice-to-have",
        "mode": "Voice",
        "question": "Your resume lists digital sales tools. What do you do with them on a normal day?",
        "answer": "“My team enters orders in the application. I look at the daily sheet before I call them. My senior officer makes the detailed reports.”",
        "private_topic": null
      },
      {
        "ref": "Q13",
        "kind": "Functional",
        "mode": "Voice",
        "question": "When did marketing change a plan because of you?",
        "answer": "“They wanted a mall event. I asked for shop boards instead. They gave me ten shops to try. The orders came regularly, but I did not measure it properly.”",
        "private_topic": null
      },
      {
        "ref": "Q14",
        "kind": "Business match",
        "mode": "Voice",
        "question": "Your dealers will earn a low margin on each packet. How will you keep them interested?",
        "answer": "“I show him how fast the stock moves. If he sells his stock three times a month, he earns more. I keep his stock near ten days, so his money is not blocked.”",
        "private_topic": null
      },
      {
        "ref": "Q15",
        "kind": "Follow-up",
        "mode": "Voice",
        "question": "You will have two support people here, not a full office. What will change in your work?",
        "answer": "“For the first six months I will visit dealers and follow collection myself. I have not worked without a back office before, so I will need help with billing.”",
        "private_topic": null
      },
      {
        "ref": "J1",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "Do you need to move soon, are you waiting for the right role, or only exploring?",
        "answer": "Waiting for the right role. “My present job is stable. I will move only for a region I can own.”",
        "private_topic": null
      },
      {
        "ref": "J2",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "Choose your top three, in order.",
        "answer": "Role, career growth, pay.",
        "private_topic": null
      },
      {
        "ref": "J3",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "Why do you want to leave? Choose up to two.",
        "answer": "Growth. The next role is not open at present.",
        "private_topic": null
      },
      {
        "ref": "J4",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "Could the same problem exist here?",
        "answer": "“It could, if the region does not grow. I would like to know the plan.”",
        "private_topic": null
      },
      {
        "ref": "J5",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "If you had two offers today, how would you choose?",
        "answer": null,
        "private_topic": "size of the region"
      },
      {
        "ref": "J6",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "What have you heard about this company? Is there anything you want cleared up?",
        "answer": null,
        "private_topic": "support for new cities"
      },
      {
        "ref": "J7",
        "kind": "Join and Stay",
        "mode": "Typed",
        "question": "This role needs 12 days of travel a month. What suits you?",
        "answer": "“Up to 10 days a month is comfortable. I can do 12 in some months.”",
        "private_topic": null
      },
      {
        "ref": "J8",
        "kind": "Join and Stay",
        "mode": "Voice",
        "question": "What must be true for you to stay for three years?",
        "answer": "“A region I can really own, and an honest talk every year about what comes next. I hope to lead a zone in two or three years.”",
        "private_topic": null
      }
    ]
  }
};
