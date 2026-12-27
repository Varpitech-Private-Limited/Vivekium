// The demo's V-HINT Analysis in the 5.0 shape the product serves
// (lib/vhint-report-v14.ts). The sample people's findings are kept in the
// demo's own record (hiring-report.ts); this reads them into 5.0, word for word,
// and invents nothing: what the record never held is left empty or reads Not
// enough information, as an earlier report does on the server.
import type { Evidence, Likely as RecordedLikely, Match, ReportParameter, VHintReport as Recorded } from "@/lib/vhint-report";
import { isInterviewItem } from "@/lib/vhint-report";
import type { Grade, Item, ItemKind, Likely, Part, Proof, VHintReport } from "@/lib/vhint-report-v14";

const GRADE: Record<Match, Grade> = {
  "Highly Matching": "Very High",
  Matching: "High",
  "Partly Matching": "Medium",
  "Not Matching": "Low",
  "Not assessed": "Not enough information",
};

const MEANING: Record<Grade, string> = {
  "Very High": "Has done this alone, at this size, with a clear result.",
  High: "Has done this with a clear result, with some support or at a smaller size.",
  Medium: "Has done part of it, or gave a sound plan without having done it.",
  Low: "Asked clearly, with specific follow-ups, and still little or no proof.",
  "Not enough information": "Not asked, no specific follow-up, or a system problem. This is not a negative finding.",
};

const KIND: Record<string, ItemKind> = { "Must-have": "Must-have", "Nice-to-have": "Nice-to-have", Capabilities: "Capability" };

/** Seen in the conversation is Shown; only said by the candidate is Only stated; nothing is Not shown. */
function proofOf(grade: Grade, evidence: Evidence[]): Proof | null {
  if (grade === "Not enough information") return null;
  if (evidence.some(({ status }) => ["Observed in assessment", "Verified", "Document-supported", "Employer-reported"].includes(status))) return "Shown";
  return evidence.length ? "Only stated" : "Not shown";
}

const sourceOf = (evidence: Evidence[]): string => [...new Set(evidence.map(({ source }) => source))].join(", ");

function partOf(parameter: ReportParameter): Part {
  const items: Item[] = parameter.groups.flatMap((group) =>
    group.lines.map((line, index) => {
      const grade = GRADE[line.grade];
      return {
        key: `${group.key}-${index}`,
        name: line.name,
        kind: parameter.key === "job_requirements" ? (KIND[group.label] ?? "Area") : parameter.key === "performance_outcomes" ? "Agreed result" : "Area",
        group: group.key,
        grade,
        proof: proofOf(grade, line.evidence),
        source: sourceOf(line.evidence),
        remark: line.finding,
        reason: grade === "Not enough information" ? "Not asked" : null,
        reached: parameter.key === "performance_outcomes" ? (grade === "Not enough information" ? "Not clear" : grade === "Low" ? "Not reached" : "Reached") : null,
      };
    })
  );
  return {
    key: parameter.key,
    label: parameter.label,
    purpose: parameter.purpose,
    grade: GRADE[parameter.grade],
    groups: parameter.groups.map((group) => ({ key: group.key, label: group.label, grade: GRADE[group.grade] })),
    remark: parameter.remarks,
    quote: null,
    note: null,
    items,
    resume_claims: [],
    after_joining: null,
    questions: parameter.probes.slice(0, 5),
  };
}

/** Join and Stay rests on what the candidate said, so its proof is Only stated. */
const likely = (label: string, value: RecordedLikely): Likely => ({
  label,
  grade: value.grade,
  remark: value.remark,
  checks: value.checks.map(({ label: name, grade, reason }) => ({ label: name, grade, reason })),
  survey: value.survey || null,
  proof: value.grade === "Not enough information" ? null : "Only stated",
});

const REPLY: Record<string, "Replied" | "Waiting" | "Not asked"> = { Responded: "Replied", Replied: "Replied", Pending: "Waiting" };

