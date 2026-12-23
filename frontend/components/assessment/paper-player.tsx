"use client";

// The assessment paper on screen: one clock, one question, the answer sheet
// and the review. Mounted inside the proctoring shell, which it talks to only
// through the bridge: it stands still while the shell holds the assessment,
// reports refused copy and paste through the field hooks, and says once when
// the paper has ended so the camera is released.

import * as React from "react";
import { ClipboardCheck, Flag, LayoutGrid } from "lucide-react";

import { AnswerSheet, AnswerSheetKey } from "@/components/assessment/answer-sheet";
import { AutosaveIndicator } from "@/components/assessment/autosave-indicator";
import { PaperClock, timeWarning, usePaperTimeLeft } from "@/components/assessment/paper-clock";
import { PaperQuestion } from "@/components/assessment/paper-question";
import { PaperReview } from "@/components/assessment/paper-review";
import {
  PaperFailed,
  PaperFinished,
  PaperPreparing,
  PaperReady,
} from "@/components/assessment/paper-screens";
import { BrandLoader } from "@/components/brand";
import { ErrorState, InlineError } from "@/components/page-primitives";
import { PAUSE_TITLE } from "@/components/proctoring/pause-overlay";
import { useProctoring } from "@/components/proctoring/proctoring-context";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { isAnswerComplete } from "@/lib/assessment/answers";
import type { AnswerBehaviour, ProctoringFieldHooks } from "@/lib/assessment/contracts";
import { isCodingQuestion, type PaperView } from "@/lib/assessment/paper";
import { usePaper } from "@/lib/assessment/use-paper";
import { useVisibleInterval } from "@/lib/visible-poll";

/** How often a paper that is not ready yet is asked for again. */
export const PREPARING_POLL_MS = 5_000;

export const OFFLINE =
  "You are offline, and the clock keeps running. Your answer is kept on this device and sent when the connection is back. An answer that reaches us after the time is over does not count.";

export const FINAL_ONCE =
  "A submitted answer is final. If you want to come back to a question, mark it for later instead.";

export function PaperPlayer({ linkId }: { linkId: string }) {
  const bridge = useProctoring();
  // Read through a ref: `fieldHooksFor` starts a new capture each time it is
  // called, so it is called once for each question, not once for each bridge.
  const bridgeRef = React.useRef(bridge);
  bridgeRef.current = bridge;
  const run = usePaper(linkId, Boolean(bridge.paused));
  const { paper } = run;

  const waiting = paper?.state === "preparing" || paper?.state === "waiting_projects";
  useVisibleInterval(async () => (await run.refresh()) !== null, PREPARING_POLL_MS, waiting);

  const ended = React.useRef(false);
  React.useEffect(() => {
    if (paper?.state !== "finished" || ended.current) return;
    ended.current = true;
    bridgeRef.current.onConversationEnded(paper.submit_reason === "session_ended" ? "terminated" : "completed");
  }, [paper]);

  if (!paper) {
    if (run.loadError === null) return <BrandLoader label="Opening your assessment" />;
    return (
      <ErrorState
        title="Your assessment could not be opened"
        description={run.loadError}
        action={<Button onClick={() => void run.load()}>Try again</Button>}
      />
    );
  }
  if (waiting) return <PaperPreparing paper={paper} />;
  if (paper.state === "failed") {
    return <PaperFailed paper={paper} busy={run.busy} notice={run.notice} onRetry={() => void run.begin()} />;
  }
  if (paper.state === "ready") {
    return (
      <PaperReady
        paper={paper}
        busy={run.busy}
        disabled={run.held}
        notice={run.notice}
        onStart={() => void run.begin()}
      />
    );
  }
  if (paper.state === "finished") return <PaperFinished paper={paper} notTaken={run.notTaken} />;
  return <RunningPaper paper={paper} run={run} bridgeRef={bridgeRef} />;
}

