"use client";

// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.
import { useState } from "react";

const ROWS = [["Job-based requirements","vh","Very High"],["Likely to join","hi","High"],["Functional alignment","hi","High"],["Likely to stay for 3 years","me","Medium"],["Business match","vh","Very High"],["Experience","ok","Confirmed"],["Performance outcomes","hi","High"],["Pay","ok","Confirmed"]] as const;
const X: Record<string, string> = {"Job-based requirements": "Can this person do the work this role needs?", "Functional alignment": "Does their experience fit how this function really works?", "Business match": "Do they fit where the business is going?", "Performance outcomes": "Have they delivered the kind of results this role is judged on?", "Overall analysis": "What do the four say together, and what is the suggested next step?", "Likely to join": "What did the person tell us that helps or slows a yes?", "Likely to stay": "What could keep the person for the 2, 3 or 5 years you choose, and what could move them?", "Background verification": "Which previous employers replied, and what did they confirm?", "Likely to stay for 3 years": "What could keep the person for the 2, 3 or 5 years you choose, and what could move them?", "Experience": "Which previous employers replied, and what did they confirm?", "Pay": "Which previous employers replied, and what did they confirm?"};

export function ReportRows() {
  const [picked, setPicked] = useState<string | null>(null);
  return (
    <>
      <div className="two" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0 34px" }}>
        {ROWS.map(([name, tone, word]) => (
          <button key={name} aria-pressed={picked === name} className="rw" type="button" onClick={() => setPicked(name)}>
            <span>{name}</span>
            <span className={"g " + tone}>{word}</span>
          </button>
        ))}
      </div>
      <p aria-live="polite" className="note" id="exp" style={{ minHeight: "48px" }}>
        {picked ? picked + ": " + X[picked] : "Select any line to see what it tells you."}
      </p>
    </>
  );
}
