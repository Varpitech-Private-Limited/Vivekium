// The API half of `lib/intelligence.ts`. The demo never imports this file.

import { apiGet, apiPost } from "./api";
import type { FilterChoices, IntelligenceOverview, IntelligenceSource, MetricDetail } from "./intelligence";
import type { Configuration, ConfigurationSource, Expenses, ExpenseSource } from "./intelligence-forms";
import { apiErrorMessage } from "./validation-errors";

const ROOT = "/intelligence";

/** The server's own sentence, as an ordinary Error the shared screens can show. */
export async function said<T>(call: Promise<T>): Promise<T> {
  try {
    return await call;
  } catch (error) {
    throw new Error(apiErrorMessage(error));
  }
}

const read = <T>(path: string, query = "") => said(apiGet<T>(`${ROOT}${path}${query ? `?${query}` : ""}`));

export const intelligenceSource: IntelligenceSource = {
  overview: (query) => read<IntelligenceOverview>("/overview", query),
  metric: (id, query) => read<MetricDetail>(`/metrics/${encodeURIComponent(id)}`, query),
  filters: () => read<FilterChoices>("/filters"),
};

export const configurationSource: ConfigurationSource = {
  read: () => read<Configuration>("/configuration"),
  add: (kind, values, effective_from, effective_to) =>
    said(apiPost(`${ROOT}/configuration`, { kind, values, effective_from, effective_to })),
  end: (id, effective_to) => said(apiPost(`${ROOT}/configuration/${id}/end`, { effective_to })),
};

export const expenseSource: ExpenseSource = {
  read: () => read<Expenses>("/expenses"),
  add: (values) => said(apiPost(`${ROOT}/expenses`, values)),
  void: (id, reason) => said(apiPost(`${ROOT}/expenses/${id}/void`, { reason })),
};
