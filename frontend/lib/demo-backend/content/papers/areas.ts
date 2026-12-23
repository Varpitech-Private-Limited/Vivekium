// The working areas each skill of the demo papers speaks to, at most one for
// each of the report's last three parameters. The areas and their meaning are
// the server's (backend/app/services/vhint/spec.py, AXES and AXIS_MEANING).
// A skill speaks to an area only when its questions are about that area; an
// area that no skill speaks to reads Not assessed.
export const AREAS = {
  functional_alignment: ["functional_depth", "leadership", "execution", "stakeholder_influence"],
  business_match: ["sector_context", "business_model", "growth_stage", "strategic_agenda"],
  performance_outcomes: ["business_impact", "delivery", "scale", "sustainability"],
} as const;
export type Area = (typeof AREAS)[keyof typeof AREAS][number];

const CRAFT: Area[] = ["functional_depth"];

export const SKILL_AREAS: Record<string, Area[]> = {
  // The function's own methods.
  "API testing": CRAFT,
  "Accounting basics": CRAFT,
  "Accounts payable": CRAFT,
  Accessibility: CRAFT,
  Dashboards: CRAFT,
  Databases: CRAFT,
  "Event queues": CRAFT,
  Excel: CRAFT,
  Forecasting: CRAFT,
  Interviewing: CRAFT,
  Payroll: CRAFT,
  PostgreSQL: CRAFT,
  Python: CRAFT,
  React: CRAFT,
  "Reading and writing code": CRAFT,
  "Reading numbers": CRAFT,
  Reconciliation: CRAFT,
  "Route planning": CRAFT,
  SQL: CRAFT,
  Sourcing: CRAFT,
  "Spreadsheets (Excel or Google Sheets)": CRAFT,
  TypeScript: CRAFT,
  "Working with an API": CRAFT,
  "Component testing": ["functional_depth", "sustainability"],
  "Page speed measurement": ["functional_depth", "business_impact"],
  "Shared components": ["functional_depth", "scale"],
  "System design": ["functional_depth", "scale"],
  "Test automation": ["functional_depth", "sustainability"],
  // The rules and customers of the sector.
  GST: ["functional_depth", "sector_context"],
  "Statutory compliance": ["functional_depth", "sector_context"],
  "Inventory or logistics exposure": ["functional_depth", "sector_context"],
  "Handling information": ["sector_context"],
  "Security in daily work": ["execution", "sector_context"],
  "Trust and the law": ["sector_context"],
  "Working safely": ["execution", "sector_context"],
  "Honest interfaces": ["sector_context", "business_impact"],
  // Planning, order and finishing.
  "Attention to detail": ["execution", "business_impact"],
  "Diagnosing a fault": ["execution"],
  "Month end": ["execution", "delivery"],
  "Planning a start date": ["execution", "delivery"],
  "Planning and priorities": ["execution", "strategic_agenda", "delivery"],
  "Planning shifts": ["execution", "delivery"],
  "Planning the day": ["execution", "delivery"],
  "Planning the month": ["execution", "delivery"],
  "Planning the work": ["execution", "delivery"],
  "Putting things right": ["execution", "business_impact"],
  "Releasing safely": ["execution", "delivery"],
  // People.
  "Leading people": ["leadership", "scale"],
  Delegation: ["leadership", "scale"],
  "Asking early": ["stakeholder_influence", "delivery"],
  "Clear writing": ["stakeholder_influence"],
  "Giving and taking review": ["stakeholder_influence"],
  "Speaking under pressure": ["stakeholder_influence"],
  "Speaking with leaders": ["stakeholder_influence", "strategic_agenda"],
  "Stakeholder updates": ["stakeholder_influence"],
  "Working across teams": ["stakeholder_influence", "scale"],
  "Working with design": ["stakeholder_influence"],
  "Working with others": ["stakeholder_influence"],
  "Written communication": ["stakeholder_influence"],
  // The business and its results.
  "Customers and commitments": ["stakeholder_influence", "business_model"],
  "Money and value": ["business_model", "business_impact"],
  "Understanding the need": ["business_model"],
  "Weighing requests": ["strategic_agenda"],
  "Reporting and decisions": ["strategic_agenda"],
  "Technical judgement": ["strategic_agenda"],
  "Controls and integrity": ["execution", "business_impact"],
  "Honest reporting": ["business_impact"],
  Integrity: ["business_impact"],
  Judgement: ["business_impact"],
  "Judging generated work": ["business_impact"],
  "Measuring a plan": ["business_impact"],
  "Measuring hiring": ["business_impact"],
  "Improving the work": ["sustainability"],
  "Learning the job": ["sustainability"],
  Ownership: ["sustainability"],
  "Risk and resilience": ["growth_stage", "sustainability"],
};

/** The skills whose questions show each outcome that the sample jobs expect.
 *  An outcome that a visitor writes has none, so it reads Not assessed. */
export const OUTCOME_SKILLS: Record<string, string[]> = {
};
