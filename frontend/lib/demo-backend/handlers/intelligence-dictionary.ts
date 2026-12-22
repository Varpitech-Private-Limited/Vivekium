// Generated from the backend's own tables (intelligence_dictionary, intelligence_config,
// intelligence_cost, hiring_pipeline), so the demo names and explains every measure exactly
// as the product does. Data only. Regenerate rather than edit by hand.
import type { FormFieldSpec } from "@/lib/schema-form";

export interface DictInput { label: string; source: string; entered_by: string; kind: string | null }
export interface DictMetric {
  id: string; section: string; title: string; unit: "count" | "percent" | "days" | "hours" | "money" | "words";
  definition: string; purpose: string; formula: string; inputs: DictInput[]; rules: string[];
  shape: string; segment: string; empty: string; empty_reason: string; words: string[]; needs: string[];
  status: string | null; reason: string | null; missing_label: string | null; relation: string | null; measurable: boolean;
}
export interface DictKind { kind: string; label: string; description: string; fields: FormFieldSpec[]; period_required: boolean; missing_reason: string; scope: string[]; unlocks: string[] }

export const CALCULATION_VERSION = "1";
export const SECTIONS: { key: string; number: number; title: string; question: string }[] = [{"key": "demand", "number": 1, "title": "Hiring Demand & Fulfilment", "question": "How many people were approved, and how many have joined?"}, {"key": "speed", "number": 2, "title": "Hiring Speed & Efficiency", "question": "How long does each step take?"}, {"key": "cost", "number": 3, "title": "Hiring Cost & Economics", "question": "What does hiring cost, and is it within budget?"}, {"key": "funnel", "number": 4, "title": "Hiring Funnel Effectiveness", "question": "Where do applications move forward, and where do they stop?"}, {"key": "quality", "number": 5, "title": "Hiring Quality & Outcomes", "question": "Were the right people hired, and did they stay?"}, {"key": "team", "number": 6, "title": "Hiring Team Performance & Accountability", "question": "Who is waiting for whom?"}, {"key": "governance", "number": 7, "title": "Hiring Governance & Requirement Effectiveness", "question": "Were requirements complete, approved and kept?"}];
export const METRICS: DictMetric[] = [
 {
  "id": "approved_positions",
  "section": "demand",
  "title": "Approved positions",
  "unit": "count",
  "definition": "The number of positions on approved requisitions. Positions, not requisitions.",
  "purpose": "Shows how much hiring the business has asked for.",
  "formula": "Sum of approved positions on requisitions approved in the period",
  "inputs": [
   {
    "label": "Number of approved positions",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Requisition approval date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Each approved position is tracked on its own, so a requisition can be partly filled.",
   "Cancelled positions stay in this count and are shown separately."
  ],
  "shape": "count",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": "Number of approved positions",
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "filled_positions",
  "section": "demand",
  "title": "Filled positions",
  "unit": "count",
  "definition": "Approved positions with a confirmed joiner.",
  "purpose": "Shows how much of the demand has been met.",
  "formula": "Count of positions with an actual joining date",
  "inputs": [
   {
    "label": "Number of approved positions",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Each approved position is tracked on its own, so a requisition can be partly filled."
  ],
  "shape": "count",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "open_positions",
  "section": "demand",
  "title": "Open positions",
  "unit": "count",
  "definition": "Approved positions still to be filled.",
  "purpose": "Shows the hiring that remains.",
  "formula": "Approved positions minus filled, cancelled and formally closed positions",
  "inputs": [
   {
    "label": "Number of approved positions",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Position cancelled or closed",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Each approved position is tracked on its own, so a requisition can be partly filled."
  ],
  "shape": "count",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": "Number of approved positions",
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "cancelled_positions",
  "section": "demand",
  "title": "Cancelled and closed positions",
  "unit": "count",
  "definition": "Positions cancelled, or closed without being filled, with the reason given.",
  "purpose": "Shows demand that went away and why.",
  "formula": "Count of positions cancelled or formally closed unfilled",
  "inputs": [
   {
    "label": "Position cancelled or closed",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "They are not open positions, and their reasons are kept."
  ],
  "shape": "count",
  "segment": "status",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "fulfilment_rate",
  "section": "demand",
  "title": "Fulfilment rate",
  "unit": "percent",
  "definition": "The share of approved positions that have been filled.",
  "purpose": "Shows whether hiring keeps up with demand.",
  "formula": "Filled positions ÷ approved positions × 100",
  "inputs": [
   {
    "label": "Number of approved positions",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Each approved position is tracked on its own, so a requisition can be partly filled."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Filled",
   "Not filled"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": "Number of approved positions",
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "open_position_ageing",
  "section": "demand",
  "title": "Open position ageing",
  "unit": "days",
  "definition": "How long each open position has waited since its requisition was approved.",
  "purpose": "Shows which demand has waited longest.",
  "formula": "Today minus requisition approval date, for each open position",
  "inputs": [
   {
    "label": "Requisition approval date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "A reopened requisition keeps its original approval date.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No position is open.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "demand_change",
  "section": "demand",
  "title": "Demand change",
  "unit": "count",
  "definition": "How the number of approved positions moved after approval.",
  "purpose": "Shows whether demand grew or shrank.",
  "formula": "Revised approved positions minus original approved positions",
  "inputs": [
   {
    "label": "Number of approved positions",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Approved requirement baseline",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Only requisitions whose original count was recorded at approval."
  ],
  "shape": "sum",
  "segment": "job",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved with a position count yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "demand_change_rate",
  "section": "demand",
  "title": "Demand change rate",
  "unit": "percent",
  "definition": "The change in approved positions as a share of the original count.",
  "purpose": "Shows how stable workforce plans are.",
  "formula": "(Revised approved positions minus original) ÷ original approved positions × 100",
  "inputs": [
   {
    "label": "Number of approved positions",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Approved requirement baseline",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Only requisitions whose original count was recorded at approval."
  ],
  "shape": "ratio",
  "segment": "job",
  "empty": "not_applicable",
  "empty_reason": "No requisition has been approved with a position count.",
  "words": [
   "Changed",
   "Unchanged"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "time_to_fill",
  "section": "speed",
  "title": "Time to fill",
  "unit": "days",
  "definition": "Days from requisition approval to the day the person actually joined, for each filled position.",
  "purpose": "Shows whether positions are filled as fast as the business needs.",
  "formula": "Actual joining date minus requisition approval date",
  "inputs": [
   {
    "label": "Requisition approval date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Time to fill targets",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "time_target"
   }
  ],
  "rules": [
   "Counts positions joined in the selected period.",
   "Ends on the joining date, never on the offer or its acceptance.",
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "Nobody has joined yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "slots",
  "measurable": true
 },
 {
  "id": "open_requisition_age",
  "section": "speed",
  "title": "Open requisition age",
  "unit": "days",
  "definition": "How long requisitions with an open position have been open.",
  "purpose": "Shows which jobs need attention first.",
  "formula": "Today minus requisition approval date, for requisitions with an open position",
  "inputs": [
   {
    "label": "Requisition approval date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "A reopened requisition keeps its original approval date."
  ],
  "shape": "duration",
  "segment": "job",
  "empty": "not_applicable",
  "empty_reason": "No requisition is open.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "time_to_hire",
  "section": "speed",
  "title": "Time to hire",
  "unit": "days",
  "definition": "Days from the application being added to the job to the offer being accepted.",
  "purpose": "Shows how quickly a candidate is secured.",
  "formula": "Offer acceptance date minus application date",
  "inputs": [
   {
    "label": "Application added to the job",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Offer acceptance date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Starts when the application was added to this job, not at the person's first contact with Vivekium.",
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No offer has been accepted yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": "Offer acceptance date",
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "time_to_shortlist",
  "section": "speed",
  "title": "Time to shortlist",
  "unit": "days",
  "definition": "Days from the application being added to its first shortlist decision.",
  "purpose": "Shows how quickly good applications are recognised.",
  "formula": "First shortlist date minus application date",
  "inputs": [
   {
    "label": "Application added to the job",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Shortlist decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No application has been shortlisted yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "time_to_interview",
  "section": "speed",
  "title": "Time to interview",
  "unit": "days",
  "definition": "Days from the shortlist decision to the first completed interview.",
  "purpose": "Shows whether interviews keep up with shortlisting.",
  "formula": "First completed interview date minus shortlist date",
  "inputs": [
   {
    "label": "Shortlist decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Interview completed",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No interview has been completed yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "interview_decision_turnaround",
  "section": "speed",
  "title": "Interview decision turnaround",
  "unit": "hours",
  "definition": "Hours from the last interview to the selection or rejection decision.",
  "purpose": "Shows how long candidates wait after interviewing.",
  "formula": "Decision time minus completion time of the final interview",
  "inputs": [
   {
    "label": "Interview completed",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Selection decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No decision has followed an interview yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "offer_approval_turnaround",
  "section": "speed",
  "title": "Offer approval turnaround",
  "unit": "hours",
  "definition": "Hours from asking for an offer to be approved to the approval.",
  "purpose": "Shows whether approvals delay offers.",
  "formula": "Offer approval time minus offer approval request time",
  "inputs": [
   {
    "label": "Offer approval requested and decided",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No offer approval has been completed yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "offer_release_turnaround",
  "section": "speed",
  "title": "Offer release turnaround",
  "unit": "hours",
  "definition": "Hours from the offer being approved to it being sent.",
  "purpose": "Shows how quickly an approved offer goes out.",
  "formula": "Offer sent time minus offer approved time",
  "inputs": [
   {
    "label": "Offer approval requested and decided",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Offer sent",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No approved offer has been sent yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "offer_to_joining",
  "section": "speed",
  "title": "Offer to joining",
  "unit": "days",
  "definition": "Days from the offer being accepted to the actual joining date.",
  "purpose": "Shows how long accepted candidates take to start.",
  "formula": "Actual joining date minus offer acceptance date",
  "inputs": [
   {
    "label": "Offer acceptance date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No accepted offer has led to a joining yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": "Offer acceptance date",
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "stage_turnaround",
  "section": "speed",
  "title": "Stage turnaround",
  "unit": "days",
  "definition": "How long applications stay in each stage.",
  "purpose": "Shows which stage slows hiring down.",
  "formula": "Stage exit date minus stage entry date, for each stage",
  "inputs": [
   {
    "label": "Stage entry and exit times",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Time on hold stays with the stage it paused.",
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "stage",
  "empty": "waiting",
  "empty_reason": "No application has left a stage yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "stages",
  "measurable": true
 },
 {
  "id": "sla_compliance",
  "section": "speed",
  "title": "Deadlines met",
  "unit": "percent",
  "definition": "The share of assigned actions completed by their due time.",
  "purpose": "Shows whether work moves on time.",
  "formula": "Actions completed on or before their due time ÷ actions due in the period × 100",
  "inputs": [
   {
    "label": "Action deadlines",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "action_sla"
   },
   {
    "label": "Owner of each action when it was due",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "An action belongs to whoever held it when it was due; reassignments are kept.",
   "An action cancelled before it was due is not counted."
  ],
  "shape": "ratio",
  "segment": "action",
  "empty": "waiting",
  "empty_reason": "No action has come due yet.",
  "words": [
   "On time",
   "Late"
  ],
  "needs": [
   "action_sla"
  ],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "internal_recruitment_cost",
  "section": "cost",
  "title": "Internal recruitment cost",
  "unit": "money",
  "definition": "The part of the recruitment team's employment cost spent on these jobs.",
  "purpose": "Shows what the team's own time costs.",
  "formula": "Team employment cost for the period × share of time on recruitment × share allocated to the selected jobs",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   }
  ],
  "rules": [
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "Amounts follow their start and end dates; part of a month counts by its days.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "external_recruitment_cost",
  "section": "cost",
  "title": "External recruitment cost",
  "unit": "money",
  "definition": "Agency, portal, advertising, assessment, verification, referral and other outside costs.",
  "purpose": "Shows what is paid to others.",
  "formula": "Agency fees + portal and advertising + assessment + verification + referral + other expenses",
  "inputs": [
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   }
  ],
  "rules": [
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "Assessments and verifications are priced from their charge, unless an actual expense for that job was recorded; never both.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "category",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "total_recruitment_cost",
  "section": "cost",
  "title": "Total recruitment cost",
  "unit": "money",
  "definition": "Internal and external recruitment cost together.",
  "purpose": "Shows the full cost of hiring.",
  "formula": "Internal recruitment cost + external recruitment cost",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   }
  ],
  "rules": [
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "cost_per_hire",
  "section": "cost",
  "title": "Cost per hire",
  "unit": "money",
  "definition": "Recruitment cost of the requisitions that produced joiners, for each person who joined.",
  "purpose": "Shows what one hire costs.",
  "formula": "Recruitment cost of requisitions with a joiner in the period ÷ joiners in the period",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Costs and joiners both come from the selected period.",
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "With no joiner it does not apply; it is never zero.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "agency_cost_per_hire",
  "section": "cost",
  "title": "Agency cost per hire",
  "unit": "money",
  "definition": "Agency fees for each person hired through an agency.",
  "purpose": "Shows what an agency hire costs.",
  "formula": "Agency fees recorded for agency joiners ÷ agency joiners",
  "inputs": [
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "A joiner is an agency joiner when an agency fee names their application.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "department_cost_per_hire",
  "section": "cost",
  "title": "Department cost per hire",
  "unit": "money",
  "definition": "Cost per hire, for each department.",
  "purpose": "Shows where hiring costs most.",
  "formula": "Recruitment cost of the department's requisitions with a joiner ÷ the department's joiners",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Costs and joiners both come from the selected period.",
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "budget_variance",
  "section": "cost",
  "title": "Budget variance",
  "unit": "money",
  "definition": "How far actual recruitment cost is above or below the approved budget.",
  "purpose": "Shows whether hiring stays within its budget.",
  "formula": "Actual recruitment cost minus approved recruitment budget",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   },
   {
    "label": "Approved recruitment budget",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Planned, approved, committed and actual amounts are kept apart and never added together.",
   "Compares only requisitions that have an approved budget.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "series",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "budget_utilisation",
  "section": "cost",
  "title": "Budget used",
  "unit": "percent",
  "definition": "The share of the approved recruitment budget spent.",
  "purpose": "Shows how much budget is left.",
  "formula": "Actual recruitment cost ÷ approved recruitment budget × 100",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   },
   {
    "label": "Approved recruitment budget",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Planned, approved, committed and actual amounts are kept apart and never added together.",
   "Compares only requisitions that have an approved budget.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "job",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "sourcing_channel_cost",
  "section": "cost",
  "title": "Sourcing channel cost",
  "unit": "money",
  "definition": "Recruitment cost by the channel it was spent on.",
  "purpose": "Shows where sourcing money goes.",
  "formula": "Cost paid for the channel + its share of the remaining cost",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   },
   {
    "label": "Source channel of each application",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "Cost not tied to a channel is shared by the applications each channel brought.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "channel",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "sourcing_channel_cost_per_hire",
  "section": "cost",
  "title": "Sourcing channel cost per hire",
  "unit": "money",
  "definition": "Cost of each channel for every person it brought who joined.",
  "purpose": "Shows which channels are worth it.",
  "formula": "Sourcing channel cost ÷ joiners from that channel",
  "inputs": [
   {
    "label": "Recruitment team cost",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_team_cost"
   },
   {
    "label": "Recruitment time",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "recruitment_time_allocation"
   },
   {
    "label": "How recruitment team cost is shared",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "shared_cost_allocation"
   },
   {
    "label": "Recruitment expenses",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   },
   {
    "label": "Job portal subscriptions",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "job_portal_subscription"
   },
   {
    "label": "Common advertising",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "common_advertising"
   },
   {
    "label": "Assessment charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "assessment_charge"
   },
   {
    "label": "Background verification charges",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "bgv_charge"
   },
   {
    "label": "Source channel of each application",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Costs and joiners both come from the selected period.",
   "A shared cost is divided once, by its one method, across every job of the company, then filtered.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "channel",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "cost_of_vacancy",
  "section": "cost",
  "title": "Cost of vacancy",
  "unit": "money",
  "definition": "The approved contribution lost while positions stayed empty, with any temporary cover.",
  "purpose": "Shows the price of not hiring.",
  "formula": "Approved daily contribution loss × vacancy days + temporary cover",
  "inputs": [
   {
    "label": "Cost of a vacancy",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "vacancy_assumption"
   },
   {
    "label": "Requisition approval date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts positions approved in the period, from approval to joining, closing or today.",
   "Revenue per employee is never used in place of an approved contribution loss.",
   "Budgeted CTC is compensation and is never part of recruitment cost."
  ],
  "shape": "cost",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": null,
  "measurable": true
 },
 {
  "id": "applications_received",
  "section": "funnel",
  "title": "Applications received",
  "unit": "count",
  "definition": "Applications added to the selected jobs. Applications, not people.",
  "purpose": "Shows how much interest the jobs attract.",
  "formula": "Count of applications added in the period",
  "inputs": [
   {
    "label": "Application added to the job",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "count",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No application has been received yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "shortlist_rate",
  "section": "funnel",
  "title": "Shortlist rate",
  "unit": "percent",
  "definition": "The share of applications that were shortlisted.",
  "purpose": "Shows how well applicants match the job.",
  "formula": "Applications shortlisted ÷ applications received × 100",
  "inputs": [
   {
    "label": "Application added to the job",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Shortlist decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No application was received.",
  "words": [
   "Shortlisted",
   "Not shortlisted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "interview_rate",
  "section": "funnel",
  "title": "Interview rate",
  "unit": "percent",
  "definition": "The share of shortlisted applications with a completed interview.",
  "purpose": "Shows whether shortlisted people are actually met.",
  "formula": "Shortlisted applications with a completed interview ÷ applications shortlisted × 100",
  "inputs": [
   {
    "label": "Shortlist decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Interview completed",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No application was shortlisted.",
  "words": [
   "Interviewed",
   "Not interviewed"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "interview_to_selection_rate",
  "section": "funnel",
  "title": "Interview to selection rate",
  "unit": "percent",
  "definition": "The share of interviewed applications that were selected.",
  "purpose": "Shows how selective interviews are.",
  "formula": "Applications selected ÷ applications with a completed interview × 100",
  "inputs": [
   {
    "label": "Interview completed",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Selection decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No application was interviewed.",
  "words": [
   "Selected",
   "Not selected"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "offer_rate",
  "section": "funnel",
  "title": "Offer rate",
  "unit": "percent",
  "definition": "The share of selected applications that received an offer.",
  "purpose": "Shows whether selections turn into offers.",
  "formula": "Offers sent ÷ applications selected × 100",
  "inputs": [
   {
    "label": "Selection decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Offer sent",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No application was selected.",
  "words": [
   "Offer sent",
   "No offer sent"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "offer_acceptance_rate",
  "section": "funnel",
  "title": "Offer acceptance rate",
  "unit": "percent",
  "definition": "The share of offers that were accepted.",
  "purpose": "Shows whether offers are attractive.",
  "formula": "Offers accepted ÷ offers sent × 100",
  "inputs": [
   {
    "label": "Offer sent",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Offer acceptance date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No offer was sent.",
  "words": [
   "Accepted",
   "Not accepted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "offer_to_join_rate",
  "section": "funnel",
  "title": "Offer to join rate",
  "unit": "percent",
  "definition": "The share of offers that ended in a joining.",
  "purpose": "Shows how many offers become colleagues.",
  "formula": "Actual joiners ÷ offers sent × 100",
  "inputs": [
   {
    "label": "Offer sent",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No offer was sent.",
  "words": [
   "Joined",
   "Not joined"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "accepted_offer_to_join_rate",
  "section": "funnel",
  "title": "Accepted offer to join rate",
  "unit": "percent",
  "definition": "The share of accepted offers that ended in a joining.",
  "purpose": "Shows how many accepted candidates drop out.",
  "formula": "Actual joiners with an accepted offer ÷ offers accepted × 100",
  "inputs": [
   {
    "label": "Offer acceptance date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added that never became an application is not counted. One person cannot apply twice to one job."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "not_applicable",
  "empty_reason": "No offer was accepted.",
  "words": [
   "Joined",
   "Not joined"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "stage_drop_off_rate",
  "section": "funnel",
  "title": "Stage drop-off rate",
  "unit": "percent",
  "definition": "The share of applications that left a stage without moving forward.",
  "purpose": "Shows where candidates are lost.",
  "formula": "Applications leaving a stage without progress ÷ applications entering it × 100",
  "inputs": [
   {
    "label": "Stage entry and exit times",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "An application still in a stage has entered it and has not dropped off."
  ],
  "shape": "ratio",
  "segment": "stage",
  "empty": "not_applicable",
  "empty_reason": "No application entered a stage.",
  "words": [
   "Left without progress",
   "Moved forward or still there"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "stages",
  "measurable": true
 },
 {
  "id": "stage_conversion_rate",
  "section": "funnel",
  "title": "Stage conversion rate",
  "unit": "percent",
  "definition": "The share of applications that moved from a stage to a later one.",
  "purpose": "Shows which stages work.",
  "formula": "Applications moving to a later stage ÷ applications entering the stage × 100",
  "inputs": [
   {
    "label": "Stage entry and exit times",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications."
  ],
  "shape": "ratio",
  "segment": "stage",
  "empty": "not_applicable",
  "empty_reason": "No application entered a stage.",
  "words": [
   "Moved forward",
   "Did not move forward"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "stages",
  "measurable": true
 },
 {
  "id": "diversity_funnel",
  "section": "funnel",
  "title": "Diversity through the funnel",
  "unit": "percent",
  "definition": "How different groups move through hiring.",
  "purpose": "Would show whether hiring is fair.",
  "formula": "Not calculated.",
  "inputs": [
   {
    "label": "Voluntary demographic data",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   }
  ],
  "rules": [],
  "shape": "fixed",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": "not_measurable",
  "reason": "Vivekium does not collect demographic attributes and never infers them.",
  "missing_label": null,
  "relation": null,
  "measurable": false
 },
 {
  "id": "vhint_overall_result",
  "section": "quality",
  "title": "V-HINT overall result",
  "unit": "words",
  "definition": "How many analysed applications received each overall V-HINT word.",
  "purpose": "Shows how well candidates fit the jobs.",
  "formula": "Count of V-HINT Analyses by overall word",
  "inputs": [
   {
    "label": "V-HINT Analysis",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Uses the V-HINT engine's own words. No score is shown and nothing is averaged.",
   "The latest Analysis of each application. Analyses are deleted 30 days after a job closes."
  ],
  "shape": "words",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No V-HINT Analysis has been written yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "analyses",
  "measurable": false
 },
 {
  "id": "vhint_parameter_result",
  "section": "quality",
  "title": "V-HINT parameter results",
  "unit": "words",
  "definition": "How many analysed applications received each word, for each V-HINT parameter.",
  "purpose": "Shows which part of the requirement candidates meet.",
  "formula": "Count of V-HINT Analyses by parameter word",
  "inputs": [
   {
    "label": "V-HINT Analysis",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Uses the V-HINT engine's own words. No score is shown and nothing is averaged.",
   "The latest Analysis of each application."
  ],
  "shape": "words",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No V-HINT Analysis has been written yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "parameters",
  "measurable": false
 },
 {
  "id": "joining_prediction_accuracy",
  "section": "quality",
  "title": "Joining prediction accuracy",
  "unit": "percent",
  "definition": "How often the V-HINT joining word matched what the candidate then did.",
  "purpose": "Shows whether the prediction can be relied on.",
  "formula": "Correct joining predictions ÷ predictions with a known joining outcome × 100",
  "inputs": [
   {
    "label": "V-HINT Analysis",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Prediction words",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "prediction_rule"
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts only offers that ended in a joining or a refusal. An offer the company withdrew says nothing about the candidate.",
   "A prediction is never treated as a result."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No predicted candidate has a known joining outcome yet.",
  "words": [
   "Correct",
   "Incorrect"
  ],
  "needs": [
   "prediction_rule:joining"
  ],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "predictions",
  "measurable": true
 },
 {
  "id": "stay_prediction_accuracy",
  "section": "quality",
  "title": "Stay prediction accuracy",
  "unit": "percent",
  "definition": "How often the V-HINT staying word matched whether the person stayed.",
  "purpose": "Shows whether the prediction can be relied on.",
  "formula": "Correct stay predictions ÷ predictions with a known stay or exit outcome × 100",
  "inputs": [
   {
    "label": "V-HINT Analysis",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Prediction words",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "prediction_rule"
   },
   {
    "label": "Early attrition windows",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "outcome_window"
   },
   {
    "label": "Post-joining outcome",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Counts only joiners who completed the first attrition window and whose outcome HR has recorded.",
   "A person still inside the window is not counted either way."
  ],
  "shape": "ratio",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No predicted joiner has completed the window with a recorded outcome yet.",
  "words": [
   "Correct",
   "Incorrect"
  ],
  "needs": [
   "prediction_rule:stay",
   "outcome_window"
  ],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "predictions",
  "measurable": true
 },
 {
  "id": "early_attrition_rate",
  "section": "quality",
  "title": "Early attrition rate",
  "unit": "percent",
  "definition": "The share of joiners who left within the first attrition window.",
  "purpose": "Shows whether new hires stay.",
  "formula": "Joiners who left within the window ÷ joiners who completed the window × 100",
  "inputs": [
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Early attrition windows",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "outcome_window"
   },
   {
    "label": "Post-joining outcome",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Counts only joiners whose whole window has passed.",
   "The main figure uses your shortest window; the breakdown shows each one."
  ],
  "shape": "ratio",
  "segment": "window",
  "empty": "waiting",
  "empty_reason": "No joiner has completed the window yet.",
  "words": [
   "Left early",
   "Not recorded as leaving"
  ],
  "needs": [
   "outcome_window"
  ],
  "status": null,
  "reason": null,
  "missing_label": "Post-joining outcome",
  "relation": "joiners",
  "measurable": true
 },
 {
  "id": "quality_of_hire",
  "section": "quality",
  "title": "Quality of hire",
  "unit": "percent",
  "definition": "A weighted measure of how well new hires perform after joining.",
  "purpose": "Would show the lasting value of hiring.",
  "formula": "Not calculated.",
  "inputs": [
   {
    "label": "Performance, probation and ramp-up results",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   },
   {
    "label": "Approved weights",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   }
  ],
  "rules": [],
  "shape": "fixed",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": "needs_external_data",
  "reason": "Needs post-joining performance, probation and ramp-up results, and approved weights. Vivekium holds none of them.",
  "missing_label": null,
  "relation": null,
  "measurable": false
 },
 {
  "id": "candidate_nps",
  "section": "quality",
  "title": "Candidate experience score",
  "unit": "count",
  "definition": "How likely candidates are to recommend the company.",
  "purpose": "Would show how candidates feel about the process.",
  "formula": "Not calculated.",
  "inputs": [
   {
    "label": "Candidate survey",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   }
  ],
  "rules": [],
  "shape": "fixed",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": "not_measurable",
  "reason": "Vivekium has no candidate survey.",
  "missing_label": null,
  "relation": null,
  "measurable": false
 },
 {
  "id": "stakeholder_sla_compliance",
  "section": "team",
  "title": "Deadlines met by stakeholder",
  "unit": "percent",
  "definition": "The share of actions each person completed by the due time.",
  "purpose": "Shows where support is needed. It is workflow accountability, not a rating.",
  "formula": "Actions the stakeholder completed on or before their due time ÷ actions due while they held them × 100",
  "inputs": [
   {
    "label": "Action deadlines",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "action_sla"
   },
   {
    "label": "Owner of each action when it was due",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "An action belongs to whoever held it when it was due; reassignments are kept.",
   "An action cancelled before it was due is not counted."
  ],
  "shape": "ratio",
  "segment": "stakeholder",
  "empty": "waiting",
  "empty_reason": "No action has come due yet.",
  "words": [
   "On time",
   "Late"
  ],
  "needs": [
   "action_sla"
  ],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "profile_review_turnaround",
  "section": "team",
  "title": "Profile review turnaround",
  "unit": "hours",
  "definition": "Hours from a profile being available to its first review decision.",
  "purpose": "Shows how long applicants wait for an answer.",
  "formula": "First review decision time minus the time the profile was available",
  "inputs": [
   {
    "label": "Application added to the job",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "First review decision",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No profile has been reviewed yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "interview_feedback_turnaround",
  "section": "team",
  "title": "Interview feedback turnaround",
  "unit": "hours",
  "definition": "Hours from an interview ending to its feedback being submitted.",
  "purpose": "Shows whether interviewers respond in time.",
  "formula": "Feedback submitted time minus interview completion time",
  "inputs": [
   {
    "label": "Interview completed",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Feedback submitted",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "stakeholder",
  "empty": "waiting",
  "empty_reason": "No interview feedback has been submitted yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "approval_turnaround",
  "section": "team",
  "title": "Approval turnaround",
  "unit": "hours",
  "definition": "Hours from an approval being asked for to its decision.",
  "purpose": "Shows whether approvals hold work up.",
  "formula": "Approval decision time minus approval request time",
  "inputs": [
   {
    "label": "Approval requested and decided",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing.",
   "A step that ends before it starts is left out and reported as a data exception."
  ],
  "shape": "duration",
  "segment": "stakeholder",
  "empty": "waiting",
  "empty_reason": "No approval has been decided yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "overdue_actions",
  "section": "team",
  "title": "Overdue actions",
  "unit": "count",
  "definition": "Pending actions past their due time.",
  "purpose": "Shows what needs attention now.",
  "formula": "Count of pending actions whose due time has passed",
  "inputs": [
   {
    "label": "Action deadlines",
    "source": "Central HR Configuration",
    "entered_by": "HR",
    "kind": "action_sla"
   },
   {
    "label": "Owner of each action when it was due",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts what is pending now, whatever the selected period.",
   "Shown against whoever holds the action today."
  ],
  "shape": "count",
  "segment": "stakeholder",
  "empty": "not_applicable",
  "empty_reason": "No action with a due time is pending.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [
   "action_sla"
  ],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "stakeholder_waiting_time",
  "section": "team",
  "title": "Stakeholder waiting time",
  "unit": "hours",
  "definition": "Total time the next step was waiting on each person.",
  "purpose": "Shows where work queues up.",
  "formula": "Sum of the time each action was pending with the stakeholder",
  "inputs": [
   {
    "label": "Owner of each action when it was due",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Each person's own intervals only; a reassigned action counts for each holder's part.",
   "Paused, withdrawn and cancelled intervals are left out."
  ],
  "shape": "sum",
  "segment": "stakeholder",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "recruiter_active_requisitions",
  "section": "team",
  "title": "Recruiter workload: active requisitions",
  "unit": "count",
  "definition": "Open requisitions assigned to each recruiter.",
  "purpose": "Shows how work is spread.",
  "formula": "Count of active requisitions assigned",
  "inputs": [
   {
    "label": "Recruiter assigned to the job",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "What is assigned now, whatever the selected period.",
   "Shown beside open applications, never added to them."
  ],
  "shape": "count",
  "segment": "stakeholder",
  "empty": "not_applicable",
  "empty_reason": "No requisition is open.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "recruiters",
  "measurable": true
 },
 {
  "id": "recruiter_open_applications",
  "section": "team",
  "title": "Recruiter workload: open applications",
  "unit": "count",
  "definition": "Applications waiting for a recruiter's next step.",
  "purpose": "Shows how much work is waiting.",
  "formula": "Count of pending actions held by a recruiter",
  "inputs": [
   {
    "label": "Owner of each action when it was due",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "What is pending now, whatever the selected period.",
   "Shown beside requisitions, never added to them."
  ],
  "shape": "count",
  "segment": "stakeholder",
  "empty": "not_applicable",
  "empty_reason": "No application is waiting for anybody.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "actions",
  "measurable": true
 },
 {
  "id": "recruiter_delivery",
  "section": "team",
  "title": "Recruiter delivery",
  "unit": "count",
  "definition": "What happened to the applications on each recruiter's requisitions, up to people joined.",
  "purpose": "Shows progress side by side. It is not a rating.",
  "formula": "Counts of requisitions, reviews, shortlists, interviews, offers and joiners for the same applications",
  "inputs": [
   {
    "label": "Owner of each action when it was due",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Stage entry and exit times",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Actual joining date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts applications added to a job in the selected period; both halves of the rate use the same applications. A person who applies to three jobs is three applications.",
   "The main figure is joiners. No combined score is made."
  ],
  "shape": "count",
  "segment": "stakeholder",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "apps",
  "measurable": true
 },
 {
  "id": "interviewer_calibration",
  "section": "team",
  "title": "Interviewer calibration",
  "unit": "percent",
  "definition": "Whether interviewers judge alike.",
  "purpose": "Would show whether interview standards are even.",
  "formula": "Not calculated.",
  "inputs": [
   {
    "label": "Structured interviewer scorecards",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   }
  ],
  "rules": [],
  "shape": "fixed",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": "not_measurable",
  "reason": "Vivekium has no structured interviewer scorecards to compare.",
  "missing_label": null,
  "relation": null,
  "measurable": false
 },
 {
  "id": "requirement_completeness",
  "section": "governance",
  "title": "Requirement completeness",
  "unit": "percent",
  "definition": "The share of mandatory Job Creation fields completed when the requisition was submitted.",
  "purpose": "Shows whether hiring starts from a full brief.",
  "formula": "Mandatory fields completed at submission ÷ mandatory fields that apply × 100",
  "inputs": [
   {
    "label": "Mandatory Job Creation fields",
    "source": "Job Creation",
    "entered_by": "HR",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "A conditional field counts only when it applies.",
   "Jobs approved before submissions were recorded are measured on their record today."
  ],
  "shape": "ratio",
  "segment": "job",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Fields completed",
   "No field completed"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "approval_compliance",
  "section": "governance",
  "title": "Approval compliance",
  "unit": "percent",
  "definition": "The share of requisitions approved through the required workflow before sourcing began.",
  "purpose": "Shows whether approvals are followed.",
  "formula": "Requisitions approved before sourcing ÷ requisitions requiring approval × 100",
  "inputs": [
   {
    "label": "Approval policy and decisions",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Requisition approval date",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "Sourcing begins at publication or the first application, whichever is earlier."
  ],
  "shape": "ratio",
  "segment": "job",
  "empty": "not_applicable",
  "empty_reason": "No requisition in this selection needed an approval.",
  "words": [
   "Approved before sourcing",
   "Not approved before sourcing"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "scope_change_rate",
  "section": "governance",
  "title": "Requirement scope change rate",
  "unit": "percent",
  "definition": "The share of approved requirement fields that changed after approval.",
  "purpose": "Shows how stable requirements are.",
  "formula": "Approved requirement fields changed after approval ÷ requirement fields in the approved baseline × 100",
  "inputs": [
   {
    "label": "Approved requirement baseline",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   },
   {
    "label": "Changes after approval",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "A field counts once however often it changed. Wording edits to the title or description do not count."
  ],
  "shape": "ratio",
  "segment": "job",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved with a recorded baseline yet.",
  "words": [
   "Changed",
   "Unchanged"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "priority_change_count",
  "section": "governance",
  "title": "Priority changes",
  "unit": "count",
  "definition": "How often a job's priority changed after approval.",
  "purpose": "Shows how settled priorities are.",
  "formula": "Count of priority changes recorded after approval",
  "inputs": [
   {
    "label": "Changes after approval",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period."
  ],
  "shape": "sum",
  "segment": "job",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "exception_rate",
  "section": "governance",
  "title": "Exception rate",
  "unit": "percent",
  "definition": "The share of requisitions with at least one governance exception.",
  "purpose": "Shows where the process was bypassed.",
  "formula": "Requisitions with an exception ÷ requisitions in scope × 100",
  "inputs": [
   {
    "label": "Recorded exceptions",
    "source": "Automatic Vivekium Capture",
    "entered_by": "System",
    "kind": null
   }
  ],
  "rules": [
   "Counts requisitions approved in the selected period.",
   "An exception is a required approval missing before sourcing, a material change with no reason, or a person joining with no approved position open."
  ],
  "shape": "ratio",
  "segment": "job",
  "empty": "waiting",
  "empty_reason": "No requisition has been approved yet.",
  "words": [
   "Has an exception",
   "No exception"
  ],
  "needs": [],
  "status": null,
  "reason": null,
  "missing_label": null,
  "relation": "reqs",
  "measurable": true
 },
 {
  "id": "requirement_feasibility",
  "section": "governance",
  "title": "Requirement feasibility",
  "unit": "percent",
  "definition": "Whether the talent market can supply what the job asks for.",
  "purpose": "Would show whether a requirement is realistic.",
  "formula": "Not calculated.",
  "inputs": [
   {
    "label": "Approved talent market data",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   }
  ],
  "rules": [],
  "shape": "fixed",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": "needs_external_data",
  "reason": "Needs an approved talent market data source and method. The number of applicants does not show feasibility.",
  "missing_label": null,
  "relation": null,
  "measurable": false
 },
 {
  "id": "competitor_talent_movement",
  "section": "governance",
  "title": "Competitor talent movement",
  "unit": "count",
  "definition": "Where talent moves between companies.",
  "purpose": "Would show who competes for the same people.",
  "formula": "Not calculated.",
  "inputs": [
   {
    "label": "Licensed talent movement data",
    "source": "External integration",
    "entered_by": "External provider",
    "kind": null
   }
  ],
  "rules": [],
  "shape": "fixed",
  "segment": "department",
  "empty": "waiting",
  "empty_reason": "No activity has been recorded for this yet.",
  "words": [
   "Counted",
   "Not counted"
  ],
  "needs": [],
  "status": "needs_external_data",
  "reason": "Needs a licensed and validated external data source.",
  "missing_label": null,
  "relation": null,
  "measurable": false
 }
];
export const KINDS: DictKind[] = [
 {
  "kind": "reporting_conventions",
  "label": "Reporting conventions",
  "description": "The currency, year, days, tax and timezone every figure uses.",
  "fields": [
   {
    "key": "currency",
    "label": "Currency",
    "type": "text",
    "required": true,
    "options": null,
    "hint": "Three letters, for example INR.",
    "show_if": null
   },
   {
    "key": "financial_year_start",
    "label": "Financial year starts in month",
    "type": "number",
    "required": true,
    "options": null,
    "hint": "1 for January, 4 for April.",
    "show_if": null
   },
   {
    "key": "day_basis",
    "label": "Count time in",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "calendar",
      "label": "Calendar days"
     },
     {
      "value": "business",
      "label": "Business days, Monday to Friday"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "tax_basis",
    "label": "Amounts are entered",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "exclusive",
      "label": "Excluding recoverable tax"
     },
     {
      "value": "inclusive",
      "label": "Including recoverable tax"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "timezone",
    "label": "Reporting timezone",
    "type": "text",
    "required": true,
    "options": null,
    "hint": "For example Asia/Kolkata.",
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Standard conventions are in use until you confirm yours.",
  "scope": [],
  "unlocks": []
 },
 {
  "kind": "recruitment_team_cost",
  "label": "Recruitment team cost",
  "description": "What each recruitment team or role costs the company to employ.",
  "fields": [
   {
    "key": "team",
    "label": "Team or role",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "amount",
    "label": "Employment cost",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "basis",
    "label": "This amount is",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "monthly",
      "label": "Per month"
     },
     {
      "value": "annual",
      "label": "Per year"
     }
    ],
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Add the employment cost of each recruitment team.",
  "scope": [
   "team"
  ],
  "unlocks": [
   "Internal recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "recruitment_time_allocation",
  "label": "Recruitment time",
  "description": "The share of each team's working time spent on recruitment.",
  "fields": [
   {
    "key": "team",
    "label": "Team or role",
    "type": "text",
    "required": true,
    "options": null,
    "hint": "The same name as in Recruitment team cost.",
    "show_if": null
   },
   {
    "key": "percent",
    "label": "Time spent on recruitment",
    "type": "percent",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Add the share of time each team spends on recruitment.",
  "scope": [
   "team"
  ],
  "unlocks": [
   "Internal recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "shared_cost_allocation",
  "label": "How recruitment team cost is shared",
  "description": "The one method that divides the recruitment team's cost between jobs.",
  "fields": [
   {
    "key": "allocation_method",
    "label": "How is it shared between jobs?",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "actual_usage",
      "label": "Actual usage"
     },
     {
      "value": "recruiter_time",
      "label": "Recruiter time"
     },
     {
      "value": "requisition_count",
      "label": "Requisition count"
     },
     {
      "value": "joiner_count",
      "label": "Joiner count"
     }
    ],
    "hint": "One method for this cost. It is applied once, so nothing is counted twice.",
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Choose how recruitment team cost is shared between jobs.",
  "scope": [],
  "unlocks": [
   "Internal recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "job_portal_subscription",
  "label": "Job portal subscriptions",
  "description": "Each paid job portal, for the period it covers.",
  "fields": [
   {
    "key": "name",
    "label": "Portal",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "amount",
    "label": "Subscription amount",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "allocation_method",
    "label": "How is it shared between jobs?",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "actual_usage",
      "label": "Actual usage"
     },
     {
      "value": "recruiter_time",
      "label": "Recruiter time"
     },
     {
      "value": "requisition_count",
      "label": "Requisition count"
     },
     {
      "value": "joiner_count",
      "label": "Joiner count"
     }
    ],
    "hint": "One method for this cost. It is applied once, so nothing is counted twice.",
    "show_if": null
   },
   {
    "key": "channel",
    "label": "Sourcing channel it pays for",
    "type": "select",
    "required": false,
    "options": [
     {
      "value": "careers_board",
      "label": "Vivekium job board"
     },
     {
      "value": "apply_link",
      "label": "Public application link"
     },
     {
      "value": "databank",
      "label": "Databank match"
     },
     {
      "value": "recruiter_sourced",
      "label": "Added by the recruitment team"
     },
     {
      "value": "agency",
      "label": "Agency"
     },
     {
      "value": "referral",
      "label": "Employee referral"
     }
    ],
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": true,
  "missing_reason": "Add your job portal subscriptions, if you have any.",
  "scope": [
   "name"
  ],
  "unlocks": [
   "External recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "common_advertising",
  "label": "Common advertising",
  "description": "Advertising that serves more than one job, for the period it covers.",
  "fields": [
   {
    "key": "name",
    "label": "Campaign",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "amount",
    "label": "Amount",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "allocation_method",
    "label": "How is it shared between jobs?",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "actual_usage",
      "label": "Actual usage"
     },
     {
      "value": "recruiter_time",
      "label": "Recruiter time"
     },
     {
      "value": "requisition_count",
      "label": "Requisition count"
     },
     {
      "value": "joiner_count",
      "label": "Joiner count"
     }
    ],
    "hint": "One method for this cost. It is applied once, so nothing is counted twice.",
    "show_if": null
   },
   {
    "key": "channel",
    "label": "Sourcing channel it pays for",
    "type": "select",
    "required": false,
    "options": [
     {
      "value": "careers_board",
      "label": "Vivekium job board"
     },
     {
      "value": "apply_link",
      "label": "Public application link"
     },
     {
      "value": "databank",
      "label": "Databank match"
     },
     {
      "value": "recruiter_sourced",
      "label": "Added by the recruitment team"
     },
     {
      "value": "agency",
      "label": "Agency"
     },
     {
      "value": "referral",
      "label": "Employee referral"
     }
    ],
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": true,
  "missing_reason": "Add shared advertising spend, if you have any.",
  "scope": [
   "name"
  ],
  "unlocks": [
   "External recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "assessment_charge",
  "label": "Assessment charges",
  "description": "What one completed assessment costs.",
  "fields": [
   {
    "key": "basis",
    "label": "Charged",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "each",
      "label": "Per assessment"
     },
     {
      "value": "package",
      "label": "As a package"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "amount",
    "label": "Amount",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "units",
    "label": "Assessments in the package",
    "type": "number",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "basis",
     "equals": "package"
    }
   }
  ],
  "period_required": false,
  "missing_reason": "Add what one completed assessment costs.",
  "scope": [],
  "unlocks": [
   "External recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "bgv_charge",
  "label": "Background verification charges",
  "description": "What one background verification costs.",
  "fields": [
   {
    "key": "basis",
    "label": "Charged",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "each",
      "label": "Per check"
     },
     {
      "value": "package",
      "label": "As a package"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "amount",
    "label": "Amount",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "units",
    "label": "Checks in the package",
    "type": "number",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "basis",
     "equals": "package"
    }
   }
  ],
  "period_required": false,
  "missing_reason": "Add what one background verification costs.",
  "scope": [],
  "unlocks": [
   "External recruitment cost",
   "Total recruitment cost",
   "Cost per hire",
   "Department cost per hire",
   "Budget variance",
   "Budget used",
   "Sourcing channel cost",
   "Sourcing channel cost per hire"
  ]
 },
 {
  "kind": "referral_policy",
  "label": "Referral policy",
  "description": "What a successful referral pays, and when.",
  "fields": [
   {
    "key": "payout_basis",
    "label": "Payout is",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "fixed",
      "label": "A fixed amount"
     },
     {
      "value": "percent",
      "label": "A percentage of salary"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "amount",
    "label": "Payout amount",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "payout_basis",
     "equals": "fixed"
    }
   },
   {
    "key": "percent",
    "label": "Percentage",
    "type": "percent",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "payout_basis",
     "equals": "percent"
    }
   },
   {
    "key": "trigger",
    "label": "Who is eligible, and when it is paid",
    "type": "textarea",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Record your referral policy. Actual payouts are entered as expenses.",
  "scope": [],
  "unlocks": []
 },
 {
  "kind": "agency_fee_rule",
  "label": "Agency fee rules",
  "description": "How each agency charges.",
  "fields": [
   {
    "key": "agency",
    "label": "Agency",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "fee_basis",
    "label": "Fee is",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "percent",
      "label": "A percentage of salary"
     },
     {
      "value": "fixed",
      "label": "A fixed fee"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "percent",
    "label": "Percentage",
    "type": "percent",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "fee_basis",
     "equals": "percent"
    }
   },
   {
    "key": "amount",
    "label": "Fixed fee",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "fee_basis",
     "equals": "fixed"
    }
   },
   {
    "key": "salary_basis",
    "label": "Which salary the percentage applies to",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": {
     "field": "fee_basis",
     "equals": "percent"
    }
   },
   {
    "key": "tax_treatment",
    "label": "Tax treatment",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "payment_trigger",
    "label": "When it is paid",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Record your agency terms. Actual fees are entered as expenses.",
  "scope": [
   "agency"
  ],
  "unlocks": []
 },
 {
  "kind": "time_target",
  "label": "Time to fill targets",
  "description": "The default days to fill, by level or role family.",
  "fields": [
   {
    "key": "level",
    "label": "Job level",
    "type": "select",
    "required": false,
    "options": [
     {
      "value": "Entry Level",
      "label": "Entry Level"
     },
     {
      "value": "Junior",
      "label": "Junior"
     },
     {
      "value": "Managerial",
      "label": "Managerial"
     },
     {
      "value": "Leadership",
      "label": "Leadership"
     },
     {
      "value": "CXO",
      "label": "CXO"
     }
    ],
    "hint": "Leave empty to use it for every level.",
    "show_if": null
   },
   {
    "key": "role_family",
    "label": "Role family",
    "type": "text",
    "required": false,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "days",
    "label": "Days to fill",
    "type": "number",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Add the days you expect a position to take to fill.",
  "scope": [
   "level",
   "role_family"
  ],
  "unlocks": [
   "Time to fill"
  ]
 },
 {
  "kind": "action_sla",
  "label": "Action deadlines",
  "description": "How long each hiring action may take before it is overdue.",
  "fields": [
   {
    "key": "action_type",
    "label": "Action",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "profile_review",
      "label": "Profile review"
     },
     {
      "value": "assessment_review",
      "label": "V-HINT Analysis review"
     },
     {
      "value": "interview_scheduling",
      "label": "Interview scheduling"
     },
     {
      "value": "interview_feedback",
      "label": "Interview feedback"
     },
     {
      "value": "selection_decision",
      "label": "Selection decision"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "hours",
    "label": "Hours allowed",
    "type": "number",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Add how long each action may take.",
  "scope": [
   "action_type"
  ],
  "unlocks": [
   "Deadlines met",
   "Deadlines met by stakeholder",
   "Overdue actions"
  ]
 },
 {
  "kind": "outcome_window",
  "label": "Early attrition windows",
  "description": "How many days after joining count as early attrition.",
  "fields": [
   {
    "key": "days",
    "label": "Days, separated by commas",
    "type": "text",
    "required": true,
    "options": null,
    "hint": "For example 90, 180.",
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Add the early attrition windows, for example 90 and 180 days.",
  "scope": [],
  "unlocks": [
   "Early attrition rate",
   "Stay prediction accuracy"
  ]
 },
 {
  "kind": "prediction_rule",
  "label": "Prediction words",
  "description": "Which V-HINT words mean the candidate was expected to join or to stay.",
  "fields": [
   {
    "key": "prediction",
    "label": "Prediction",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "joining",
      "label": "Likely to join"
     },
     {
      "value": "stay",
      "label": "Likely to stay"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "positive_words",
    "label": "Words that mean yes",
    "type": "multi_select",
    "required": true,
    "options": [
     {
      "value": "Very High",
      "label": "Very High"
     },
     {
      "value": "High",
      "label": "High"
     },
     {
      "value": "Medium",
      "label": "Medium"
     },
     {
      "value": "Low",
      "label": "Low"
     }
    ],
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Say which words count as a positive prediction.",
  "scope": [
   "prediction"
  ],
  "unlocks": [
   "Joining prediction accuracy",
   "Stay prediction accuracy"
  ]
 },
 {
  "kind": "priority_values",
  "label": "Hiring priorities",
  "description": "The priorities a job can have, highest first.",
  "fields": [
   {
    "key": "names",
    "label": "Priorities, separated by commas",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Critical, High, Medium and Low are used until you set your own.",
  "scope": [],
  "unlocks": []
 },
 {
  "kind": "vacancy_assumption",
  "label": "Cost of a vacancy",
  "description": "The approved contribution lost for each day a position stays empty. Never revenue per employee.",
  "fields": [
   {
    "key": "level",
    "label": "Job level",
    "type": "select",
    "required": false,
    "options": [
     {
      "value": "Entry Level",
      "label": "Entry Level"
     },
     {
      "value": "Junior",
      "label": "Junior"
     },
     {
      "value": "Managerial",
      "label": "Managerial"
     },
     {
      "value": "Leadership",
      "label": "Leadership"
     },
     {
      "value": "CXO",
      "label": "CXO"
     }
    ],
    "hint": "Leave empty to use it for every level.",
    "show_if": null
   },
   {
    "key": "daily_contribution_loss",
    "label": "Contribution lost per day",
    "type": "money",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "daily_cover_cost",
    "label": "Temporary cover per day",
    "type": "money",
    "required": false,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "source",
    "label": "Who approved it, and how it was worked out",
    "type": "textarea",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Add an approved daily contribution loss.",
  "scope": [
   "level"
  ],
  "unlocks": [
   "Cost of vacancy"
  ]
 },
 {
  "kind": "metric_target",
  "label": "Targets",
  "description": "A target for one measure, with where it came from.",
  "fields": [
   {
    "key": "metric_id",
    "label": "Measure",
    "type": "select",
    "required": true,
    "options": [
     {
      "value": "approved_positions",
      "label": "Approved positions"
     },
     {
      "value": "filled_positions",
      "label": "Filled positions"
     },
     {
      "value": "open_positions",
      "label": "Open positions"
     },
     {
      "value": "cancelled_positions",
      "label": "Cancelled and closed positions"
     },
     {
      "value": "fulfilment_rate",
      "label": "Fulfilment rate"
     },
     {
      "value": "open_position_ageing",
      "label": "Open position ageing"
     },
     {
      "value": "demand_change",
      "label": "Demand change"
     },
     {
      "value": "demand_change_rate",
      "label": "Demand change rate"
     },
     {
      "value": "time_to_fill",
      "label": "Time to fill"
     },
     {
      "value": "open_requisition_age",
      "label": "Open requisition age"
     },
     {
      "value": "time_to_hire",
      "label": "Time to hire"
     },
     {
      "value": "time_to_shortlist",
      "label": "Time to shortlist"
     },
     {
      "value": "time_to_interview",
      "label": "Time to interview"
     },
     {
      "value": "interview_decision_turnaround",
      "label": "Interview decision turnaround"
     },
     {
      "value": "offer_approval_turnaround",
      "label": "Offer approval turnaround"
     },
     {
      "value": "offer_release_turnaround",
      "label": "Offer release turnaround"
     },
     {
      "value": "offer_to_joining",
      "label": "Offer to joining"
     },
     {
      "value": "stage_turnaround",
      "label": "Stage turnaround"
     },
     {
      "value": "sla_compliance",
      "label": "Deadlines met"
     },
     {
      "value": "internal_recruitment_cost",
      "label": "Internal recruitment cost"
     },
     {
      "value": "external_recruitment_cost",
      "label": "External recruitment cost"
     },
     {
      "value": "total_recruitment_cost",
      "label": "Total recruitment cost"
     },
     {
      "value": "cost_per_hire",
      "label": "Cost per hire"
     },
     {
      "value": "agency_cost_per_hire",
      "label": "Agency cost per hire"
     },
     {
      "value": "department_cost_per_hire",
      "label": "Department cost per hire"
     },
     {
      "value": "budget_variance",
      "label": "Budget variance"
     },
     {
      "value": "budget_utilisation",
      "label": "Budget used"
     },
     {
      "value": "sourcing_channel_cost",
      "label": "Sourcing channel cost"
     },
     {
      "value": "sourcing_channel_cost_per_hire",
      "label": "Sourcing channel cost per hire"
     },
     {
      "value": "cost_of_vacancy",
      "label": "Cost of vacancy"
     },
     {
      "value": "applications_received",
      "label": "Applications received"
     },
     {
      "value": "shortlist_rate",
      "label": "Shortlist rate"
     },
     {
      "value": "interview_rate",
      "label": "Interview rate"
     },
     {
      "value": "interview_to_selection_rate",
      "label": "Interview to selection rate"
     },
     {
      "value": "offer_rate",
      "label": "Offer rate"
     },
     {
      "value": "offer_acceptance_rate",
      "label": "Offer acceptance rate"
     },
     {
      "value": "offer_to_join_rate",
      "label": "Offer to join rate"
     },
     {
      "value": "accepted_offer_to_join_rate",
      "label": "Accepted offer to join rate"
     },
     {
      "value": "stage_drop_off_rate",
      "label": "Stage drop-off rate"
     },
     {
      "value": "stage_conversion_rate",
      "label": "Stage conversion rate"
     },
     {
      "value": "joining_prediction_accuracy",
      "label": "Joining prediction accuracy"
     },
     {
      "value": "stay_prediction_accuracy",
      "label": "Stay prediction accuracy"
     },
     {
      "value": "early_attrition_rate",
      "label": "Early attrition rate"
     },
     {
      "value": "stakeholder_sla_compliance",
      "label": "Deadlines met by stakeholder"
     },
     {
      "value": "profile_review_turnaround",
      "label": "Profile review turnaround"
     },
     {
      "value": "interview_feedback_turnaround",
      "label": "Interview feedback turnaround"
     },
     {
      "value": "approval_turnaround",
      "label": "Approval turnaround"
     },
     {
      "value": "overdue_actions",
      "label": "Overdue actions"
     },
     {
      "value": "stakeholder_waiting_time",
      "label": "Stakeholder waiting time"
     },
     {
      "value": "recruiter_active_requisitions",
      "label": "Recruiter workload: active requisitions"
     },
     {
      "value": "recruiter_open_applications",
      "label": "Recruiter workload: open applications"
     },
     {
      "value": "recruiter_delivery",
      "label": "Recruiter delivery"
     },
     {
      "value": "requirement_completeness",
      "label": "Requirement completeness"
     },
     {
      "value": "approval_compliance",
      "label": "Approval compliance"
     },
     {
      "value": "scope_change_rate",
      "label": "Requirement scope change rate"
     },
     {
      "value": "priority_change_count",
      "label": "Priority changes"
     },
     {
      "value": "exception_rate",
      "label": "Exception rate"
     }
    ],
    "hint": null,
    "show_if": null
   },
   {
    "key": "value",
    "label": "Target",
    "type": "number",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   },
   {
    "key": "source",
    "label": "Source of the target",
    "type": "text",
    "required": true,
    "options": null,
    "hint": null,
    "show_if": null
   }
  ],
  "period_required": false,
  "missing_reason": "Targets are optional.",
  "scope": [
   "metric_id"
  ],
  "unlocks": []
 }
] as DictKind[];
export const EXPENSE_FIELDS: FormFieldSpec[] = [
 {
  "key": "kind",
  "label": "This is",
  "type": "select",
  "required": true,
  "options": [
   {
    "value": "planned",
    "label": "Planned"
   },
   {
    "value": "approved",
    "label": "Approved budget"
   },
   {
    "value": "committed",
    "label": "Committed"
   },
   {
    "value": "actual",
    "label": "Actual"
   }
  ],
  "hint": "Planned, approved, committed and actual amounts are never added together.",
  "show_if": null
 },
 {
  "key": "category",
  "label": "Category",
  "type": "select",
  "required": true,
  "options": [
   {
    "value": "agency_fee",
    "label": "Agency fee"
   },
   {
    "value": "job_portal",
    "label": "Job portal for this job"
   },
   {
    "value": "advertising",
    "label": "Advertising for this job"
   },
   {
    "value": "assessment",
    "label": "Assessments"
   },
   {
    "value": "bgv",
    "label": "Background verification"
   },
   {
    "value": "referral",
    "label": "Referral payout"
   },
   {
    "value": "other",
    "label": "Other recruitment expense"
   }
  ],
  "hint": null,
  "show_if": null
 },
 {
  "key": "amount",
  "label": "Amount",
  "type": "money",
  "required": true,
  "options": null,
  "hint": "Never include candidate pay (CTC).",
  "show_if": null
 },
 {
  "key": "spent_on",
  "label": "Date",
  "type": "date",
  "required": true,
  "options": null,
  "hint": null,
  "show_if": null
 },
 {
  "key": "job_id",
  "label": "Job",
  "type": "select",
  "required": false,
  "options": [],
  "hint": "Leave empty only for another recruitment expense shared by several jobs.",
  "show_if": null
 },
 {
  "key": "link_id",
  "label": "Person hired",
  "type": "select",
  "required": false,
  "options": [],
  "hint": "Who an agency fee or referral payout is for.",
  "show_if": null
 },
 {
  "key": "channel",
  "label": "Sourcing channel",
  "type": "select",
  "required": false,
  "options": [
   {
    "value": "careers_board",
    "label": "Vivekium job board"
   },
   {
    "value": "apply_link",
    "label": "Public application link"
   },
   {
    "value": "databank",
    "label": "Databank match"
   },
   {
    "value": "recruiter_sourced",
    "label": "Added by the recruitment team"
   },
   {
    "value": "agency",
    "label": "Agency"
   },
   {
    "value": "referral",
    "label": "Employee referral"
   }
  ],
  "hint": null,
  "show_if": null
 },
 {
  "key": "allocation_method",
  "label": "How is it shared between jobs?",
  "type": "select",
  "required": false,
  "options": [
   {
    "value": "actual_usage",
    "label": "Actual usage"
   },
   {
    "value": "recruiter_time",
    "label": "Recruiter time"
   },
   {
    "value": "requisition_count",
    "label": "Requisition count"
   },
   {
    "value": "joiner_count",
    "label": "Joiner count"
   }
  ],
  "hint": "Only when no job is chosen.",
  "show_if": null
 },
 {
  "key": "vendor",
  "label": "Paid to",
  "type": "text",
  "required": false,
  "options": null,
  "hint": null,
  "show_if": null
 },
 {
  "key": "description",
  "label": "Description",
  "type": "textarea",
  "required": false,
  "options": null,
  "hint": null,
  "show_if": null
 },
 {
  "key": "evidence_reference",
  "label": "Invoice or reference",
  "type": "text",
  "required": false,
  "options": null,
  "hint": null,
  "show_if": null
 }
] as FormFieldSpec[];
export const EXPENSE_KINDS: Record<string, string> = {"planned": "Planned", "approved": "Approved budget", "committed": "Committed", "actual": "Actual"};
export const EXPENSE_CATEGORIES: Record<string, string> = {"agency_fee": "Agency fee", "job_portal": "Job portal for this job", "advertising": "Advertising for this job", "assessment": "Assessments", "bgv": "Background verification", "referral": "Referral payout", "other": "Other recruitment expense"};
export const CHANNELS: Record<string, string> = {"careers_board": "Vivekium job board", "apply_link": "Public application link", "databank": "Databank match", "recruiter_sourced": "Added by the recruitment team", "agency": "Agency", "referral": "Employee referral"};
export const ACTION_TYPES: Record<string, string> = {"profile_review": "Profile review", "assessment_review": "V-HINT Analysis review", "interview_scheduling": "Interview scheduling", "interview_feedback": "Interview feedback", "selection_decision": "Selection decision"};
export const ALLOCATION_METHODS: Record<string, string> = {"actual_usage": "Actual usage", "recruiter_time": "Recruiter time", "requisition_count": "Requisition count", "joiner_count": "Joiner count"};
export const DEFAULT_PRIORITIES: string[] = ["Critical", "High", "Medium", "Low"];
export const PIPELINE_ORDER: string[] = ["sourced", "applied", "assessment_invited", "assessment_in_progress", "assessment_completed", "shortlisted", "interview_scheduled", "interview_completed", "offer_extended", "joined", "hold", "rejected"];
export const STAGE_LABELS: Record<string, string> = {"sourced": "Sourced, not yet applied", "applied": "Application received", "assessment_invited": "Assessment invitation sent", "assessment_in_progress": "Assessment in progress", "assessment_completed": "Assessment complete, under review", "shortlisted": "Shortlisted", "rejected": "Not proceeding", "interview_scheduled": "Interview scheduled", "interview_completed": "Interview complete", "offer_extended": "Offer extended", "offered": "Offer extended", "joined": "Joined", "hold": "On hold"};
