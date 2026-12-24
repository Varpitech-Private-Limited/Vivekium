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

function RoleTabs() {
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
            <img key={src} alt={alt} className="ra" hidden={i !== r} src={src} style={{ width: "100%", display: "block", borderRadius: "16px", height: "100%", objectFit: "cover" }} />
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

export function WhyPage() {
  return (
    <div className="vs page" id="p-why">
      <section className="sec sl"><div className="w st" style={{maxWidth: "1200px"}}><h1 style={{maxWidth: "860px"}}>Understand people in the context of your business</h1><p className="lead" style={{maxWidth: "760px"}}>Vivekium looks at how a person, the role, the function and the direction of the business fit together. It does not stop at matching a CV to a job description.</p></div></section>
<section className="sec"><div className="w st" style={{gap: "28px"}}><h2>What changes for you</h2><RoleTabs /></div></section>
<section className="sec pale" id="how-it-works"><div className="w st" style={{gap: "32px"}}><h2>How it works</h2><div className="card" style={{flexDirection: "row", gap: "28px", alignItems: "flex-start", padding: "26px 30px"}}><span className="n" style={{width: "36px"}}>1</span><div className="st" style={{gap: "4px"}}><h3>Understand the business</h3><p>Leaders share where the business is going, what is changing and what this role must help it achieve. Everything after this is read against that need.</p></div></div><div className="card" style={{flexDirection: "row", gap: "28px", alignItems: "flex-start", padding: "26px 30px"}}><span className="n" style={{width: "36px"}}>2</span><div className="st" style={{gap: "4px"}}><h3>Agree the role</h3><p>The function head and hiring manager confirm the duties, the grade and five results the role is judged on. The role is locked, so every candidate is read against the same need.</p></div></div><div className="card" style={{flexDirection: "row", gap: "28px", alignItems: "flex-start", padding: "26px 30px"}}><span className="n" style={{width: "36px"}}>3</span><div className="st" style={{gap: "4px"}}><h3>Talk to each person</h3><p>Each candidate has one natural conversation, shaped to the role and to their own experience. Follow-up questions adapt to what they say.</p></div></div><div className="card" style={{flexDirection: "row", gap: "28px", alignItems: "flex-start", padding: "26px 30px"}}><span className="n" style={{width: "36px"}}>4</span><div className="st" style={{gap: "4px"}}><h3>Weigh the evidence</h3><p>Strengths, gaps and open points are kept apart. The report separates what the person said, what was confirmed and what the AI read into it.</p></div></div><div className="card" style={{flexDirection: "row", gap: "28px", alignItems: "flex-start", padding: "26px 30px"}}><span className="n" style={{width: "36px"}}>5</span><div className="st" style={{gap: "4px"}}><h3>Read the V-HINT Analysis</h3><p>Your leaders read one report, question it and decide.</p></div></div></div></section>
<section className="sec ink"><div className="w g2"><h2>No two companies are the same<br />No two reports are the same</h2><p className="lead">A V-HINT Analysis is made for one person and one job in one company. The same person applying to another company, or to another job in your own company, gets a different analysis, because the business need is different.</p></div></section>
<section className="sec"><div className="w st" style={{gap: "26px"}}><h2>From automating activities to applying intelligence</h2><p className="lead" style={{maxWidth: "820px"}}>Agentic AI describes how AI systems can act. Applied AI describes the purposeful application of AI to a real-world problem. Vivekium’s proposition is centred on the latter.</p><div className="tb"><table><tbody><tr><th style={{width: "50%"}}>Automation-led Agentic AI approach</th><th>Vivekium’s Applied AI approach</th></tr><tr><td style={{fontWeight: "400", color: "var(--text)"}}>Focuses on automating activities and workflows.</td><td className="v">Focuses on applying intelligence to organisational problems.</td></tr><tr><td style={{fontWeight: "400", color: "var(--text)"}}>Emphasises speed, productivity and process execution.</td><td className="v">Emphasises understanding people in the context of organisational needs.</td></tr><tr><td style={{fontWeight: "400", color: "var(--text)"}}>Connects tasks, tools and workflows.</td><td className="v">Connects relevant human evidence to meaningful organisational decisions.</td></tr></tbody></table></div></div></section>
<section className="sec pale"><div className="w st" style={{gap: "26px"}}><h2>Built for every grade from Entry Level to CXO</h2><p className="lead" style={{maxWidth: "820px"}}>The four parameters stay the same at every grade. What counts as strong evidence changes. A graduate is not read like a business head.</p><div className="tb card" style={{padding: "12px 20px"}}><table><tbody><tr><th style={{width: "17%"}}>Grade</th><th style={{width: "41%"}}>What the role carries</th><th>What the V-HINT Analysis looks for</th></tr><tr><td>Entry Level</td><td>Learning the work and delivering tasks under guidance</td><td>Foundations, ability to learn, reliability</td></tr><tr><td>Junior</td><td>Owning defined pieces of work and delivering on time</td><td>Skills in practice, quality of delivery, growth so far</td></tr><tr><td>Managerial</td><td>Delivering through a team</td><td>Execution, people leadership, results against targets</td></tr><tr><td>Senior</td><td>Owning a function’s results and decisions across teams</td><td>Depth in the function, judgement across teams, lasting improvement</td></tr><tr><td>Leadership</td><td>Setting direction and leading change across the organisation</td><td>Strategy, change delivered, influence, culture built</td></tr><tr><td>CXO</td><td>Leading the whole business with the Board</td><td>Judgement, growth, governance, fit with where the business is heading</td></tr></tbody></table></div><div><a className="btn" href="/demo">Book Demo</a></div></div></section>
    </div>
  );
}
