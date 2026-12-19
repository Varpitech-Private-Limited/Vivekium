type ValidationIssue = {
  loc?: unknown;
  msg?: unknown;
};

function humanizeField(value: unknown): string {
  if (!Array.isArray(value)) return "Request";
  const path = value
    .filter((part) => part !== "body")
    .map(String)
    .join(".");
  return path || "Request";
}

/** One issue as a sentence. A rule over the whole form names no field, and
 *  the validator's own "Value error," prefix is not for a reader. */
function issueText(item: ValidationIssue): string {
  const text = String(item.msg || "Invalid value").replace(/^Value error, /, "");
  const field = humanizeField(item.loc);
  return field === "Request" ? text : `${field}: ${text}`;
}

export function apiErrorMessage(error: unknown): string {
  if (
    !error ||
    typeof error !== "object" ||
    !("status" in error) ||
    !("detail" in error)
  ) {
    return error instanceof Error ? error.message : "Something went wrong.";
  }

  const payload =
    error.detail && typeof error.detail === "object"
      ? (error.detail as { detail?: unknown }).detail
      : undefined;
  if (Array.isArray(payload)) {
    const issues = payload
      .filter((item): item is ValidationIssue => Boolean(item && typeof item === "object"))
      .map(issueText);
    if (issues.length) return issues.join(" · ");
  }
  // The server names the capability for a developer; a person is told what to do.
  if (typeof payload === "string" && /^(Missing capability|Not permitted): /.test(payload)) {
    return "This is not part of your access. Ask an administrator to grant it.";
  }
  if (typeof payload === "string") return payload;
  if (payload && typeof payload === "object" && "message" in payload) {
    return String((payload as { message: unknown }).message);
  }
  return error instanceof Error ? error.message : "Request failed.";
}
