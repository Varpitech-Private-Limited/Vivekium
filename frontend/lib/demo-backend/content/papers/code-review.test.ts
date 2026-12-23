// The demo's review of code depends on what was written: what a solution does,
// what it leaves out, and where its brackets, quotes and blocks go wrong.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { LANGUAGES, NOT_REVIEWED, readCode, reviewCode } from "./code-review";
import { DEMO_PAPERS, credit, outcomeOf, shareOf, type CodingQuestion } from "./index";
import { modelAnswer } from "./model-answers";

const source = (file: string) => readFileSync(resolve(process.cwd(), "../backend/app/services", file), "utf-8");
const questions = Object.values(DEMO_PAPERS).flatMap((paper) => paper.questions).filter((item): item is CodingQuestion => item.type === "coding");
const charges = questions.find((item) => item.prompt.includes("doubleCharges"))!;
const python = (code: string) => ({ language: "python", code });

describe("the languages", () => {
  it("are the server's own, in its order", () => {
    const parsers = source("assessment_paper/syntax_child.py").split("PARSERS")[1].split("\n}")[0];
    expect([...parsers.matchAll(/^ {4}"(\w+)":/gm)].map(([, name]) => name)).toEqual(LANGUAGES);
  });
});

describe("the review", () => {
  it.each(questions.map((question) => [question.prompt.slice(0, 40), question] as const))("%s: a full answer is strong, and it is so for no other question", (_, question) => {
    const { code } = modelAnswer(question);
    expect(reviewCode(question, python(code))).toMatchObject({ band: "strong" });
    for (const other of questions.filter((item) => item.prompt !== question.prompt)) expect(reviewCode(other, python(code)).band, other.prompt.slice(0, 40)).not.toBe("strong");
  });

  it.each([
    ["javascript", `function doubleCharges(charges) {
  const times = new Map(); // by order
  for (const { order_id, at } of charges) times.set(order_id, [...(times.get(order_id) ?? []), at]);
  const found = new Set();
  for (const [id, list] of times) {
    list.sort((a, b) => a - b);
    for (let i = 1; i < list.length; i += 1) if (list[i] - list[i - 1] <= 60) found.add(id);
  }
  return [...found].sort();
}`],
    ["java", `class Charges {
    static List<String> doubleCharges(List<Charge> charges) {
        Map<String, List<Integer>> times = new TreeMap<>();
        for (Charge c : charges) times.computeIfAbsent(c.orderId(), k -> new ArrayList<>()).add(c.at());
        Set<String> found = new TreeSet<>();
        for (var entry : times.entrySet()) {
            var list = entry.getValue();
            Collections.sort(list);
            for (int i = 1; i < list.size(); i++) if (list.get(i) - list.get(i - 1) <= 60) found.add(entry.getKey());
        }
        return List.copyOf(found);
    }
}`],
    ["go", `func doubleCharges(charges []Charge) []string {
	times := map[string][]int{}
	for _, c := range charges {
		times[c.OrderID] = append(times[c.OrderID], c.At)
	}
	found := []string{}
	for id, list := range times {
		sort.Ints(list)
		for i := 1; i < len(list); i++ {
			if list[i]-list[i-1] <= 60 {
				found = append(found, id)
				break
			}
		}
	}
	sort.Strings(found)
	return found
}`],
  ])("reads the same solution in %s", (language, code) => {
    expect(reviewCode(charges, { language, code })).toMatchObject({ band: "strong" });
    expect(readCode(language, code).fault).toBeNull();
  });

  it("names what is there and what is missing", () => {
    const { band, reasoning, so } = reviewCode(charges, python(`def double_charges(charges):
    found = set()
    for first in charges:
        for second in charges:
            if first is not second and first["order_id"] == second["order_id"] and abs(first["at"] - second["at"]) < 60:
                found.add(first["order_id"])
    return list(found)
`));
    expect(band).toBe("workable");
    expect(reasoning).toBe("The solution keeps the charges of different orders apart and returns each order once. No part of it compares each charge with the next one in time or counts a gap that is exactly at the limit. Whether the code parses was not established.");
    expect(so).toBe("No part of it compares each charge with the next one in time.");
  });

  it("finds an empty shell weak, however long it is and whatever its comments promise", () => {
    const filler = "    # sort each order_id with zip, keep a set, and check later - earlier <= 60\n".repeat(20);
    for (const code of [`def double_charges(charges):\n${filler}    return []\n`, "def double_charges(charges):\n    pass\n", "I would sort the charges first"]) {
      expect(reviewCode(charges, python(code)).band, code.slice(0, 40)).toBe("weak");
    }
    expect(reviewCode(charges, { language: "java", code: "class A {\n  static List<String> doubleCharges(List<Charge> charges) {\n    return List.of();\n  }\n}" }).band).toBe("weak");
  });

  it("gives no result where nothing can be said, and that counts for nothing", () => {
    const answer = python("total = 0\nfor number in range(9):\n    total += number\nprint(total)\n");
    expect(reviewCode(charges, answer)).toMatchObject({ band: null, reasoning: NOT_REVIEWED });
    expect(source("vhint/sections.py")).toContain(`"${NOT_REVIEWED}"`);
    expect([credit(charges, answer), outcomeOf(charges, answer), shareOf([charges], { [charges.id]: answer })]).toEqual([null, "Not reviewed", null]);
    expect(shareOf([charges], {})).toBe(0);
  });

  it("says a fault in the syntax and lowers nothing for it", () => {
    const code = modelAnswer(charges).code.replace("return sorted(found)", "return sorted(found");
    expect(reviewCode(charges, python(code))).toMatchObject({ band: "strong", reasoning: expect.stringContaining("The code does not parse: a ')' is missing near line eleven.") });
  });
});

describe("the check of brackets, quotes and blocks", () => {
  it.each([
    ["python", "def f(a)\n    return a", "a ':' is missing near line one"],
    ["python", "def f(a):\nreturn a", "the part that begins near line one cannot be read"],
    ["python", "x = 'a\ny = 2", "a ''' is missing near line one"],
    ["python", "x = {\n    'a': 1,\n    'b': [1, 2\n}", "a ']' is missing near line four"],
    ["java", "class A {\n  int a() { return 1; }", "a '}' is missing near line two"],
    ["cpp", "int a() { return 1; } }", "the part that begins near line one cannot be read"],
    ["go", "/* begun\nfunc a() {}", "a '*/' is missing near line one"],
  ])("%s: finds the fault in %j", (language, code, fault) => expect(readCode(language, code).fault).toBe(fault));

  it.each([
    ["python", "def f(a: dict[str, int] = {}) -> int:\n    '''It (does'''\n    if a: return 1\n    return {k: v for k, v in a.items()}[\n        ':'\n    ]"],
    ["python", "for x in y:\n\n    # why (\n    print(f\"{x}: it's\")"],
    ["javascript", "const a = b.replace(/[(\"']/g, '') // it's\nconst c = d / 2 / (3)"],
    ["typescript", "const a = `one\n(two`;"],
    ["cpp", "#include <map>\nint a = 1'000'000; char c = '{';"],
    ["csharp", "var p = @\"c:\\\"; var q = '}';"],
  ])("%s: finds nothing wrong with %j", (language, code) => expect(readCode(language, code).fault).toBeNull());

  it("uses the server's words", () => {
    const server = source("assessment_paper/syntax.py");
    for (const words of ["does not parse: ", "is missing {where}", "the part that begins {where} cannot be read", "not established", "near line {", "after line {"]) expect(server).toContain(words);
  });
});
