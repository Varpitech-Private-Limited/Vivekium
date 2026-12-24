// The pure answer helpers every format and the player agree through.

import { describe, expect, it } from "vitest";

import { fillTemplate, isAnswerComplete, turnKeyFor } from "./answers";
import type { FillBlankPayloadView, QuestionOut } from "./contracts";

const BLANK: QuestionOut = {
  id: "q-blank",
  question_type: "fill_blank",
  payload: {
    template: "Postgres stores row versions under ___ and reclaims them with ___.",
    blanks: [
      { index: 0, case_sensitive: false, expected_length: 4 },
      { index: 1, case_sensitive: false, expected_length: 6 },
    ],
  },
  time_allocation_seconds: 60,
};

describe("emptiness and completeness", () => {
  it("does not count untouched starter code as an answer", () => {
    // The starter is the question's, not the candidate's.
    const starter = "def solve(items):\n    pass\n";
    expect(isAnswerComplete({ language: "python", code: starter }, starter)).toBe(false);
    expect(isAnswerComplete({ language: "python", code: "print(1)" }, starter)).toBe(true);
  });

  it("accepts a fill-blank with one blank filled and one left", () => {
    expect(isAnswerComplete({ values: ["", "vacuum"] })).toBe(true);
    expect(isAnswerComplete({ values: ["  ", ""] })).toBe(false);
  });

  it("refuses blank prose and an unselected radio", () => {
    expect(isAnswerComplete({ text: "   " })).toBe(false);
    expect(isAnswerComplete({ selected_option_id: "" })).toBe(false);
  });
});

describe("the readable line", () => {
  it("writes the filled sentence, keeping the marker where a blank was left", () => {
    expect(fillTemplate((BLANK.payload as FillBlankPayloadView).template, ["heap", ""])).toBe(
      "Postgres stores row versions under heap and reclaims them with ___."
    );
  });
});

describe("turn keys", () => {
  it("keys every turn by the server's turn sequence, never by the question", () => {
    // A re-ask of the same base question is a different turn, so it must
    // not inherit the first attempt's draft or behaviour capture.
    expect(turnKeyFor("conv-1", 3)).toBe("conv-1:turn:3");
    expect(turnKeyFor("conv-1", 4)).not.toBe(turnKeyFor("conv-1", 3));
    expect(turnKeyFor("conv-2", 3)).not.toBe(turnKeyFor("conv-1", 3));
  });
});
