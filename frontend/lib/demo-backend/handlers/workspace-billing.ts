// Demo backend routes: Billing, and a company registering itself. A purchase
// grants its reports at once and charges nothing, as the product does while
// payments are off. See ../README.md.
import { acceptInvite, addOwner, alreadyBought, balance, buyPlan, expireReports, workspaceFor, type Ledger, type Workspace } from "@/lib/demo-sim/workspace";
import { PLANS, ROLLOVER_MONTHS, TRIAL_DAYS, gstOn, type Plan } from "@/lib/demo-sim/seed-workspace";
import { sendEmail } from "@/lib/demo-sim/actions";
import { getState, newId, update } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import { invoicePdf } from "../pdf/invoice";
import { file, refuse, reply, route } from "../router";
import { accountOf, checkCode, emailCode, issueCode } from "../security-codes";
import { signIn } from "../session";
import { requireSession } from "./auth";
import { change, fields, me, need, passwordRule, workspaceOf, type MoreWorkspace } from "./workspace-shared";

/** One report is 60 sub-units on the server (`SUBUNITS_PER_CREDIT`). */
const PER = 60;
const EVENT: Record<Ledger["event"], string> = { added: "grant", used: "completed_assessment", expired: "expiry" };
const sum = (rows: Ledger[]) => rows.reduce((total, row) => total + row.delta, 0);

const EXHAUSTED =
  "Your credits are used up. New jobs cannot be created. Assessments continue, and each finished candidate's V-HINT report is prepared as soon as credits are added. Buy a plan to continue.";

function alert(level: number, left: number): string | null {
  if (level >= 2) return `Only ${left} credits remaining. V-HINT reports wait once the credits are used up. Buy a plan now.`;
  if (level === 1) return `Credits running low. You have ${left} credits remaining. Buy a plan to keep reports arriving without a wait.`;
  return null;
}

const entry = (row: Ledger) => ({
  id: row.id, event_type: EVENT[row.event], subunits_delta: row.delta * PER, credits_delta: String(row.delta), created_at: row.at, job_candidate_link_id: null,
});

/** The statement first loses what lapsed, as the server does on every read. */
function current(companyId: string): Workspace {
  const at = new Date().toISOString();
  const lapsed = workspaceOf(getState(), companyId)?.lots.some((lot) => lot.left > 0 && lot.expiresAt <= at);
  if (lapsed) update((draft) => expireReports(workspaceFor(draft, companyId), at));
  return workspaceOf(getState(), companyId) ?? workspaceFor(structuredClone(getState()), companyId);
}

function creditSummary(workspace: Workspace) {
  const now = new Date();
  const at = now.toISOString();
  const monthStart = new Date(now.getFullYear(), now.getMonth(), 1).toISOString();
  const rows = workspace.ledger;
  const left = balance(workspace, at);
  const granted = sum(rows.filter((row) => row.event === "added"));
  const expired = -sum(rows.filter((row) => row.event === "expired"));
  const consumed = -sum(rows.filter((row) => row.event === "used"));
  const month = rows.filter((row) => row.at >= monthStart);
  const rollover = sum(rows.filter((row) => row.at < monthStart));
  const lots = workspace.lots.filter((lot) => lot.left > 0 && lot.expiresAt > at).sort((a, b) => a.expiresAt.localeCompare(b.expiresAt));
  const soon = new Date(Date.now() + 14 * 86_400_000).toISOString();
  const exhausted = left <= 0;
  const level = left <= 10 ? 2 : left <= 20 ? 1 : 0;
  return {
    balance_subunits: left * PER,
    balance_credits: String(left),
    subunits_per_credit: PER,
    granted_subunits: granted * PER,
    consumed_subunits: consumed * PER,
    rollover_subunits: rollover * PER,
    rollover_credits: String(rollover),
    expired_subunits: expired * PER,
    expired_credits: String(expired),
    non_expiring_subunits: 0,
    non_expiring_credits: "0",
    expiring_soon_subunits: lots.filter((lot) => lot.expiresAt <= soon).reduce((total, lot) => total + lot.left, 0) * PER,
    expiring_soon_credits: String(lots.filter((lot) => lot.expiresAt <= soon).reduce((total, lot) => total + lot.left, 0)),
    expiring_soon_days: 14,
    next_expiry_at: lots[0]?.expiresAt ?? null,
    credit_validity_months: ROLLOVER_MONTHS,
    lots: lots.map((lot) => ({ lot_id: lot.id, issued_at: lot.at, expires_at: lot.expiresAt, remaining_subunits: lot.left * PER, remaining_credits: String(lot.left) })),
    usage_this_month_subunits: {
      completed_assessment: -sum(month.filter((row) => row.event === "used")) * PER,
      incomplete_assessment: 0,
      no_show: 0,
      old_profile_review: 0,
      adjustment: 0,
    },
    in_deficit: false,
    deficit_message: null,
    exhausted,
    low_balance: level > 0,
    balance_fraction: granted > 0 ? Math.max(0, left) / granted : 0,
    warning_level: level,
    warning_1_threshold_credits: 20,
    warning_2_threshold_credits: 10,
    reports_waiting_for_credits: 0,
    uploads_this_month: 0,
    alert_message: exhausted ? EXHAUSTED : alert(level, left),
    unlimited: false,
  };
}

