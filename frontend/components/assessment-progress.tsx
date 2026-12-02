export function AssessmentProgress({
  answered,
  total,
}: {
  answered: number;
  total: number;
}) {
  return (
    <aside className="rounded-2xl border border-border bg-surface px-5 py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-semibold">Assessment Progress</p>
        <p className="text-sm font-medium tabular-nums">
          {answered} / {total} Questions Answered
        </p>
      </div>
      <p className="mt-2 text-xs text-muted-foreground">
        Re-asks and clarification probes do not change this count.
      </p>
    </aside>
  );
}
