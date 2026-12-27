"""The metric dictionary: what every Intelligence Dashboard measure means, as data.

Owner specification 2026-12-21. Seven sections, no more. A metric names the
relation it reads (`services/intelligence_engine`), the rows that count and the
expression it computes; the same expressions make the card, the breakdown and
the supporting records, so a figure and its evidence cannot disagree.

SQL here is written by us and never carries a value from a request.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: Raised when a formula or a counting rule changes, so a stored or exported
#: figure says which rules made it.
CALCULATION_VERSION = "1"

JOB_CREATION = "Job Creation"
CENTRAL = "Central HR Configuration"
CAPTURE = "Automatic Vivekium Capture"
EXTERNAL = "External integration"

AVAILABLE = "available"
PARTIAL = "partial"
WAITING = "waiting"
NEEDS_HR = "needs_hr_input"
NEEDS_EXTERNAL = "needs_external_data"
NOT_MEASURABLE = "not_measurable"
NOT_APPLICABLE = "not_applicable"
STATUSES = (AVAILABLE, PARTIAL, WAITING, NEEDS_HR, NEEDS_EXTERNAL, NOT_MEASURABLE, NOT_APPLICABLE)


@dataclass(frozen=True)
class Section:
    key: str
    number: int
    title: str
    question: str


SECTIONS: tuple[Section, ...] = (
    Section("demand", 1, "Hiring Demand & Fulfilment", "How many people were approved, and how many have joined?"),
    Section("speed", 2, "Hiring Speed & Efficiency", "How long does each step take?"),
    Section("cost", 3, "Hiring Cost & Economics", "What does hiring cost, and is it within budget?"),
    Section("funnel", 4, "Hiring Funnel Effectiveness", "Where do applications move forward, and where do they stop?"),
    Section("quality", 5, "Hiring Quality & Outcomes", "Were the right people hired, and did they stay?"),
    Section("team", 6, "Hiring Team Performance & Accountability", "Who is waiting for whom?"),
    Section("governance", 7, "Hiring Governance & Requirement Effectiveness",
            "Were requirements complete, approved and kept?"),
)


@dataclass(frozen=True)
class Input:
    label: str
    source: str
    #: The configuration kind that holds it, when HR states it centrally.
    kind: str | None = None

    @property
    def entered_by(self) -> str:
        return "HR" if self.source in (JOB_CREATION, CENTRAL) else (
            "System" if self.source == CAPTURE else "External provider"
        )


@dataclass(frozen=True)
class Metric:
    id: str
    section: str
    title: str
    unit: str  # count percent days hours money words
    definition: str
    purpose: str
    formula: str
    inputs: tuple[Input, ...]
    rules: tuple[str, ...] = ()
    #: count | ratio | duration | sum | words | cost | fixed
    shape: str = "fixed"
    relation: str = ""
    #: The date that puts a row inside the reporting period; "" = always inside.
    period: str = ""
    where: str = "TRUE"
    #: ratio: 1 or 0, or an amount. sum: the amount in `num`.
    num: str = ""
    den: str = "1"
    start: str = ""
    end: str = ""
    #: Rows that lack an input HR or the workflow should have given.
    missing: str = "FALSE"
    missing_label: str = ""
    #: Configuration kinds without which nothing can be computed.
    needs: tuple[str, ...] = ()
    #: What an empty result means, and the words for it.
    empty: str = WAITING
    empty_reason: str = "No activity has been recorded for this yet."
    #: What a ratio's row reads as in the evidence: (counted, not counted).
    words: tuple[str, str] = ("Counted", "Not counted")
    segment: str = "department"
    #: fixed shape: the status and why.
    status: str = ""
    reason: str = ""
    #: words shape: what one counted row is, for the card ("12 candidates").
    total: str = ""
    #: What one counted row is, as SQL, so a row counts once.
    key: str = "x.link_id"
    #: Days are calendar days whatever HR's convention, as the job page counts them.
    calendar: bool = False
    #: words shape: what a record says, as SQL; the word itself when empty.
    detail: str = ""

    @property
    def measurable(self) -> bool:
        return self.shape not in ("fixed", "words")


def _yes(condition: str) -> str:
    return f"(CASE WHEN {condition} THEN 1 ELSE 0 END)"


# ── Inputs used more than once ───────────────────────────────────────────────
POSITIONS = Input("Number of approved positions", JOB_CREATION)
APPROVAL = Input("Requisition approval date", CAPTURE)
JOINING = Input("Actual joining date", CAPTURE)
APPLICATION = Input("Application added to the job", CAPTURE)
SHORTLIST = Input("Shortlist decision", CAPTURE)
INTERVIEW = Input("Interview completed", CAPTURE)
SELECTION = Input("Selection decision", CAPTURE)
OFFER_SENT = Input("Offer sent", CAPTURE)
ACCEPTANCE = Input("Offer acceptance date", CAPTURE)
STAGES = Input("Stage entry and exit times", CAPTURE)
OWNER = Input("Owner of each action when it was due", CAPTURE)
DEADLINES = Input("Action deadlines", CENTRAL, "action_sla")
TEAM_COST = Input("Recruitment team cost", CENTRAL, "recruitment_team_cost")
TEAM_TIME = Input("Recruitment time", CENTRAL, "recruitment_time_allocation")
TEAM_SHARE = Input("How recruitment team cost is shared", CENTRAL, "shared_cost_allocation")
EXPENSES = Input("Recruitment expenses", CENTRAL)
PORTALS = Input("Job portal subscriptions", CENTRAL, "job_portal_subscription")
ADVERTS = Input("Common advertising", CENTRAL, "common_advertising")
CHARGE = Input("Assessment charges", CENTRAL, "assessment_charge")
BGV_CHARGE = Input("Background verification charges", CENTRAL, "bgv_charge")
BUDGET = Input("Approved recruitment budget", CENTRAL)
WINDOW = Input("Early attrition windows", CENTRAL, "outcome_window")
OUTCOME = Input("Post-joining outcome", CENTRAL)
WORDS = Input("Prediction words", CENTRAL, "prediction_rule")
ANALYSIS = Input("V-HINT Analysis", CAPTURE)
BASELINE = Input("Approved requirement baseline", CAPTURE)
COSTS = (TEAM_COST, TEAM_TIME, TEAM_SHARE, EXPENSES, PORTALS, ADVERTS, CHARGE, BGV_CHARGE)

# ── Rules used more than once ────────────────────────────────────────────────
R_SLOT = "Each approved position is tracked on its own, so a requisition can be partly filled."
R_COHORT = "Counts requisitions approved in the selected period."
R_FUNNEL = (
    "Counts applications added to a job in the selected period; both halves of the rate use the same applications. "
    "A person who applies to three jobs is three applications."
)
R_CLOSED = (
    "Rejected, withdrawn and archived applications stay in the counts they reached. A profile the team added "
    "that never became an application is not counted. One person cannot apply twice to one job."
)
R_COMPLETED = "Only completed steps are averaged; the main figure is the median. Pending steps appear as ageing."
R_NEGATIVE = "A step that ends before it starts is left out and reported as a data exception."
R_OWNER = "An action belongs to whoever held it when it was due; reassignments are kept."
R_CTC = "Budgeted CTC is compensation and is never part of recruitment cost."
R_SHARED = "A shared cost is divided once, by its one method, across every job of the company, then filtered."
R_PERIOD_COST = "Costs and joiners both come from the selected period."
R_SERIES = "Planned, approved, committed and actual amounts are kept apart and never added together."
R_WORDS = "Uses the V-HINT engine's own words, never a number, and nothing is averaged."



def _funnel(
    metric_id: str, title: str, definition: str, purpose: str, formula: str,
    where: str, num: str, inputs: tuple[Input, ...], words: tuple[str, str], empty_reason: str,
) -> Metric:
    return Metric(
        metric_id, "funnel", title, "percent", definition, purpose, formula, inputs, (R_FUNNEL, R_CLOSED),
        shape="ratio", relation="apps", period="x.created_on", where=where, num=_yes(num), words=words,
        empty=NOT_APPLICABLE, empty_reason=empty_reason,
    )


def _step(
    metric_id: str, title: str, unit: str, definition: str, purpose: str, formula: str,
    start: str, end: str, period: str, inputs: tuple[Input, ...], **extra: Any,
) -> Metric:
    options: dict[str, Any] = {"relation": "apps", "shape": "duration", "section": "speed"} | extra
    section = options.pop("section")
    rules = options.pop("rules", ())
    return Metric(
        metric_id, section, title, unit, definition, purpose, formula, inputs,
        (*rules, R_COMPLETED, R_NEGATIVE), start=start, end=end, period=period, **options,
    )


def _cost(
    metric_id: str, title: str, definition: str, purpose: str, formula: str,
    rules: tuple[str, ...], inputs: tuple[Input, ...] = COSTS, unit: str = "money", segment: str = "department",
) -> Metric:
    return Metric(
        metric_id, "cost", title, unit, definition, purpose, formula, inputs, (*rules, R_CTC),
        shape="cost", segment=segment,
    )


def _later(metric_id: str, section: str, title: str, unit: str, definition: str, purpose: str,
           inputs: tuple[Input, ...], status: str, reason: str) -> Metric:
    return Metric(metric_id, section, title, unit, definition, purpose, "Not calculated.", inputs,
                  status=status, reason=reason)


_ALL: tuple[Metric, ...] = (
    # ── 1. Demand and fulfilment ─────────────────────────────────────────────
    Metric(
        "approved_positions", "demand", "Approved positions", "count",
        "The number of positions on approved requisitions. Positions, not requisitions.",
        "Shows how much hiring the business has asked for.",
        "Sum of approved positions on requisitions approved in the period",
        (POSITIONS, APPROVAL), (R_COHORT, R_SLOT, "Cancelled positions stay in this count and are shown separately."),
        shape="count", relation="slots", period="x.approved_on", missing="x.positions IS NULL",
        missing_label="Number of approved positions", empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "filled_positions", "demand", "Filled positions", "count",
        "Approved positions with a confirmed joiner.", "Shows how much of the demand has been met.",
        "Count of positions with an actual joining date", (POSITIONS, JOINING), (R_COHORT, R_SLOT),
        shape="count", relation="slots", period="x.approved_on", num="x.status = 'filled'",
        empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "open_positions", "demand", "Open positions", "count",
        "Approved positions still to be filled.", "Shows the hiring that remains.",
        "Approved positions minus filled, cancelled and formally closed positions",
        (POSITIONS, JOINING, Input("Position cancelled or closed", JOB_CREATION)), (R_COHORT, R_SLOT),
        shape="count", relation="slots", period="x.approved_on", num="x.status = 'open'",
        missing="x.positions IS NULL", missing_label="Number of approved positions",
        empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "cancelled_positions", "demand", "Cancelled and closed positions", "count",
        "Positions cancelled, or closed without being filled, with the reason given.",
        "Shows demand that went away and why.", "Count of positions cancelled or formally closed unfilled",
        (Input("Position cancelled or closed", JOB_CREATION),),
        (R_COHORT, "They are not open positions, and their reasons are kept."),
        shape="count", relation="slots", period="x.approved_on", num="x.status IN ('cancelled', 'closed')",
        segment="status", empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "fulfilment_rate", "demand", "Fulfilment rate", "percent",
        "The share of approved positions that have been filled.", "Shows whether hiring keeps up with demand.",
        "Filled positions ÷ approved positions × 100", (POSITIONS, JOINING), (R_COHORT, R_SLOT),
        shape="ratio", relation="slots", period="x.approved_on", num=_yes("x.status = 'filled'"),
        words=("Filled", "Not filled"), missing="x.positions IS NULL",
        missing_label="Number of approved positions",
        empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "open_position_ageing", "demand", "Open position ageing", "days",
        "How long each open position has waited since its requisition was approved.",
        "Shows which demand has waited longest.", "Today minus requisition approval date, for each open position",
        (APPROVAL,), (R_COHORT, "A reopened requisition keeps its original approval date.", R_NEGATIVE),
        shape="duration", relation="slots", period="x.approved_on", where="x.status = 'open'",
        start="x.approved_on", end="x.today", empty=NOT_APPLICABLE, empty_reason="No position is open.",
    ),
    Metric(
        "demand_change", "demand", "Demand change", "count",
        "How the number of approved positions moved after approval.", "Shows whether demand grew or shrank.",
        "Revised approved positions minus original approved positions", (POSITIONS, BASELINE),
        (R_COHORT, "Only requisitions whose original count was recorded at approval."),
        shape="sum", relation="reqs", period="x.approved_on", where="x.original_positions IS NOT NULL",
        num="x.positions - x.original_positions", segment="job",
        empty_reason="No requisition has been approved with a position count yet.",
    ),
    Metric(
        "demand_change_rate", "demand", "Demand change rate", "percent",
        "The change in approved positions as a share of the original count.",
        "Shows how stable workforce plans are.",
        "(Revised approved positions minus original) ÷ original approved positions × 100", (POSITIONS, BASELINE),
        (R_COHORT, "Only requisitions whose original count was recorded at approval."),
        shape="ratio", relation="reqs", period="x.approved_on", where="x.original_positions IS NOT NULL",
        num="x.positions - x.original_positions", den="x.original_positions", segment="job",
        words=("Changed", "Unchanged"), empty=NOT_APPLICABLE,
        empty_reason="No requisition has been approved with a position count.",
    ),
    # ── 2. Speed ─────────────────────────────────────────────────────────────
    _step(
        "time_to_fill", "Time to fill", "days",
        "Days from requisition approval to the day the person actually joined, for each filled position.",
        "Shows whether positions are filled as fast as the business needs.",
        "Actual joining date minus requisition approval date", "x.approved_on", "x.joined_on", "x.joined_on",
        (APPROVAL, JOINING, Input("Time to fill targets", CENTRAL, "time_target")), relation="slots",
        rules=("Counts positions joined in the selected period.",
               "Ends on the joining date, never on the offer or its acceptance."),
        empty_reason="Nobody has joined yet.",
    ),
    Metric(
        "open_requisition_age", "speed", "Open requisition age", "days",
        "How long requisitions with an open position have been open.", "Shows which jobs need attention first.",
        "Today minus requisition approval date, for requisitions with an open position", (APPROVAL,),
        (R_COHORT, "A reopened requisition keeps its original approval date."),
        shape="duration", relation="reqs", period="x.approved_on", where="x.open_slots > 0",
        start="x.approved_on", end="x.today", segment="job", empty=NOT_APPLICABLE,
        empty_reason="No requisition is open.",
    ),
    _step(
        "time_to_hire", "Time to hire", "days",
        "Days from the application being added to the job to the offer being accepted.",
        "Shows how quickly a candidate is secured.", "Offer acceptance date minus application date",
        "x.created_on", "x.accepted_on", "COALESCE(x.accepted_on, x.joined_on)", (APPLICATION, ACCEPTANCE),
        missing="x.joined_on IS NOT NULL AND x.accepted_on IS NULL", missing_label="Offer acceptance date",
        rules=("Starts when the application was added to this job, not at the person's first contact with Vivekium.",),
        empty_reason="No offer has been accepted yet.",
    ),
    _step(
        "time_to_shortlist", "Time to shortlist", "days",
        "Days from the application being added to its first shortlist decision.",
        "Shows how quickly good applications are recognised.", "First shortlist date minus application date",
        "x.created_on", "x.shortlisted_on", "x.shortlisted_on", (APPLICATION, SHORTLIST),
        empty_reason="No application has been shortlisted yet.",
    ),
    _step(
        "time_to_interview", "Time to interview", "days",
        "Days from the shortlist decision to the first completed interview.",
        "Shows whether interviews keep up with shortlisting.",
        "First completed interview date minus shortlist date", "x.shortlisted_on", "x.interviewed_on",
        "x.interviewed_on", (SHORTLIST, INTERVIEW), empty_reason="No interview has been completed yet.",
    ),
    _step(
        "interview_decision_turnaround", "Interview decision turnaround", "hours",
        "Hours from the last interview to the selection or rejection decision.",
        "Shows how long candidates wait after interviewing.",
        "Decision time minus completion time of the final interview", "x.last_interviewed_at", "x.decision_at",
        "x.decision_on", (INTERVIEW, SELECTION), empty_reason="No decision has followed an interview yet.",
    ),
    _step(
        "offer_approval_turnaround", "Offer approval turnaround", "hours",
        "Hours from asking for an offer to be approved to the approval.", "Shows whether approvals delay offers.",
        "Offer approval time minus offer approval request time", "x.offer_requested_at", "x.offer_approved_at",
        "x.offer_approved_on", (Input("Offer approval requested and decided", CAPTURE),),
        empty_reason="No offer approval has been completed yet.",
    ),
    _step(
        "offer_release_turnaround", "Offer release turnaround", "hours",
        "Hours from the offer being approved to it being sent.", "Shows how quickly an approved offer goes out.",
        "Offer sent time minus offer approved time", "x.offer_approved_at", "x.sent_at", "x.sent_on",
        (Input("Offer approval requested and decided", CAPTURE), OFFER_SENT),
        empty_reason="No approved offer has been sent yet.",
    ),
    _step(
        "offer_to_joining", "Offer to joining", "days",
        "Days from the offer being accepted to the actual joining date.",
        "Shows how long accepted candidates take to start.", "Actual joining date minus offer acceptance date",
        "x.accepted_on", "x.joined_on", "x.joined_on", (ACCEPTANCE, JOINING),
        where="x.joined_on IS NOT NULL", missing="x.accepted_on IS NULL", missing_label="Offer acceptance date",
        empty_reason="No accepted offer has led to a joining yet.",
    ),
    _step(
        "stage_turnaround", "Stage turnaround", "days",
        "How long applications stay in each stage.", "Shows which stage slows hiring down.",
        "Stage exit date minus stage entry date, for each stage", "x.entered_on", "x.left_on", "x.left_on",
        (STAGES,), relation="stages", segment="stage",
        rules=("Time on hold stays with the stage it paused.",), empty_reason="No application has left a stage yet.",
    ),
    Metric(
        "sla_compliance", "speed", "Deadlines met", "percent",
        "The share of assigned actions completed by their due time.", "Shows whether work moves on time.",
        "Actions completed on or before their due time ÷ actions due in the period × 100", (DEADLINES, OWNER),
        (R_OWNER, "An action cancelled before it was due is not counted."),
        shape="ratio", relation="actions", period="x.due_on", where="x.answers_for", num=_yes("x.on_time"),
        words=("On time", "Late"), segment="action", needs=("action_sla",),
        empty_reason="No action has come due yet.",
    ),
    # ── 3. Cost ──────────────────────────────────────────────────────────────
    _cost(
        "internal_recruitment_cost", "Internal recruitment cost",
        "The part of the recruitment team's employment cost spent on these jobs.",
        "Shows what the team's own time costs.",
        "Team employment cost for the period × share of time on recruitment × share allocated to the selected jobs",
        (R_SHARED, "Amounts follow their start and end dates; part of a month counts by its days."),
        (TEAM_COST, TEAM_TIME, TEAM_SHARE),
    ),
    _cost(
        "external_recruitment_cost", "External recruitment cost",
        "Agency, portal, advertising, assessment, verification, referral and other outside costs.",
        "Shows what is paid to others.",
        "Agency fees + portal and advertising + assessment + verification + referral + other expenses",
        (R_SHARED, "Assessments and verifications are priced from their charge, unless an actual expense for that "
                   "job was recorded; never both."),
        (EXPENSES, PORTALS, ADVERTS, CHARGE, BGV_CHARGE), segment="category",
    ),
    _cost(
        "total_recruitment_cost", "Total recruitment cost", "Internal and external recruitment cost together.",
        "Shows the full cost of hiring.", "Internal recruitment cost + external recruitment cost", (R_SHARED,),
    ),
    _cost(
        "cost_per_hire", "Cost per hire",
        "Recruitment cost of the requisitions that produced joiners, for each person who joined.",
        "Shows what one hire costs.",
        "Recruitment cost of requisitions with a joiner in the period ÷ joiners in the period",
        (R_PERIOD_COST, R_SHARED, "With no joiner it does not apply; it is never zero."), (*COSTS, JOINING),
    ),
    _cost(
        "agency_cost_per_hire", "Agency cost per hire",
        "Agency fees for each person hired through an agency.", "Shows what an agency hire costs.",
        "Agency fees recorded for agency joiners ÷ agency joiners",
        ("A joiner is an agency joiner when an agency fee names their application.",), (EXPENSES, JOINING),
    ),
    _cost(
        "department_cost_per_hire", "Department cost per hire", "Cost per hire, for each department.",
        "Shows where hiring costs most.",
        "Recruitment cost of the department's requisitions with a joiner ÷ the department's joiners",
        (R_PERIOD_COST, R_SHARED), (*COSTS, JOINING),
    ),
    _cost(
        "budget_variance", "Budget variance",
        "How far actual recruitment cost is above or below the approved budget.",
        "Shows whether hiring stays within its budget.",
        "Actual recruitment cost minus approved recruitment budget",
        (R_SERIES, "Compares only requisitions that have an approved budget."), (*COSTS, BUDGET), segment="series",
    ),
    _cost(
        "budget_utilisation", "Budget used", "The share of the approved recruitment budget spent.",
        "Shows how much budget is left.", "Actual recruitment cost ÷ approved recruitment budget × 100",
        (R_SERIES, "Compares only requisitions that have an approved budget."), (*COSTS, BUDGET), unit="percent",
        segment="job",
    ),
    _cost(
        "sourcing_channel_cost", "Sourcing channel cost",
        "Recruitment cost by the channel it was spent on.", "Shows where sourcing money goes.",
        "Cost paid for the channel + its share of the remaining cost",
        (R_SHARED, "Cost not tied to a channel is shared by the applications each channel brought."),
        (*COSTS, Input("Source channel of each application", CAPTURE)), segment="channel",
    ),
    _cost(
        "sourcing_channel_cost_per_hire", "Sourcing channel cost per hire",
        "Cost of each channel for every person it brought who joined.", "Shows which channels are worth it.",
        "Sourcing channel cost ÷ joiners from that channel",
        (R_PERIOD_COST, R_SHARED), (*COSTS, Input("Source channel of each application", CAPTURE), JOINING),
        segment="channel",
    ),
    _cost(
        "cost_of_vacancy", "Cost of vacancy",
        "The approved contribution lost while positions stayed empty, with any temporary cover.",
        "Shows the price of not hiring.",
        "Approved daily contribution loss × vacancy days + temporary cover",
        ("Counts positions approved in the period, from approval to joining, closing or today.",
         "Revenue per employee is never used in place of an approved contribution loss."),
        (Input("Cost of a vacancy", CENTRAL, "vacancy_assumption"), APPROVAL, JOINING),
    ),
    # ── 4. Funnel ────────────────────────────────────────────────────────────
    Metric(
        "applications_received", "funnel", "Applications received", "count",
        "Applications added to the selected jobs. Applications, not people.",
        "Shows how much interest the jobs attract.", "Count of applications added in the period", (APPLICATION,),
        (R_FUNNEL, R_CLOSED), shape="count", relation="apps", period="x.created_on",
        empty_reason="No application has been received yet.",
    ),
    _funnel(
        "shortlist_rate", "Shortlist rate", "The share of applications that were shortlisted.",
        "Shows how well applicants match the job.", "Applications shortlisted ÷ applications received × 100",
        "TRUE", "x.shortlisted_at IS NOT NULL", (APPLICATION, SHORTLIST), ("Shortlisted", "Not shortlisted"),
        "No application was received.",
    ),
    _funnel(
        "interview_rate", "Interview rate", "The share of shortlisted applications with a completed interview.",
        "Shows whether shortlisted people are actually met.",
        "Shortlisted applications with a completed interview ÷ applications shortlisted × 100",
        "x.shortlisted_at IS NOT NULL", "x.interviewed_at IS NOT NULL", (SHORTLIST, INTERVIEW),
        ("Interviewed", "Not interviewed"), "No application was shortlisted.",
    ),
    _funnel(
        "interview_to_selection_rate", "Interview to selection rate",
        "The share of interviewed applications that were selected.", "Shows how selective interviews are.",
        "Applications selected ÷ applications with a completed interview × 100",
        "x.interviewed_at IS NOT NULL", "x.selected_at IS NOT NULL", (INTERVIEW, SELECTION),
        ("Selected", "Not selected"), "No application was interviewed.",
    ),
    _funnel(
        "offer_rate", "Offer rate", "The share of selected applications that received an offer.",
        "Shows whether selections turn into offers.", "Offers sent ÷ applications selected × 100",
        "x.selected_at IS NOT NULL", "x.sent_at IS NOT NULL", (SELECTION, OFFER_SENT),
        ("Offer sent", "No offer sent"), "No application was selected.",
    ),
    _funnel(
        "offer_acceptance_rate", "Offer acceptance rate", "The share of offers that were accepted.",
        "Shows whether offers are attractive.", "Offers accepted ÷ offers sent × 100",
        "x.sent_at IS NOT NULL", "x.accepted_on IS NOT NULL", (OFFER_SENT, ACCEPTANCE),
        ("Accepted", "Not accepted"), "No offer was sent.",
    ),
    _funnel(
        "offer_to_join_rate", "Offer to join rate", "The share of offers that ended in a joining.",
        "Shows how many offers become colleagues.", "Actual joiners ÷ offers sent × 100",
        "x.sent_at IS NOT NULL", "x.joined_on IS NOT NULL", (OFFER_SENT, JOINING),
        ("Joined", "Not joined"), "No offer was sent.",
    ),
    _funnel(
        "accepted_offer_to_join_rate", "Accepted offer to join rate",
        "The share of accepted offers that ended in a joining.", "Shows how many accepted candidates drop out.",
        "Actual joiners with an accepted offer ÷ offers accepted × 100",
        "x.accepted_on IS NOT NULL", "x.joined_on IS NOT NULL", (ACCEPTANCE, JOINING),
        ("Joined", "Not joined"), "No offer was accepted.",
    ),
    Metric(
        "stage_drop_off_rate", "funnel", "Stage drop-off rate", "percent",
        "The share of applications that left a stage without moving forward.",
        "Shows where candidates are lost.",
        "Applications leaving a stage without progress ÷ applications entering it × 100", (STAGES,),
        (R_FUNNEL, "An application still in a stage has entered it and has not dropped off."),
        shape="ratio", relation="stages", period="x.created_on", num=_yes("x.dropped"), segment="stage",
        words=("Left without progress", "Moved forward or still there"), empty=NOT_APPLICABLE,
        empty_reason="No application entered a stage.",
    ),
    Metric(
        "stage_conversion_rate", "funnel", "Stage conversion rate", "percent",
        "The share of applications that moved from a stage to a later one.",
        "Shows which stages work.", "Applications moving to a later stage ÷ applications entering the stage × 100",
        (STAGES,), (R_FUNNEL,), shape="ratio", relation="stages", period="x.created_on",
        num=_yes("x.progressed"), segment="stage", words=("Moved forward", "Did not move forward"),
        empty=NOT_APPLICABLE, empty_reason="No application entered a stage.",
    ),
    _later(
        "diversity_funnel", "funnel", "Diversity through the funnel", "percent",
        "How different groups move through hiring.", "Would show whether hiring is fair.",
        (Input("Voluntary demographic data", EXTERNAL),), NOT_MEASURABLE,
        "Vivekium does not collect demographic attributes and never infers them.",
    ),
    # ── 5. Quality ───────────────────────────────────────────────────────────
    Metric(
        "vhint_parameter_result", "quality", "V-HINT parameter results", "words",
        "How many analysed applications received each word, for each V-HINT parameter.",
        "Shows which part of the requirement candidates meet.", "Count of V-HINT Analyses by parameter word",
        (ANALYSIS,), (R_WORDS, "The latest Analysis of each application."), shape="words",
        relation="parameters", period="x.created_on", num="x.word", total="analysed",
        empty_reason="No V-HINT Analysis has been written yet.",
    ),
    Metric(
        "stay_prediction_accuracy", "quality", "Stay prediction accuracy", "percent",
        "How often the V-HINT staying word matched whether the person stayed.",
        "Shows whether the prediction can be relied on.",
        "Correct stay predictions ÷ predictions with a known stay or exit outcome × 100",
        (ANALYSIS, WORDS, WINDOW, OUTCOME),
        ("Counts only joiners who completed the first attrition window and whose outcome HR has recorded.",
         "A person still inside the window is not counted either way."),
        shape="ratio", relation="predictions", period="x.joined_on", where="x.stay_outcome IS NOT NULL",
        num=_yes("(x.stay_word = ANY(CAST(:stay_words AS text[]))) = x.stay_outcome"),
        needs=("prediction_rule:stay", "outcome_window"), words=("Correct", "Incorrect"),
        empty_reason="No predicted joiner has completed the window with a recorded outcome yet.",
    ),
    Metric(
        "early_attrition_rate", "quality", "Early attrition rate", "percent",
        "The share of joiners who left within the first attrition window.", "Shows whether new hires stay.",
        "Joiners who left within the window ÷ joiners who completed the window × 100", (JOINING, WINDOW, OUTCOME),
        ("Counts only joiners whose whole window has passed.",
         "The main figure uses your shortest window; the breakdown shows each one."),
        shape="ratio", relation="joiners", period="x.joined_on", where="x.matured AND x.is_first_window",
        num=_yes("x.left_early"), missing="NOT x.verified",
        missing_label="Post-joining outcome", needs=("outcome_window",), segment="window",
        words=("Left early", "Not recorded as leaving"), empty_reason="No joiner has completed the window yet.",
    ),
    _later(
        "quality_of_hire", "quality", "Quality of hire", "percent",
        "A weighted measure of how well new hires perform after joining.", "Would show the lasting value of hiring.",
        (Input("Performance, probation and ramp-up results", EXTERNAL), Input("Approved weights", EXTERNAL)),
        NEEDS_EXTERNAL,
        "Needs post-joining performance, probation and ramp-up results, and approved weights. Vivekium holds none of them.",
    ),
    _later(
        "candidate_nps", "quality", "Candidate experience score", "count",
        "How likely candidates are to recommend the company.", "Would show how candidates feel about the process.",
        (Input("Candidate survey", EXTERNAL),), NOT_MEASURABLE, "Vivekium has no candidate survey.",
    ),
    # ── 6. Team ──────────────────────────────────────────────────────────────
    Metric(
        "stakeholder_sla_compliance", "team", "Deadlines met by stakeholder", "percent",
        "The share of actions each person completed by the due time.",
        "Shows where support is needed. It is workflow accountability, not a rating.",
        "Actions the stakeholder completed on or before their due time ÷ actions due while they held them × 100",
        (DEADLINES, OWNER), (R_OWNER, "An action cancelled before it was due is not counted."),
        shape="ratio", relation="actions", period="x.due_on", where="x.answers_for", num=_yes("x.on_time"),
        words=("On time", "Late"), segment="stakeholder", needs=("action_sla",),
        empty_reason="No action has come due yet.",
    ),
    _step(
        "profile_review_turnaround", "Profile review turnaround", "hours",
        "Hours from a profile being available to its first review decision.",
        "Shows how long applicants wait for an answer.",
        "First review decision time minus the time the profile was available", "x.available_at", "x.first_review_at",
        "x.first_review_on", (APPLICATION, Input("First review decision", CAPTURE)), section="team",
        empty_reason="No profile has been reviewed yet.",
    ),
    _step(
        "interview_feedback_turnaround", "Interview feedback turnaround", "hours",
        "Hours from an interview ending to its feedback being submitted.",
        "Shows whether interviewers respond in time.", "Feedback submitted time minus interview completion time",
        "x.chain_started_at", "x.ended_at", "x.ended_on", (INTERVIEW, Input("Feedback submitted", CAPTURE)),
        section="team", relation="actions", where="x.action_type = 'interview_feedback' AND x.outcome = 'completed'",
        segment="stakeholder", empty_reason="No interview feedback has been submitted yet.",
    ),
    _step(
        "approval_turnaround", "Approval turnaround", "hours",
        "Hours from an approval being asked for to its decision.", "Shows whether approvals hold work up.",
        "Approval decision time minus approval request time", "x.started_at", "x.ended_at", "x.ended_on",
        (Input("Approval requested and decided", CAPTURE),), section="team", relation="actions",
        where="x.action_type = 'approval' AND x.outcome = 'completed'", segment="stakeholder",
        empty_reason="No approval has been decided yet.",
    ),
    Metric(
        "overdue_actions", "team", "Overdue actions", "count",
        "Pending actions past their due time.", "Shows what needs attention now.",
        "Count of pending actions whose due time has passed", (DEADLINES, OWNER),
        ("Counts what is pending now, whatever the selected period.", "Shown against whoever holds the action today."),
        shape="count", relation="actions", where="x.ended_at IS NULL AND x.due_at IS NOT NULL", num="x.due_at < :now",
        segment="stakeholder", needs=("action_sla",), empty=NOT_APPLICABLE,
        empty_reason="No action with a due time is pending.",
    ),
    Metric(
        "stakeholder_waiting_time", "team", "Stakeholder waiting time", "hours",
        "Total time the next step was waiting on each person.", "Shows where work queues up.",
        "Sum of the time each action was pending with the stakeholder", (OWNER,),
        ("Each person's own intervals only; a reassigned action counts for each holder's part.",
         "Paused, withdrawn and cancelled intervals are left out."),
        shape="sum", relation="actions", period="x.started_on", where="x.outcome IS DISTINCT FROM 'cancelled'",
        start="x.started_at", end="COALESCE(x.ended_at, :now)", segment="stakeholder",
    ),
    Metric(
        "recruiter_active_requisitions", "team", "Recruiter workload: active requisitions", "count",
        "Open requisitions assigned to each recruiter.", "Shows how work is spread.",
        "Count of active requisitions assigned", (Input("Recruiter assigned to the job", CAPTURE),),
        ("What is assigned now, whatever the selected period.", "Shown beside open applications, never added to them."),
        shape="count", relation="recruiters", where="x.open_slots > 0", num="x.user_id IS NOT NULL",
        segment="stakeholder", empty=NOT_APPLICABLE, empty_reason="No requisition is open.",
    ),
    Metric(
        "recruiter_open_applications", "team", "Recruiter workload: open applications", "count",
        "Applications waiting for a recruiter's next step.", "Shows how much work is waiting.",
        "Count of pending actions held by a recruiter", (OWNER,),
        ("What is pending now, whatever the selected period.", "Shown beside requisitions, never added to them."),
        shape="count", relation="actions", where="x.ended_at IS NULL", num="x.owner_role = 'recruiter'",
        segment="stakeholder", empty=NOT_APPLICABLE, empty_reason="No application is waiting for anybody.",
    ),
    Metric(
        "recruiter_delivery", "team", "Recruiter delivery", "count",
        "What happened to the applications on each recruiter's requisitions, up to people joined.",
        "Shows progress side by side. It is not a rating.",
        "Counts of requisitions, reviews, shortlists, interviews, offers and joiners for the same applications",
        (OWNER, STAGES, JOINING), (R_FUNNEL, "The main figure is joiners. No combined score is made."),
        shape="count", relation="apps", period="x.created_on", num="x.joined_on IS NOT NULL",
        segment="stakeholder",
    ),
    _later(
        "interviewer_calibration", "team", "Interviewer calibration", "percent",
        "Whether interviewers judge alike.", "Would show whether interview standards are even.",
        (Input("Structured interviewer scorecards", EXTERNAL),), NOT_MEASURABLE,
        "Vivekium has no structured interviewer scorecards to compare.",
    ),
    # ── 7. Governance ────────────────────────────────────────────────────────
    Metric(
        "requirement_completeness", "governance", "Requirement completeness", "percent",
        "The share of mandatory Job Creation fields completed when the requisition was submitted.",
        "Shows whether hiring starts from a full brief.",
        "Mandatory fields completed at submission ÷ mandatory fields that apply × 100",
        (Input("Mandatory Job Creation fields", JOB_CREATION),),
        (R_COHORT, "A conditional field counts only when it applies.",
         "Jobs approved before submissions were recorded are measured on their record today."),
        shape="ratio", relation="reqs", period="x.approved_on", num="x.fields_done", den="x.fields_total",
        segment="job", words=("Fields completed", "No field completed"),
        empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "approval_compliance", "governance", "Approval compliance", "percent",
        "The share of requisitions approved through the required workflow before sourcing began.",
        "Shows whether approvals are followed.",
        "Requisitions approved before sourcing ÷ requisitions requiring approval × 100",
        (Input("Approval policy and decisions", CAPTURE), APPROVAL),
        (R_COHORT, "Sourcing begins at publication or the first application, whichever is earlier."),
        shape="ratio", relation="reqs", period="x.approved_on", where="x.approval_required", segment="job",
        num=_yes("x.approval_source = 'approval_workflow' AND x.approved_at <= COALESCE(x.sourcing_at, x.approved_at)"),
        words=("Approved before sourcing", "Not approved before sourcing"), empty=NOT_APPLICABLE,
        empty_reason="No requisition in this selection needed an approval.",
    ),
    Metric(
        "scope_change_rate", "governance", "Requirement scope change rate", "percent",
        "The share of approved requirement fields that changed after approval.",
        "Shows how stable requirements are.",
        "Approved requirement fields changed after approval ÷ requirement fields in the approved baseline × 100",
        (BASELINE, Input("Changes after approval", CAPTURE)),
        (R_COHORT, "A field counts once however often it changed. Wording edits to the title or description do not count."),
        shape="ratio", relation="reqs", period="x.approved_on", where="x.baseline_fields > 0",
        num="x.changed_fields", den="x.baseline_fields", segment="job", words=("Changed", "Unchanged"),
        empty_reason="No requisition has been approved with a recorded baseline yet.",
    ),
    Metric(
        "priority_change_count", "governance", "Priority changes", "count",
        "How often a job's priority changed after approval.", "Shows how settled priorities are.",
        "Count of priority changes recorded after approval", (Input("Changes after approval", CAPTURE),), (R_COHORT,),
        shape="sum", relation="reqs", period="x.approved_on", num="x.priority_changes", segment="job",
        empty_reason="No requisition has been approved yet.",
    ),
    Metric(
        "exception_rate", "governance", "Exception rate", "percent",
        "The share of requisitions with at least one governance exception.", "Shows where the process was bypassed.",
        "Requisitions with an exception ÷ requisitions in scope × 100",
        (Input("Recorded exceptions", CAPTURE),),
        (R_COHORT, "An exception is a required approval missing before sourcing, a material change with no reason, "
                   "or a person joining with no approved position open."),
        shape="ratio", relation="reqs", period="x.approved_on", num=_yes("x.exceptions > 0"), segment="job",
        words=("Has an exception", "No exception"), empty_reason="No requisition has been approved yet.",
    ),
    _later(
        "requirement_feasibility", "governance", "Requirement feasibility", "percent",
        "Whether the talent market can supply what the job asks for.", "Would show whether a requirement is realistic.",
        (Input("Approved talent market data", EXTERNAL),), NEEDS_EXTERNAL,
        "Needs an approved talent market data source and method. The number of applicants does not show feasibility.",
    ),
    _later(
        "competitor_talent_movement", "governance", "Competitor talent movement", "count",
        "Where talent moves between companies.", "Would show who competes for the same people.",
        (Input("Licensed talent movement data", EXTERNAL),), NEEDS_EXTERNAL,
        "Needs a licensed and validated external data source.",
    ),
)

# ── The Final Build rows (build document 2026-12-27, section 15) ─────────────
#
# Every figure counts candidates or jobs and opens the list behind it. No
# candidate score, no rank, no private answer. V-HINT grades are Very High,
# High, Medium and Low; only AI Match and Compensation say "Matching".
AI_MATCH = Input("AI Match of the resume", CAPTURE)
INVITATION = Input("Assessment email sent", CAPTURE)
SESSION = Input("Assessment started and completed", CAPTURE)
DECISION = Input("Shortlist, Hold or Not shortlisted, with the person and date", CAPTURE)
REASON = Input("Not shortlisted reason", CAPTURE)
PAY = Input("Expected pay, the job's budget and its limit", JOB_CREATION)
RESULTS = Input("Agreed results", JOB_CREATION)
EDITS = Input("Job changes before publishing, with the person and date", CAPTURE)
HOLD = Input("Hold and Close, with the person and date", CAPTURE)
NEW_JOB = Input("Activation as a new job after 30 days", CAPTURE)
PUBLISHED = Input("Publishing date", CAPTURE)
CREDIT_USE = Input("Credits used when a report is ready", CAPTURE)
LOTS = Input("Credits bought and the date they end", CAPTURE)

R_PEOPLE = (
    "Counts every candidate on the job's list: applied, uploaded or matched, once each. "
    "Archived candidates are left out."
)
R_LIST = "Each number opens the candidates or jobs behind it."
R_NEW_JOB = (
    "A job activated as new after 30 days is a new job, linked to the earlier one. "
    "A report belongs to the job it was written for, so it is never counted twice."
)
R_COMPANY = "Credits belong to the whole company, so the job filters do not change this figure."

_RULES: tuple[Metric, ...] = (
    # Assessments and AI Match: the funnel.
    Metric(
        "ai_match_grades", "funnel", "AI Match grades", "words",
        "How many candidates hold each AI Match grade.",
        "Shows the resumes the team can choose from.", "Count of candidates by AI Match grade",
        (AI_MATCH,), (R_PEOPLE, "A resume AI Matching has not read yet is shown as Not matched yet.", R_LIST),
        shape="words", relation="people", period="x.created_on", num="COALESCE(x.ai_match, 'Not matched yet')",
        total="candidates", segment="job", empty_reason="No candidate is on a job yet.",
    ),
    Metric(
        "ai_match_sent", "funnel", "AI Match of candidates sent the assessment", "words",
        "How many candidates of each AI Match grade were sent the assessment email.",
        "Shows whether the assessment goes to the best matched resumes.",
        "Count of candidates sent the assessment, by their AI Match grade when it was sent",
        (AI_MATCH, INVITATION), (R_PEOPLE, "The grade is the one the candidate held when the email was sent.", R_LIST),
        shape="words", relation="people", period="x.invited_on", where="x.invited_at IS NOT NULL",
        num="COALESCE(x.ai_match_at_send, x.ai_match, 'Not matched yet')", total="sent the assessment",
        segment="job", empty_reason="No assessment email has been sent yet.",
    ),
    Metric(
        "assessments_sent", "funnel", "Assessments sent", "count",
        "Candidates who were sent the one assessment email.", "Shows how many candidates were invited.",
        "Count of candidates sent the assessment email", (INVITATION,), (R_PEOPLE, R_LIST),
        shape="count", relation="people", period="x.invited_on", num="x.invited_at IS NOT NULL", segment="job",
        empty_reason="No assessment email has been sent yet.",
    ),
    Metric(
        "assessments_completed", "funnel", "Assessments completed", "count",
        "Candidates who completed the assessment.", "Shows how many invited candidates finished.",
        "Count of candidates who completed the assessment", (INVITATION, SESSION), (R_PEOPLE, R_LIST),
        shape="count", relation="people", period="x.invited_on", where="x.invited_at IS NOT NULL",
        num="x.completed", segment="job", empty_reason="No assessment email has been sent yet.",
    ),
    Metric(
        "assessment_status", "funnel", "Where each assessment stands", "words",
        "Candidates sent the assessment: not started, in progress, report being written, waiting for credits, "
        "report ready, report failed, or report not shared when the candidate has not shared the result.",
        "Shows where invited candidates are.", "Count of candidates sent the assessment, by where it stands",
        (INVITATION, SESSION, ANALYSIS), (R_PEOPLE, "Completed is report being written, waiting for credits, report "
                                          "ready and report failed together.", R_LIST),
        shape="words", relation="people", period="x.invited_on", where="x.invited_at IS NOT NULL",
        num="x.assessment_state", total="sent the assessment", segment="job",
        empty_reason="No assessment email has been sent yet.",
    ),
    _step(
        "email_to_completion", "Days from the assessment email to completion", "days",
        "Days from the assessment email to the candidate completing the assessment.",
        "Shows how quickly invited candidates finish.", "Completion date minus the date the email was sent",
        "x.invited_on", "x.completed_on", "x.completed_on", (INVITATION, SESSION), relation="people",
        section="speed", segment="job", calendar=True,
    ),
    # V-HINT, performance measures, compensation and join: quality.
    Metric(
        "vhint_overall_result", "quality", "V-HINT Overall Analysis", "words",
        "How many candidates received each Overall Analysis grade.",
        "Shows how well candidates fit each job.", "Count of V-HINT Analyses by Overall Analysis grade",
        (ANALYSIS,),
        (R_WORDS, "The latest Analysis of each candidate, in today's grades: Very High, High, Medium, Low and "
                  "Not enough information.", R_NEW_JOB, R_LIST),
        shape="words", relation="people", period="x.report_on", where="x.vhint IS NOT NULL", num="x.vhint",
        total="analysed", segment="job", empty_reason="No V-HINT Analysis has been written yet.",
    ),
    Metric(
        "ai_match_vhint_differ", "quality", "Where AI Match and V-HINT differ", "words",
        "Candidates whose Overall Analysis grade sits at a different place from their AI Match grade.",
        "Shows where the assessment found more, or less, than the resume showed.",
        "Count of analysed candidates whose two grades differ, by the pair of grades",
        (AI_MATCH, ANALYSIS),
        (R_LIST, "Highly Matching sits beside Very High, Matching beside High, Partly Matching beside Medium and "
                 "Not Matching beside Low. Not enough information is left out."),
        shape="words", relation="people", period="x.report_on", where="x.grades_differ",
        num="'AI Match ' || x.ai_match || ', V-HINT ' || x.vhint", total="candidates", segment="job",
        empty_reason="No analysed candidate has grades that differ.",
    ),
    Metric(
        "agreed_results_source", "quality", "Where the agreed results came from", "words",
        "Each job's agreed results, by whether the company uploaded them, our agents recommended them, or the "
        "company wrote them.",
        "Shows how jobs set the measures candidates are assessed against.",
        "Count of agreed results by where they came from", (RESULTS,), (R_LIST,),
        shape="words", relation="measures", period="x.approved_on", num="x.source", total="agreed results",
        detail="x.measure || ': ' || x.source",
        key="x.measure_key", segment="job", empty_reason="No job has agreed results yet.",
    ),
    Metric(
        "agreed_result_reached", "quality", "Agreed results reached", "words",
        "For each agreed result, how many analysed candidates were Reached, Not reached or Not clear.",
        "Shows which of the company's own measures candidates have met before.",
        "Count of analysed candidates by agreed result and its finding", (RESULTS, ANALYSIS),
        (R_WORDS, "From the candidate's own answers. A result not asked is Not clear.", R_LIST),
        shape="words", relation="reached", period="x.report_on", num="x.measure || ': ' || x.reached",
        total="analysed", segment="job", empty_reason="No V-HINT Analysis has graded an agreed result yet.",
    ),
    Metric(
        "performance_after_joining", "quality", "Performance after joining", "words",
        "How many analysed candidates received each Performance after joining grade.",
        "Shows how candidates are likely to perform against the company's own measures.",
        "Count of V-HINT Analyses by Performance after joining grade", (RESULTS, ANALYSIS),
        (R_WORDS, "A likelihood written in the report, never a result.", R_LIST),
        shape="words", relation="people", period="x.report_on", where="x.perf IS NOT NULL", num="x.perf",
        total="analysed", segment="job", empty_reason="No V-HINT Analysis has a Performance after joining grade yet.",
    ),
    Metric(
        "compensation_fit", "quality", "Compensation", "words",
        "Candidates whose expected pay is Matching, Marginally matching, Not matching or Not stated.",
        "Shows whether the budget suits the candidates.", "Count of candidates by Compensation",
        (PAY,), (R_PEOPLE, "Only jobs with a budget are counted. Nobody's pay is shown.", R_LIST),
        shape="words", relation="people", period="x.created_on", where="x.compensation IS NOT NULL",
        num="x.compensation", total="candidates", segment="job", empty_reason="No job with a budget has candidates yet.",
    ),
    Metric(
        "join_grade_outcome", "quality", "Likely to join beside what happened", "words",
        "Each Likely to join grade beside what happened: Offer, Joined or Withdrew.",
        "Shows how the Likely to join grade compares with what candidates did.",
        "Count of analysed candidates by Likely to join grade and what happened",
        (ANALYSIS, OFFER_SENT, JOINING),
        (R_WORDS, "Withdrew is an offer the candidate declined, or Not shortlisted because the candidate withdrew.",
         "A grade is never treated as a result.", R_LIST),
        shape="words", relation="people", period="x.report_on", where="x.join_word IS NOT NULL AND x.outcome IS NOT NULL",
        num="x.join_word || ': ' || x.outcome", total="with an outcome", segment="job",
        empty_reason="No analysed candidate has an offer, a joining or a withdrawal yet.",
    ),
    # Decisions: the team.
    _step(
        "report_to_decision", "Days from report ready to decision", "days",
        "Days from the V-HINT report being ready to Shortlist, Hold or Not shortlisted.",
        "Shows how long candidates wait for a decision.", "First decision date minus the date the report was ready",
        "x.report_on", "x.decision_on", "x.decision_on", (ANALYSIS, DECISION), relation="people", section="team",
        segment="job", calendar=True,
    ),
    Metric(
        "waiting_for_decision", "team", "Candidates waiting for a decision", "count",
        "Candidates with a ready report and no Shortlist, Hold or Not shortlisted yet.",
        "Shows decisions the team still owes.", "Count of candidates with a ready report and no decision",
        (ANALYSIS, DECISION), ("What is waiting now, whatever the selected period.", R_LIST),
        shape="count", relation="people", num="x.waiting", segment="job", empty=NOT_APPLICABLE,
        empty_reason="No candidate with a ready report is waiting.",
    ),
    Metric(
        "not_shortlisted_reasons", "team", "Not shortlisted reasons", "words",
        "How many candidates were Not shortlisted for each reason, with the text written for Other.",
        "Shows why candidates are not taken forward. The reason is the company's and never reaches the candidate.",
        "Count of Not shortlisted candidates by reason", (DECISION, REASON),
        ("Each candidate's latest Not shortlisted reason.", R_LIST),
        shape="words", relation="people", period="x.decision_on", where="x.reason IS NOT NULL", num="x.reason",
        detail="x.reason || COALESCE(': ' || x.reason_text, '')",
        total="Not shortlisted", segment="job", empty_reason="No candidate has been Not shortlisted with a reason yet.",
    ),
    # Job changes and the 30-day rule: governance.
    Metric(
        "job_changes_before_publishing", "governance", "Job changes before publishing", "words",
        "How often each job was changed before it was published, what was changed and by whom.",
        "Shows how settled a job is when it is published.", "Count of saved changes before publishing, by what changed",
        (EDITS, PUBLISHED), ("Each change counts once for each fact it changed.", R_LIST),
        shape="words", relation="job_changes", period="x.changed_on", num="x.field", total="changes",
        detail="x.field || ', by ' || x.who",
        key="x.change_key", segment="job", empty_reason="No job was changed before publishing.",
    ),
    Metric(
        "jobs_by_validity", "governance", "Jobs under the 30-day rule", "words",
        "Published jobs that are active, on hold, closed or past their 30 days.",
        "Shows which jobs can still take new assessments.", "Count of published jobs by where they stand",
        (PUBLISHED, HOLD),
        ("A job is valid for 30 days from publishing. Hold and Close do not stop the count.", R_NEW_JOB, R_LIST),
        shape="words", relation="jobs", where="x.validity IS NOT NULL", num="x.validity", total="jobs",
        key="x.job_id", segment="job",
        empty_reason="No job has been published yet.",
    ),
    Metric(
        "job_days_left", "governance", "Days left for active jobs", "days",
        "Days left of the 30 days, for each active job.", "Shows which jobs end soon.",
        "The job's 30th day minus today", (PUBLISHED,), ("Counts calendar days, as the job page does.", R_LIST),
        shape="duration", relation="jobs", where="x.validity = 'Active'", start="x.today", end="x.ends_on",
        key="x.job_id", segment="job", calendar=True, empty=NOT_APPLICABLE, empty_reason="No job is active.",
    ),
    Metric(
        "job_days_on_hold", "governance", "Days spent on hold", "days",
        "Days published jobs spent on hold, within their 30 days.", "Shows how long hiring was paused.",
        "Sum of the days from each hold to its removal, or to today, never past the 30th day",
        (HOLD,), ("Each job's days are in its record.", R_LIST),
        shape="sum", relation="jobs", where="x.days_on_hold > 0", num="x.days_on_hold", key="x.job_id",
        segment="job", empty_reason="No job has been on hold.",
    ),
    Metric(
        "jobs_activated_as_new", "governance", "Jobs activated again as new", "count",
        "Jobs created from an earlier job after its 30 days ended.",
        "Shows how often hiring had to start a new 30 days.", "Count of jobs activated from an earlier job",
        (NEW_JOB,), (R_NEW_JOB, R_LIST),
        shape="count", relation="jobs", num="x.previous_job_id IS NOT NULL", key="x.job_id", segment="job",
        empty=NOT_APPLICABLE, empty_reason="No job has been activated again as new.",
    ),
    Metric(
        "new_job_days_added", "governance", "Days added by a new job", "days",
        "For a job activated as new, days from publishing the earlier job to publishing the new one.",
        "Shows the time a new 30 days added to the hiring.", "New job's publishing date minus the earlier job's",
        (NEW_JOB, PUBLISHED), ("Counts calendar days.", R_LIST),
        shape="duration", relation="jobs", where="x.previous_job_id IS NOT NULL", start="x.earlier_published_on",
        end="x.published_on", key="x.job_id", segment="job", calendar=True, empty=NOT_APPLICABLE,
        empty_reason="No job activated as new has been published.",
    ),
    Metric(
        "new_job_candidates_carried", "governance", "Candidates carried to a new job", "count",
        "Candidates of an earlier job carried to the job activated from it.",
        "Shows how many candidates a new 30 days affected.", "Sum of candidates carried from the earlier job",
        (NEW_JOB,), ("Their earlier reports stay readable and are never charged again.", R_LIST),
        shape="sum", relation="jobs", where="x.previous_job_id IS NOT NULL", num="x.carried", key="x.job_id",
        segment="job", empty=NOT_APPLICABLE, empty_reason="No job has been activated again as new.",
    ),
    # Credits: cost.
    Metric(
        "credits_used", "cost", "Credits used", "count",
        "Credits used by V-HINT reports that became ready, by job, job level and month.",
        "Shows where credits go.", "Credits used by ready reports minus credits returned",
        (CREDIT_USE,), ("A report uses 1, 2 or 4 credits by the job's level, once, when it is ready.", R_NEW_JOB, R_LIST),
        shape="sum", relation="charges", period="x.charged_on", num="x.credits", segment="job",
        empty_reason="No report has used credits yet.",
    ),
    Metric(
        "credit_balance", "cost", "Credit balance", "count",
        "Credits the company has left.", "Shows how many reports the company can still receive.",
        "Credits left in every plan that has not ended", (LOTS,), (R_COMPANY,),
        shape="sum", relation="lots", num="x.credits", key="x.lot_id", segment="ends",
        empty_reason="The company has no credits left.",
    ),
    Metric(
        "credit_days_left", "cost", "Days left for credits", "days",
        "Days until the credits that end first.", "Shows when credits must be used or bought.",
        "The date the first credits end minus today", (LOTS,),
        (R_COMPANY, "If credits end on different dates, the nearest date counts.", "Counts calendar days."),
        shape="duration", relation="lots", where="x.nearest", start="x.today", end="x.ends_on", key="x.lot_id",
        segment="ends", calendar=True, empty=NOT_APPLICABLE, empty_reason="No credits have an end date.",
    ),
    Metric(
        "reports_waiting_for_credits", "cost", "Reports waiting for credits", "count",
        "Completed assessments whose report waits until credits are added.",
        "Shows reports the company will receive after buying a plan.",
        "Count of completed assessments waiting for credits", (SESSION, CREDIT_USE),
        ("What is waiting now, whatever the selected period.", R_LIST),
        shape="count", relation="people", num="x.waiting_since IS NOT NULL", segment="job", empty=NOT_APPLICABLE,
        empty_reason="No report is waiting for credits.",
    ),
)

#: In section order, each section's measures in the order written.
METRICS: dict[str, Metric] = {
    metric.id: metric
    for metric in sorted((*_ALL, *_RULES), key=lambda m: [s.key for s in SECTIONS].index(m.section))
}
