// Where spoken words go in the answer box. Pure text arithmetic: no speech and
// no React, so every case is a plain test.
//
// The recogniser keeps changing its mind about the words of the phrase being
// spoken, so that phrase occupies a RANGE of the box that each new reading
// replaces. Everything outside the range belongs to the candidate and is never
// touched, whatever they type while the mic is on.

export interface Marks {
  /** The range the phrase being spoken fills now; empty between phrases. */
  start: number;
  end: number;
  /** Where the next phrase goes: after the range and anything typed there. */
  next: number;
  /** Words of this phrase the candidate has already corrected by hand. They
   *  are the candidate's now, so later readings leave that many words out. */
  taken: number;
}

export const marksAt = (at: number): Marks => ({ start: at, end: at, next: at, taken: 0 });

const wordsOf = (text: string) => text.split(/\s+/).filter(Boolean);

/** Put the current reading of the phrase into the box. `full` says that the
 *  longest answer left no room for all of it. */
export function addWords(
  text: string,
  marks: Marks,
  spoken: string,
  settled: boolean,
  max: number
): { text: string; marks: Marks; full: boolean } {
  const before = text.slice(0, marks.start);
  const after = text.slice(marks.end);
  let phrase = wordsOf(spoken).slice(marks.taken).join(" ");
  if (/(^|[.!?\n])\s*$/.test(before)) phrase = phrase.charAt(0).toUpperCase() + phrase.slice(1);
  let piece = "";
  if (phrase) {
    const lead = before && !/[\s([{"']$/.test(before) && !/^[.,!?;:)\]}%]/.test(phrase) ? " " : "";
    const trail = after && !/^[\s.,!?;:)\]}]/.test(after) ? " " : "";
    piece = lead + phrase + trail;
  }
  const room = Math.max(0, max - before.length - after.length);
  const full = piece.length > room;
  // Stop at a whole word.
  if (full) piece = piece.slice(0, room + 1).replace(/\s*\S*$/, "");

  const end = marks.start + piece.length;
  const next = marks.next + end - marks.end;
  return {
    text: before + piece + after,
    marks: settled ? marksAt(next) : { ...marks, end, next },
    full,
  };
}

/** The marks after the candidate edited the box from `before` to `after`. The
 *  `caret` stands where the edit ended, which alone tells a space typed before
 *  a space from one typed after it. */
export function editMarks(before: string, after: string, marks: Marks, caret: number): Marks {
  if (before === after) return marks;
  const shorter = Math.min(before.length, after.length);
  let same = 0;
  while (
    same < Math.min(shorter, after.length - caret) &&
    before[before.length - 1 - same] === after[after.length - 1 - same]
  )
    same += 1;
  let from = 0;
  while (from < shorter - same && before[from] === after[from]) from += 1;
  const to = before.length - same;
  const shift = after.length - before.length;
  // Typing exactly at a point pushes it along, so speech carries on after it.
  const move = (point: number) => (to <= point ? point + shift : from > point ? point : to + shift);

  const next = move(marks.next);
  if (marks.start === marks.end) return { ...marks, start: next, end: next, next };
  if (to <= marks.start) return { ...marks, start: marks.start + shift, end: marks.end + shift, next };
  if (from >= marks.end) return { ...marks, next };
  const taken = marks.taken + wordsOf(before.slice(marks.start, marks.end)).length;
  return { start: next, end: next, next, taken };
}

/** Where the caret belongs once the range `was` has become `now`. */
export function caretAfter(caret: number, was: Marks, lengthChange: number): number {
  if (caret >= was.end) return caret + lengthChange;
  return Math.min(caret, was.end + lengthChange);
}