export function toAnalysis(report: Recorded, stayYears: number): VHintReport {
  const { header, candidate, job, overall } = report;
  // Numbered in the order asked; a follow-up is a question of its own, as in the sample.
  const asked = report.transcript.sections.flatMap((section) =>
    section.items.flatMap((item) =>
      isInterviewItem(item)
        ? [
            { kind: section.label, question: item.question, answer: item.answer },
            ...(item.extra_question ? [{ kind: "Follow-up", question: item.extra_question, answer: item.extra_answer ?? "" }] : []),
          ]
        : [{ ref: item.reference ?? undefined, kind: item.reference ? "Join and Stay" : item.kind, question: item.question, answer: item.answer }]
    )
  );
  // A Join and Stay question keeps its own J number; a private answer shows only its topic.
  let main = 0;
  const items = asked.map((item: { ref?: string; kind: string; question: string; answer: string }) => {
    const topic = item.answer.match(/^Private answer\. Topic for discussion: (.*)\.$/)?.[1] ?? null;
    return {
      ref: item.ref ?? `Q${(main += 1)}`,
      kind: item.kind,
      mode: "",
      question: item.question,
      answer: topic ? null : item.answer || "No answer was given.",
      private_topic: topic,
    };
  });
  const replied = report.background.employers.filter((row) => REPLY[row.response] === "Replied").length;
  return {
    report_version: "5.0",
    earlier_format: report.from_earlier_assessment,
    header: {
      title: "V-HINT Analysis",
      company: header.company,
      legal_name: header.legal_name,
      confidentiality: "Strictly confidential. Not to be copied, shared or used without written consent.",
      report_date: header.report_date,
      candidate_reference: header.candidate_reference,
      job_reference: header.job_reference,
    },
    candidate: { name: candidate.name, headline: candidate.headline ?? `${job.title}. ${job.grade_level} level.` },
    job: {
      employer: job.employer,
      title: job.title,
      level: job.grade_level,
      assessed_at: null,
      location: job.location,
      reporting_to: job.reporting_line,
      pay: job.compensation,
      joining: job.joining_requirement,
    },
    scale: {
      note: "Agreed before the first candidate. The same meaning is used for everyone in this job. Beside each grade you will see the proof level: Shown, Only stated or Not shown.",
      rows: (Object.keys(MEANING) as Grade[]).map((grade) => ({ grade, meaning: MEANING[grade] })),
    },
    summary: {
      overall: GRADE[overall.grade],
      parts: report.parameters.map(({ key, label, grade }) => ({ key, label, grade: GRADE[grade] })),
      remark: overall.narrative,
      strengths: overall.strengths.slice(0, 3),
      confirm: [...overall.focus, ...overall.gaps].slice(0, 3),
      missing_note: overall.must_have_note,
      coverage_note: null,
    },
    parts: report.parameters.map(partOf),
    join_stay: {
      note: "Based on what the candidate told us. The employer chooses the number of years.",
      join: likely("Likely to join", report.joining),
      stay: likely(`Likely to stay for ${stayYears} years`, report.stay),
      questions: [...report.joining.questions, ...report.stay.questions].slice(0, 5),
    },
    expects_offers: [],
    first_90_days: [],
    background: {
      status: report.background.employers.length ? `${replied} of ${report.background.employers.length} replied` : report.background.status,
      employers: report.background.employers.map((row, index) => ({
        employer: row.employer,
        present: index === 0 && /present|current/i.test(row.period),
        reply: REPLY[row.response] ?? "Not asked",
        period: row.period,
        title: row.title,
        pay: row.compensation,
        education: row.education,
        address: row.address,
        identity: row.identity,
      })),
      remark: "",
      note: "\u201cNot reported\u201d means the employer gave no answer. It does not mean a problem.",
    },
    conversation_notes: {
      note: "Facts only. They do not change any grade, and they are not proof of anything by themselves.",
      facts: [],
      remark: "",
      identity: "Identity: to be checked by the employer at the first meeting",
      conduct: report.transcript.conduct_note ?? null,
    },
    clarity: null,
    questions_answers: {
      note: report.transcript.note,
      items,
    },
  };
}
