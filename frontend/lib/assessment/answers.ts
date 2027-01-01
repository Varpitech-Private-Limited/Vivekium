// What a stored answer's readers share, and the key a turn's draft is kept under.

/** The blank marker, as `services/assessment_formats/types.BLANK_MARKER`
 *  writes it. Each occurrence is one blank, in order. */
export const BLANK_MARKER = "___";

/**
 * How each coding language is written for a person.
 *
 * These are the keys a stored answer may carry, so the recruiter's transcript
 * can name them.
 */
export const CODING_LANGUAGE_LABELS: Record<string, string> = {
  python: "Python 3",
  java: "Java",
  cpp: "C++",
  javascript: "JavaScript (Node.js)",
  typescript: "TypeScript",
  go: "Go",
  csharp: "C#",
  sql: "SQL",
  plaintext: "Plain text",
};

export function languageLabel(language: string): string {
  return CODING_LANGUAGE_LABELS[language] ?? language;
}

/** The key under which a turn's answer is drafted and its behaviour captured.
 *
 *  The server's `turn_seq` names every turn it opens, a base question, a
 *  follow-up and a re-ask alike, and it only ever increases within one
 *  conversation. Keying on it rather than on the question id means a re-ask
 *  of the same question is a fresh draft and a fresh capture, which is what
 *  the server measures it as, and a key can never be reused by a later turn.
 *  The conversation id is part of the key because local drafts are stored
 *  per application and a retaken conversation starts its sequence again. */
export function turnKeyFor(conversationId: string, turnSeq: number): string {
  return `${conversationId}:turn:${turnSeq}`;
}
