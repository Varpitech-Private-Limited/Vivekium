// A full answer in Python to every coding question of the demo papers, by the
// name the question gives its function. For tests only.
import type { CodingQuestion } from "./types";

const ANSWERS: Record<string, string> = {
  groupByDay: `def group_by_day(events):
    days = {}
    for event in sorted(events, key=lambda item: item["at"]):
        days.setdefault(event["at"][:10], []).append(event)
    return [{"date": day, "events": days[day]} for day in sorted(days, reverse=True)]
`,
  pageState: `def page_state(entries):
    if not entries:
        return {"kind": "empty"}
    newest = max(entry["request"] for entry in entries)
    for entry in entries:
        if entry["request"] == newest and entry["kind"] != "asked":
            kind = "loaded" if entry["kind"] == "arrived" else "failed"
            return {"kind": kind, "text": entry["text"]}
    return {"kind": "loading"}
`,
  doubleCharges: `def double_charges(charges):
    times = {}
    for charge in charges:
        times.setdefault(charge["order_id"], []).append(charge["at"])
    found = set()
    for order_id, moments in times.items():
        moments.sort()
        for earlier, later in zip(moments, moments[1:]):
            if later - earlier <= 60:
                found.add(order_id)
    return sorted(found)
`,
  unstableChecks: `def unstable_checks(results):
    seen = {}
    for result in results:
        key = (result["check"], result["version"])
        seen.setdefault(key, set()).add(result["passed"])
    return sorted({check for (check, _), outcomes in seen.items() if len(outcomes) == 2})
`,
  toSend: `def to_send(changes):
    newest = {}
    for change in changes:
        known = newest.get(change["delivery_id"])
        if known is None or change["made_at"] > known["made_at"]:
            newest[change["delivery_id"]] = change
    waiting = [change for change in newest.values() if not change["confirmed"]]
    return sorted(waiting, key=lambda change: change["made_at"])
`,
  nextStops: `def next_stops(stops, now, minutes):
    due = [stop for stop in stops if not stop["done"] and stop["due_at"] <= now + minutes]
    return [stop["id"] for stop in sorted(due, key=lambda stop: (stop["due_at"], stop["id"]))]
`,
};

export function modelAnswer(question: CodingQuestion): { language: string; code: string } {
  const name = /`(\w+)`/.exec(question.prompt)?.[1] ?? "";
  if (!ANSWERS[name]) throw new Error(`No model answer for ${name}.`);
  return { language: "python", code: ANSWERS[name] };
}
