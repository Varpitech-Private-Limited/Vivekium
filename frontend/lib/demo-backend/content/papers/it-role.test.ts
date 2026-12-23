// The demo asks the same jobs for code as the server does. Its lists and
// patterns are read from the server's source, and so are the server's cases.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { isItRole, PATTERNS, WORDS } from "./it-role";

const read = (file: string) => readFileSync(resolve(process.cwd(), "../backend", file), "utf-8").replace(/\r\n/g, "\n");
const source = read("app/services/stem_classification.py").replace(/^\s*#.*$/gm, "").replace(/ {2,}#[^"\n]*$/gm, "");
const strings = (text: string) => [...text.matchAll(/"([^"\n]*)"/g)].map(([, word]) => word);
const list = (name: string) => strings(new RegExp(`^${name}\\b[^=]*= (\\(.*\\)$|[\\s\\S]*?^(?:\\}\\)|\\)))`, "m").exec(source)![1]);

describe("the rule for an IT job", () => {
  it.each([
    ["TITLE_NOISE", "_TITLE_NOISE"],
    ["STEM_PHRASES", "_STEM_DOMAIN_PHRASES"],
    ["OTHER_PHRASES", "_NON_STEM_DOMAIN_PHRASES"],
    ["OTHER_DOMAINS", "_NON_STEM_DOMAINS"],
    ["STEM_HEADS", "_STEM_HEAD_NOUNS"],
    ["OTHER_HEADS", "_NON_STEM_HEAD_NOUNS"],
    ["QUALIFIED_HEADS", "_QUALIFIED_HEAD_NOUNS"],
    ["COMPUTING_HEADS", "COMPUTING_HEAD_NOUNS"],
    ["BUILDER_HEADS", "_BUILDER_HEAD_NOUNS"],
    ["COMPUTING_DOMAINS", "COMPUTING_DOMAINS"],
    ["SCIENTIFIC_ENDINGS", "_SCIENTIFIC_SUFFIXES"],
  ] as const)("holds the server's %s", (ours, theirs) => expect([...new Set(WORDS[ours])].sort()).toEqual([...new Set(list(theirs))].sort()));

  it("holds the server's patterns and technologies", () => {
    const pattern = (name: string) => [...new RegExp(`^${name} = re\\.compile\\(([\\s\\S]*?)re\\.IGNORECASE`, "m").exec(source)![1].matchAll(/r"([^"]*)"/g)].map(([, part]) => part).join("");
    expect(PATTERNS.usuallyIt.source).toBe(pattern("_USUALLY_IT_TITLE"));
    expect(PATTERNS.otherField.source).toBe(pattern("_OTHER_FIELD"));
    expect(PATTERNS.itField.source).toBe(pattern("_IT_FIELD").replace("(?-i:IT)|", ""));
    const signals = source.slice(source.indexOf("\n_SIGNALS"), source.indexOf("\n_TITLE_PATTERN"));
    const groups = [...signals.matchAll(/\("(\w+):" \+ p, \w+, p\) for p in \(([\s\S]*?)\)\]/g)].filter(([, label]) => /^(lang|framework|concept|platform|ai|data)$/.test(label)).flatMap(([, , words]) => strings(words));
    const single = [...signals.matchAll(/\("concept:[^"]*", \w+, "([^"]*)"\)/g)].map(([, word]) => word);
    expect([...WORDS.IT_SIGNALS].sort()).toEqual([...groups, ...single].filter((word) => word !== "matlab").sort());
  });

  it("answers the server's own cases", () => {
    const tests = read("tests/test_assessment_paper_rules.py");
    const titles = (test: string) => strings(new RegExp(`parametrize\\("title", \\[\\n([\\s\\S]*?)\\n\\]\\)\\ndef ${test}`).exec(tests.slice(tests.lastIndexOf("@pytest", tests.indexOf(`def ${test}`))))![1]);
    const [inside, outside] = [titles("test_an_it_title_is_an_it_job"), titles("test_a_title_outside_it_is_not_an_it_job")];
    expect(inside).toContain("Data Analyst");
    for (const title of inside) for (const [department, skills] of [[null, []], ["Engineering", ["Communication", "Problem solving"]]] as const) expect(isItRole(title, department, [...skills]), title).toBe(true);
    for (const title of outside) for (const [department, skills] of [[null, []], ["Information Technology", ["Microsoft Excel", "Communication"]]] as const) expect(isItRole(title, department, [...skills]), title).toBe(false);
    const rows = [...tests.matchAll(/^ {4}\("([^"]*)", (None|"[^"]*"), \[(.*)\], (True|False)\),$/gm)];
    expect(rows.length).toBeGreaterThan(10);
    for (const [row, title, department, skills, wanted] of rows) expect(isItRole(title, department === "None" ? null : department.slice(1, -1), strings(skills)), row).toBe(wanted === "True");
  });
});
