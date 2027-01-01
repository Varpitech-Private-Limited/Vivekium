// Spoken words in the answer box: nothing already there is lost or repeated.
import { describe, expect, it } from "vitest";

import { addWords, caretAfter, editMarks, marksAt } from "./spoken-words";

const MAX = 10000;

/** A box that hears phrases and is typed into, as the chat drives it. */
function box(text: string, at = text.length, max = MAX) {
  let marks = marksAt(at);
  const self = {
    text,
    full: false,
    hear(words: string, settled = false) {
      const next = addWords(self.text, marks, words, settled, max);
      ({ text: self.text, full: self.full } = next);
      marks = next.marks;
      return self;
    },
    /** `caret` is where the edit ended; left out, the end of what differs. */
    type(after: string, caret?: number) {
      let same = 0;
      while (same < Math.min(self.text.length, after.length) && self.text.at(-1 - same) === after.at(-1 - same)) same += 1;
      marks = editMarks(self.text, after, marks, caret ?? after.length - same);
      self.text = after;
      return self;
    },
  };
  return self;
}

describe("spoken words in the box", () => {
  it("replaces the phrase being spoken and then keeps it", () => {
    const b = box("").hear("we moved").hear("we moved the queue").hear("we moved the queue.", true);
    expect(b.text).toBe("We moved the queue.");
    expect(b.hear("it held", true).text).toBe("We moved the queue. It held");
    expect(b.hear("under load", true).text).toBe("We moved the queue. It held under load");
  });

  it("goes to the end of what is there, spaced, and never changes it", () => {
    expect(box("I chose Redis").hear("because it is fast", true).text).toBe("I chose Redis because it is fast");
    expect(box("First line\n").hear("second", true).text).toBe("First line\nSecond");
    expect(box("It held").hear(", mostly", true).text).toBe("It held, mostly");
  });

  it("goes to the caret, between the words on both sides", () => {
    const b = box("I chose because it is fast.", 7).hear("postgres").hear("Postgres", true);
    expect(b.text).toBe("I chose Postgres because it is fast.");
    expect(b.hear("sixteen", true).text).toBe("I chose Postgres sixteen because it is fast.");
  });

  it("takes back a phrase the recogniser withdraws", () => {
    expect(box("Kept").hear("noise").hear("", true).text).toBe("Kept");
  });

  it("keeps what is typed after the phrase, and carries on after it", () => {
    const b = box("").hear("we moved the");
    expect(b.type("We moved the (in May)").hear("we moved the queue", true).text).toBe("We moved the queue (in May)");
    expect(b.hear("and it held", true).text).toBe("We moved the queue (in May) and it held");
  });

  it("keeps a correction made earlier in the text, and speaks on at the end", () => {
    const b = box("Teh team met.").hear("we moved");
    expect(b.type("The team met. We moved").hear("we moved the queue", true).text).toBe("The team met. We moved the queue");
    expect(b.type("The whole team met. We moved the queue").hear("today", true).text).toBe(
      "The whole team met. We moved the queue today"
    );
  });

  it("carries on after a word typed at the speaking point, one key at a time", () => {
    const b = box("I chose because it is fast.", 7).hear("PostgreSQL", true);
    for (let typed = 1; typed <= 3; typed += 1) {
      b.type(`I chose PostgreSQL${" 17".slice(0, typed)} because it is fast.`, 18 + typed);
    }
    expect(b.hear("on Kubernetes", true).text).toBe("I chose PostgreSQL 17 on Kubernetes because it is fast.");
    // And back again, with Backspace beside a space.
    b.type("I chose PostgreSQL 17 on because it is fast.", 24);
    expect(b.hear("AWS", true).text).toBe("I chose PostgreSQL 17 on AWS because it is fast.");
  });

  it("never repeats words the candidate corrected while they were being heard", () => {
    const b = box("").hear("we use post grass");
    b.type("We use PostgreSQL").hear("we use post grass in production");
    expect(b.text).toBe("We use PostgreSQL in production");
    expect(b.hear("we use post grass in production today", true).text).toBe("We use PostgreSQL in production today");
    expect(b.hear("and it holds", true).text).toBe("We use PostgreSQL in production today and it holds");
  });

  it("survives the box being cleared while a phrase is heard", () => {
    expect(box("Before").hear("these words").type("").hear("these words again", true).text).toBe("Again");
  });

  it("stops at the longest answer, at a whole word, without cutting typed text", () => {
    const b = box("0123456789", 10, 20).hear("one two three four", true);
    expect(b.text).toBe("0123456789 one two");
    expect(b.full).toBe(true);
    expect(box("0123456789", 5, 10).hear("more", true).text).toBe("0123456789");
  });

  it("keeps the caret on the words it stood at", () => {
    const was = { start: 5, end: 10, next: 10, taken: 0 };
    expect(caretAfter(2, was, 4)).toBe(2);
    expect(caretAfter(10, was, 4)).toBe(14);
    expect(caretAfter(12, was, -3)).toBe(9);
    expect(caretAfter(9, was, -3)).toBe(7);
    expect(caretAfter(5, marksAt(5), 6)).toBe(11);
  });
});