function overview(companyId: string) {
  const workspace = current(companyId);
  return {
    credits: creditSummary(workspace),
    razorpay_key_id: null,
    recent_ledger: workspace.ledger.slice(0, 25).map(entry),
    transactions: workspace.purchases.slice(0, 25).map((row) => ({
      id: row.id, razorpay_payment_id: null, amount_inr: row.price + row.gst, status: "success", transaction_type: "credit_pack", created_at: row.at,
    })),
  };
}

const planOut = (plan: Plan) => ({
  id: plan.id,
  name: plan.name,
  credits: plan.reports,
  price_inr: plan.price,
  gst_inr: gstOn(plan.price),
  total_inr: plan.price + gstOn(plan.price),
  one_time: Boolean(plan.oneTime),
  popular: plan.id === "growth",
  validity_months: plan.oneTime ? null : ROLLOVER_MONTHS,
  validity_days: plan.oneTime ? TRIAL_DAYS : null,
});

function reader() {
  const viewer = me();
  need(viewer, "view_billing", "Your role cannot see billing.");
  return viewer;
}

route("GET", "/billing/overview", () => overview(reader().companyId));

/** The corner of every company page: balance, days to the nearest expiry, every expiry date. */
route("GET", "/billing/credit-chip", () => {
  const workspace = current(reader().companyId);
  const at = new Date().toISOString();
  const lots = workspace.lots.filter((lot) => lot.left > 0 && lot.expiresAt > at).sort((a, b) => a.expiresAt.localeCompare(b.expiresAt));
  const nearest = lots[0]?.expiresAt;
  return {
    balance_credits: String(balance(workspace, at)),
    days_left: nearest ? Math.max(0, Math.floor((Date.parse(nearest) - Date.now()) / 86_400_000)) : null,
    expiries: lots.map((lot) => ({ expires_at: lot.expiresAt, credits: String(lot.left) })),
    reports_waiting_for_credits: 0,
    unlimited: false,
  };
});

/** Credits for one report at a job level, and the reports the balance allows. */
const LEVEL_CREDITS: Record<string, number> = { "Entry Level": 1, Junior: 1, Managerial: 2, Leadership: 4, CXO: 4 };
route("GET", "/billing/credit-hint", ({ query }) => {
  const level = query.get("level") ?? "";
  const perReport = LEVEL_CREDITS[level];
  if (!perReport) throw refuse(422, "Unknown job level.");
  const left = balance(current(reader().companyId));
  return {
    level,
    credits_per_report: perReport,
    balance_credits: String(left),
    reports_allowed: Math.max(0, Math.floor(left / perReport)),
    unlimited: false,
    levels: Object.entries(LEVEL_CREDITS).map(([name, credits]) => ({ level: name, credits_per_report: credits })),
  };
});

