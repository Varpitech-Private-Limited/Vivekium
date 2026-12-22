// Anaya Example, Graduate Trainee, Operations at Northwind (sample). Entry Level.
// Overall: Matching, Proceed with focus areas. A High, B Medium, C Medium, D High.
// Join High, Stay Medium (horizon two years). A fresher, read as a fresher.
import type { VHintNarrative } from "./types";

const p = (...paragraphs: string[]) => paragraphs.join("\n\n");

export const ANAYA_TRAINEE: VHintNarrative = {
  applicationId: "app-anaya-trainee",
  job_level: "Entry Level",
  phrase: "Matching",
  recommendation: "Proceed with focus areas",

  overall: p(
    "Anaya Example is assessed as Matching for the Graduate Trainee, Operations role at Northwind Example Pvt Ltd in Bengaluru, and the recommendation is to proceed with focus areas. She is a fresher. She completed her B.Com at Riverside College of Commerce (example), Pune, in 2026, and her working experience is one three-month internship at Saltmarsh Distribution (example), from May to July 2025, where she reconciled weekly stock counts against the warehouse system. The role is an entry level one. It asks for a graduate degree, up to a year of experience, good spreadsheets, clear writing and care with detail, and it comes with a six-month training plan. Read against that, and not against what an operations executive with three or four years would bring, her assessment is a sound one. She meets the stated requirements, she has already done one real piece of the work the job lists, and her answers were careful, specific and honest about what she has not done yet.",
    "The case for Matching rests mainly on the internship. Saltmarsh distributes packaged food and household goods to shops around Pune, and Anaya worked in one of its warehouses beside the inventory lead. Every week she took the physical count of about four hundred product lines, set it against the stock the system showed, listed the differences and looked for their causes before the Friday cut-off. Her clearest example was a run of differences on one dishwashing liquid that kept coming back week after week. She sorted the differences by product, noticed that they were always a multiple of twelve, and worked out that returns were being booked in single bottles while the system held that product in cases of twelve. She took it to the inventory lead with three examples, the returns entry was corrected and the way returns were booked was changed. She attached a copy of her reconciliation sheet with the company's figures replaced by made-up values, and V-HINT discussed it with her during the assessment. Proof reviewed: the sheet was consistent with the candidate's account. That one example speaks to three of the five outcomes the job will be judged on: keeping a tracker accurate, reconciling stock counts with the system, and sending a short weekly summary to a lead.",
    "Her strengths are the ones an operations trainee most needs on the first day. Spreadsheets are demonstrated, not claimed. She explained how she used lookups to bring the system stock into her count sheet, why a lookup sometimes fails (a trailing space in a product code, or a code stored as text on one side and as a number on the other), how she used a pivot table to group differences by product and by aisle, and how she used conditional formatting so that anything beyond a set tolerance stood out. Attention to detail is also demonstrated. She described a second pass she makes on her own work before she sends it, and the multiple-of-twelve pattern is the kind of thing only a careful person notices. Outside work, she was the logistics lead for her college's annual festival in her final year: two days, about two thousand visitors, around fifteen vendors and a team of twelve volunteers. She kept every delivery, setup and return in a shared Google Sheet that the rest of the committee used, and when the tent vendor arrived half a day late she already had a second supplier's number and a fallback layout. This is not workplace experience, and the analysis does not treat it as such, but it shows she can run a tracker that other people rely on, under time pressure, and keep people informed while it changes.",
    "The gaps are mostly the gaps of someone who has not yet held a full-time job, and they sit where this role is new to her. She has not handled customer or order queries. Her examples of dealing with people are with vendors, volunteers and warehouse staff, and resolving a routine order query within one working day needs a different set of habits: knowing which record to check, who to ask when the record is unclear, and how to write back to someone who is waiting. Written communication is partly shown. Her written answers were clear and correct, but they were often longer than they needed to be, and the one workplace example she gave, her Friday note to the inventory lead, came with her own admission that the lead had asked her to put the totals first. Her understanding of Northwind's business is general. She knew it takes orders and delivers them, but she had not looked into how its dispatch works, who its customers are or what a normal day's volume looks like, and she answered the business questions from reasoning rather than from anything she had read about the company. Basic SQL is a nice-to-have, and she is learning it online; she knows simple queries but has not used SQL at work.",
    "The risks for the decision are pace and the move. Her internship ran on a weekly cycle, while the dispatch tracker at Northwind changes through the day and its errors are noticed by customers within hours, not by a lead at the end of the week. She has not yet worked at that pace, and nothing in the assessment shows how she would cope with it. She is willing to relocate from Pune to Bengaluru and is available immediately, but she has not yet looked at housing, and she has one other interview in progress. None of these is a reason not to proceed. They are the things the next round should test, and they are what the focus areas below are for.",
    "Before an offer, three things are worth confirming. First, the internship: the internship certificate from Saltmarsh Distribution should show the dates and the nature of the work, and a short call with the inventory lead, if she agrees, would show how the reconciliation work was received. The background check shows No previous employer, which is what a fresher's check should show and is not a concern in itself. Second, the degree certificate, since the qualification is a stated requirement. Third, her writing: a short written exercise, such as replying to a customer whose order is a day late, would settle the open question on written communication more quickly than another conversation would.",
    "For the decision, Matching with focus areas means this. On the evidence so far, Anaya meets what the job asks of a graduate trainee and has already done part of the work, which is more than many freshers can show. What is not yet known is how she handles a live dispatch desk and a customer who is waiting for an answer. If the next round shows she can keep a tracker right while it changes and write a short, clear reply to an order query, she is a strong trainee for this role and the training plan will cover the rest. If she struggles with either, the hiring manager will have learned that before the offer and not after it. This analysis is an indication built from what she said and showed; the hiring manager decides.",
  ),

  focus: [
    "Responsibilities",
    "Must-have skills",
    "Function knowledge",
    "Working with the function's stakeholders",
    "Business context",
    "Business priorities",
  ],

  first_questions: [
    "Tell me about a time someone was waiting on an answer from you. How did you reply?",
    "Here is a dispatch sheet with three late changes. Show me how you would update it.",
    "What have you found out about how Northwind's orders reach its customers?",
  ],

  parameters: {
    A: {
      grade: "High",
      expected_at_grade:
        "Learns the operations routines quickly, keeps assigned records accurate, follows set processes, asks for help early and completes the training plan on time.",
      summary: p(
        "Job-based requirements are graded High. This parameter asks whether Anaya meets what the job states: the qualification, the experience range, the work listed, the must-have and nice-to-have skills, and what an entry level trainee is expected to do. She meets the stated requirements cleanly, and on two of them she goes beyond what most freshers can show. The grade is High and not Very High because one of the three must-have skills, written communication, is only partly shown, and because she has done one part of the listed work well but has not yet done the parts that involve customers and a live dispatch desk.",
        "The qualification is met in full. The job asks for a graduate degree and she completed a B.Com at Riverside College of Commerce (example), Pune, in 2026. She chose a commerce degree with an accounting and cost accounting focus, and in the assessment she linked it sensibly to the work: stock valuation, why a physical count and a book figure can differ, and what a write-off does to a month's numbers. She did not overstate it. When asked which subject helped most in her internship, she named a spreadsheet module her college ran in the second year, not a theory paper, and said the theory helped her understand why the reconciliation mattered more than how to do it. That is an accurate reading of what a commerce degree gives an operations trainee.",
        "Experience is within the stated range. The job asks for zero to one year, which is a fresher's range, and her experience is one three-month internship at Saltmarsh Distribution (example) from May to July 2025. The analysis does not mark her down for having little experience, because the job does not ask for more. What matters at this level is whether the experience she does have is real and relevant, and it is both. She described the warehouse, the weekly rhythm, the inventory lead she reported to and the system the stock was held in, and her answers stayed consistent when the assessment came back to the same work from a different angle. The internship certificate will confirm the dates.",
        "Responsibilities are where the picture is mixed, and this sub-parameter is graded Medium. The job lists five areas of work. She has done the weekly stock reconciliation in a real warehouse, and she has kept a tracker that others depended on and sent a weekly note to a lead. She has not handled routine order queries, and she has not worked on a dispatch tracker that changes through the day. Her festival work comes close to a live tracker, and the analysis takes it into account, but a college festival over two days is not the same as a dispatch desk every working day. This is normal for a fresher, and it is the main thing the next round should look at.",
        "The must-have skills are graded High. Spreadsheets are demonstrated: she explained lookups, pivot tables, conditional formatting and data validation in terms of what she built and why, and she knew how lookups fail, which is the mark of someone who has used them on messy data. Attention to detail is demonstrated by the multiple-of-twelve example and by the way she checks her own work: a second pass on totals, a count of rows before and after a lookup, and a habit of reading a summary aloud before she sends it. Written communication is partly shown. Her written answers were correct and organised, but long, and her one workplace example came with feedback that she should put the totals first. She took that feedback well and described how she changed the note, which is a good sign, but the skill is not yet shown at the level the job will need for customer replies and the weekly operations summary.",
        "The nice-to-have skills are graded High. Inventory and logistics exposure is demonstrated through the internship and, to a lesser degree, the festival. Basic SQL is partly shown. She is working through an online course, she could explain simple queries that select, filter and group rows and a basic join between two tables, and she described practising on a sample sales dataset. She has not used SQL on real work data, and she said so without being asked. For a nice-to-have at entry level, that is a reasonable place to be.",
        "Capabilities at the job grade are graded High. An entry level trainee is expected to learn routines quickly, keep assigned records accurate, follow set processes, ask for help early and finish the training plan. She showed each of these in small ways. She learned the reconciliation routine in her first two weeks at Saltmarsh and was running the weekly count on her own by the fourth week. She asked the inventory lead before changing anything in the system, rather than fixing it herself. She described writing down the steps of the reconciliation so the next intern could follow them. The one capability she has not yet shown is working at a fast daily pace, which is not the same as being unable to; the evidence is simply not there yet.",
        "Taken together, Job-based requirements are a clear strength. The probes below focus on the listed work she has not done and on her writing, because those are the two places where the grade could move in either direction after the next conversation.",
      ),
      subs: {
        qualification: {
          grade: "Very High",
          text: p(
            "The job asks for a graduate degree, with no subject named. Anaya completed a B.Com at Riverside College of Commerce (example), Pune, in 2026. Her degree included financial accounting, cost accounting, business statistics and a spreadsheet module in the second year, and she listed these on her resume. The requirement is fully met, and the subject is a good one for an operations trainee who will be reconciling stock and preparing weekly figures.",
            "What lifts this to Very High is not the degree alone but how she connected it to the work. Asked which parts of her course helped in her internship, she said cost accounting gave her the idea that stock has a value as well as a count, so a difference in the count is also a difference in money, and that this was why her inventory lead cared about the Friday cut-off. She named the spreadsheet module as the most practical thing she learned. She did not claim that her degree had taught her operations, and she said she learned how a warehouse actually runs only during the internship.",
            "Nothing is open here beyond the ordinary check. The degree certificate should be seen before an offer, as for any candidate. Her final results were declared in 2026, so there is no pending examination that could delay her start date or leave the qualification incomplete when she joins.",
          ),
        },
        experience_years: {
          grade: "Very High",
          text: p(
            "The job asks for zero to one year of experience. This is a fresher's range, and the employer has set it on purpose: the role is a graduate trainee role with a six-month training plan, built for someone at the start of a career. Anaya's experience is one three-month internship at Saltmarsh Distribution (example), a Pune distributor of packaged food and household goods, from May to July 2025, in the summer before her final year. She has no full-time employment, and her background check correctly shows No previous employer.",
            "Against the stated range she sits exactly where the job expects. The analysis does not treat her short experience as a weakness, because the job does not ask for more, and comparing a fresher with candidates who have two or three years would be unfair to her and unhelpful to the employer. The useful question at this level is whether the experience she does have is real and relevant. It is. She described the warehouse layout, the weekly count, the system the stock was held in, the inventory lead she reported to and the Friday cut-off, and she gave the same account each time the assessment came back to it from a different direction.",
            "The one thing to confirm is the internship itself: the certificate should show the dates and the nature of the work. A short reference from the inventory lead, if Anaya agrees to it, would add more than the certificate, because it would show how her work was received.",
          ),
        },
        responsibilities: {
          grade: "Medium",
          text: p(
            "The job lists five areas of work: keeping the daily dispatch tracker accurate, resolving routine order queries within one working day, reconciling weekly stock counts, preparing the weekly operations summary for the team lead, and completing the six-month training plan. Anaya has done one of these in a real job, done a close version of a second, and has not yet done the others.",
            "Weekly stock reconciliation is the work she did at Saltmarsh, and she did it well. She took the count for about four hundred product lines each week, set it against the system, listed the differences and looked for causes before the Friday cut-off. She also sent a short Friday note to the inventory lead with the week's differences and what she thought had caused them, which is a smaller version of a weekly operations summary. The daily dispatch tracker is the area where she has the nearest thing to experience without having done the job. At the college festival she kept a shared sheet of deliveries, setups and returns that the whole committee used and that changed through both days, and she described how she kept it right when plans moved. That shows the habit, but a two-day festival is not a dispatch desk running every working day.",
            "She has not handled order queries from customers at all, and she said so plainly. This is normal for a fresher and the training plan exists for it, but it is the area of listed work with the least evidence, and the next round should ask her to work through a realistic query from start to reply.",
          ),
        },
        must_have_skills: {
          grade: "High",
          text: p(
            "The job names three must-have skills: spreadsheets (Excel or Google Sheets), written communication and attention to detail. Two are demonstrated and one is partly shown, so no must-have is missing and the overall phrase is not capped.",
            "Spreadsheets are demonstrated. She described building her reconciliation sheet in Excel: a lookup to bring the system stock against each counted line, a difference column, conditional formatting to highlight anything beyond the tolerance her lead set, and a pivot table to group differences by product and by aisle. She knew why lookups fail on real data, naming trailing spaces and codes stored as text on one side and numbers on the other, and she described cleaning the codes before the lookup. She also used Google Sheets for the festival tracker, with data validation on the status column so volunteers could only choose from a short list. Attention to detail is demonstrated by the multiple-of-twelve example and by a checking routine she described without being prompted: a row count before and after every lookup, a second pass on totals, and reading a summary aloud before sending it.",
            "Written communication is partly shown. Her written answers were clear and correct but often longer than needed. Her only workplace example, the Friday note, came with her own account that the lead asked her to put the totals at the top; she changed it and kept the change. That is a good response to feedback, but customer replies and a weekly summary need short writing from the start, and a written exercise in the next round would settle it.",
          ),
          evidence: [
            { name: "Spreadsheets (Excel or Google Sheets)", status: "Demonstrated" },
            { name: "Written communication", status: "Partly shown" },
            { name: "Attention to detail", status: "Demonstrated" },
          ],
        },
        nice_to_have_skills: {
          grade: "High",
          text: p(
            "The job names two nice-to-have skills: basic SQL, and exposure to inventory or logistics. These carry less weight than the must-haves, and for an entry level role the employer does not expect either to be strong. Anaya shows one fully and the other in part.",
            "Inventory and logistics exposure is demonstrated. The internship at Saltmarsh Distribution (example) was inventory work in a real warehouse: weekly counts, reconciliation against the system, and tracing the causes of differences, including a returns booking error that she found and that the business then corrected. She also described the warehouse's basic flow, from goods received to put-away, picking and dispatch to shops, in terms that showed she had watched it rather than read about it. The festival logistics work adds a little more on the logistics side: booking vendors, scheduling deliveries into a site with one gate and tracking returns afterwards.",
            "Basic SQL is partly shown. She is working through a free online course in her own time and has finished the sections on selecting, filtering, sorting, grouping and simple joins. She explained a query she wrote on a practice dataset to total sales by region and month, and she described the difference between filtering rows before grouping and filtering groups afterwards, which she had clearly understood rather than memorised. She has not used SQL on work data and said so without being asked. That is a fair place for a fresher to be on a nice-to-have, and it is something the training plan could build on.",
          ),
          evidence: [
            { name: "Basic SQL", status: "Partly shown" },
            { name: "Inventory or logistics exposure", status: "Demonstrated" },
          ],
        },
        capabilities_at_grade: {
          grade: "High",
          text: p(
            "At entry level, a graduate trainee is expected to learn the operations routines quickly, keep the records they are given accurate, follow the set process, ask for help early when something is unclear, and complete the training plan on time. The job does not expect a trainee to design processes, manage people or make decisions on their own beyond routine ones.",
            "Anaya showed each of these expectations in small, concrete ways. She learned the reconciliation routine at Saltmarsh in her first two weeks and was running the weekly count on her own by the fourth. When she found the returns booking error, she did not correct the system herself; she took three examples to the inventory lead and let the lead decide, which is the right instinct for a trainee who does not yet own the process. She described writing down the steps of the reconciliation in a one-page guide before she left so that the next intern could pick it up, which shows she thinks about the people who come after her. She also described asking for help early at the festival when the sound vendor's contract was unclear, rather than guessing.",
            "The capability she has not yet shown is working at a fast daily pace with interruptions, because her internship ran on a weekly cycle. That is a gap in evidence, not a sign of a weakness, and the next round can test it with a short live exercise on a changing tracker.",
          ),
        },
      },
      qa: [
        {
          question: "Tell us about your degree. Which parts of it do you think will help you most in an operations role?",
          answer:
            "I did a B.Com at Riverside College of Commerce in Pune and finished in 2026. The subjects I use most are cost accounting and the spreadsheet module we had in second year. Cost accounting taught me that stock is money, not just a number on a shelf, so when the count is off, the value is off too. That helped me understand why my inventory lead at the internship cared so much about the Friday cut-off. The spreadsheet module was the most practical thing I did in college, because it is where I first used lookups and pivot tables properly. I would not say my degree taught me operations. I learned how a warehouse really works only during my internship, by being there every day.",
          v_hint_remark:
            "She connects the degree to the work accurately and does not overstate it. Naming the spreadsheet module over theory papers is an honest reading of what helped. The qualification is met and relevant.",
        },
        {
          question: "Describe your internship at Saltmarsh Distribution. What did a normal week look like?",
          answer:
            "Saltmarsh distributes packaged food and household goods to shops around Pune. I was in one of their warehouses for three months, from May to July 2025, working with the inventory lead. On Monday and Tuesday I took the physical count for my section, about four hundred product lines, with one of the warehouse staff. On Wednesday I put the count into my sheet and compared it with the system stock. Thursday was for finding out why the differences happened, which meant checking the goods received records, returns and dispatch notes. On Friday before four o'clock I sent the inventory lead a short note with the differences and what I thought caused them. In the first two weeks the lead did the count with me, and by the fourth week I was doing it on my own.",
          v_hint_remark:
            "A clear, consistent account of a weekly routine with real detail: the days, the records checked and the cut-off. The progression from supervised to independent in four weeks is a useful sign of how quickly she learns a routine.",
        },
        {
          question: "Walk us through the reconciliation sheet you built. Which spreadsheet functions did you use, and why?",
          answer:
            "The system export came as one sheet with product codes and stock, and my count was another sheet. I used XLOOKUP to bring the system stock next to each counted line, then a difference column. At first some lookups failed and I could not see why. It turned out some codes had a space at the end and some were stored as text in one sheet and numbers in the other, so I added a step to clean the codes with TRIM and convert them before the lookup. I also count the rows before and after, so I know nothing was dropped. Then I used conditional formatting to colour any difference above the tolerance my lead set, and a pivot table to group the differences by product and by aisle, which is how I saw patterns.",
          v_hint_remark:
            "Spreadsheets are demonstrated through use on messy data, not through a list of functions. Knowing why lookups fail and checking row counts are habits of someone who has made the mistakes and fixed them. She attached the sheet with dummy values; it was consistent with this account.",
        },
        {
          question: "Tell us about a time you found an error that other people had missed.",
          answer:
            "There was one dishwashing liquid that showed a difference almost every week. Everyone assumed it was breakage, because bottles do break. When I grouped the differences by product in the pivot table, I noticed the number was always a multiple of twelve, like twelve or twenty-four or thirty-six. That did not look like breakage. I checked how that product was held in the system and it was in cases of twelve, but when shops returned bottles, the returns were being entered as single bottles against the case code. So every return made the system think a whole case had come back. I collected three examples with the return slips and showed the inventory lead. She checked it, had the returns corrected and changed how returns were entered for that product group.",
          v_hint_remark:
            "This is strong evidence of attention to detail: she noticed a pattern others had explained away and traced it to a cause. She took it to the lead with evidence rather than fixing it herself, which is the right judgement for a trainee.",
        },
        {
          question: "How do you check your own work before you send it to someone?",
          answer:
            "I have a few habits. When I do a lookup, I count the rows before and after so I know nothing went missing. I check the totals twice, once from the sheet and once from the pivot table, and they should agree. If I am sending a summary, I read it aloud to myself, because I catch things I would skip when reading silently, like a number in the wrong place or a sentence that does not make sense. For the Friday note I also checked that every difference I mentioned had a reason next to it or said clearly that I had not found one yet. I would rather say I do not know than guess and be wrong.",
          v_hint_remark:
            "A specific routine, not a general claim to be careful. Marking unexplained differences as unexplained shows good judgement about what a lead needs. Attention to detail is demonstrated.",
        },
        {
          question: "Show us how you would write a short note to a team lead about a problem you found in a record.",
          answer:
            "I would write something like this. Subject: Stock difference on two items this week. Hi, this week's count shows two items lower than the system: the five litre oil is short by six units and the rice bags by two. The oil difference matches a damaged pallet noted on Tuesday that has not been written off yet. I have not found the reason for the rice yet and will check the dispatch notes tomorrow morning. No action needed from you today. Thanks, Anaya. My lead at Saltmarsh told me early on to put the totals first, because she read my notes on her phone between other things, so I learned to start with the answer and keep the detail short.",
          v_hint_remark:
            "When given a structure, her note is short and puts the answer first. Elsewhere in the assessment her written answers ran longer than needed. Written communication is partly shown; a timed written exercise would settle it.",
        },
        {
          question: "What do you know about SQL, and have you used it anywhere?",
          answer:
            "I am learning it through a free online course, in the evenings. I have finished the parts on SELECT, WHERE, ORDER BY, GROUP BY and simple joins between two tables. I practised on a sample sales dataset from the course and wrote a query to total sales by region and by month. The thing that took me longest was understanding the difference between WHERE and HAVING, that one filters rows before grouping and the other filters the groups after. I have not used SQL at work, because at Saltmarsh everything came to me as a spreadsheet export. I would like to use it, because I can see it would make the reconciliation faster if I could pull the system stock myself.",
          v_hint_remark:
            "Basic SQL is partly shown: real understanding of the basics, no work use. She volunteered the limit herself. For a nice-to-have at entry level this is a reasonable position.",
        },
        {
          question: "Tell us about the logistics work you did for your college festival.",
          answer:
            "In my final year I was the logistics lead for our annual festival. It ran for two days with about two thousand visitors. I looked after around fifteen vendors, for tents, sound, food stalls and chairs, and a team of twelve volunteers. I made a shared Google Sheet with every delivery, setup time and return, and who was responsible for each. I put a dropdown on the status column so volunteers could only choose from a few options, because otherwise everyone wrote something different. On the first morning the tent vendor was half a day late. I had kept a second supplier's number and a layout that used the auditorium for the morning events, so we moved those inside and the tents went up by lunch.",
          v_hint_remark:
            "Not workplace experience, and not treated as such, but it shows she can run a shared tracker under time pressure and plan for things going wrong. The dropdown detail shows she thinks about how others will use what she builds.",
        },
        {
          question: "What do you expect to be doing in your first three months as a graduate trainee?",
          answer:
            "I expect to spend most of the first month learning how things work: the dispatch tracker, the systems, who does what and how orders move. I would want to shadow someone on the order queries before I answer any myself, because a wrong answer to a customer is worse than a slow one. By the second or third month I hope to be doing some of the routine work on my own, like updating the tracker and the stock reconciliation, with someone checking it. I would also want to know what the training plan covers and what I need to show at the end of it, so I can keep track of it myself instead of waiting to be told.",
          v_hint_remark:
            "Realistic expectations for a trainee, with a sensible instinct to shadow before handling customers. Wanting to track the training plan herself is a good sign for the fifth outcome.",
        },
      ],
      probes: [
        "Tell me about a time you replied to someone waiting on you. What did you write?",
        "Show me how you would update a tracker when two orders change at once.",
        "Write three lines to a customer whose order is a day late.",
        "Tell me about a time a lookup gave a wrong answer. How did you notice?",
      ],
    },
    B: {
      grade: "Medium",
      summary: p(
        "Functional alignment is graded Medium. This parameter asks how well Anaya understands operations as a function: what an operations team in a business like Northwind does, how the work normally runs, and how the people in it deal with the people it serves. For a fresher the bar is not depth of years. It is whether she has a working picture of the function that the training plan can build on, and whether the picture she has is accurate. Her picture is accurate and detailed on the inventory side, outline only on the dispatch and order side, and untested with customers. That mix is what Medium means here: the facts are mixed, with real strength in one part of the function and little evidence in the parts this job uses most each day.",
        "Function knowledge is graded Medium. On inventory she spoke like someone who has worked in a warehouse. She described the flow from goods received to put-away, storage, picking and dispatch to shops, and she knew where differences tend to come from at each step: a receipt booked before the goods were checked, a pick from the wrong bin, a return entered against the wrong unit, breakage not written off. She understood why stock is held in cases for some products and singles for others, and what that does to a count. On dispatch and order handling her knowledge is general. Asked what a dispatch tracker is for, she gave a sensible answer, that it shows each order's status from packed to delivered so the team can see what is late and tell the customer, but she did not know the usual stages a delivery business tracks or what usually causes a record to be wrong, beyond guessing that a driver might not update it. She was clear that she was reasoning rather than speaking from experience, which is the honest answer for a fresher, but it leaves this part of the function untested.",
        "Practices and process fit is graded High, and it is the strongest part of this parameter. The reconciliation at Saltmarsh had a set process and she followed it closely: count with a second person, compare with the system on a set day, investigate before the cut-off, report with causes, and never change system stock without the lead's approval. She described the tolerance her lead set for small differences and why it existed, so that the team spent its time on the differences that mattered. She described writing the steps down in a one-page guide for the next intern. She also showed she understands why process matters, not only that it exists. When asked what she would do if she found a difference she was sure about, late on a Friday with the lead away, she said she would report it with her evidence and leave the system unchanged until Monday, because a wrong correction is harder to undo than a late one. For an entry level role that is the right instinct, and it should carry over to the dispatch tracker and the weekly summary.",
        "Working with the function's stakeholders is graded Medium. The people an operations trainee at Northwind will deal with are the team lead, colleagues on the operations desk, the warehouse or dispatch staff, delivery partners, and customers with order queries. Anaya has good evidence with the first three kinds of people and none with customers or delivery partners. At Saltmarsh she counted alongside the warehouse staff and spoke of them with respect; she described asking one of the pickers how returns were handled on the floor, and said that conversation was what made the multiple-of-twelve pattern make sense. With the inventory lead she took feedback well and brought problems with evidence. At the festival she worked with fifteen vendors and twelve volunteers and handled the late tent vendor calmly. What she has not done is answer a customer who is waiting, or chase a delivery partner for an update with a customer on the other line. Her answer on how she would handle an upset customer was sensible, to listen, check the record before promising anything, and give a time for the next update, but it was a description of what she would do, not of something she had done.",
        "The reason this parameter sits at Medium and not High is weight. The parts of the function where she is strongest, inventory and process, are real parts of this job, but the dispatch tracker and the order queries are the parts the job will use every day, and those are the parts with the least evidence. The reason it is not Low is that nothing she said was wrong or careless. Her gaps are gaps of exposure, not of judgement, and the training plan is built for exactly that kind of gap.",
        "For the next round, the useful thing is to give her something close to the real work and watch how she handles it. A short dispatch sheet with two or three changes arriving during the conversation would show whether her care with records holds at a daily pace. A realistic order query, with a record that does not quite answer the question, would show whether she checks before she promises and how she writes back. Asking her to explain how she worked with the warehouse staff at Saltmarsh, in more detail, would show whether her respect for the people on the floor carries over to delivery partners and colleagues she has not met. These are the three areas where the grade could move after the next conversation.",
        "Overall, Functional alignment shows a candidate who understands one part of operations well, follows process by instinct and treats people properly, and who has not yet seen the customer-facing, daily side of the function. That is a reasonable starting point for a graduate trainee and a clear list of what to test.",
      ),
      subs: {
        function_knowledge: {
          grade: "Medium",
          text: p(
            "Function knowledge asks how well Anaya understands operations as a function, here the operations of a business that takes orders and delivers them. The assessment asked her to describe what an operations team does, what a dispatch tracker is for, how stock reconciliation works and where records go wrong.",
            "On the inventory side her knowledge is good for a fresher and clearly comes from being there. She described the flow from goods received through put-away, storage, picking and dispatch, and where differences arise at each step: a receipt entered before the goods were checked, a pick from the wrong bin, a return booked against the wrong unit, breakage not written off. She understood why some products are held in cases and others in singles, and how that affects a count. She also knew the difference between a timing difference, which clears itself the next day, and a real loss, and said her lead taught her to look for timing first.",
            "On the dispatch and order side her knowledge is general. She described a dispatch tracker sensibly, as a record of each order's status from packed to delivered so the team can see what is late and tell the customer, but she did not know the usual stages a delivery business tracks, such as out for delivery, attempted and returned to hub, or the common reasons a record is wrong. She was open that she was reasoning, not recalling. This is the part of the function the job uses most each day, so the grade is Medium, with the training plan expected to close most of the gap.",
          ),
        },
        practices_process_fit: {
          grade: "High",
          text: p(
            "Practices and process fit asks whether Anaya is familiar with how operations work normally runs: set routines, cut-offs, checks, approvals and records. This is the strongest part of her functional alignment.",
            "At Saltmarsh the reconciliation had a set process, and she described it step by step and followed it: count with a second person, compare with the system on a set day, investigate before the Friday cut-off, report with causes, and never change system stock without the inventory lead's approval. She explained the tolerance her lead set for small differences and why it existed, so time went on the differences that mattered. When she found the returns booking error, she brought three examples to the lead rather than correcting the system herself. Before she left, she wrote the steps into a one-page guide for the next intern, which shows she sees a process as something others depend on.",
            "She also showed she understands why process matters. Asked what she would do with a difference she was sure about, late on a Friday with the lead away, she said she would report it with her evidence and leave the system as it was until Monday, because a wrong correction is harder to undo than a late one. The open question is how this carries over to a process that runs daily and changes during the day, since her experience is of a weekly cycle. Her instincts suggest it will, and the next round can check it with a short live exercise.",
          ),
        },
        function_stakeholders: {
          grade: "Medium",
          text: p(
            "This sub-parameter asks how Anaya deals with the people operations serves and works with. For this role that means the team lead, colleagues on the desk, warehouse and dispatch staff, delivery partners, and customers with order queries.",
            "With the people she has worked with, the evidence is good. At Saltmarsh she counted alongside the warehouse staff and spoke about them with respect. She described asking one of the pickers how returns were handled on the floor, and said that conversation was what made the multiple-of-twelve pattern make sense, which shows she treats the people doing the physical work as a source of knowledge, not just as labour. With the inventory lead she took feedback well and brought problems with evidence. At the festival she coordinated around fifteen vendors and twelve volunteers, kept them informed through a shared sheet, and dealt calmly with the late tent vendor, calling a second supplier and moving events indoors rather than arguing.",
            "With customers and delivery partners there is no evidence yet. Her answer on handling an upset customer was sensible: listen, check the record before promising anything, give a time for the next update and keep to it. But it was a description of what she would do, not of something she has done, and the one working day target for order queries makes this part of the job matter. That is why the grade is Medium. A short role-play with a waiting customer in the next round would show far more than another question would.",
          ),
        },
      },
      qa: [
        {
          question: "As you understand it, what does an operations team in a business that delivers orders do each day?",
          answer:
            "I think the core is making sure every order that comes in gets packed, dispatched and delivered on time, and that the records show where each one is. So someone has to watch the dispatch list in the morning, make sure the stock is there, and follow up on anything that is late. When a customer asks where their order is, the team has to find the answer and reply. There is also the background work, like keeping stock counts right and preparing reports so the lead can see how the week went. I have seen the stock side properly at Saltmarsh. The delivery side I understand from the outside, from ordering things myself and from what I saw of the dispatch bay in the warehouse, but I have not worked on it.",
          v_hint_remark:
            "A sensible outline of the function, with an honest line between what she has seen and what she is reasoning about. Her knowledge of the delivery side is general, which is why function knowledge is Medium.",
        },
        {
          question: "What is a dispatch tracker for, and what do you think makes one go wrong?",
          answer:
            "I would say it is the list of every order going out, with its status, so anyone on the team can see what is packed, what has left and what is delivered, and which ones are late. It is how the team answers a customer without calling around. I think it goes wrong when people update it late or not at all, for example if a driver delivers but the status is not changed until the evening, or when two people edit the same row. It could also go wrong if an order is split into two parcels and only one is tracked. I am guessing on some of this, because I have not used one at work. At the festival our sheet went wrong mostly when volunteers forgot to update it, so I started asking for updates at set times.",
          v_hint_remark:
            "Her reasoning about failure points is sensible and she draws on the festival sheet, but she does not know the usual delivery stages. She flagged her own guesswork, which is useful for the interviewer.",
        },
        {
          question: "Explain how a stock reconciliation works, step by step, as you did it.",
          answer:
            "First, the count. Two people count each bin, one counting and one writing, so mistakes get caught on the spot. Then I enter the count into my sheet and bring the system stock against it with a lookup. I work out the difference for every line. Anything within the tolerance my lead set I note and leave, because small differences often clear themselves. For everything else I look for timing first: was something received or dispatched during the count that the system has not caught up with? If it is not timing, I check goods received records, returns and dispatch notes. Then I write the Friday note with each difference and its cause, or say clearly that I have not found the cause. I do not change system stock. The lead approves any adjustment.",
          v_hint_remark:
            "A complete and correct account of the process, including the tolerance, the timing check and the approval step. Practices and process fit is High on this kind of evidence.",
        },
        {
          question: "Your count shows thirty units fewer than the system for one product. What do you do?",
          answer:
            "I would not assume it is lost. First I would recount that bin, ideally with someone else. If the count is right, I would check whether anything was dispatched during the count that the system has not picked up yet, because that is the most common reason. Then I would check if the product is held in another location, like an overflow area, because sometimes stock is moved and not updated. Then returns and damage records. If I still could not find it, I would report it to my lead with what I had checked, and say it is unexplained. I would not adjust the system myself. At Saltmarsh a difference like that once turned out to be a pallet put in the wrong aisle.",
          v_hint_remark:
            "She works from the most likely cause outward and does not jump to loss. The approval instinct is right for a trainee. This is a reliable process answer drawn from real work.",
        },
        {
          question: "How did you work with the warehouse staff during the counts?",
          answer:
            "I counted with them, I did not just stand with the sheet. The staff knew the warehouse much better than I did, so I asked a lot of questions. One of the pickers, who had been there for years, explained how returns came back from shops and where they were put, and that was what helped me understand the dishwashing liquid problem. I tried to fit the counts around their work, so we did my section early on Monday before the picking got busy. I also told them what I found, so it did not feel like I was checking up on them. When the returns process changed, I made sure they heard it from me first and why.",
          v_hint_remark:
            "She treats the people on the floor as colleagues and a source of knowledge, and plans around their work. Good evidence for internal stakeholders; customers and delivery partners remain untested.",
        },
        {
          question: "Tell us about a time someone you depended on let you down. What did you do?",
          answer:
            "At the festival the tent vendor was supposed to arrive at six in the morning on the first day and came after eleven. I had called him the night before to confirm, so I knew something was wrong when he did not pick up at six. I called the second supplier whose number I had kept, but they could only come in the afternoon. So I spoke to the faculty coordinator and we moved the morning events into the auditorium, and I updated the sheet and messaged the volunteers so everyone knew. When the vendor arrived I did not argue with him on the spot. I noted the delay, and afterwards the committee used it when we settled his payment.",
          v_hint_remark:
            "A calm, practical response with a backup already in place and people kept informed. She separated fixing the problem from settling the dispute, which shows good judgement under pressure.",
        },
        {
          question: "A customer is upset that their order is two days late. How would you handle the conversation?",
          answer:
            "I have not done this at work, so I can only say how I would try. First I would let them finish and not interrupt. Then I would say I am sorry it is late and that I will check what has happened. I would look at the record before promising anything, because the worst thing is to promise a date that is wrong. If I can see where the order is, I would tell them plainly. If I cannot, I would tell them I will find out and come back by a specific time, and then do it, even if I only have a partial answer. If it is beyond what I can decide, like a refund, I would ask my lead rather than make something up.",
          v_hint_remark:
            "The approach is sound: listen, check before promising, give a time and keep it, escalate what she cannot decide. It is a description rather than an example, so stakeholder handling with customers is still open.",
        },
        {
          question: "When several things need your attention at once, how do you decide what to do first?",
          answer:
            "I ask what happens if each one waits. At the festival, on the first morning, I had the tents late, a food stall asking for more power points and two volunteers who had not turned up. The tents affected every event, so that came first. The power could wait an hour because the stalls opened later. For the volunteers I asked someone else to cover. At Saltmarsh it was simpler because the week had a set rhythm, but if something came up close to the Friday cut-off, I would finish what the lead needed by four and leave the rest for Monday. I think in a dispatch team it would be whatever affects a customer today first.",
          v_hint_remark:
            "A clear way of deciding, based on consequence, with a real example. She has not yet prioritised in a daily operations setting, but her reasoning transfers.",
        },
      ],
      probes: [
        "Here is a dispatch sheet with two late changes. Walk me through updating it.",
        "Tell me about a time you had to chase someone for information. What happened?",
        "Show me how you would reply to an order query the record does not fully answer.",
        "What did the warehouse staff teach you that you would not have learned otherwise?",
      ],
    },
    C: {
      grade: "Medium",
      summary: p(
        "Business match is graded Medium. This parameter asks how well Anaya understands the kind of business Northwind is, how well her aims fit what the business is trying to achieve, and how well she would fit the way it works. At entry level, a candidate is not expected to know a company's strategy or its numbers. What the job can reasonably expect is a basic picture of what the business does and why the operations work matters to it, some effort to find out about the employer before the assessment, and a clear sense of whether the working arrangements suit her. On the last of these she is strong. On the first two her answers were sensible but general, and that is why the grade is Medium.",
        "Business context is graded Medium. Asked what she knew about Northwind, she said it is a business that takes orders and delivers them, that the role sits in the Bengaluru operations team and that the team tracks dispatch and handles order queries. All of that came from the job description. She had not looked further: she did not know who Northwind's customers are, what it sells or delivers, roughly how many orders a day the team handles, or how it compares with others in its market. When asked what she would want to find out in her first week, her answer was good. She said she would want to know what a normal day's volume looks like, which orders matter most to the business, what usually goes wrong and what a late order costs. But those are questions she could have begun to answer before the assessment. For a fresher this is a common gap and an easy one to close, and her questions show she knows what to look for, but on the evidence so far her picture of the business is generic.",
        "Business priorities are graded Medium. She reasoned well about why the operations work matters to a business like Northwind. She connected an accurate dispatch tracker to the team being able to answer customers without calling around, a one working day reply to the customer's trust and the cost of repeat calls, and stock reconciliation to money, since a difference in the count is a difference in value. Her cost accounting background helped here, and she put it simply. What she could not do was say what Northwind in particular is trying to achieve this year, whether that is faster delivery, fewer complaints, lower cost per order or growth into new areas, because she had not looked. Her own aims fit a trainee role well: she wants to learn operations properly, become good at the core routines and in time move towards planning or inventory analysis, ideally using SQL. Those aims fit the role and the training plan. Whether they fit the direction of the business depends on what that direction is, which the next round can explain to her and test her response to.",
        "Working environment is graded High. The role is work from office in Bengaluru, and she is comfortable with both. Her internship was on site every day, with early starts on count days, and she said she prefers working beside people to working alone at home because she learns faster by watching and asking. She is willing to relocate from Pune and is available immediately. She has not yet looked at housing in Bengaluru, and she said she would start once she had an offer; this is an ordinary open item for a fresher, not a concern, but it does bear on the joining date and is noted under Join and Stay. She also responded well to the idea of a structured six-month training plan with a set routine. Asked how she would feel about work where much of the day repeats, she said she likes routine work when she can see it being used and when she is allowed to suggest small improvements, and she gave the one-page reconciliation guide as an example of that. That is a good fit for an operations desk, where the same routines run every day and the value is in doing them right.",
        "The reason Business match is Medium overall is that two of its three parts are general. This is not a sign that she would not fit Northwind. It is a sign that she has not yet done the homework a candidate can do on the employer, and that her understanding of why the work matters is built on reasoning rather than on anything particular to this company. For an entry level role the weight on this parameter is lower than on job-based requirements, so this gap matters less to the overall phrase than the same gap would in a senior role.",
        "For the next round, the most useful step is to tell her briefly what Northwind does, who its customers are and what the operations team is being asked to improve, then ask her how she would see her role in that. Her response will show more than her prior knowledge would: whether she picks up the business quickly, whether she connects the daily work to the business's aims, and whether her interest in the role holds once she knows the detail. It is also worth asking whether she has looked into Northwind since the assessment. A fresher who has done that between rounds is showing exactly the habit the job needs.",
        "Overall, Business match shows a candidate whose working arrangements suit the role well and whose reasoning about why operations matters is sound, but whose knowledge of this particular business is still thin. That is common at this stage and should close quickly, and the next round can check how quickly.",
      ),
      subs: {
        business_context: {
          grade: "Medium",
          text: p(
            "Business context asks how well Anaya understands the kind of business Northwind is. The assessment asked what she knew about the company, how its orders reach customers, and what she would want to learn in her first week.",
            "What she knew came from the job description. She described Northwind as a business that takes orders and delivers them, with an operations team in Bengaluru that tracks dispatch, handles order queries and reconciles stock. She did not know what Northwind sells or delivers, who its customers are, roughly how many orders the team handles in a day, or who it competes with. When asked, she said she had read the job description carefully but had not looked further, and that she should have. She did not try to cover the gap with guesses about the company, which is to her credit.",
            "Her questions for the first week were good and show she knows what matters: what a normal day's volume looks like, which orders or customers matter most, what usually goes wrong, and what a late order costs the business. Those are the questions an operations person should ask. The grade is Medium because the picture is generic so far, not because it is wrong. For a fresher this gap closes quickly once someone explains the business, and the next round can test how fast she takes it in by giving her a short outline of Northwind and asking her to connect it to the role.",
          ),
        },
        business_priorities: {
          grade: "Medium",
          text: p(
            "Business priorities asks whether Anaya's aims fit what Northwind is trying to achieve, and whether she understands what the operations work does for the business. The assessment asked why the role's outcomes matter, what she wants from her first years of work and how she thinks operations affects the business.",
            "Her reasoning about why the work matters was sound. She linked an accurate dispatch tracker to the team being able to answer a customer quickly without calling around, a one working day reply to the customer's trust and to fewer repeat calls, and stock reconciliation to money, since a difference in the count is also a difference in value. Her cost accounting background helped her put that simply. Her own aims fit a graduate trainee role well. She wants to learn operations properly, become reliable on the core routines, and in time move towards planning or inventory analysis, ideally using SQL. Those aims fit the training plan and the work.",
            "What she could not do was say what Northwind in particular is trying to achieve, whether that is faster delivery, fewer complaints, lower cost per order or growth, because she had not looked into it. So the fit between her aims and the business's direction is likely but not shown. The next round can tell her what the operations team is being asked to improve and ask how she would contribute to it as a trainee. Her answer will settle this better than any prior knowledge would.",
          ),
        },
        working_environment: {
          grade: "High",
          text: p(
            "Working environment asks whether Anaya would fit the way Northwind works. The role is work from office in Bengaluru, on an operations desk with daily routines, a team lead and a structured six-month training plan.",
            "She fits these arrangements well. Her internship at Saltmarsh was on site every day, with early starts on count days, and she said she prefers working beside people because she learns faster by watching and asking than she would alone at home. She is willing to relocate from Pune to Bengaluru and is available immediately. She responded well to the idea of a set training plan, and said she would want to know what it covers and what she must show at the end, so she could keep track of it herself. Asked how she would feel about work where much of the day repeats, she said she likes routine work when she can see it being used and is allowed to suggest small improvements, and she gave the one-page reconciliation guide she wrote as an example.",
            "Two things remain open, and neither is a concern on its own. She has not yet looked at housing in Bengaluru and said she would begin once she had an offer, which bears on the exact joining date. She has also not yet worked at the pace of a live operations desk, which belongs to the functional questions more than to the environment. On the arrangements themselves, the evidence points to a good fit, which is why this is High.",
          ),
        },
      },
      qa: [
        {
          question: "What do you know about Northwind and the work of its operations team?",
          answer:
            "Honestly, mostly what was in the job description. Northwind takes orders and delivers them, and the operations team in Bengaluru keeps the dispatch tracker, answers routine order queries, reconciles stock every week and sends a weekly summary to the team lead. I read the description carefully, but I did not look further into what Northwind sells or who its customers are, and I should have. If I am invited to the next round, I will. I would not want to guess about the company and get it wrong. What I can say is that the work described is close to what I did at Saltmarsh on the stock side, which is part of why I applied.",
          v_hint_remark:
            "An honest answer that does not cover the gap with guesses. Her knowledge of Northwind is limited to the job description, which is why business context is Medium.",
        },
        {
          question: "Why do you think a business like Northwind cares about replying to order queries within one working day?",
          answer:
            "Because a customer who is waiting and does not hear back will call again, or complain, or not order next time. So a slow reply costs twice: once in trust and once in the time it takes to handle the second and third call. A quick reply, even if it is only to say we are checking and will come back by a certain time, keeps the customer calm. I also think it matters inside the team, because if queries pile up, nobody knows which ones are urgent. A one day target means the list is cleared every day and nothing gets old. I have not worked with customers, so this is my reasoning, but at the festival unanswered questions from vendors always turned into bigger problems by the afternoon.",
          v_hint_remark:
            "Sound reasoning about why the target matters, linking it to trust and to the team's workload. It is general rather than particular to Northwind's priorities.",
        },
        {
          question: "How does accurate stock reconciliation help the business, in your view?",
          answer:
            "Stock is money sitting on shelves. If the count and the system disagree, the business does not really know what it has, so it might promise an order it cannot fill, or order more of something it already has. At Saltmarsh, the returns error meant the system showed more dishwashing liquid than we had, so shops were sometimes told it was available when it was not. Fixing it meant fewer orders short-shipped to shops. In cost accounting terms, every unexplained difference is either a loss to write off or a record to correct, and the business needs to know which. So the reconciliation is not just tidying a sheet. It affects what customers are told.",
          v_hint_remark:
            "She connects the routine to its effect on customers and money with a real example. This is the clearest evidence of business understanding in the assessment.",
        },
        {
          question: "The role is work from office in Bengaluru. How do you feel about that?",
          answer:
            "I am happy with it. I prefer working in an office, because I learn faster by watching and asking than I would on my own at home. At Saltmarsh I was in the warehouse every day, and count days started at seven, which was fine. I am willing to move from Pune to Bengaluru. I have not lived in Bengaluru before, and I have not started looking for a place yet, because I wanted to wait until I had an offer. Once I do, I think I can arrange it within two or three weeks. I would ask colleagues or the company if there is any guidance on areas near the office.",
          v_hint_remark:
            "A clear yes to the work mode and the move, with an honest open item on housing. Working environment is a good fit; the housing timing is carried into Join and Stay.",
        },
        {
          question: "How do you like to learn something new at work?",
          answer:
            "By doing it with someone first and then on my own with them checking. At Saltmarsh the inventory lead did the count with me for the first two weeks, then watched me do it, then let me do it alone and checked my Friday note. That worked well. I also write things down as I learn them, because I forget steps otherwise, and by the end I had a one-page guide that I left for the next intern. For SQL I am learning from an online course, which is slower because there is nobody to ask, so I use the course forum when I am stuck. I think a structured training plan would suit me, because I like knowing what I am expected to learn and by when.",
          v_hint_remark:
            "A clear, practical way of learning that suits a structured training plan. The written guide shows she turns learning into something others can use.",
        },
        {
          question: "Much of an operations desk's work repeats every day. How would you feel about that?",
          answer:
            "I do not mind routine work if I can see it is being used. The weekly count at Saltmarsh was the same every week, but it mattered because the lead used my note to decide what to correct. What I would find hard is routine work where nobody looks at the result. I also like being allowed to suggest small improvements. At Saltmarsh I suggested adding a column for the cause of each difference, so that over a few weeks we could see which causes came back most, and the lead agreed. I would want to learn the routines exactly as they are first, and only suggest changes once I understand why things are done the way they are.",
          v_hint_remark:
            "A good fit for daily operations work: comfortable with routine, keen to improve it, and willing to learn the current way first. Her example of a small, accepted improvement supports this.",
        },
        {
          question: "What would you want to understand about Northwind in your first week?",
          answer:
            "I would want to know what a normal day looks like in numbers, how many orders go out and how many queries come in, so I know what busy means. Then which orders or customers matter most, because not every late order is equally serious. I would want to know what usually goes wrong, from the team's experience, and what a late or wrong order costs the business, in money or in complaints. And I would want to see last month's weekly summaries, so I can understand what the team lead looks at. I think if I know those things, I would understand why each part of my work matters.",
          v_hint_remark:
            "The right questions for an operations trainee to ask, showing she knows what matters even without knowing Northwind yet. This supports a quick close of the business context gap.",
        },
        {
          question: "Where would you like your work to take you over the next few years?",
          answer:
            "First I want to become really good at the core operations work, so that the team can rely on me without checking everything. After that I would like to move towards planning or inventory analysis, where I would use data to decide things rather than only record them. That is why I am learning SQL. I do not have a fixed plan beyond that. I have thought about doing an MBA at some point, but not before I have a few years of real work, because I think it is worth more once you know what you want from it. For now I want a role where I learn properly, and this one seems built for that.",
          v_hint_remark:
            "Her aims fit a trainee role and a path within operations. The interest in planning and the possible later MBA bear on the stay horizon and are carried into Join and Stay.",
        },
      ],
      probes: [
        "What have you found out about Northwind since the assessment?",
        "Northwind wants fewer late orders this year. How would your daily work help?",
        "Tell me about a time you learned how a new place worked. What did you do first?",
      ],
    },
    D: {
      grade: "High",
      summary: p(
        "Performance outcomes are graded High. This parameter looks at the five things the Graduate Trainee, Operations role will be judged on, and asks whether Anaya has delivered a similar result before, with a real example. For a fresher, the honest test is not whether she has done this exact job, because she has not had a full-time job, but whether she has delivered results of the same kind in the work she has done: her three-month internship at Saltmarsh Distribution (example) and, with less weight, the logistics she ran for her college festival. On that test she does well. Three of the five outcomes are Reached, with concrete examples behind each, and two are Not clear, because the evidence exists but is not enough to say. None is Not reached. That is why the grade is High.",
        "The first outcome is keeping the daily dispatch tracker accurate and up to date, and it is Reached. She has not kept a dispatch tracker, but she has twice kept a shared record accurate while other people relied on it. At Saltmarsh she kept her reconciliation sheet right every week for three months, with the row-count and double-total checks she described, and the inventory lead acted on it each Friday. At the festival she kept the shared Google Sheet of deliveries, setups and returns right across two days while plans changed, introduced a fixed list of statuses so that volunteers' updates were consistent, and asked for updates at set times when people forgot. The result she delivered, a record others could rely on without checking, is the same result this outcome asks for. The difference is pace: a dispatch tracker changes through every working day, and she has not yet done that. The outcome is Reached on the kind of result; the pace is a focus for the next round.",
        "The second outcome is resolving routine order queries within one working day, and it is Not clear. She has not handled customer or order queries, and she said so. The nearest evidence is from the festival, where she answered vendors' and volunteers' questions through the two days and saw how unanswered questions grew into bigger problems, and from Saltmarsh, where she answered the inventory lead's follow-up questions on her Friday note, usually the same day. Her description of how she would handle a waiting customer was sound. But there is no real example of resolving an order query from start to reply, so there is some evidence and not enough to say. This is the outcome with the least behind it, and it is the first thing the next round should test.",
        "The third outcome is reconciling weekly stock counts with the system, and it is Reached clearly. This is the work she did at Saltmarsh for three months. She counted about four hundred product lines each week, set them against the system, investigated the differences and reported them before the Friday cut-off. Her best example, the dishwashing liquid differences that were always a multiple of twelve, led her to a returns booking error that the business corrected and that changed how returns were entered. She attached a copy of her reconciliation sheet with dummy values; it was consistent with her account. This is as close to the outcome as a fresher can come.",
        "The fourth outcome is preparing the weekly operations summary for the team lead, and it is Reached. Each Friday at Saltmarsh she sent the inventory lead a short note with the week's differences and their causes, or a clear statement that a cause had not been found. After early feedback she changed the note to put the totals first, because the lead read it on her phone, and she kept that format for the rest of the internship. A weekly operations summary at Northwind will cover more than stock, and her writing is still only partly shown under the must-have skills, but the result, a regular summary that a lead relied on and acted on, is a real example of the same kind.",
        "The fifth outcome is completing the six-month operations training plan, and it is Not clear. There is some good evidence. At Saltmarsh she moved from supervised to independent on the weekly count within four weeks and left a written guide for the next intern. She is working through an online SQL course in her own time and has finished the sections on the basics. She said she would want to know what the Northwind plan covers and what she must show at the end, so she could track it herself. But she has not yet completed a formal training plan of this length, and the SQL course is still in progress. The evidence points the right way, without being enough to say.",
        "The probes for this parameter follow the two outcomes that are Not clear and the pace question behind the first. A short role-play with a waiting customer, a live tracker exercise and a question about how she kept going on her SQL course when nobody was checking would give the hiring manager most of what is missing. Overall, for a fresher, three outcomes Reached with real examples and none Not reached is a strong showing, and it is the main reason the overall phrase is Matching rather than Partly Matching.",
      ),
      outcomes: [
        {
          text: "Keep the daily dispatch tracker accurate and up to date",
          status: "Reached",
          description:
            "She has not kept a dispatch tracker, but she has twice kept a shared record accurate while others relied on it. At Saltmarsh Distribution (example) her weekly reconciliation sheet was right for three months, with a row count before and after every lookup and a second check of the totals, and the inventory lead acted on it every Friday. At her college festival she ran the shared Google Sheet of deliveries, setups and returns for two days while plans changed, used a fixed list of statuses so that volunteers' updates were consistent, and asked for updates at set times when people forgot. The result, a record others could use without checking, is the result this outcome asks for. What she has not yet shown is doing it at a daily pace with changes arriving through the day, so the next round should give her a live tracker exercise.",
        },
        {
          text: "Resolve routine order queries within one working day",
          status: "Not clear",
          description:
            "She has not handled customer or order queries in any role, and she said so without being asked. The nearest evidence is indirect. At the festival she answered questions from vendors and volunteers through both days and described how unanswered questions turned into larger problems by the afternoon. At Saltmarsh she answered the inventory lead's follow-up questions on her Friday note, usually the same day. Her description of how she would handle a waiting customer was sound: let them finish, check the record before promising anything, give a time for the next update and keep to it, and ask the lead about anything beyond her authority, such as a refund. There is some evidence of the right instincts, but no real example of a query resolved from start to reply, so the outcome cannot be called. A role-play in the next round would settle it.",
        },
        {
          text: "Reconcile weekly stock counts with the system",
          status: "Reached",
          description:
            "This is the work she did at Saltmarsh Distribution (example) from May to July 2025. Each week she counted about four hundred product lines with a member of the warehouse staff, brought the system stock against the count with a lookup, set aside differences within the tolerance her lead had set, checked timing before anything else, then traced the rest through goods received records, returns and dispatch notes before the Friday cut-off. Her clearest result was the dishwashing liquid differences that were always a multiple of twelve, which she traced to returns being booked in single bottles against a code held in cases of twelve; the inventory lead had the entries corrected and changed how returns were booked. She never changed system stock without approval. She attached her reconciliation sheet with dummy values. Proof reviewed: it was consistent with the candidate's account.",
        },
        {
          text: "Prepare the weekly operations summary for the team lead",
          status: "Reached",
          description:
            "Every Friday at Saltmarsh she sent the inventory lead a short note before four o'clock listing the week's stock differences, the cause of each, and a clear statement where a cause had not yet been found. Early in the internship the lead asked her to put the totals first because she read the note on her phone between other work, and Anaya changed the format and kept it for the rest of the internship. She also suggested adding a column for the cause of each difference so that, over several weeks, the lead could see which causes came back most, and the lead agreed. This is a real example of a regular summary that a lead relied on and acted on. A Northwind summary will cover dispatch and queries as well as stock, and her writing is only partly shown, so the format and length are worth checking in the next round.",
        },
        {
          text: "Complete the six-month operations training plan",
          status: "Not clear",
          description:
            "She has not yet completed a formal training plan of this length, so there is no direct example. The indirect evidence points the right way. At Saltmarsh she moved from being supervised on the weekly count to running it alone within four weeks, and before she left she wrote a one-page guide so that the next intern could follow the routine. She is working through a free online SQL course in her own evenings and has finished the sections on selecting, filtering, grouping and simple joins, using the course forum when she is stuck. She said she would want to know what the Northwind plan covers and what she must show at the end, so she could track her own progress rather than wait to be told. That is good evidence of how she learns, but not enough to say she will complete a six-month plan, so the outcome is Not clear.",
        },
      ],
      qa: [
        {
          question: "Tell us about a record or tracker you kept that other people relied on.",
          answer:
            "Two, really. At Saltmarsh my reconciliation sheet was what the inventory lead used every Friday to decide what to correct, so it had to be right. I counted rows before and after every lookup and checked the totals two ways before I sent anything. At the festival I kept the shared sheet for deliveries, setups and returns, and the whole committee used it on both days. The problem there was that people updated it in different ways, so I put a dropdown on the status column with five options. When volunteers forgot to update it, I started asking everyone for an update at ten, one and four. By the second day it was right most of the time without me chasing.",
          v_hint_remark:
            "Two real examples of a shared record kept accurate, with the checks and fixes she used. Neither was at a daily dispatch pace, which is the open part of the first outcome.",
        },
        {
          question: "Tell us about a question or request you resolved for someone, from start to finish.",
          answer:
            "The closest I have is from the festival. A food stall owner came to me on the first morning saying his stall had been given a spot with no power. I checked the sheet and saw that two stalls had been swapped by mistake when the layout changed because of the tents. I told him I would sort it within half an hour, spoke to the other stall, who did not need power, and moved them. I updated the sheet and told the volunteers. It took about twenty minutes. I know that is not the same as a customer order query, because I could see the whole problem in front of me, and with an order you have to find out what happened somewhere else.",
          v_hint_remark:
            "A real example of resolving a request quickly, with the record checked first and people informed. She correctly notes it is not an order query, so the second outcome remains Not clear.",
        },
        {
          question: "Describe one week's stock reconciliation from start to finish, as you actually did it.",
          answer:
            "Take a week in June. On Monday I counted my section with one of the warehouse team, about four hundred lines. On Tuesday morning I finished the overflow area. On Wednesday I entered the count and brought the system stock against it. There were about thirty differences, most of them within tolerance. That left nine to look at. Four were timing, goods dispatched during the count. Two were a pallet in the wrong aisle. One was the dishwashing liquid again. Two I could not explain by Thursday evening. On Friday I sent the note with the nine, the causes for seven and a line saying the last two were still open and what I would check next. The lead approved the corrections on Monday.",
          v_hint_remark:
            "A full, specific account of one week's reconciliation, consistent with everything else she said. The third outcome is Reached clearly.",
        },
        {
          question: "Tell us about the weekly summary you prepared. How did it change over time?",
          answer:
            "At first I wrote it like a report, with an explanation of each difference in a paragraph and the totals at the end. After the second week my lead told me she read it on her phone between other things and wanted the totals and anything she had to act on at the top. So I changed it: first line, how many differences and how many need her approval, then a short list, then the detail underneath for anyone who wanted it. Later I suggested adding the cause as a separate column in the sheet, so after a few weeks we could see which causes kept coming back. She liked that and used it in her own monthly note.",
          v_hint_remark:
            "A real example of a regular summary, improved after feedback and extended with a small useful idea. The fourth outcome is Reached; her writing for a broader operations summary is still worth checking.",
        },
        {
          question: "Tell us about a course or training you completed. How did you keep going?",
          answer:
            "The SQL course is the one I am doing now, so I have not finished it yet. I do about an hour most evenings and more at weekends. I keep a list of the sections and tick them off, and I do the practice questions before I move on, even when they are boring, because I found I did not really understand the earlier ones when I skipped them. When I am stuck I post on the course forum. The one I have completed is the internship itself, in a way. My lead had a list of things she wanted me to be able to do by the end, and I checked it with her at the end of each month.",
          v_hint_remark:
            "A steady, self-managed approach, with a sensible habit of checking progress against a list. There is no completed formal plan of this length, so the fifth outcome is Not clear.",
        },
        {
          question: "Tell us about a time you could not finish something by the deadline. What did you do?",
          answer:
            "In my second week at Saltmarsh I could not finish investigating all the differences by Friday, because I was still slow at checking the dispatch notes. I did not want to send a note that looked complete when it was not. So I sent it on time with the ones I had finished and a separate line saying three were still open, what I had checked so far and that I would finish them on Monday morning. My lead said that was the right thing to do, and that the worst note is one that hides what is missing. I finished them by Monday lunch. After that I started the investigation on Wednesday afternoon instead of Thursday.",
          v_hint_remark:
            "She met the deadline with what she had, was clear about what was missing and changed her routine afterwards. That is the right behaviour for a trainee and relevant to every outcome on a deadline.",
        },
        {
          question: "How do you know your reconciliation work made a difference?",
          answer:
            "The clearest one is the returns problem. Before I found it, the dishwashing liquid showed a difference almost every week. After the returns entry was changed, it did not show up again in the last five weeks I was there. Also, the cause column I suggested meant the lead could see that most differences came from timing and wrong locations, not from loss, and she used that in her monthly report. Beyond that I cannot say much, because I was only there three months and I did not see the full effect. I would not want to claim more than I saw.",
          v_hint_remark:
            "She points to a real, observed effect and does not overclaim beyond it. This supports the third and fourth outcomes as Reached.",
        },
        {
          question: "If the dispatch tracker says an order is delivered but the customer says it has not arrived, what would you do?",
          answer:
            "I would not tell the customer they are wrong, and I would not promise anything yet. First I would check what the record actually shows: who marked it delivered, when, and whether there is any proof, like a signature or a photo. Then I would check with the delivery partner or whoever made the update. Sometimes it is delivered to a neighbour or the wrong gate, and sometimes the status is updated by mistake. I would tell the customer what I am checking and when I will come back to them, the same day if possible. If it turns out it was not delivered, I would ask my lead what we normally do, a redelivery or something else.",
          v_hint_remark:
            "A careful, sensible approach that checks the record first and keeps the customer informed. It is reasoning rather than experience, which is why the second outcome stays Not clear.",
        },
      ],
      probes: [
        "Tell me about a day when your record changed many times. How did you keep it right?",
        "Walk me through a query you answered for someone who was waiting.",
        "Tell me about a learning goal you set yourself and how you tracked it.",
        "Show me how you would write this week's operations summary for a busy lead.",
      ],
    },
  },

  join: {
    grade: "High",
    paragraph: p(
      "Likely to join: High. The main facts line up, with one point still open. Anaya is a fresher with no current employer, so there is no notice period to serve and no buyout to discuss. She said she is available immediately. The role's joining window is thirty days, and the only thing between an offer and her first day is the move from Pune to Bengaluru. She has not yet looked for housing, because she wanted to wait until she had an offer, and she estimated that she could arrange it within two to three weeks of one. That would put a realistic first day inside the joining window, with some room to spare. It is still worth agreeing a date with her at the offer stage, so that the move does not drift.",
      "Her expected pay is 4.2 LPA, which is within the role's range of 3.6 to 4.8 LPA. She arrived at the figure by looking at what graduate trainee and operations roles in Bengaluru were offering and allowing for the higher cost of living compared with Pune, and she explained that reasoning plainly. She did not anchor at the top of the range, and she said the training plan and the kind of work mattered more to her than a small difference in pay. As she has no current employment, there is no current pay to compare with; her only earnings so far were an internship stipend.",
      "The open point is her other process. She told us she has one other interview in progress, for a back-office finance role at a firm in Pune, and that she has had a second round there and expects to hear within about two weeks. This is shown as a fact, not as a verdict. She was open about it without being pushed, and she said that if both came through she would prefer Northwind, because the work is operations rather than accounts processing and because the training plan gives her a structured start. She was also honest that a large pay difference would make her think, while a small one would not. The Pune role would not need her to move, and that is a real pull to set against her stated preference. The timing matters: if Northwind's decision after the final round takes longer than two weeks, she may already have an answer from the other firm. The hiring manager may want to keep the gap between the final round and the offer short.",
      "There is no counter-offer to weigh, because she has no employer who would try to keep her. The nearest equivalent is the other firm improving its offer once it hears she has another, and she said she would compare the work first and the pay second. Her reason for looking now is simple and consistent: she finished her B.Com in 2026 and is looking for her first full-time role. She has been applying since her results, mainly to operations roles, and she has spent the time since on her SQL course. That time between graduating and starting work is ordinary and is not held against her.",
      "Her interest in the role is specific, not general. She applied because the work described is close to the stock reconciliation she did at Saltmarsh Distribution (example), because she wants to learn the dispatch and customer side of operations that she has not yet seen, and because the role comes with a six-month training plan. She described what she expects of the first three months in realistic terms: shadowing before answering customers, taking on the routine work with someone checking, and keeping track of the training plan herself. She asked sensible questions about the team and the plan. That kind of interest usually holds through an offer, and it is the strongest single reason the grade is High.",
      "Her readiness on the practical side is good. She has no notice to serve, she is willing to relocate, she is comfortable with working from the office every day, and her expected pay is inside the range. She has the documents a first employer normally asks for, PAN and Aadhaar, and as a fresher she does not yet have a PF account number, which is normal and will be created on joining. Her background check correctly shows No previous employer, and her internship certificate will confirm the internship. None of these points stands in the way of her joining.",
      "Taken together, the facts point clearly towards joining if an offer is made: no notice, pay within range, a real interest in this particular role, willingness to move and a clear timeline for doing so. The one open point is the other process in Pune, and its timing relative to Northwind's decision. That is why the grade is High rather than Very High. Keeping the time from the final round to the offer short, confirming a joining date at the offer, and asking her directly where the other process stands at the next round would close most of what remains open.",
    ),
  },

  stay: {
    grade: "Medium",
    paragraph: p(
      "Likely to stay for two years: Medium. The facts are mixed. Some of what Anaya wants from her first job is clearly offered by this role, and some is only partly offered, and the place she says she wants to be in three years sits a little beyond what the role describes. Nothing she said points to an early exit, and several things point to a solid first year. The question for the stay horizon is the second year, when the training plan is over and the work has become routine.",
      "Her three most important drivers, in her own words, are learning, growth and scope. On learning she said she wants a first job where she will be taught properly rather than left to pick things up, and where she can see herself getting better month by month. On growth she said she wants to know that doing the core work well will lead somewhere, not that she will be doing the same tasks in three years. On scope she said she would like, over time, to use data to decide things rather than only record them, which is why she is learning SQL and why she mentioned planning and inventory analysis as where she wants to go.",
      "Set against what the role offers, learning Fits. The six-month operations training plan is exactly the structured start she described, and she said so herself. Growth Partly fits. The job describes a graduate trainee role and its first year clearly, but it does not set out what follows the training plan or how a trainee moves on, so she would be relying on what the hiring manager can tell her about the path. Scope Partly fits. The weekly operations summary and the stock reconciliation use data, and there is room for someone with SQL to make that work faster, but the role is mainly about running the daily operation well, not about planning. If the work stays at that level for two full years with no visible step, her own words suggest the second year is where her interest would start to drift.",
      "Asked what would make her leave a job within the first year, she gave two things: work that is only data entry with nothing to learn, and a training plan that is promised and does not happen. Neither is what the role describes, so on the first year the facts line up well. Asked what would keep her in a job for many years, she said a manager who teaches, work that is used, and a visible next step every year or two. Asked where she wants to be in three years, she said doing planning or inventory analysis, ideally in the same company if that path exists. She mentioned that she has thought about an MBA at some point, but not before she has a few years of real work. That is shown here as she said it. It is a plan for later, not a sign that she intends to leave early, and the timing she gave would fall at or after the two-year horizon rather than inside it.",
      "There is no tenure pattern to read. She is a fresher, and her only work so far was a three-month internship at Saltmarsh Distribution (example) from May to July 2025, which she completed in full; this is from the candidate and will be confirmed against the internship certificate. Her background check shows No previous employer. Tenure alone never decides a stay grade, and a fresher's lack of history is neither a strength nor a weakness here. What can be said is that she completed what she started at Saltmarsh, stayed with the festival committee through her final year, and is working steadily through her SQL course, all of which show some steadiness, though none of it is evidence of staying in a job.",
      "Location is not among her top three drivers. She is moving from Pune to Bengaluru for this role, and she said she wants to try living and working in Bengaluru and has no plan to move back within a set time. The move itself is a real change for a first job, and how she settles in the first months is unknown, but she did not raise it as a concern.",
      "Taken together, the first year looks solid: the training plan answers her main driver, the work is close to what she has done and wants to learn, and the things she says would make her leave early are not what the role describes. The second year depends on whether the role can show her a step towards planning or analysis, or at least a widening of what she owns, by the time the training plan ends. That is why the grade is Medium. If the hiring manager can describe a realistic path after the training plan, for example taking over the weekly summary, or a move towards the planning team after a year of good work, the stay picture would be stronger. The next round is the place to ask what she would need to see in her first year to want to stay for a second.",
    ),
  },

  next_round_questions: [
    "Where does your other interview stand, and when do you expect to decide?",
    "Once you have an offer, by what date could you realistically be settled in Bengaluru?",
    "What would you need to see in your first year to want to stay for a second?",
    "If this role stayed mostly operations for two years, how would that sit with you?",
    "What would a good manager do in your first six months?",
  ],
};
