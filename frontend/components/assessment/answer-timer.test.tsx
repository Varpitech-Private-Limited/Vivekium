// @vitest-environment jsdom
import * as React from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { answerPhase } from "./answer-timer";
import { CodeToRead, codeLines } from "./code-to-read";
import { CoverageProgressList, progressLine } from "./coverage-progress";

afterEach(cleanup);

const PAST = { think: 30, speak: 120, type: 180 };

describe("the time for one answer", () => {
  it("runs think, then speak or type, then ends", () => {
    expect(answerPhase(PAST, "type", 10_000)).toEqual({ phase: "think", leftMs: 20_000 });
    expect(answerPhase(PAST, "type", 40_000)).toEqual({ phase: "answer", leftMs: 170_000 });
    expect(answerPhase(PAST, "speak", 40_000)).toEqual({ phase: "answer", leftMs: 110_000 });
    expect(answerPhase(PAST, "speak", 150_000).phase).toBe("over");
    expect(answerPhase(PAST, "type", 150_000).phase).toBe("answer");
  });
});

describe("progress", () => {
  it("is counts per part, never a topic", () => {
    expect(progressLine({ label: "Must-have needs", covered: 3, total: 5 })).toBe("Must-have needs: 3 of 5 covered");
    render(<CoverageProgressList parts={[{ label: "Must-have needs", covered: 3, total: 5 }, { label: "Agreed results", covered: 0, total: 5 }]} />);
    expect(screen.getByTestId("coverage-progress").textContent).toBe("Must-have needs: 3 of 5 coveredAgreed results: 0 of 5 covered");
  });
});

describe("code to read", () => {
  it("is drawn as a picture, with no text to copy and no context menu", () => {
    const code = "def total(items):\n\treturn sum(i.price for i in items)";
    expect(codeLines(code)[1]).toBe("    return sum(i.price for i in items)");
    render(<CodeToRead code={code} />);
    const box = screen.getByTestId("code-to-read");
    expect(box.textContent).toBe("");
    expect(screen.getByRole("img", { name: "Code to read" })).toBeTruthy();
    expect(fireEvent.contextMenu(box)).toBe(false);
    expect(fireEvent.copy(box)).toBe(false);
  });
});
