// Speech to text by the candidate's own browser (Web Speech API). No React and
// no network call of ours: the recognition class is passed in, so a test drives
// every path with a fake one. Facts and sources:
// docs/verification/VOICE_BROWSER_RESEARCH_2027-01-01.md.
//
// One press of the mic is one `startRecogniser`. The browser ends its own
// session after a silence, so a new one is opened quietly until the candidate
// stops, and it gives up after a few that heard nothing. Every session is a
// NEW object: Chrome and Safari keep and clear the results of a reused one
// differently, which is how words come back twice.

export const LANGUAGE = "en-IN";

/** Sessions in a row that hear nothing before the mic turns itself off. */
export const EMPTY_TRIES = 4;
const RETRY_MS = 300;
/** How long a stopped session may take to hand over its last words. */
export const STOP_MS = 2000;
// shortcut: a middle value of the allowed 0 to 10, not measured; tune it with the microphone test.
const TERM_BOOST = 3;

/** What the server records, with the browser and nothing else. */
export type VoiceFailureCode =
  | "not-allowed"
  | "service-not-allowed"
  | "audio-capture"
  | "network"
  | "language-not-supported"
  | "no-speech"
  | "aborted"
  | "unsupported"
  | "start-failed";

/** The same answer would come back at once, so these are never tried again. */
const FINAL_CODES: readonly string[] = ["not-allowed", "service-not-allowed", "audio-capture", "language-not-supported"];
const SOFT_CODES: readonly string[] = ["no-speech", "aborted", "network"];

interface ResultEvent {
  results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }>;
}

