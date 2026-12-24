"use client";

// The demo's whole backend: one object in localStorage, seeded from `seed.ts`.
// It never touches the network. See README.md for how to add a portal.
import * as React from "react";
import { seedCycles } from "./evaluation-inputs";
import { createSeed } from "./seed";
import type { DemoState } from "./types";

export const STORAGE_KEY = "vivekium-demo-v7";

let state: DemoState | null = null;
/** False when the browser refuses storage; the demo then lasts until reload. */
let saved = true;
const listeners = new Set<() => void>();
/** One seed object for server render and hydration, so both see the same data. */
const hydrationSeed = createSeed();

function read(): DemoState | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as DemoState;
    if (parsed?.version !== 2) return null;
    // A collection added after this visitor's last visit comes from the seed.
    const state = { ...createSeed(), ...parsed };
    // So does the cycle of a job matched before the demo kept them.
    return state.hiring.matchedIn ? state : seedCycles(state);
  } catch {
    // Unreadable data is replaced by the seed: it is sample data, not work.
    return null;
  }
}

export function getState(): DemoState {
  state ??= read() ?? createSeed();
  return state;
}

function commit(next: DemoState) {
  state = next;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    saved = true;
  } catch {
    saved = false;
  }
  listeners.forEach((listener) => listener());
}

/**
 * Change the demo data now. The recipe edits a private copy, so a component
 * never sees a half-made change and never mutates what another one is reading.
 */
export function update(recipe: (draft: DemoState) => void): void {
  const draft = structuredClone(getState());
  recipe(draft);
  commit(draft);
}

/** The pause a real request would have: 150 to 400 ms. */
export const latency = () => new Promise<void>((resolve) => setTimeout(resolve, 150 + Math.random() * 250));

/** `update` after the pause, for anything a person pressed a button to do. */
export async function act(recipe: (draft: DemoState) => void): Promise<void> {
  await latency();
  update(recipe);
}

export function resetDemo(): void {
  commit(createSeed());
  resets.forEach((listener) => listener());
}

const resets = new Set<() => void>();
/** Called after a reset, by whatever holds something outside the state. */
export const onReset = (listener: () => void) => void resets.add(listener);

export function storageWorks(): boolean {
  return saved;
}

function onOtherTab(event: StorageEvent) {
  if (event.key !== STORAGE_KEY && event.key !== null) return;
  state = read() ?? createSeed();
  listeners.forEach((listener) => listener());
}

export function subscribe(listener: () => void): () => void {
  if (listeners.size === 0) window.addEventListener("storage", onOtherTab);
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) window.removeEventListener("storage", onOtherTab);
  };
}

/** Read the demo data and re-render when it changes. */
export function useDemo(): DemoState {
  return React.useSyncExternalStore(subscribe, getState, () => hydrationSeed);
}

/** False for the first moments of a page, so every page shows its loading state. */
export function useLoaded(): boolean {
  const [loaded, setLoaded] = React.useState(false);
  React.useEffect(() => {
    let live = true;
    void latency().then(() => {
      if (live) setLoaded(true);
    });
    return () => {
      live = false;
    };
  }, []);
  return loaded;
}

export const newId = (prefix: string) => `${prefix}-${crypto.randomUUID().slice(0, 8)}`;
