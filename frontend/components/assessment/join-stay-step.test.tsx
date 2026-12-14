// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { JoinStayStep, type JoinStay, type JoinStayQuestion } from "./join-stay-step";

const { apiPut, apiPost } = vi.hoisted(() => ({ apiPut: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => ({ apiPut, apiPost }));

const URL = "/api/v2/assessments/conversations/links/link-1/join-stay";

function question(key: string, kind: JoinStayQuestion["kind"], options?: string[]) {
  return { key, kind, options, section: "About joining", text: `Question ${key}?` };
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

beforeEach(() => {
  apiPut.mockReset().mockResolvedValue({});
  apiPost.mockReset().mockResolvedValue({});
});
afterEach(cleanup);

describe("Join and Stay step", () => {
  it("asks one question at a time, saves each, skips with null, then finishes", async () => {
    const onDone = show([question("notice", "notice"), question("keep_words", "text")]);
    expect(screen.queryByText("Question keep_words?")).toBeNull();

    type("Notice period in days", "60");
    fireEvent.click(screen.getByRole("radio", { name: "Yes" }));
    click("Save and continue");
    await screen.findByText("Question keep_words?");
    expect(apiPut).toHaveBeenLastCalledWith(URL, {
      key: "notice",
      answer: { notice_days: 60, negotiable: "Yes" },
    });

    click("Skip this question");
    await screen.findByText("That was the last question.");
    expect(apiPut).toHaveBeenLastCalledWith(URL, { key: "keep_words", answer: null });

    click("Finish and continue");
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(apiPost).toHaveBeenCalledWith(`${URL}/finish`);
  });

  it("resumes past answered questions and caps drivers at three", async () => {
    show([question("notice", "notice"), question("top_drivers", "drivers")], {
      notice: { skipped: true },
    });
    for (const name of ["Growth", "Scope", "Pay path"]) {
      fireEvent.click(screen.getByRole("checkbox", { name }));
    }
    expect(screen.getByRole<HTMLInputElement>("checkbox", { name: "Learning" }).disabled).toBe(true);
    click("Save and continue");
    await screen.findByText("That was the last question.");
    expect(apiPut).toHaveBeenCalledWith(URL, {
      key: "top_drivers",
      answer: { drivers: ["growth", "scope", "pay_path"] },
    });
  });

  it("sends a past job row in the server's shape", async () => {
    show([question("past_jobs", "past_jobs")]);
    type("Employer", "Acme");
    type("From (month)", "2022-01");
    type("To (month)", "2024-02");
    type(/Why did you leave/, "Wanted growth");
    type("How it ended", "My choice");
    click("Save and continue");
    await screen.findByText("That was the last question.");
    expect(apiPut.mock.calls[0][1].answer).toEqual({
      jobs: [
        {
          employer: "Acme",
          from: "2022-01",
          to: "2024-02",
          reason: "Wanted growth",
          ended_by: "My choice",
        },
      ],
    });
  });

  it("shows the server's refusal and never traps the candidate", async () => {
    apiPut.mockRejectedValue(new Error("Keep it to 120 words."));
    const onDone = show([question("keep_words", "text")]);
    click("Skip this question");
    await screen.findByText("Keep it to 120 words.");
    expect(screen.getByText("Question keep_words?")).toBeTruthy();
    click("Continue to the assessment");
    expect(onDone).toHaveBeenCalled();
  });
});