route("GET", "/billing/ledger", ({ query }) => {
  const viewer = reader();
  const skip = Math.max(0, Number(query.get("skip") ?? 0) || 0);
  const limit = Math.min(100, Math.max(1, Number(query.get("limit") ?? 25) || 25));
  return current(viewer.companyId).ledger.slice(skip, skip + limit).map(entry);
});

route("GET", "/billing/public/plans", () => ({ plans: PLANS.map(planOut), gst_rate_percent: 18 }));

route("GET", "/billing/plans", () => {
  const viewer = reader();
  const workspace = workspaceOf(getState(), viewer.companyId) ?? undefined;
  return { plans: PLANS.map((plan) => ({ ...planOut(plan), available: !alreadyBought(workspace, plan.id) })), gst_rate_percent: 18 };
});

route("GET", "/billing/purchases", () =>
  (workspaceOf(getState(), reader().companyId)?.purchases ?? []).map((row) => ({
    id: row.id,
    pack_slug: row.planId,
    credits_purchased: row.reports,
    bonus_credits: 0,
    subtotal_inr: row.price,
    setup_fee_inr: 0,
    gst_inr: row.gst,
    total_inr: row.price + row.gst,
    status: "paid",
    invoice_number: row.invoice,
    created_at: row.at,
    paid_at: row.at,
  })),
);

route("GET", "/billing/purchases/:id/invoice", ({ params }) => {
  const { companyId } = reader();
  const s = getState();
  const row = workspaceOf(s, companyId)?.purchases.find((item) => item.id === params.id);
  if (!row) throw refuse(404, "No invoice for this purchase");
  const validity = planOut(PLANS.find((plan) => plan.id === row.planId) as Plan).validity_days ? `${TRIAL_DAYS} days` : `${ROLLOVER_MONTHS} months`;
  const pdf = invoicePdf({
    number: row.invoice,
    at: row.at,
    billTo: detailsOut(s, companyId),
    states: STATES,
    description: `Vivekium credits: ${row.name}`,
    quantity: row.reports,
    subtotal: row.price,
    total: row.price + row.gst,
    terms: `Unused credits are valid for ${validity} from the date of this invoice. Payment is due in full at purchase. This is a computer-generated invoice.`,
  });
  return file(new Blob([pdf as BlobPart], { type: "application/pdf" }), `${row.invoice}.pdf`, "application/pdf");
});

async function buy(body: unknown) {
  const viewer = me();
  const planId = fields<{ plan_id: string }>(body).plan_id ?? "";
  await change((draft) => buyPlan(draft, viewer.id, planId));
  return { viewer, plan: PLANS.find((item) => item.id === planId) as Plan };
}

route("POST", "/billing/purchase", async ({ body }) => {
  const { viewer, plan } = await buy(body);
  const latest = workspaceOf(getState(), viewer.companyId)?.purchases[0];
  return reply(201, {
    purchase_id: latest?.id ?? newId("buy"),
    razorpay_order_id: "",
    razorpay_key_id: "",
    settled: true,
    total_inr: 0,
    credits: plan.reports,
    bonus_credits: 0,
    subtotal_inr: 0,
    setup_fee_inr: 0,
    gst_inr: 0,
  });
});

route("POST", "/billing/demo/purchase", async ({ body }) => overview((await buy(body)).viewer.companyId));

route("POST", "/billing/purchase/verify", () => {
  me();
  throw refuse(409, "Payments are off, so there is no payment to confirm. The reports were added when you chose the plan.");
});

/* Monthly plans: no sample company subscribes to one */

route("GET", "/billing/monthly/current", () => {
  reader();
  return { plan_slug: null, pending_plan_slug: null, status: null, current_end: null };
});

route("GET", "/billing/monthly/charges", () => {
  reader();
  return [];
});

route("GET", "/billing/monthly/charges/:id/invoice", () => {
  reader();
  throw refuse(404, "No invoice for this charge");
});

