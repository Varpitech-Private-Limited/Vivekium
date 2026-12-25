/* eslint-disable @next/next/no-img-element */
// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.
// The page is server rendered; only DemoCard runs in the browser.
import { DemoCard } from "./demo-card";

export function DemoPage() {
  return (
    <div className="vs page" id="p-demo">
      <section className="sec sl"><div className="w g2" style={{alignItems: "start"}}><div className="st"><h1>See Vivekium with a role of your own</h1><p className="lead">Bring one role you are filling now. In 30 minutes we will show how Vivekium reads it, and what your leaders would receive.</p><h3>What you can discuss</h3><ul><li>A product demonstration</li><li>Your own use case</li><li>A small pilot</li></ul><img alt="A leader joins a 30-minute video demo of Vivekium" src="/brand/drawings/demo-call.webp" width={1536} height={1024} style={{width: "100%", display: "block", borderRadius: "16px"}} /></div><DemoCard /></div></section>
    </div>
  );
}
