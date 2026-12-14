"use client";

// The hiring manager's Join and Stay answers (V-55), part of the job's V-HINT
// settings. The server validates and decides what the lock still needs.
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { JoinStayInputs } from "./types";

const DRIVERS = [
  ["growth", "Growth"],
  ["scope", "Scope"],
  ["pay_path", "Pay path"],
  ["manager_style", "Manager style"],
  ["learning", "Learning"],
  ["location_flexibility", "Location or flexibility"],
] as const;
const LEVELS = ["Offered", "Partly", "Not offered"];
const HORIZONS = ["1", "2", "3", "5"];
const SELECT = "mt-1 block h-10 w-full rounded-md border border-input bg-background px-3 text-sm";

export function joinStayForm(inputs: JoinStayInputs | undefined) {
  const horizon = inputs?.stay_horizon_years?.toString() ?? "";
  return {
    horizon,
    custom: horizon !== "" && !HORIZONS.includes(horizon),
    needed_by_date: inputs?.needed_by_date ?? "",
    max_notice_days: inputs?.max_notice_days?.toString() ?? "",
    buyout:
      inputs?.notice_buyout_allowed == null ? "" : inputs.notice_buyout_allowed ? "Yes" : "No",
    buyout_limit: inputs?.notice_buyout_limit_inr?.toString() ?? "",
    decision_days: inputs?.decision_days_after_final_round?.toString() ?? "",
    offer: Object.fromEntries(
      DRIVERS.map(([key]) => [
        key,
        {
          level: inputs?.role_offer?.[key]?.level ?? "",
          example: inputs?.role_offer?.[key]?.example ?? "",
        },
      ])
    ),
    past_leavers_note: inputs?.past_leavers_note ?? "",
    retention_note: inputs?.retention_note ?? "",
  };
}

export type JoinStayDraft = ReturnType<typeof joinStayForm>;

/** The PUT is partial: an unanswered required field is left out. */
export function joinStayBody(draft: JoinStayDraft): JoinStayInputs {
  const number = (value: string) => (value.trim() === "" ? undefined : Number(value));
  const offer = DRIVERS.filter(([key]) => draft.offer[key].level).map(
    ([key]) =>
      [
        key,
        { level: draft.offer[key].level, example: draft.offer[key].example.trim() || null },
      ] as const
  );
  return {
    stay_horizon_years: number(draft.horizon),
    needed_by_date: draft.needed_by_date || undefined,
    max_notice_days: number(draft.max_notice_days),
    notice_buyout_allowed: draft.buyout ? draft.buyout === "Yes" : undefined,
    notice_buyout_limit_inr: number(draft.buyout_limit) ?? null,
    decision_days_after_final_round: number(draft.decision_days),
    role_offer: offer.length ? Object.fromEntries(offer) : undefined,
    past_leavers_note: draft.past_leavers_note.trim() || null,
    retention_note: draft.retention_note.trim() || null,
  };
}

export function JoinStayFields({
  draft,
  onChange,
  canEdit,
  busy,
  onSuggest,
}: {
  draft: JoinStayDraft;
  onChange: (next: JoinStayDraft) => void;
  canEdit: boolean;
  busy: boolean;
  /** Absent once the settings are locked. */
  onSuggest?: () => void;
}) {
  const set = (patch: Partial<JoinStayDraft>) => onChange({ ...draft, ...patch });
  const setOffer = (key: string, patch: { level?: string; example?: string }) =>
    set({ offer: { ...draft.offer, [key]: { ...draft.offer[key], ...patch } } });

  const input = (
    label: string,
    key: "needed_by_date" | "max_notice_days" | "buyout_limit" | "decision_days",
    type: string
  ) => (
    <label className="block text-sm font-medium">
      {label}
      <Input
        type={type}
        disabled={!canEdit}
        value={draft[key]}
        onChange={(event) => set({ [key]: event.target.value })}
      />
    </label>
  );
  const note = (label: string, key: "past_leavers_note" | "retention_note") => (
    <label className="block text-sm font-medium">
      {label}
      <Textarea
        disabled={!canEdit}
        value={draft[key]}
        onChange={(event) => set({ [key]: event.target.value })}
      />
    </label>
  );

  return (
    <fieldset className="space-y-4 border-t border-border pt-4">
      <legend className="text-sm font-semibold">Join and Stay</legend>
      <p className="text-sm">
        The candidate never sees these answers. The pay range is also required before locking.
      </p>

      <h3 className="text-sm font-semibold">For Likely to join</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        {input("By what date do you need this person in the seat? (required)", "needed_by_date", "date")}
        {input(
          "What is the longest notice period you can accept, in days? (required)",
          "max_notice_days",
          "number"
        )}
        <label className="block text-sm font-medium">
          Will you pay to buy out a notice period? (required)
          <select
            className={SELECT}
            disabled={!canEdit}
            value={draft.buyout}
            onChange={(event) => set({ buyout: event.target.value })}
          >
            <option value="">Not set</option>
            <option>Yes</option>
            <option>No</option>
          </select>
        </label>
        {canEdit ? input("If yes, up to how much (rupees)? (optional)", "buyout_limit", "number") : null}
        {input(
          "How many days after the final round can you decide and make an offer? (required)",
          "decision_days",
          "number"
        )}
      </div>

      <h3 className="text-sm font-semibold">For Likely to stay</h3>
      <label className="block text-sm font-medium">
        For how many years do you want the person to stay? (required)
        <select
          className={SELECT}
          disabled={!canEdit}
          value={draft.custom ? "custom" : draft.horizon}
          onChange={(event) =>
            event.target.value === "custom"
              ? set({ custom: true })
              : set({ custom: false, horizon: event.target.value })
          }
        >
          <option value="">Not set</option>
          {HORIZONS.map((years) => (
            <option key={years} value={years}>
              {years === "1" ? "1 year" : `${years} years`}
            </option>
          ))}
          <option value="custom">My own number</option>
        </select>
      </label>
      {draft.custom ? (
        <label className="block text-sm font-medium">
          Number of years
          <Input
            type="number"
            disabled={!canEdit}
            value={draft.horizon}
            onChange={(event) => set({ horizon: event.target.value })}
          />
        </label>
      ) : null}

      <p className="text-sm">
        For each of these six, does the role offer it? Add one real example each, in 25 words at
        most.
      </p>
      {DRIVERS.map(([key, label]) => (
        <div key={key} className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm font-medium">
            {label} (required)
            <select
              className={SELECT}
              disabled={!canEdit}
              value={draft.offer[key].level}
              onChange={(event) => setOffer(key, { level: event.target.value })}
            >
              <option value="">Not set</option>
              {LEVELS.map((level) => (
                <option key={level}>{level}</option>
              ))}
            </select>
          </label>
          <label className="block text-sm font-medium">
            {label} example (optional)
            {/* An example is saved with its level, so it waits for one. */}
            <Input
              disabled={!canEdit || !draft.offer[key].level}
              value={draft.offer[key].example}
              onChange={(event) => setOffer(key, { example: event.target.value })}
            />
          </label>
        </div>
      ))}

      {note(
        "How many people have left this role or team in the last two years, and why? (optional, 60 words at most)",
        "past_leavers_note"
      )}
      {note(
        "What has kept people in your team for a long time? (optional, 60 words at most)",
        "retention_note"
      )}

      {canEdit && onSuggest ? (
        <Button variant="outline" disabled={busy} onClick={onSuggest}>
          Suggest answers
        </Button>
      ) : null}
    </fieldset>
  );
}