route("POST", "/billing/monthly/cancel", () => {
  need(me(), "manage_billing", "Your role can read billing but not change the plan.");
  throw refuse(409, "No active subscription");
});

/* Who the invoice is made out to */

const STATES: Record<string, string> = {
  "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana", "07": "Delhi",
  "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram",
  "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
  "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
  "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh",
  "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
};
const GSTIN = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;
type BillTo = NonNullable<MoreWorkspace["billingDetails"]>;

function detailsOut(s: DemoState, companyId: string) {
  const saved = workspaceOf(s, companyId)?.billingDetails;
  const name = s.companies.find((item) => item.id === companyId)?.name ?? "";
  return {
    legal_name: saved?.legal_name ?? name,
    address: saved?.address ?? "",
    gstin: saved?.gstin ?? "",
    state_code: saved?.state_code ?? "",
    states: Object.entries(STATES).map(([code, stateName]) => ({ code, name: stateName })),
  };
}

route("GET", "/billing/details", () => detailsOut(getState(), reader().companyId));

route("PUT", "/billing/details", async ({ body }) => {
  const viewer = me();
  need(viewer, "manage_billing", "Your role can read billing but not change it.");
  const given = fields<BillTo>(body);
  const next: BillTo = {
    legal_name: given.legal_name?.trim() ?? "",
    address: given.address?.trim() ?? "",
    gstin: given.gstin?.trim().toUpperCase() ?? "",
    state_code: given.state_code ?? "",
  };
  if (!next.legal_name || !next.address) throw refuse(422, "The legal name and address cannot be blank.");
  if (!STATES[next.state_code]) throw refuse(422, "Choose a state from the list.");
  if (next.gstin && !GSTIN.test(next.gstin)) throw refuse(422, "The GSTIN is not in the 15 character GST format.");
  if (next.gstin && next.gstin.slice(0, 2) !== next.state_code) throw refuse(422, "The state must match the first two digits of the GSTIN.");
  await change((draft) => {
    (workspaceFor(draft, viewer.companyId) as MoreWorkspace).billingDetails = next;
  });
  return detailsOut(getState(), viewer.companyId);
});

/* A company registers itself (/company/register): details, a security code, a plan, a password */

interface Registration {
  stage: "verify_email" | "choose_pack" | "set_password";
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  company_name: string;
  industry: string;
  planId: string | null;
}
/** This browser's registration in progress, kept with the rest of the demo. */
type WithRegistration = DemoState & { registration?: Registration | null };
const registration = (s: DemoState) => (s as WithRegistration).registration ?? null;

const stateOut = (s: DemoState) => {
  const pending = registration(s);
  return pending ? { stage: pending.stage, email: pending.email, first_name: pending.first_name, company_name: pending.company_name } : { stage: "details" };
};

type Details = Omit<Registration, "stage" | "planId"> & { industry_other: string | null; password?: string };

function checkDetails(s: DemoState, body: unknown): Registration {
  const given = fields<Details>(body);
  const text = (value: string | null | undefined) => value?.trim() ?? "";
  const industry = text(given.industry) === "Other" ? text(given.industry_other) : text(given.industry);
  const values: Registration = {
    stage: "verify_email",
    first_name: text(given.first_name),
    last_name: text(given.last_name),
    email: text(given.email).toLowerCase(),
    phone: text(given.phone),
    company_name: text(given.company_name),
    industry,
    planId: null,
  };
  if (Object.values(values).some((value) => value === "")) throw refuse(422, "Fill in every field to register your company.");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email)) throw refuse(422, "Enter a valid email address.");
  if (s.companies.some((item) => item.name.toLowerCase() === values.company_name.toLowerCase())) {
    throw refuse(409, "A company with this name is already registered on Vivekium. If it is yours, sign in instead, or contact us.");
  }
  return values;
}

