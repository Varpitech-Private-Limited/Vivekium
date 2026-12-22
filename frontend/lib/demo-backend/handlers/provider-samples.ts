// The extra Business Development and Provider sample data, added to the store
// the first time either portal asks for anything. The seed (`createSeed`) is
// shared by every lane, so these rows join it here instead.
import { addBDSamples } from "@/lib/demo-sim/bd";
import { addProviderSamples } from "@/lib/demo-sim/provider";
import { getState, update } from "@/lib/demo-sim/store";

/** A lead the extras bring. Leads are archived, never deleted, so it stays. */
const SENTINEL = "lead-7";

export function ensureSamples(): void {
  if (getState().leads.some((lead) => lead.id === SENTINEL)) return;
  update((draft) => {
    // Team first: a few sample leads are owned by a sample team member.
    addProviderSamples(draft);
    addBDSamples(draft);
  });
}
