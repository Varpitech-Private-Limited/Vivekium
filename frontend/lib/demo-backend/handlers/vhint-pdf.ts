// Demo backend routes: the two V-HINT downloads, built in the browser
// (backend/app/api/vhint.py `_download`; the layout is ../pdf/vhint.ts, the
// same document as backend/app/services/vhint/pdf.py). Nothing leaves the
// browser.
import { getState } from "@/lib/demo-sim/store";
import { analysisPdf, qaPdf } from "../pdf/vhint";
import { file, refuse, route } from "../router";
import { requireSession } from "./auth";
import { demoReportAccess, demoVHintReport } from "./vhint";

const NOT_READY = "The V-HINT Analysis is not ready yet.";
const NO_PERMISSION = "You do not have permission to do this.";

function download(linkId: string, document: "analysis" | "qa") {
  const { user, capabilities } = requireSession();
  const holds = (capability: string) => capabilities.includes(capability) || capabilities.includes("*");
  // The Q and A is the detailed analysis, so a copy of it needs both permissions.
  const needed = ["download_reports", "view_candidate_reports", ...(document === "qa" ? ["view_detailed_analysis"] : [])];
  if (!needed.every(holds)) throw refuse(403, NO_PERMISSION);
  const report = demoVHintReport(linkId);
  if (!report) throw refuse(404, NOT_READY);
  const access = demoReportAccess(linkId);
  if (!access?.access.download_open) {
    throw refuse(403, access?.access.message ?? "The candidate consented to view-only access for this assessment.");
  }
  const state = getState();
  const context = {
    tenantName: state.companies.find((company) => company.id === user.tenant_id)?.name ?? "Vivekium customer",
    generatedAt: new Date(),
  };
  const bytes =
    document === "analysis"
      ? analysisPdf(report, holds("view_bgv_findings") ? access.bgv : null, context)
      : qaPdf(report, context);
  const name = report.candidate.name ?? "candidate";
  const safe = name.replace(/[^A-Za-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "") || "candidate";
  return file(new Blob([bytes as BlobPart], { type: "application/pdf" }), `v-hint-${document}-${safe}.pdf`, "application/pdf");
}

route("GET", "/api/v2/vhint/links/:id/pdf", ({ params }) => download(params.id, "analysis"));
route("GET", "/api/v2/vhint/links/:id/qa-pdf", ({ params }) => download(params.id, "qa"));
