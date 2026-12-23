import type { Dossier } from "../types";

export const OMAR: Dossier = {
  marks: {
    conceptual: "RRRPRWRPRRRRRWW",
    cases: "SKAKAKKKAAKKK",
    coding: [
      {
        result: "Strong solution",
        answer: "Adds the weights in one pass with a map from depot to total, then sorts the totals. Empty input returns an empty list.",
        code: {
          language: "typescript",
          text: "type Shipment = { depot: string; weight: number };\n\nexport function weightByDepot(shipments: Shipment[]) {\n  const totals = new Map<string, number>();\n  for (const { depot, weight } of shipments) {\n    totals.set(depot, (totals.get(depot) ?? 0) + weight);\n  }\n  return [...totals]\n    .map(([depot, weight]) => ({ depot, weight }))\n    .sort((a, b) => b.weight - a.weight);\n}",
        },
        review: "Correct, typed and easy to read. The list is walked once, and an empty list needs no special case.",
      },
      {
        result: "Workable solution",
        answer: "Keeps the delayed term in state and starts a timer when the term changes.",
        code: {
          language: "typescript",
          text: "export function useDelayed(term: string, wait: number) {\n  const [value, setValue] = useState(term);\n  useEffect(() => {\n    const timer = setTimeout(() => setValue(term), wait);\n    return () => clearTimeout(timer);\n  }, [term]);\n  return value;\n}",
        },
        review: "The timer is cleared as it should be. The waiting time is missing from the dependencies, so a change to it is not picked up until the person types again.",
      },
    ],
  },
  grades: { overall: "P", job: "M", functional: "P", business: "P", outcomes: "P" },
  narrative:
    "Omar builds interfaces that everybody can use, and he knows why this matters. He made every menu work from the keyboard before a deadline, and he understands what a screen reader says and where the focus belongs when a dialog opens. His code is tidy and correct. For a junior post that is a good base.\n\nHis view ends at the edge of the component. When the screen was slow he cut the images before he measured, when a colleague disagreed about focus lines he added his own without a word, and when he found a wrong figure he took it to his manager while the meeting drew closer. He needs a team that talks to him often, and he says so himself.",
  strengths: ["Thorough knowledge of accessible interfaces", "Clean TypeScript with careful types", "Has built a shared component library with a designer"],
  gaps: ["Changes things before he measures them", "Avoids an open word when he disagrees"],
  focus: ["How he works with a designer who sees it differently", "What he does when he notices a mistake"],
  skills: {
    TypeScript: ["H", "Narrows types correctly and prefers a type that has to be checked for data from outside. His function for depot totals was correct and easy to read.", "Uses TypeScript daily at Backwater Example Technologies."],
    React: ["M", "Understands keys and derived values. He expected an effect to run after every render, and missed one reason why a component renders again.", "Builds a dispatch console and a shared component library in React."],
    Accessibility: ["H", "Sure about names, focus, colour and links. Made a complete screen usable from the keyboard.", "Made the dispatch console usable with a screen reader."],
    "Component testing": ["P", "Tests what a person sees. He blamed the test runner when tests influenced each other.", "Wrote tests for a full module at Coir Sample Systems."],
    "Page speed measurement": ["N", "Judged a page by the size of its files, and compressed images before he knew what was slow.", undefined],
    "Clear writing": ["P", "Clear in code and in types. In conversation he leaves disagreement unspoken.", undefined],
  },
  job: {
    remarks:
      "The must-have skills are in good shape for a junior role. Accessibility stands out: every answer on it was right, and his own work on a dispatch console supports it. TypeScript is reliable, and the depot totals he wrote would pass a review without comment. React is good with one misunderstanding about when effects run, which also left a small trace in his second piece of code. The two useful extras need work. He knows what a test should look for but not how tests disturb one another, and he has not yet learned to measure the speed of a page before changing it.",
    aligned: ["Keyboard and screen reader use", "Careful types for data from outside", "Readable code"],
    partial: ["When effects run in React", "Keeping tests independent"],
    gaps: ["Measuring the speed of a page"],
    probes: [
      "What did you learn from people who use your console with a screen reader?",
      "When does an effect run again, and how do you control it?",
      "How would you find out what a planner is waiting for when a page opens?",
    ],
    groups: {
      must: ["M", "Accessibility and TypeScript are strong, React is good with one gap."],
      nice: ["P", "Testing is partly there. Measuring speed is new to him."],
      capabilities: ["P", "Writes clearly in code and hesitates in conversation."],
    },
  },
  functional: {
    remarks:
      "Omar is a careful craftsman who is still learning the parts of the job that lie between people. He would not release a screen that two colleagues cannot use, and that was the right call. Then he added a focus line without telling the designer, who would have found it in the finished product. He wanted to replace all six buttons before he started on the week's feature, and would have missed the week. For a junior engineer these are normal lessons. A lead who asks early and often would help him learn them within months.",
    aligned: ["Does not let a screen exclude people"],
    partial: ["Bringing colleagues to a shared component"],
    gaps: ["Speaking up when he disagrees", "Fitting improvement into the week's work"],
    probes: [
      "Tell me about a design you did not agree with. What did you say?",
      "How do you decide what to leave for later?",
      "What did you and the designer argue about when you built the component library?",
    ],
    groups: {
      depth: ["H", "Builds for the keyboard fully and tests it without a mouse."],
      leadership: ["M", "Asks others to use the shared parts. Showing them would work better."],
      execution: ["P", "Began with the clean-up where the feature was due."],
      stakeholders: ["P", "Changed a design without telling its author."],
    },
  },
  business: {
    remarks:
      "Omar thinks about the person at the screen more than about the company behind it. For staff who lose a damage form in the yard he suggested a warning when the connection is weak, which tells them about the loss and does not prevent it. He would argue for the repair by saying that staff are unhappy, where the number of lost records would convince a manager sooner. When a task came without a reason he built it and asked at the end. He has good material to learn from, because dispatch is a trade he already knows from his present client.",
    aligned: ["Knows the daily work of dispatchers"],
    partial: ["Explaining why a repair should come first"],
    gaps: ["Designing for weak connections", "Asking what a task is meant to change"],
    probes: [
      "What does your freight client do all day in the console you build?",
      "What would you ask before you begin a task that has no reason attached?",
      "How would you keep a form safe when the connection drops?",
    ],
    groups: {
      sector: ["P", "Knows dispatch, and did not solve the weak connection in the yard."],
      model: ["M", "Speaks for the staff, and leaves out what the loss costs."],
      stage: ["P", "Would draw nine thousand rows and hide those that do not match."],
      agenda: ["M", "Works to the description and asks about the aim at the end."],
    },
  },
  outcomes: {
    remarks:
      "Of the results this job names, Omar can contribute to two from the start: screens that work with a keyboard, and shared components in place of single buttons. He has done both in his present job. The other three ask for habits he does not have yet. He changes a slow page before he knows why it is slow, he relies on reviewers to remember what a test could check, and he asks a colleague to look over his work instead of adding a check. With a clear definition of done and regular reviews these are within reach.",
    aligned: ["Accessible screens in daily use", "A shared component library in use at a client"],
    partial: ["Protecting a fix against later changes"],
    gaps: ["Measuring before and after a change", "Raising a mistake early"],
    probes: [
      "How many screens use your component library today?",
      "Which of your releases broke something, and how did you find out?",
      "What would you check before you say that a page is faster?",
    ],
    groups: {
      impact: ["P", "Asked his manager whether to speak, while the teams were about to decide."],
      delivery: ["M", "Asks reviewers to remember keyboard use, where a test would do it."],
      scale: ["P", "Worked on images before he knew what was slow."],
      sustain: ["P", "Asks a colleague to check his work and leaves the process as it is."],
    },
    results: [
      ["H", "Has done this for a dispatch console and showed how."],
      ["M", "Built a shared library before. Would try to replace everything at once here."],
      ["N", "Starts to change a page before he measures it."],
      ["P", "Works with a designer, and keeps disagreement to himself."],
      ["P", "Relies on reviewers to catch what a test could catch."],
    ],
  },
  joining: {
    likelihood: "Medium",
    statement: "Omar may join, and another company is ahead in time.",
    rationale: "He would resign once he has a written offer and has thirty days to serve. The role is remote within India, so he can stay in Kochi. He is in the final round with a product company there, and that answer may come first.",
    unknowns: ["When the other company will decide", "Expected pay"],
    probes: ["What would make you choose this role over the one in Kochi?", "By when do you need an answer from us?"],
  },
  stay: {
    likelihood: "Medium",
    statement: "Omar may stay if he has company in his work.",
    rationale: "He wants a path to a senior role and regular time with his manager and team, because remote work can be lonely. He stayed for more than two years with his first employer and has been with the present one since 2023. A remote post without contact would lose him.",
    unknowns: ["How often the team would meet him"],
    probes: ["What does a good week of remote work look like for you?", "What did your last manager do that helped you?"],
  },
};
