"use client";

/* eslint-disable @next/next/no-img-element */
// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.
import { useState } from "react";

const TABS = ["CEO and business heads", "CHRO and HR leaders", "Hiring managers", "Recruiters"] as const;
const ART = [
  ["/brand/drawings/role-ceo.webp", "A chief executive with a clear view of where the business is heading"],
  ["/brand/drawings/role-chro.webp", "An HR leader reads every person on the same four parameters"],
  ["/brand/drawings/role-manager.webp", "A hiring manager meets a candidate with the evidence and the open questions in hand"],
  ["/brand/drawings/role-recruiter.webp", "A recruiter brings leaders one clear analysis instead of a pile of CVs"],
] as const;
const R: readonly (readonly [string, string])[] = [["You meet candidates with little more than a CV and a recruiter’s summary, and the opening interview is spent finding out who the person is.", "For a candidate who has completed the assessment, you can read a V-HINT Analysis before the meeting. You know how the candidate matches where the business is heading, what they are likely to deliver, and which questions are worth your time."], ["Each function fills roles its own way, evidence is scattered across emails and spreadsheets, and an appointment that goes wrong is hard to explain afterwards.", "Every role is read on the same four parameters. Each completed assessment leads to its own V-HINT Analysis, with background verification in the same report."], ["You sit through interviews with candidates who were never right for the role, and you have to defend a choice built on impressions.", "You define what the role needs once and confirm it. You then meet people with the evidence, the reasons and the open questions in front of you."], ["You spend most of the week reading CVs, scheduling screening calls and chasing feedback, with little time left for the candidates who matter.", "You bring your leaders one clear analysis for each person who completed the assessment, and spend your time moving the right conversations forward."]];

export function RoleTabs() {
  const [r, setR] = useState(0);
  return (
    <>
      <div className="tabs">
        {TABS.map((label, i) => (
          <button key={label} aria-pressed={i === r} className={i === r ? "tab on" : "tab"} type="button" onClick={() => setR(i)}>
            {label}
          </button>
        ))}
      </div>
      <div className="rolegrid">
        <div id="roleart">
          {ART.map(([src, alt], i) => (
            <img key={src} alt={alt} className="ra" hidden={i !== r} src={src} loading="lazy" decoding="async" width={1536} height={1024} style={{ width: "100%", display: "block", borderRadius: "16px", height: "100%", objectFit: "cover" }} />
          ))}
        </div>
        <div className="card" style={{ padding: "28px" }}>
          <h3>Without Vivekium</h3>
          <p className="lead" id="wo">{R[r][0]}</p>
        </div>
        <div className="card vv" style={{ padding: "28px" }}>
          <h3>With Vivekium</h3>
          <p className="lead" id="wi">{R[r][1]}</p>
        </div>
      </div>
    </>
  );
}
