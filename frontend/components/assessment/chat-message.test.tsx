// @vitest-environment jsdom
//
// Vivai (owner change document of 2026-12-29, B4).

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { AssistantMessage } from "./chat-message";
import { HistoryList } from "./history-list";

afterEach(cleanup);

describe("Vivai", () => {
  it("heads every message with the icon, then the name, on one line above it", () => {
    render(<AssistantMessage>Body</AssistantMessage>);
    const header = screen.getByTestId("assistant-header");
    expect(header.firstElementChild?.classList.contains("vk-ai-mark")).toBe(true);
    expect(header.textContent).toBe("Vivai");
    expect(header.parentElement?.nextElementSibling?.textContent).toBe("Body");
  });

  it("greets first, once, then shows only the header and the message", () => {
    render(<HistoryList messages={[{ speaker: "ai", kind: "question", text: "What did you build?" }]} />);
    const headers = screen.getAllByTestId("assistant-header");
    expect(headers).toHaveLength(2);
    expect(headers[0].parentElement?.nextElementSibling?.textContent).toBe("Hi, I am Vivai, your AI assistant from Vivekium.");
    expect(headers[1].parentElement?.nextElementSibling?.textContent).toBe("What did you build?");
  });
});
