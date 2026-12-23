// Demo backend route: the one V-HINT download, built in the browser
// (backend/app/api/vhint.py `get_pdf`; the layout is ../pdf/vhint.ts, the same
// document as backend/app/services/vhint/pdf.py). Nothing leaves the browser.
import { getState } from "@/lib/demo-sim/store";
import { vhintPdf } from "../pdf/vhint";
import { file, refuse, route } from "../router";
import { requireSession } from "./auth";
import { mayOn } from "./jobs-shared";
import { demoReportAccess, demoVHintReport } from "./vhint";
import { me } from "./workspace-shared";

const part = (text: string) => text.replace(/[^\p{L}\p{N}_-]+/gu, "-").replace(/^-+|-+$/g, "");

route("GET", "/api/v2/vhint/links/:id/pdf", ({ params }) => {
  requireSession();
  const state = getState();
  const member = me();
  if (!mayOn(state, member, params.id, "download_reports") || !mayOn(state, member, params.id, "view_candidate_reports")) throw refuse(403, "You do not have permission to do this.");
  const report = demoVHintReport(params.id);
  if (!report) throw refuse(404, "The V-HINT Analysis is not ready yet.");
  const access = demoReportAccess(params.id)?.access;
  if (!access?.download_open) throw refuse(403, access?.message ?? "The candidate has not agreed to a downloaded copy of this report.");
  const at = new Date(report.header.report_date);
  const stamp = [at.getFullYear(), at.getMonth() + 1, at.getDate()].map((value) => String(value).padStart(2, "0")).join("");
  const name = `Vivekium_VHINT_${part(report.candidate.name)}_${report.header.job_reference}_${stamp}.pdf`;
  return file(new Blob([vhintPdf(report) as BlobPart], { type: "application/pdf" }), name, "application/pdf");
});
