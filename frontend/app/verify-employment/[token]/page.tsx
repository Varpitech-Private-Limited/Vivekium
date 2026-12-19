"use client";

// The employer HR checkbox form (vivekium feature 4). PUBLIC BY TOKEN: the
// link in the HR team's mailbox is the whole credential, single use, three
// day expiry. Under two minutes, no typing: the seven items come from the
// server (`bgv_form.FORM_ITEMS`) and this page authors none of them.
//
// EVERY ITEM MUST BE ANSWERED, yes or no, because an unticked box is
// indistinguishable from an unseen one. The page therefore renders explicit
// Confirm / Cannot confirm choices rather than bare checkboxes, and submits
// only when every row has one.

import * as React from "react";
import { useParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { apiGet, apiPost, ApiError } from "@/lib/api";

interface FormItem {
  key: string;
  label: string;
  required: boolean;
}

interface FormPayload {
  candidate_name: string | null;
  employer_name: string | null;
  designation: string | null;
  started_on: string | null;
  ended_on: string | null;
  items: FormItem[];
  expires_at: string;
}

const day = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleDateString("en-IN", {
        day: "numeric",
        month: "long",
        year: "numeric",
        timeZone: "UTC",
      })
    : "Not stated";

export default function VerifyEmploymentPage() {
  const params = useParams<{ token: string }>();
  const token = params.token;
  const [form, setForm] = React.useState<FormPayload | null>(null);
  const [answers, setAnswers] = React.useState<Record<string, boolean>>({});
  const [blocked, setBlocked] = React.useState<string | null>(null);
  const [done, setDone] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    apiGet<FormPayload>(`/bgv/form/${token}`)
      .then(setForm)
      .catch((err: unknown) => {
        // 409 already completed, 410 expired, 404 unknown: the server's own
        // sentence is the page, verbatim.
        setBlocked(
          err instanceof ApiError
            ? err.message
            : "This link could not be opened right now. Please try again."
        );
      });
  }, [token]);

  const submit = React.useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      await apiPost(`/bgv/form/${token}`, { answers });
      setDone(true);
    } catch (err: unknown) {
      setError(
        err instanceof ApiError
          ? err.message
          : "The submission did not go through. Please try again."
      );
    } finally {
      setBusy(false);
    }
  }, [token, answers]);

  if (blocked) {
    return (
      <main className="mx-auto max-w-xl px-4 py-16">
        <Card>
          <CardHeader>
            <h1 className="text-subheading font-semibold">Employment verification</h1>
          </CardHeader>
          <CardContent>
            <p className="text-sm">{blocked}</p>
          </CardContent>
        </Card>
      </main>
    );
  }

  if (done) {
    return (
      <main className="mx-auto max-w-xl px-4 py-16">
        <Card>
          <CardHeader>
            <h1 className="text-subheading font-semibold">Thank you</h1>
          </CardHeader>
          <CardContent>
            <p className="text-sm">
              Your response has been recorded. Nothing further is needed, and
              this link no longer works.
            </p>
          </CardContent>
        </Card>
      </main>
    );
  }

  if (!form) {
    return (
      <main className="mx-auto max-w-xl px-4 py-16">
        <p role="status" className="text-sm">
          Opening the verification form
        </p>
      </main>
    );
  }

  const unanswered = form.items.filter(
    (item) => item.required && !(item.key in answers),
  );

  return (
    <main className="mx-auto max-w-xl px-4 py-16">
      <Card>
        <CardHeader>
          <h1 className="text-subheading font-semibold">
            Employment verification for {form.candidate_name ?? "a candidate"}
          </h1>
        </CardHeader>
        <CardContent className="space-y-5">
          <p className="text-sm">
            {form.candidate_name ?? "This candidate"} has named{" "}
            {form.employer_name ?? "your organisation"} as a previous employer.
            Please confirm each statement below. This takes under two minutes,
            and the link works once.
          </p>
          <dl className="text-sm">
            <div>
              <dt className="inline font-medium">Job title stated: </dt>
              <dd className="inline">{form.designation ?? "Not stated"}</dd>
            </div>
            <div>
              <dt className="inline font-medium">Employment period stated: </dt>
              <dd className="inline">
                {day(form.started_on)} to {day(form.ended_on)}
              </dd>
            </div>
          </dl>
          <ul className="space-y-4">
            {form.items.map((item) => (
              <li key={item.key} className="space-y-1.5">
                <p className="text-sm font-medium">
                  {item.label}
                  {item.required ? null : (
                    <span className="ml-2 text-xs font-normal">Optional</span>
                  )}
                </p>
                <div className="flex gap-2" role="group" aria-label={item.label}>
                  <Button
                    size="sm"
                    aria-pressed={answers[item.key] === true}
                    variant={answers[item.key] === true ? "default" : "outline"}
                    onClick={() =>
                      setAnswers((a) => ({ ...a, [item.key]: true }))
                    }
                  >
                    Confirm
                  </Button>
                  <Button
                    size="sm"
                    aria-pressed={answers[item.key] === false}
                    variant={
                      answers[item.key] === false ? "default" : "outline"
                    }
                    onClick={() =>
                      setAnswers((a) => ({ ...a, [item.key]: false }))
                    }
                  >
                    Cannot confirm
                  </Button>
                </div>
              </li>
            ))}
          </ul>
          {error ? (
            <p role="alert" className="text-sm font-medium">
              {error}
            </p>
          ) : null}
          <Button
            size="lg"
            disabled={busy || unanswered.length > 0}
            onClick={() => void submit()}
          >
            {busy
              ? "Submitting"
              : unanswered.length > 0
                ? `Answer ${unanswered.length} more to submit`
                : "Submit verification"}
          </Button>
        </CardContent>
      </Card>
    </main>
  );
}
