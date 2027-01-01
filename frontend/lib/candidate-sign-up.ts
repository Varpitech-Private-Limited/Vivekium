"use client";

import * as React from "react";
import type { User as FirebaseUser } from "firebase/auth";

import { ApiError, apiGet } from "@/lib/api";
import type { SignUpDetails } from "@/lib/candidate-account-rules";
import {
  exchangeFirebaseSession,
  isSignUpQuestion,
  type ExchangePurpose,
  type FirebaseExchangeResult,
  type SignUpQuestion,
} from "@/lib/firebase-session";

/**
 * One candidate, one account (owner, 2026-12-31). The server asks a new
 * candidate for a mobile number, and whether it is correct, before it makes an
 * account. Register, Login and the apply page all go through here, so each
 * asks the same questions and none leaves half an account behind.
 */

/** The assessment invitation a person came from, read out of `next`. */
export interface Invitation {
  /** Sent with a new account, which must then use the invited address. */
  token: string | null;
  /** The address it was sent to, once the server has answered. */
  email: string | null;
  loading: boolean;
}

const INVITE = /^\/assessments\/invite\/([^/?#]+)/;
const NO_INVITATION: Invitation = { token: null, email: null, loading: false };

/**
 * The invited address comes from the server against the signed link, in a
 * response body: an email address is never put in a URL.
 */
export function useInvitation(nextPath: string | null): Invitation {
  const token = nextPath?.match(INVITE)?.[1] ?? null;
  const [answer, setAnswer] = React.useState<(Invitation & { of: string }) | null>(null);
  React.useEffect(() => {
    if (!token) return;
    let stopped = false;
    const settle = (kept: string | null, email: string | null) => {
      if (!stopped) setAnswer({ of: token, token: kept, email, loading: false });
    };
    apiGet<{ state: string; invited_email?: string | null }>(`/api/v2/assessments/invitations/${token}`)
      .then((found) =>
        // A link that opens nothing binds nobody: they sign up as usual, and
        // the invitation page then says what is wrong with the link.
        ["expired", "invalid", "gone", "replaced"].includes(found.state)
          ? settle(null, null)
          : settle(token, found.invited_email ?? null),
      )
      // Unread: the address is not filled in, and the server still checks it.
      .catch(() => settle(token, null));
    return () => {
      stopped = true;
    };
  }, [token]);
  if (!token) return NO_INVITATION;
  return answer?.of === token ? answer : { token, email: null, loading: true };
}

/** One sign-in that may turn out to be a new candidate. */
export interface SignUpAttempt {
  send: (details: SignUpDetails) => Promise<FirebaseExchangeResult | SignUpQuestion>;
  /** Undo the Firebase sign-in when no account came of it. */
  abandon: () => Promise<void>;
}

/** The attempt for a Firebase sign-in. `isNew`: Firebase made its user just now. */
export function firebaseAttempt(
  user: FirebaseUser,
  purpose: ExchangePurpose,
  isNew: boolean,
): SignUpAttempt {
  const signOut = async () => {
    const { firebaseAuth } = await import("@/lib/firebase");
    await firebaseAuth.signOut();
  };
  return {
    send: (details) => exchangeFirebaseSession(user, purpose, details),
    abandon: () => (isNew ? user.delete().catch(signOut) : signOut()),
  };
}

/** The server said no, as opposed to "not now" or no answer at all. */
const refused = (failure: unknown) =>
  failure instanceof ApiError &&
  failure.status >= 400 &&
  failure.status < 500 &&
  failure.status !== 408 &&
  failure.status !== 429;

export interface OpenQuestion extends SignUpQuestion {
  mobile: string;
}

export function useCandidateSignUp(
  invitation: Invitation,
  onSession: (result: FirebaseExchangeResult) => void | Promise<void>,
) {
  const [open, setOpen] = React.useState<(OpenQuestion & { attempt: SignUpAttempt }) | null>(null);

  const submit = async (attempt: SignUpAttempt, details: SignUpDetails = {}) => {
    let result;
    try {
      result = await attempt.send({ ...details, ...(invitation.token ? { invite: invitation.token } : {}) });
    } catch (failure) {
      // A mistyped number keeps the question open; any other refusal ends the
      // attempt, and no Firebase sign-in is left behind for an account that
      // does not exist.
      const mistyped = open !== null && failure instanceof ApiError && failure.status === 422;
      if (refused(failure) && !mistyped) {
        setOpen(null);
        await attempt.abandon();
      }
      throw failure;
    }
    if (isSignUpQuestion(result)) {
      setOpen({ step: result.step, mobile: details.mobile ?? "", attempt });
      return;
    }
    await onSession(result);
  };

  return {
    /** What the candidate must answer before the account is made, or null. */
    question: open as OpenQuestion | null,
    submit,
    answer: async (details: SignUpDetails) => {
      if (open) await submit(open.attempt, details);
    },
    /** Back to typing the number. */
    correct: () => setOpen((current) => current && { ...current, step: "mobile" }),
    cancel: async () => {
      setOpen(null);
      await open?.attempt.abandon();
    },
  };
}
