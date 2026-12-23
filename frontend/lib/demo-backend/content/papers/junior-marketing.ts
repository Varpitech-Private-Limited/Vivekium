// Junior marketing: knowing the reader, campaigns that can be measured and
// claims that are true. Fifteen conceptual and fifteen case questions.
import { buildPaper, caseStudy, concept } from "./types";

const CAMPAIGNS = "Campaign planning";
const NUMBERS = "Marketing analytics";
const CONTENT = "Content writing";
const WRITING = "Clear writing";
const OWNERSHIP = "Ownership";

export const JUNIOR_MARKETING = buildPaper("junior-marketing", "Marketing, Junior", [
  "A marketer spends the company's money to reach people, so texts, audiences and the sums behind a campaign must be right.",
  "Each channel and each reader asks for something different, and the skill is to know who is meant before writing a line.",
  "An advertisement speaks for the whole company in public, where one false claim is remembered longer than many good ones.",
  "Sales and leadership decide on the results of campaigns, which makes honest figures worth more than impressive ones.",
], [
  // ── Conceptual ───────────────────────────────────────────────────────────
  concept(
    { skill: CAMPAIGNS, topic: 1, prompt: "You are asked to \"do something on social media\" for a new product. What do you find out first?", when: "asked for a campaign without a goal or an audience", ask: "What do you ask before you begin work on a campaign?", explanation: "Whom you want to reach and what they should do afterwards decide the channel, the text and the measure of success." },
    [
      ["Whom the product is for", "asked whom the product is meant for", "The text can speak to a person and not to everybody at once."],
      ["What people should do after seeing it", "asked what readers should do afterwards", "It can later be said whether the campaign has worked."],
    ],
    [
      ["Which network has the nicest logo", "compared the logos of the networks", "A logo does not tell where the buyers spend their evenings."],
      ["How many posts the competitor published last year", "counted the posts of a competitor", "Copying a number would not bring a single reader closer."],
    ]
  ),
  concept(
    { skill: NUMBERS, topic: 0, prompt: "An advertisement was shown 40,000 times and clicked 800 times. What is the click rate?", when: "asked for the click rate of an advertisement", ask: "Which figures do you look at first when a campaign has started?", explanation: "800 divided by 40,000 is 0.02, which is 2 percent." },
    [["2 percent", "divided the clicks by the views", "Two advertisements can be compared even if one was shown more often."]],
    [
      ["20 percent", "moved the decimal point by one place", "A weak advertisement would be praised as a rare success."],
      ["50 percent", "divided the views by the clicks", "The figure would be read as if every second person had clicked."],
      ["0.5 percent", "mixed up the two figures and lost a part of the result", "A decent advertisement would be stopped too early."],
    ]
  ),
  concept(
    { skill: NUMBERS, topic: 0, prompt: "A campaign cost 60,000 rupees and brought 150 new customers. What did one new customer cost?", when: "asked what one new customer has cost", ask: "How do you work out whether a campaign was worth its money?", explanation: "60,000 rupees shared among 150 new customers makes 400 rupees for each." },
    [["400 rupees", "divided the cost by the number of new customers", "It can be compared with what a customer brings in."]],
    [
      ["4,000 rupees", "lost a digit in the division", "A good campaign would look far too expensive."],
      ["250 rupees", "guessed a figure that does not follow from the numbers", "The next budget would be too small for its goal."],
      ["90 rupees", "mixed up cost and customers in the sum", "The campaign would be repeated on the strength of a wrong figure."],
    ]
  ),
  concept(
    {
      skill: NUMBERS, topic: 3, prompt: "The budget allows only one of these channels next month. The goal is new customers. Which one do you choose?",
      code: { language: "plaintext", text: `Channel      Cost      Views      Clicks   New customers
Search      50,000     20,000     1,000             100
Video       50,000    400,000     2,000              20
Newsletter  10,000      5,000       500              40` },
      when: "asked to choose one channel by its results",
      ask: "How do you compare channels that do very different things?",
      explanation: "A new customer costs 500 rupees through search, 2,500 through video and 250 through the newsletter. The newsletter brings the most customers for its money.",
    },
    [["The newsletter, because each new customer costs least there", "chose the channel with the lowest cost for each new customer", "The budget goes where it brings the most customers for the money."]],
    [
      ["Video, because it has the most views", "chose the channel with the most views", "Many people would watch, and very few would buy."],
      ["Video, because it has the most clicks", "chose the channel with the most clicks", "Clicks that lead nowhere cost as much as those that do."],
      ["Search, because it is the channel that brought the highest number of customers in all", "chose the largest number and left out what it cost", "The same money would have brought more people elsewhere."],
    ]
  ),
  concept(
    { skill: CONTENT, topic: 0, prompt: "Which headline works best for a page that sells lunch boxes to parents of schoolchildren?", when: "asked for a headline aimed at parents of schoolchildren", ask: "Show us a headline you wrote and tell us whom it was for.", explanation: "It names what the parents get out of it, in their own words. The others speak of the company or of nothing in particular." },
    [["\"Lunch that is still warm at one o'clock\"", "named what the family gains from the product", "A parent knows within a second why to read on."]],
    [
      ["\"Innovative solutions for modern food transport needs\"", "used large words that fit any product", "Nobody would recognise a child's lunch in such a line."],
      ["\"Welcome to our website\"", "welcomed the visitor and said nothing more", "The most read line of the page would be wasted."],
      ["\"We have been making high quality boxes in our own factory since the year 1987\"", "spoke about the company's history", "Parents look for a good lunch and not for a birthday."],
    ]
  ),
  concept(
    { skill: NUMBERS, topic: 1, prompt: "You want to know which of two email subject lines works better. How do you test it?", when: "asked how to compare two subject lines", ask: "Tell us about a test you ran. What did you keep the same?", explanation: "Two random groups at the same hour differ only in the subject line, so the difference can only come from there." },
    [["Send each to a random half of a group, at the same time", "tested both on random halves at the same time", "The better line is known and not only suspected."]],
    [
      ["Send the first one in the morning and the second one in the evening", "sent the two versions at different hours", "Nobody could say whether the hour or the words had made the difference."],
      ["Send the first to old customers and the second to new ones", "sent the two versions to different kinds of customers", "Old friends open almost anything, whatever the subject says."],
      ["Ask your colleagues which of the two they like better", "asked colleagues for their taste", "People who wrote the text are the worst judges of it."],
    ]
  ),
  concept(
    { skill: "Data privacy", topic: 2, prompt: "People gave you their email address to get an invoice. May you send them your newsletter?", when: "asked whether addresses given for invoices may be used for a newsletter", ask: "How do you make sure that people want to hear from you?", explanation: "They agreed to an invoice and to nothing else. Asking them first is the law, and it also gives a list of people who want to read." },
    [["Only if they agree to it first", "asked for permission before using the addresses", "The list is shorter, and everybody on it wants to be there."]],
    [
      ["Yes, they are customers already", "took a purchase for a permission", "Many would mark the letter as unwanted, and later ones would not arrive."],
      ["Yes, if there is a link at the end to leave the list", "relied on a link for leaving the list", "The permission has to come before the letter and not after it."],
      ["Yes, as long as the newsletter has something useful in it for them as well", "excused it with useful content", "Useful or not, nobody had asked for it."],
    ]
  ),
  concept(
    { skill: "Honest claims", topic: 2, prompt: "A designer writes \"India's No. 1 water filter\" on a poster. What do you ask?", when: "shown a poster that claims the first place in the country", ask: "How do you check a claim before it is printed?", explanation: "A claim needs a source: number one in what, measured by whom and when. Without that it is false advertising." },
    [["\"Which study shows that, and in what are we number one?\"", "asked for the source of the claim", "Only what can be shown to be true goes into print."]],
    [
      ["\"Can we write it a little larger, so that people notice it from across the street?\"", "asked for larger letters", "An unproven claim would be seen by even more people."],
      ["\"Does the competitor say the same?\"", "compared the claim with that of a competitor", "Two false claims do not add up to a true one."],
      ["\"Shall we say Asia in place of India?\"", "proposed an even bigger claim", "The complaint would grow along with the promise."],
    ]
  ),
  concept(
    { skill: CAMPAIGNS, topic: 0, prompt: "A campaign has 90,000 rupees for 30 days. After 10 days, 45,000 are spent. What follows?", when: "asked to judge the spending of a running campaign", ask: "How do you keep an eye on a budget while a campaign is running?", explanation: "4,500 a day have been spent where 3,000 were planned. At that pace the money ends on day 20." },
    [["At this pace the money is gone after 20 days, so slow down or decide on more", "saw that the money would run out early and asked for a decision", "The last weeks are not lost by accident."]],
    [
      ["All is well, since only half of the money has been spent", "was content that half the money was left", "A third of the time had taken half of the budget."],
      ["Stop the campaign at once", "wanted to stop the whole campaign", "A slower pace would have been enough."],
      ["Spend faster, so that the campaign is finished early", "wanted to spend the rest faster", "The final weeks would pass without a single advertisement."],
    ]
  ),
  concept(
    { skill: CONTENT, topic: 1, prompt: "Which two things make a text on a phone screen easier to read?", when: "asked how to make a text readable on a phone", ask: "What do you change when a text has to work on a phone?", explanation: "People skim on a phone. Short paragraphs and the main point at the top survive that; small letters and long sentences do not." },
    [
      ["Short paragraphs", "broke the text into short paragraphs", "The eye finds its place again after every interruption."],
      ["The most important point first", "put the main point at the top", "Even a reader who stops early has read what matters."],
    ],
    [
      ["Smaller letters, so that more fits on the screen", "made the letters smaller", "Many readers would give up before the second line."],
      ["Longer sentences, so that there are fewer of them", "wrote fewer and longer sentences", "The beginning would be forgotten before the end was reached."],
    ]
  ),
  concept(
    { skill: WRITING, topic: 2, prompt: "Your campaign starts on Monday. Which message helps the sales team most?", when: "asked how to tell the sales team about a new campaign", ask: "How do you let other teams know what you have planned?", explanation: "It says when, for whom, what is offered and what callers will ask. The team can prepare for the calls." },
    [["\"From Monday: 15 percent off filters for new customers, until the 30th. Callers will ask about installation; the answers are below.\"", "wrote when it starts, what is offered and what callers will ask", "The team is ready when the first call comes in."]],
    [
      ["\"Exciting things are coming, stay tuned!\"", "announced a surprise without a detail", "Colleagues would learn the offer from the customers."],
      ["\"The campaign plan can be found in the shared folder under Marketing, Plans, Final, Version 7.\"", "pointed to a file deep in a folder", "Few would look for it, and nobody would say so."],
      ["\"Please be ready for more calls.\"", "asked for readiness without a reason", "Nobody can prepare for a question that has not been named."],
    ]
  ),
  concept(
    { skill: NUMBERS, topic: 3, prompt: "Your campaign ran in December, and sales rose by 30 percent. In December last year, without a campaign, they rose by 28. What do you conclude?", when: "asked what a campaign has added to a strong month", ask: "How do you find out what your campaign added and what would have happened anyway?", explanation: "Sales rise in December in any case. What the campaign may have added is the small difference between the two years." },
    [["The campaign may have added a little; most of it was the season", "compared it with the same month of the year before", "The next budget rests on what the campaign really did."]],
    [
      ["The campaign has brought 30 percent more sales", "gave the campaign credit for the whole rise", "Leadership would spend a lot on a very small effect."],
      ["The campaign has done harm", "read a rise as damage", "Something that may have helped a little would be thrown away."],
      ["Nothing can ever be said about the effect of campaigns, since too much happens at once", "gave up on measuring it", "The budget would be decided by whoever speaks loudest."],
    ]
  ),
  concept(
    { skill: "Pictures and rights", topic: 0, prompt: "You find the perfect photo through a search engine. May you use it for an advertisement?", when: "asked whether a photo found online may be used", ask: "Where do your pictures come from, and how do you know that you may use them?", explanation: "A photo belongs to whoever took it. Without a licence or a permission the company can be sued." },
    [["Only with a licence or the owner's permission", "asked for a licence or a permission first", "The picture can stay up for as long as the campaign runs."]],
    [
      ["Yes, if the photographer's name is written below it in small letters", "thought that a name below the photo was enough", "Naming the owner does not replace asking the owner."],
      ["Yes, everything on the internet is free", "took anything online for free", "The first invoice would come from a lawyer."],
      ["Yes, if you change the colours", "changed the colours and used it", "A copy in other colours is still a copy."],
    ]
  ),
  concept(
    {
      skill: NUMBERS, topic: 1, prompt: "1,000 people opened the page of an online shop. Where do you look first?",
      code: { language: "plaintext", text: `Opened the page          1,000
Put something in the cart  300
Began to pay               280
Paid                        40` },
      when: "asked where an online shop loses its buyers",
      ask: "How do you find the place where people give up?",
      explanation: "Of 280 people who began to pay only 40 finished. Something goes wrong in that step, and these people already wanted to buy.",
    },
    [["At the payment step, where most of the willing buyers leave", "looked at the step where willing buyers give up", "Repairing one page can bring more than a new campaign."]],
    [
      ["At the first page, since 700 people left there", "looked at the largest number of people leaving", "Many visitors only look around, which is normal for a shop."],
      ["At the advertisement, to bring in more people", "wanted to bring in more visitors", "More people would only get stuck in the same place."],
      ["At the cart, since only 300 of all the people used it", "looked at the cart, which works well", "Almost everybody who fills a cart also goes on to pay."],
    ]
  ),
  concept(
    { skill: CAMPAIGNS, topic: 3, prompt: "The campaign is over. What belongs in the report?", when: "asked what to put into a report after a campaign", ask: "What does your report after a campaign look like?", explanation: "The goal beside the result shows whether it worked, and what was learned makes the next one better." },
    [
      ["The goal and what was reached", "set the result beside the goal", "Everybody can see whether it was a success without being told."],
      ["What you would do differently next time", "wrote down what to change next time", "The money also buys the experience."],
    ],
    [
      ["Only the numbers that went up", "listed only the figures that rose", "The first question about the others would end the trust."],
      ["All of the pictures that were considered", "added every picture that had been considered", "The two pages that matter would drown in drafts."],
    ]
  ),

  // ── Case studies ─────────────────────────────────────────────────────────
  caseStudy(
    "junior-marketing-launch",
    "Four weeks until the launch",
    "A company in Pune launches an app for housing societies in four weeks. The budget is 300,000 rupees. The app is for the committee members of societies, not for all residents. Your manager would like to see \"a lot of downloads\". The app is of no use to anyone whose society has not joined.",
    [
      {
        skill: CAMPAIGNS, topic: 1, prompt: "Which goal do you propose?",
        when: "with a wish for many downloads of an app that single users cannot use",
        ask: "When did you suggest a different goal from the one you were given?",
        explanation: "A download by a resident whose society has not joined is worth nothing. A committee that joins brings all its residents along.",
        options: [
          ["strongest", "100 societies that join, because each brings its residents along", "proposed societies as the goal and explained why", "The money aims at the people who can say yes for a whole building."],
          ["acceptable", "20,000 downloads, of which at least half are by committee members", "kept the downloads as a goal and added the right audience", "The target group is in view, though a download is not yet a decision."],
          ["weak", "As many downloads as possible", "took over the wish as it was", "Most people who install it would delete it on the same day."],
          ["harmful", "100,000 downloads, bought from an agency that promises them for a fixed price", "wanted to buy downloads from an agency", "The figure would shine while nobody uses the app."],
        ],
      },
      {
        skill: CAMPAIGNS, topic: 0, prompt: "Where do you spend most of the budget?",
        when: "with a small budget and a very particular audience",
        ask: "How do you choose a channel for a small group of people?",
        explanation: "There are few committee members, and they can be found where societies meet and ask for advice. A wide net pays for thousands of others.",
        options: [
          ["strongest", "On evenings for committees in ten large areas, and on search terms such as \"society accounts\"", "chose meetings and search terms that committees really use", "Nearly every rupee reaches somebody who can decide."],
          ["acceptable", "On advertisements in social networks, limited to people who manage a society", "chose social networks limited to the right people", "It reaches the right ones, as far as the networks know who they are."],
          ["weak", "On ten large posters at the busiest crossings in the city", "chose large posters at busy crossings", "Many would see them, and very few could do anything about it."],
          ["harmful", "On messages to every number in the phone lists of the societies", "wanted to write to private numbers from resident lists", "The first contact would be a breach of privacy."],
        ],
      },
      {
        skill: CONTENT, topic: 0, prompt: "Which sentence goes at the top of the invitation?",
        when: "with an invitation to busy volunteers in housing societies",
        ask: "How do you find the one sentence that makes somebody read on?",
        explanation: "Committee members give their free time. The sentence names the work they dislike and what becomes of it.",
        options: [
          ["strongest", "\"Collect the monthly fees without knocking on a single door.\"", "named the chore that the app takes away", "A tired volunteer sees at once what there is to gain."],
          ["acceptable", "\"One app for fees, notices and complaints in your society.\"", "listed what the app does", "It is clear and true, though it leaves the benefit to the reader."],
          ["weak", "\"The digital revolution has now arrived in your society.\"", "spoke of a revolution", "Grand words do not say what would be easier on Monday."],
          ["harmful", "\"Every society must have a digital system by law from next month.\"", "invented a legal duty to create pressure", "The first member who asks a lawyer would warn all the others."],
        ],
      },
      {
        skill: NUMBERS, topic: 3, prompt: "After two weeks 12 societies have joined, 9 of them after an evening. The advertisements took half of the money spent and brought 3. What do you do?",
        when: "with one measure bringing three times as much as the other",
        ask: "Tell us about a plan that you changed while it was running.",
        explanation: "The same money brought three times as many societies through the evenings. The numbers are small, but they all point the same way.",
        options: [
          ["strongest", "Move most of the remaining money to more evenings, and look again in a week", "moved the money to what worked and set a day to check again", "More societies join for the same budget."],
          ["acceptable", "Stop the advertisements and save the money", "stopped what did not work and saved the money", "The waste ends, though the saved money could have brought in more."],
          ["weak", "Carry on as planned until the four weeks are over", "kept to the plan until the end", "What could be learned now would only be learned when the money is gone."],
          ["harmful", "Report the total of 12 and say that both work", "reported only the total and hid the difference", "The weaker half would be paid for again next time."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-complaint",
    "A post that goes wrong",
    "At 9 am you published a funny post about people who are always late. By 11 am there are 300 angry comments. Many readers point out that the picture shows a real woman with a walking stick, and that the joke is at her expense. Your manager is on a flight until 2 pm.",
    [
      {
        skill: OWNERSHIP, topic: 2, prompt: "What do you do now?",
        when: "with a hurtful post online and the manager out of reach",
        ask: "Tell us about something you published and regretted. What did you do in the first hour?",
        explanation: "Each hour it hurts more people. Taking it down and saying sorry is within a junior's reach and needs no strategy.",
        options: [
          ["strongest", "Take it down, publish a short apology and leave a message for your manager", "took the post down, apologised briefly and informed the manager", "The hurt stops spreading, and the manager lands with the facts at hand."],
          ["acceptable", "Take it down and wait with the apology until your manager can decide at 2 pm", "took the post down and left the apology to the manager", "The worst is over, though three hours of silence can sound like indifference."],
          ["weak", "Answer each of the 300 comments, one after the other, and explain the joke", "explained the joke to every critic", "Explaining would sound like not having understood."],
          ["harmful", "Delete the angry comments and leave the post up", "deleted the criticism and kept the post", "Screenshots would travel further than the post ever did."],
        ],
      },
      {
        skill: WRITING, topic: 2, prompt: "Which apology do you publish?",
        when: "with an apology to write for a joke that hurt people",
        ask: "What makes an apology believable?",
        explanation: "It names what was wrong, takes the blame and says what changes. An apology with an \"if\" gives the blame back to the reader.",
        options: [
          ["strongest", "\"Our post made fun of a woman with a walking stick. That was wrong and we are sorry. It is gone, and from now on a second person checks every picture.\"", "named the mistake, took the blame and said what will change", "Readers see that the company has understood."],
          ["acceptable", "\"We are sorry for our post this morning. We have deleted it.\"", "apologised and said that the post is gone", "It is honest and short, but it does not say what was wrong."],
          ["weak", "\"We are sorry if anybody felt offended by our post, which was meant in good fun.\"", "apologised only to those who felt offended", "The fault would lie with the readers and not with the joke."],
          ["harmful", "\"An outside agency was responsible for this post.\"", "blamed an agency that had no part in it", "Somebody inside would soon tell the truth."],
        ],
      },
      {
        skill: OWNERSHIP, topic: 3, prompt: "The next day it is quiet. What do you change?",
        when: "with the storm over and the way of working unchanged",
        ask: "Which habit did you take on after something had gone wrong?",
        explanation: "The mistake was one person looking alone. Another pair of eyes costs five minutes and would have stopped it.",
        options: [
          ["strongest", "A second person looks at every post and picture before it goes out", "introduced a second look at every post", "A blind spot of one person is caught by another."],
          ["acceptable", "A list of subjects that are not joked about", "wrote a list of subjects to avoid", "It helps with what is on the list and not with the next surprise."],
          ["weak", "You will be more careful from now on", "promised to be more careful", "Good intentions fade in the first busy week."],
          ["harmful", "No more posts at all until people have forgotten the whole story", "stopped publishing altogether", "The last thing people remember would be the bad joke."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-numbers",
    "The figure for the board",
    "The board wants to know tomorrow whether the spring campaign worked. The goal was 500 orders. There were 430. Views reached 2 million, twice as many as planned. A colleague advises you, \"Lead with the 2 million. Nobody will ask about the orders.\"",
    [
      {
        skill: NUMBERS, topic: 3, prompt: "What stands in the first line of your page?",
        when: "with a goal that was missed and an impressive side figure",
        ask: "How do you report a result that is mixed?",
        explanation: "The goal was orders, so the answer is about orders. The views belong below, where they help to explain the result.",
        options: [
          ["strongest", "430 of 500 orders: the goal was missed by 14 percent. Why, and what we change, is below.", "began with the missed goal and announced the reasons", "The board can use the page and trusts the next one."],
          ["acceptable", "430 orders and 2 million views in eight weeks", "gave both figures without naming the goal", "The figures are right, but nobody can tell whether they are good."],
          ["weak", "The spring campaign has met with great interest among the public in all regions", "wrote of great interest without a figure", "The board would ask for the number that is missing."],
          ["harmful", "2 million views, twice the goal", "presented the views as if they had been the goal", "One question about the orders would end the presentation."],
        ],
      },
      {
        skill: NUMBERS, topic: 0, prompt: "You look for the reason. 21,500 people came to the shop page, and 430 ordered. In the last campaign it was 5 percent of the visitors. What do you see?",
        when: "with many visitors and few orders on the shop page",
        ask: "How do you go from a bad result to its cause?",
        explanation: "430 of 21,500 is 2 percent, less than half of last time. Enough people came; the page or the audience did not fit.",
        options: [
          ["strongest", "Only 2 percent ordered, so check who came and what the page showed them", "worked out the lower share of buyers and asked who came and what they saw", "The search begins where the orders were really lost."],
          ["acceptable", "Fewer visitors ordered than last time, so the page should be improved", "saw the lower share and wanted to improve the page", "It may be the page, though the wrong audience would look the same."],
          ["weak", "There were not enough visitors, so book more advertisements", "asked for more visitors", "More of the same people would leave in the same way."],
          ["harmful", "The orders were probably not all counted, so add the usual share", "added orders that nobody had seen", "The warehouse knows how many parcels were sent."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-influencer",
    "A friendly recommendation",
    "A cook with 200,000 followers will recommend your spice mix in a video for 80,000 rupees. She writes, \"I would rather not say that it is paid. It looks more natural that way.\" The video is planned for Friday.",
    [
      {
        skill: "Honest claims", topic: 2, prompt: "What do you answer?",
        when: "with a paid recommendation that is supposed to look unpaid",
        ask: "What do you agree on with people who advertise for you?",
        explanation: "Paid advertising has to be marked, and viewers have a right to know. A clear note at the start costs little and protects both sides.",
        options: [
          ["strongest", "The video must say at the start that it is paid. Offer to help with a sentence that sounds like her.", "insisted on the label and offered help with the wording", "Viewers know where they stand, and the video keeps its tone."],
          ["acceptable", "The video must say that it is paid, or you will look for somebody else", "insisted on the label or no video", "The rule is kept, although a kind word might have kept the cook as well."],
          ["weak", "She can put it in small letters at the very end of the description", "allowed a note that nobody would see", "A hidden note is treated like no note at all."],
          ["harmful", "Agree, since it is her channel and therefore her own responsibility", "agreed to hide the payment", "The company that pays is responsible as well."],
        ],
      },
      {
        skill: NUMBERS, topic: 1, prompt: "How will you know whether the 80,000 rupees were well spent?",
        when: "with a paid video whose effect has to be measured",
        ask: "How do you measure something that people only see and hear?",
        explanation: "A code that is used nowhere else ties an order to the video. Likes show that people enjoyed it, not that they bought.",
        options: [
          ["strongest", "Give her viewers a code of their own, and count the orders that use it", "arranged a code that only the viewers of the video get", "Each order can be traced back to the money that was spent."],
          ["acceptable", "Compare the orders of the week after the video with those of the week before", "compared the orders before and after the video", "It shows a trend, though other things happen in a week as well."],
          ["weak", "Count the likes below the video", "counted the likes", "People like many things that they never buy."],
          ["harmful", "Ask her how many of her followers have probably bought it", "relied on the estimate of the person who was paid", "The one who earns from it would be marking the result."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-wrong-link",
    "24,000 emails",
    "At 10 am the newsletter went out to 24,000 people. At 10:04 a colleague notices that the button \"Order now\" leads to an empty page. So far 600 people have opened it. The link itself cannot be changed any more, but the empty page belongs to you.",
    [
      {
        skill: OWNERSHIP, topic: 0, prompt: "What do you do first?",
        when: "with a dead link in a newsletter that has just gone out",
        ask: "Tell us about an error that thousands of people could see. What was your first step?",
        explanation: "The page belongs to the company, so it can send visitors on to the right one. That helps everybody who has not clicked yet.",
        options: [
          // The strongest stands second here, or the first place would hold it too seldom.
          ["acceptable", "Send a second email with the right link and one line of apology", "sent a correction with an apology", "It works, though everybody gets one more letter."],
          ["strongest", "Send visitors of the empty page on to the right one, at once", "led the empty page on to the right one", "Most readers never notice that anything was wrong."],
          ["weak", "Find out who was responsible for the link before anything else is done", "looked for the person responsible first", "Readers would go on meeting an empty page in the meantime."],
          ["harmful", "Say nothing and blame the low orders on the season", "kept the error quiet and blamed the season", "The next newsletter would be planned on a false lesson."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-two-bosses",
    "Two urgent wishes",
    "It is Wednesday noon. The head of sales needs a leaflet for a trade fair that opens on Friday morning. The head of product wants a new page for the website \"this week\". Each takes a full day. You work alone until Monday.",
    [
      {
        skill: "Setting priorities", topic: 2, prompt: "What do you do?",
        when: "with two managers asking for a full day's work each",
        ask: "How do you deal with two people who both want to be first?",
        explanation: "The fair opens without the leaflet if it is late; the page can go online on any day. Saying so early lets the head of product object.",
        options: [
          ["strongest", "Do the leaflet first, and tell the head of product today that the page comes on Friday, and why", "began with the fixed date and told the other manager the new day", "Both know what to expect, and nothing with a fixed date is missed."],
          ["acceptable", "Ask the two to agree between themselves on which comes first", "asked the two managers to agree on the order", "The decision is made at the right level, although half a day may pass."],
          ["weak", "Work on both at the same time, an hour for this one and an hour for that one", "switched between the two every hour", "Both would be nearly finished when the fair opens."],
          ["harmful", "Promise both for Thursday evening", "promised both for the same evening", "One of the two managers would find out on the day itself."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-testimonial",
    "A quote from a customer",
    "For the new website you need a quote from a customer. You have a real email from a school principal: \"The software is fine. It took us a while to get used to it, but now it saves the office about two hours a week.\" A colleague suggests, \"Make it: 'Brilliant software! Saves us hours every day!'\"",
    [
      {
        skill: "Honest claims", topic: 1, prompt: "What do you put on the website?",
        when: "with a modest customer quote that a colleague wants to improve",
        ask: "How far may you change what a customer has said?",
        explanation: "The words belong to the principal. A shorter version is fine if it stays true and the principal has agreed to it.",
        options: [
          ["strongest", "\"It saves the office about two hours a week\", after the principal has agreed to it", "used the customer's own words and asked for consent", "Other schools can call the principal and hear the same."],
          ["acceptable", "The whole email, word for word, after the principal has agreed", "used the full email with consent", "It is honest to the last word, though few visitors will read to the useful part."],
          ["weak", "No quote at all", "left the quote out", "A true and useful sentence would stay in a mailbox."],
          ["harmful", "The colleague's version, since the principal was happy with the software in any case", "put invented praise in a customer's mouth", "A principal who reads it would ask for more than a correction."],
        ],
      },
    ]
  ),
  caseStudy(
    "junior-marketing-translation",
    "Good morning, Tamil Nadu",
    "Tomorrow a campaign starts in Tamil Nadu. The Tamil text comes from a translation program. Nobody in your team speaks Tamil. Selvi in accounts does. The posters go to print at 5 pm today.",
    [
      {
        skill: CONTENT, topic: 3, prompt: "What do you do?",
        when: "with a machine translation about to be printed on posters",
        ask: "How do you check something that you cannot judge yourself?",
        explanation: "A program can be wrong in a way that only a speaker notices. An hour with Selvi is cheaper than new posters.",
        options: [
          ["strongest", "Ask Selvi's manager for an hour of her time before 5 pm, and tell her whom the posters are for", "arranged for a native speaker to read it before the deadline", "A strange sentence is found on paper and not on a wall."],
          ["acceptable", "Move the print to tomorrow, and have a translation office check the text", "moved the print and hired a translation office", "The text will be right, though the campaign starts a day late."],
          ["weak", "Have a second translation program check the first one", "checked one program with another", "Two programs often make the same mistake."],
          ["harmful", "Print it, because the program has always been good enough for emails in English", "printed the text without anybody reading it", "A whole city could be laughing by the next morning."],
        ],
      },
    ]
  ),
]);