/** The part of SpeechRecognition used here; TypeScript's DOM types have none. */
export interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  /** Chrome 139 and later. */
  processLocally?: boolean;
  /** Chrome 142 and later. */
  phrases?: unknown;
  /** Chrome 151 and later. */
  unspokenPunctuation?: boolean;
  onstart: (() => void) | null;
  onresult: ((event: ResultEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

export interface RecognitionClass {
  new (): Recognition;
  available?(options: { langs: string[]; processLocally: boolean }): Promise<string>;
}

type PhraseClass = new (phrase: string, boost?: number) => unknown;

export interface Speech {
  Recognition?: RecognitionClass;
  Phrase?: PhraseClass;
}

/** What this browser offers. Safari has only the prefixed name. */
export function browserSpeech(win: Window = window): Speech {
  const found = win as unknown as {
    SpeechRecognition?: RecognitionClass;
    webkitSpeechRecognition?: RecognitionClass;
    SpeechRecognitionPhrase?: PhraseClass;
  };
  return {
    Recognition: found.SpeechRecognition ?? found.webkitSpeechRecognition,
    Phrase: found.SpeechRecognitionPhrase,
  };
}

export interface RecogniserHandlers {
  /** The browser is listening. Once per press. */
  onLive(): void;
  /** The words of the phrase being spoken, whole each time. `settled` is its
   *  last reading; the next call is a new phrase. */
  onWords(words: string, settled: boolean): void;
  /** The mic is off, once, with the reason when it was not the candidate. */
  onEnd(failure: VoiceFailureCode | null): void;
}

export interface Recogniser {
  /** The candidate pressed stop: the last words still arrive, then it ends. */
  stop(): void;
  /** Off now. The words already shown are settled; nothing comes after. */
  abort(): void;
}

const wordsOf = (text: string) => text.split(/\s+/).filter(Boolean);
const plain = (word: string) => word.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

/** `words` without a beginning that repeats `earlier`. Safari has been reported
 *  to hand the same phrase over twice; under three words it is ordinary speech. */
function withoutRepeat(words: string[], earlier: string[]): string[] {
  const repeats = earlier.length >= 3 && earlier.every((word, index) => plain(word) === plain(words[index] ?? ""));
  return repeats ? words.slice(earlier.length) : words;
}

export function startRecogniser(
  { Recognition, Phrase }: Speech,
  terms: readonly string[],
  handlers: RecogniserHandlers
): Recogniser {
  let wanted = true;
  let over = false;
  let live = false;
  let current: Recognition | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  /** The phrase on screen that is not settled yet. */
  let shown = "";
  let lastPhrase: string[] = [];
  let emptyTries = 0;
  /** Recognise on this computer, with the job's terms, when the browser can. */
  let onDevice = false;
  let biased = terms.length > 0;

  const settle = () => {
    if (!shown) return;
    lastPhrase = wordsOf(shown);
    handlers.onWords(shown, true);
    shown = "";
  };

  const letGo = () => {
    const session = current;
    current = null;
    if (!session) return;
    session.onstart = session.onresult = session.onerror = session.onend = null;
    session.abort();
  };

  const finish = (failure: VoiceFailureCode | null) => {
    if (over) return;
    over = true;
    clearTimeout(timer);
    letGo();
    settle();
    handlers.onEnd(failure);
  };

  /** A session is over. Safari may send an error and no end, Chrome sends both,
   *  so whichever comes first counts and the other is no longer listened to. */
  const closed = (code: string | null, heard: boolean) => {
    letGo();
    settle();
    if (!wanted) return finish(null);
    if (code === "phrases-not-supported" && biased) {
      biased = false;
      return open();
    }
    if (onDevice && code !== null && code !== "no-speech") {
      onDevice = false;
      return open();
    }
    if (code !== null && FINAL_CODES.includes(code)) return finish(code as VoiceFailureCode);
    emptyTries = heard ? 0 : emptyTries + 1;
    if (emptyTries >= EMPTY_TRIES) {
      if (code === null) return finish("no-speech");
      return finish(SOFT_CODES.includes(code) ? (code as VoiceFailureCode) : "start-failed");
    }
    timer = setTimeout(open, heard ? 0 : RETRY_MS);
  };

  function open(): void {
    if (over || !Recognition) return;
    let settledResults = 0;
    let sessionWords: string[] = [];
    let heard = false;
    const fresh = (transcript: string) =>
      withoutRepeat(withoutRepeat(wordsOf(transcript), sessionWords), lastPhrase).join(" ");
    try {
      const session = new Recognition();
      current = session;
      session.lang = LANGUAGE;
      session.continuous = true;
      session.interimResults = true;
      if ("unspokenPunctuation" in session) session.unspokenPunctuation = true;
      if (onDevice) {
        session.processLocally = true;
        // Chrome takes terms only when it recognises on the device.
        if (biased && Phrase && "phrases" in session) {
          try {
            session.phrases = terms.map((term) => new Phrase(term, TERM_BOOST));
          } catch (error) {
            biased = false;
            console.warn("speech terms were refused: " + (error instanceof Error ? error.name : "unknown"));
          }
        }
      }
      session.onstart = () => {
        if (live) return;
        live = true;
        handlers.onLive();
      };
      session.onresult = ({ results }) => {
        let rest = "";
        for (let index = settledResults; index < results.length && !over; index += 1) {
          const { isFinal, 0: best } = results[index];
          if (isFinal && !rest) {
            settledResults = index + 1;
            const words = fresh(best.transcript);
            shown = "";
            handlers.onWords(words, true);
            if (!words) continue;
            heard = true;
            lastPhrase = wordsOf(words);
            sessionWords = [...sessionWords, ...lastPhrase];
          } else rest += ` ${best.transcript}`;
        }
        const words = fresh(rest);
        if (over || (!words && !shown)) return;
        if (words) heard = true;
        shown = words;
        handlers.onWords(words, false);
      };
      session.onerror = ({ error }) => closed(error, heard);
      session.onend = () => closed(null, heard);
      session.start();
    } catch (error) {
      console.warn("speech recognition did not start: " + (error instanceof Error ? error.name : "unknown"));
      finish("start-failed");
    }
  }

  const begin = async () => {
    if (!Recognition) return finish("unsupported");
    // Without `available` (Safari) nothing is awaited, so start() still runs
    // inside the candidate's own click.
    if (typeof Recognition.available === "function") {
      try {
        // Only a language pack that is already here: nothing is downloaded.
        onDevice = (await Recognition.available({ langs: [LANGUAGE], processLocally: true })) === "available";
      } catch (error) {
        console.warn("on-device speech could not be checked: " + (error instanceof Error ? error.name : "unknown"));
      }
    }
    open();
  };
  void begin();

  return {
    stop: () => {
      if (over || !wanted) return;
      wanted = false;
      if (!current) return finish(null);
      clearTimeout(timer);
      timer = setTimeout(() => finish(null), STOP_MS);
      current.stop();
    },
    abort: () => finish(null),
  };
}
