"use client";

// Extra time for a candidate who needs it (Final Build Document section 5).
//
// The employer allows it before the start, even beyond 90 minutes. Only the
// minutes are kept; no reason is asked for, and the report says only "Extra
// time given". Once the conversation has started the server refuses a change,
// so the control turns read-only. The evidence panel mounts it only for an
// invited candidate who has not started; a 404 (no assessment) shows nothing.

import * as React from "react";

import { ApiError, apiGet, apiPut } from "@/lib/api";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";

export interface ExtraTime {
  extra_minutes: number;
  extra_time_given: boolean;
  label: string | null;
  editable: boolean;
}

const MINUTES = [15, 30, 45, 60, 90] as const;
const DEFAULT_MINUTES = 30;

export function AssessmentExtraTime({ linkId }: { linkId: string }) {
  const { toast } = useToast();
  const [state, setState] = React.useState<ExtraTime | null>(null);
  const [saving, setSaving] = React.useState(false);
  const path = `/pipeline/applications/${linkId}/assessment/extra-time`;

  React.useEffect(() => {
    let live = true;
    setState(null);
    apiGet<ExtraTime>(path)
      .then((found) => live && setState(found))
      .catch((error: unknown) => {
        // No assessment for this application yet: there is nothing to set.
        if (!(error instanceof ApiError && error.status === 404)) {
          toast({ title: "Extra time could not be loaded", variant: "destructive" });
        }
      });
    return () => {
      live = false;
    };
  }, [path, toast]);

  if (state === null) return null;

  async function save(minutes: number) {
    setSaving(true);
    try {
      setState(await apiPut<ExtraTime>(path, { extra_minutes: minutes }));
    } catch {
      toast({ title: "Extra time could not be saved", variant: "destructive" });
    } finally {
      setSaving(false);
    }
  }

  if (!state.editable) {
    return state.label ? (
      <p className="text-meta" data-testid="extra-time-given">
        {state.label}
      </p>
    ) : null;
  }

  return (
    <div className="flex flex-wrap items-center gap-3" data-testid="extra-time">
      <Switch
        id={`extra-time-${linkId}`}
        checked={state.extra_time_given}
        disabled={saving}
        onCheckedChange={(on) => void save(on ? DEFAULT_MINUTES : 0)}
        aria-describedby={`extra-time-help-${linkId}`}
      />
      <Label htmlFor={`extra-time-${linkId}`}>Allow extra time</Label>
      {state.extra_time_given ? (
        <Select
          value={String(state.extra_minutes)}
          disabled={saving}
          onValueChange={(value) => void save(Number(value))}
        >
          <SelectTrigger className="w-36" aria-label="Extra minutes">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {MINUTES.map((minutes) => (
              <SelectItem key={minutes} value={String(minutes)}>
                {minutes} more minutes
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      ) : null}
      <p id={`extra-time-help-${linkId}`} className="text-meta w-full">
        For a candidate who needs more time. Set before the conversation starts.
      </p>
    </div>
  );
}