/** The company, its owner and the chosen plan, then the owner is signed in. */
async function createCompany(values: Registration, planId: string) {
  let ownerId = "";
  await change((draft) => {
    checkDetails(draft, values);
    const companyId = newId("co");
    draft.companies.push({ id: companyId, name: values.company_name, industry: values.industry, location: "", about: "", culture: "", benefits: "" });
    const owner = addOwner(draft, companyId, `${values.first_name} ${values.last_name}`, values.email);
    owner.phone = values.phone;
    acceptInvite(draft, owner.id);
    buyPlan(draft, owner.id, planId);
    draft.session.company = owner.id;
    (draft as WithRegistration).registration = null;
    ownerId = owner.id;
  });
  signIn({ portal: "company", personaId: ownerId });
  return requireSession();
}

const CODE_ON_ITS_WAY =
  "If this email address can be used to register a company, a security code is on its way to it. It expires in ten minutes.";

/** The same answer for every address. One that has an account is told so by email, and gets no code. */
function sendRegistrationCode(draft: DemoState, email: string): void {
  const code = issueCode(draft, "company_register", email);
  const pending = registration(draft);
  const known = accountOf(draft, email);
  if (pending?.email !== email) return;
  if (known) sendEmail(draft, { to: email, toName: known, from: "Vivekium", template: "account_exists", data: {} });
  else emailCode(draft, email, pending.first_name, code, "verify");
}

const pendingOrRefuse = (stage: Registration["stage"]) => {
  const pending = registration(getState());
  if (!pending || pending.stage !== stage) throw refuse(409, "Start your registration again from the first step.");
  return pending;
};

const saveRegistration = (next: Registration | null) =>
  change((draft) => {
    (draft as WithRegistration).registration = next;
  });

route("GET", "/company-onboarding/state", () => stateOut(getState()));

route("POST", "/company-onboarding/register", async ({ body }) => {
  const values = checkDetails(getState(), body);
  await change((draft) => {
    (draft as WithRegistration).registration = values;
    sendRegistrationCode(draft, values.email);
  });
  return reply(202, { message: CODE_ON_ITS_WAY });
});

route("POST", "/company-onboarding/code/resend", async ({ body }) => {
  await change((draft) => sendRegistrationCode(draft, (fields<{ email: string }>(body).email ?? "").trim().toLowerCase()));
  return reply(202, { message: CODE_ON_ITS_WAY });
});

route("POST", "/company-onboarding/code/verify", async ({ body }) => {
  const pending = pendingOrRefuse("verify_email");
  let right = false;
  // A wrong code is counted, so the refusal comes after the change is kept.
  await change((draft) => {
    right = checkCode(draft, "company_register", pending.email, fields<{ code: string }>(body).code ?? "");
  });
  if (!right) throw refuse(400, "That security code is not right or has expired. Check the latest email or ask for a new code.");
  if (accountOf(getState(), pending.email)) {
    throw refuse(409, "This email address already has a Vivekium account, so it cannot register a new company. Sign in instead.");
  }
  await saveRegistration({ ...pending, stage: "choose_pack" });
  return stateOut(getState());
});

route("POST", "/company-onboarding/purchase", async ({ body }) => {
  const pending = pendingOrRefuse("choose_pack");
  const planId = fields<{ plan_id: string }>(body).plan_id ?? "";
  const plan = PLANS.find((item) => item.id === planId);
  if (!plan) throw refuse(422, "This plan is not on sale.");
  await saveRegistration({ ...pending, stage: "set_password", planId });
  return { razorpay_order_id: "", razorpay_key_id: "", total_inr: 0, settled: true };
});

route("POST", "/company-onboarding/purchase/verify", () => stateOut(getState()));

route("POST", "/company-onboarding/activate", ({ body }) => {
  const pending = pendingOrRefuse("set_password");
  passwordRule(fields<{ password: string }>(body).password);
  return createCompany(pending, pending.planId ?? "trial");
});

/** One step, for a build with NEXT_PUBLIC_DEMO_MODE: details and password, then the Trial. */
route("POST", "/company-onboarding/demo", ({ body }) => {
  const values = checkDetails(getState(), body);
  passwordRule(fields<{ password: string }>(body).password);
  return createCompany(values, "trial");
});
