// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { JoinStayStep, type JoinStay, type JoinStayQuestion } from "./join-stay-step";

const { apiPut, apiPost } = vi.hoisted(() => ({ apiPut: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiPut, apiPost }));

const URL = "/api/v2/assessments/conversations/links/link-1/join-stay";

function question(key: string, options: string[], over: Partial<JoinStayQuestion> = {}): JoinStayQuestion {
  return {
    key, options, part: "join", text: `Question ${key}?`, pick: 1, ordered: false, private: false,
    notice: null, employer_sees: "The answer", checks: ["real_interest"], ...over,
  };
}

function show(questions: JoinStayQuestion[], answers: JoinStay["answers"] = {}) {
  const onDone = vi.fn();
  render(
    <JoinStayStep
      linkId="link-1"
      data={{ intro: "Intro line.", questions, answers, finished: false, due: true }}
      onDone={onDone}
    />
  );
  return onDone;
}

const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const type = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const URGENCY = ["I need to move soon", "I am waiting for the right role", "I am only exploring"];
const TOP = ["Pay", "Role", "Career growth", "Next grade", "Culture", "Location", "Flexibility"];

beforeEach(() => {
  apiPut.mockReset().mockResolvedValue({});
  apiPost.mockReset().mockResolvedValue({});
});
afterEach(cleanup);

describe("Join and Stay step", () => {
  it("asks one question at a time, saves a choice and an explanation, skips with null, then finishes", async () => {
    const onDone = show([question("urgency", URGENCY), question("heard", ["Leadership"])]);
    expect(screen.queryByText("Question heard?")).toBeNull();

    fireEvent.click(screen.getByRole("radio", { name: "I am waiting for the right role" }));
    type(/One short explanation/, "  My job is stable.  ");
    click("Save and continue");
    await screen.findByText("Question heard?");
    expect(apiPut).toHaveBeenLastCalledWith(URL, {
      key: "urgency",
      answer: { choices: ["I am waiting for the right role"], explanation: "My job is stable." },
    });

    click("Skip this question");
    await screen.findByText("That was the last question.");
    expect(apiPut).toHaveBeenLastCalledWith(URL, { key: "heard", answer: null });

    click("Finish and continue");
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(apiPost).toHaveBeenCalledWith(`${URL}/finish`);
  });

  it("resumes past answered questions and keeps the top three in the order chosen", async () => {
    show([question("urgency", URGENCY), question("top_three", TOP, { pick: 3, ordered: true })], {
      urgency: { skipped: true },
    });
    for (const name of ["Career growth", "Role", "Pay"]) {
      fireEvent.click(screen.getByRole("checkbox", { name: new RegExp(`^${name}`) }));
    }
    expect(screen.getByRole<HTMLInputElement>("checkbox", { name: "Culture" }).disabled).toBe(true);
    click("Save and continue");
    await screen.findByText("That was the last question.");
    expect(apiPut).toHaveBeenCalledWith(URL, {
      key: "top_three",
      answer: { choices: ["Career growth", "Role", "Pay"], explanation: null },
    });
  });

  it("tells the candidate before a private question that only the topic is shown", () => {
    const notice = "This answer is private. The employer will see only the topic, never your words.";
    show([question("heard", ["Leadership", "Policies"], { private: true, notice })]);
    expect(screen.getByText(notice)).toBeTruthy();
    expect(screen.getByLabelText(/One short explanation/).getAttribute("maxLength")).toBe("400");
  });

  it("shows the server's refusal and never traps the candidate", async () => {
    apiPut.mockRejectedValue(new Error("Keep the explanation to 40 words or fewer."));
    const onDone = show([question("urgency", URGENCY)]);
    click("Skip this question");
    await screen.findByText("Keep the explanation to 40 words or fewer.");
    expect(screen.getByText("Question urgency?")).toBeTruthy();
    click("Continue to the assessment");
    expect(onDone).toHaveBeenCalled();
  });
});