function RunningPaper({
  paper,
  run,
  bridgeRef,
}: {
  paper: PaperView;
  run: ReturnType<typeof usePaper>;
  bridgeRef: React.MutableRefObject<ReturnType<typeof useProctoring>>;
}) {
  const { question } = paper;
  const [reviewing, setReviewing] = React.useState(false);
  const [sheetOpen, setSheetOpen] = React.useState(false);
  const [fieldHooks, setFieldHooks] = React.useState<{ id: string; hooks: ProctoringFieldHooks } | null>(null);
  const headingRef = React.useRef<HTMLHeadingElement>(null);
  const left = usePaperTimeLeft(paper, run.receivedAt, run.held, run.expire);

  // A stopped camera or microphone: the server gives no question until it is back.
  const paused = paper.paused && question === null;
  // Otherwise nothing is left but marked questions: the review is where they are.
  const review = !paused && (reviewing || question === null);
  const questionId = question?.id ?? null;

  React.useEffect(() => {
    if (questionId === null) return;
    setFieldHooks({ id: questionId, hooks: bridgeRef.current.fieldHooksFor(`paper:${questionId}`) });
  }, [bridgeRef, questionId]);

  // Keyboard and screen reader users land on what just opened, and it starts
  // at the top whatever was scrolled before, the first question too. A
  // question is on screen only once its field hooks are there.
  const place = review ? "review" : fieldHooks?.id === questionId ? questionId : null;
  React.useEffect(() => {
    if (place === null) return;
    window.scrollTo({ top: 0 });
    headingRef.current?.focus({ preventScroll: true });
  }, [place]);

  // How a coding answer was typed. Collecting it empties it, so it is kept
  // here for a second try when the first did not arrive.
  const typed = React.useRef<{ id: string; behaviour: AnswerBehaviour } | null>(null);
  const typing = (): AnswerBehaviour | null => {
    if (!question || !isCodingQuestion(question)) return null;
    const behaviour = bridgeRef.current.collectAnswerBehaviour(`paper:${question.id}`);
    if (behaviour) typed.current = { id: question.id, behaviour };
    return typed.current?.id === question.id ? typed.current.behaviour : null;
  };

  // Typing can earn a warning, and that one comes with the answer to a submit.
  const { warning: issued } = paper;
  React.useEffect(() => {
    if (issued) bridgeRef.current.onWarning(issued);
  }, [bridgeRef, issued]);

  const blocked = run.held || run.busy || run.timeUp;
  const openFromSheet = async (id: string) => {
    setSheetOpen(false);
    if (await run.open(id)) setReviewing(false);
  };
  const act = async (work: () => Promise<boolean>) => {
    if (await work()) setReviewing(false);
  };

  const warning = run.held ? null : timeWarning(left);
  const complete =
    question !== null &&
    isAnswerComplete(run.answer, isCodingQuestion(question) ? question.payload.starter_code : "");
  const linked = (question?.case?.parts ?? 1) > 1;
  const section = paper.sections.find((item) => item.key === question?.section);

  return (
    <div>
      <h1 className="sr-only">Your assessment for {paper.job_title}</h1>

      <div data-testid="paper-bar" className="sticky top-16 z-20 -mx-6 -mt-6 mb-7 border-b border-border bg-canvas px-6 py-3 md:top-0 md:-mx-10 md:-mt-8 md:px-10">
        <div className="flex items-center gap-2 sm:gap-3">
          <p className="min-w-0 flex-1 leading-tight">
            <span data-testid="paper-place" className="block truncate text-sm font-medium">
              {paused ? PAUSE_TITLE : review ? "Review" : `Question ${question?.number} of ${paper.items.length}`}
            </span>
            <span className="block truncate text-xs">
              {review || paused ? `${paper.submitted_count} of ${paper.items.length} submitted` : section?.label}
            </span>
          </p>
          <PaperClock left={left} held={run.held} />
          <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
            <SheetTrigger asChild>
              <Button type="button" variant="outline" className="px-3 sm:px-4 min-[1400px]:hidden">
                <LayoutGrid aria-hidden="true" />
                <span className="sr-only sm:not-sr-only">Questions</span>
              </Button>
            </SheetTrigger>
            <SheetContent side="right" className="w-[min(22rem,90vw)] overflow-y-auto pb-20">
              <SheetHeader className="text-left">
                <SheetTitle>Your answer sheet</SheetTitle>
                <SheetDescription className="text-ink">
                  Open the current question or a marked one. The rest follow in order.
                </SheetDescription>
              </SheetHeader>
              <AnswerSheet
                paper={paper}
                shownId={review ? null : questionId}
                disabled={blocked}
                onOpen={(id) => void openFromSheet(id)}
                className="mt-6 flex-col"
              />
              <div className="mt-6 border-t border-border pt-5">
                <AnswerSheetKey />
              </div>
              <Button
                type="button"
                variant="outline"
                className="mt-6 w-full"
                onClick={() => {
                  setSheetOpen(false);
                  setReviewing(true);
                }}
              >
                <ClipboardCheck aria-hidden="true" />
                Review and finish
              </Button>
            </SheetContent>
          </Sheet>
          {review ? null : (
            <Button type="button" variant="outline" className="hidden min-[1400px]:inline-flex" onClick={() => setReviewing(true)}>
              <ClipboardCheck aria-hidden="true" />
              Review and finish
            </Button>
          )}
        </div>
        <AnswerSheet
          paper={paper}
          shownId={review ? null : questionId}
          disabled={blocked}
          onOpen={(id) => void openFromSheet(id)}
          className="mt-3 hidden min-[1400px]:flex"
        />
        {run.offline ? (
          <p role="alert" className="mt-2 text-xs font-medium" data-testid="offline">
            {OFFLINE}
          </p>
        ) : null}
        {warning ? (
          <p className="mt-2 text-xs font-medium" data-testid="time-warning">
            {warning}
          </p>
        ) : null}
      </div>

      {run.timeUp ? (
        <p role="status" className="mb-6 max-w-3xl rounded-lg border border-warning bg-warning/10 px-4 py-3 text-sm">
          Time is up. Your paper is being handed in with the answers you have chosen.
        </p>
      ) : null}

      {review ? (
        <PaperReview
          paper={paper}
          notice={run.notice}
          disabled={blocked}
          busy={run.busy}
          headingRef={headingRef}
          onOpen={(id) => void openFromSheet(id)}
          onBack={question ? () => setReviewing(false) : null}
          onSubmit={() => void run.finish()}
        />
      ) : question && fieldHooks?.id === question.id ? (
        <PaperQuestion
          key={question.id}
          question={question}
          value={run.answer}
          onChange={run.setAnswer}
          disabled={blocked}
          autosave={run.save}
          fieldHooks={fieldHooks.hooks}
          headingRef={headingRef}
        >
          <div className="mt-7 border-t border-border pt-5">
            <InlineError className="mb-4">{run.notice}</InlineError>
            <div className="flex flex-wrap items-center gap-3">
              <Button type="button" size="lg" disabled={blocked || !complete} onClick={() => void act(() => run.submit(typing()))}>
                Submit answer
              </Button>
              <Button type="button" size="lg" variant="outline" className="px-5" disabled={blocked} onClick={() => void act(() => run.mark(typing()))}>
                <Flag aria-hidden="true" />
                {question.status === "marked"
                  ? "Keep for later"
                  : linked
                    ? "Mark the whole case for later"
                    : "Mark for later"}
              </Button>
              <AutosaveIndicator state={run.save} />
            </div>
            {paper.submitted_count === 0 ? <p className="mt-4 max-w-prose text-sm">{FINAL_ONCE}</p> : null}
          </div>
        </PaperQuestion>
      ) : null}
    </div>
  );
}
