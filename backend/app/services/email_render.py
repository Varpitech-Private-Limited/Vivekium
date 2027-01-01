"""Named email templates, the one HTML layout, and .ics building (ESD §11/§12).

Rendering picks the tenant's highest active EmailTemplate row by name, else
the default below. The defaults are the reviewed copy (owner, 2026-12-21):
plain, short, polite, no praise, no evaluation content, no em dash, signed by
the company or by Vivekium. Owner, 2026-12-26: every platform email is fixed,
formal corporate copy ("Dear <name>," or "Dear Sir or Madam,", a "Kind
regards," sign-off) and no model writes or personalises a body.
`tests/test_candidate_email_copy.py` renders every one and enforces the rules. The candidate application emails live in
`lifecycle_email`; this table holds the rest.
"""
from __future__ import annotations

import html as _html
import re
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EmailTemplate
from app.services.lifecycle_email import START_BUTTON

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

DEFAULT_TEMPLATES: dict[str, tuple[str, str]] = {
    # OTP delivery must work for EVERY user — including platform-level users
    # (Owner/super_admin) who have no tenant and therefore no tenant-authored
    # templates. The body carries the code; it is never logged (ESD §16).
    "otp": (
        "Your Vivekium verification code",
        "Dear Sir or Madam,\n\n"
        "Your Vivekium one-time password is {{code}}. It is valid for "
        "{{ttl_minutes}} minutes.\n\n"
        "If you did not request this code, you may disregard this email.\n\n"
        "Kind regards,\nVivekium",
    ),
    # A pass-through for a fixed message composed in code (the skills reminder
    # in workers/tasks). The name is historical: tenant rows of this name
    # exist from the retired outreach composer and hold the same pass-through.
    "outreach_direct": (
        "{{subject}}",
        "{{body}}",
    ),
    "verification": (
        "Employment verification request for {{candidate_name}}",
        "Dear HR Team,\n\n"
        "{{candidate_name}} has listed your organisation as a previous "
        "employer. Please verify their employment details using this secure "
        "form:\n\n{{verification_link}}\n\n"
        "You may also reply to this email with the details.\n\n"
        "Kind regards,\n{{company_name}} Hiring Team",
    ),
    # The two credit-balance warning tiers, with the balance at send time.
    "credit_warning_low": (
        "Your Vivekium credit balance is low",
        "Dear Sir or Madam,\n\n"
        "{{company_name}} has {{balance_credits}} credits remaining. Each "
        "V-HINT report uses 1, 2 or 4 credits, by the job level. Assessments "
        "continue whatever the balance; a report that finds too few credits "
        "waits until credits are added.\n\n"
        "You can buy a plan from your billing page:\n{{billing_url}}\n\n"
        "Kind regards,\nVivekium",
    ),
    "credit_warning_critical": (
        "Action needed: {{balance_credits}} credits remaining",
        "Dear Sir or Madam,\n\n"
        "{{company_name}} has {{balance_credits}} credits remaining. "
        "Assessments continue, but V-HINT reports wait once the credits are "
        "used up, and are prepared as soon as credits are added.\n\n"
        "Please buy a plan from your billing page:\n{{billing_url}}\n\n"
        "Kind regards,\nVivekium",
    ),
    # The Trial ends one month from purchase, with no carry forward and no
    # extension; sent 7 days and 1 day before the end (final build document,
    # section 11).
    "trial_ending": (
        "Your Vivekium Trial ends on {{end_date}}",
        "Dear Sir or Madam,\n\n"
        "The Trial for {{company_name}} ends on {{end_date}}. Unused Trial "
        "credits do not carry forward, and the Trial cannot be extended. An "
        "assessment already started can still be finished.\n\n"
        "You can choose a plan from your billing page:\n{{billing_url}}\n\n"
        "Kind regards,\nVivekium",
    ),
    # Master Directive Part 5 §7.3 — the GST invoice email that accompanies a
    # settled credit-pack purchase. The invoice itself is a PDF attachment
    # rendered by the worker; the body only confirms the top-up and points at
    # the billing page, where the invoice stays downloadable.
    "credit_invoice": (
        "Your Vivekium plan purchase and invoice {{invoice_number}}",
        "Dear Sir or Madam,\n\n"
        "Your plan purchase for {{company_name}} is confirmed. "
        "{{credits_total}} credits have been added to your account."
        "\n\n{{validity_sentence}}\n\n"
        "Invoice {{invoice_number}} (total Rs. {{total_inr}} incl. GST) is "
        "attached, and remains available from your billing page:\n"
        "{{billing_url}}\n\n"
        "Kind regards,\nVivekium",
    ),
    "interview_invite": (
        "Interview invitation: {{job_title}} at {{company_name}}",
        "Dear {{candidate_name}},\n\n"
        "You are invited to an interview for the {{job_title}} role at "
        "{{company_name}} on {{scheduled_at}}. A calendar invitation is "
        "attached.\n\n"
        "If this time does not work for you, please reply to this email.\n\n"
        "Kind regards,\n{{company_name}} Hiring Team",
    ),
    # ── Names that MUST exist here because a caller sends them ───────────────
    # `render` raises ValueError when a template name resolves to neither a
    # tenant row nor a default, and that raise happens inside the background task,
    # AFTER the API has already answered 200. Three names were being sent with
    # no default and no seeded row, so those invitations were discarded with no
    # email_log row, no audit_log row, and nothing the user could see. The
    # invariant is enforced by tests/test_email_delivery.py, which walks every
    # literal name passed to pickready.send_email in backend/app.
    # The `sender_verification` template was REMOVED with the mailbox OTP on
    # 2026-09-08. It was the only carrier of a six-digit code into a client
    # mailbox, and nothing dispatches it any more. Left in place it would be
    # a renderable OTP email one dispatch call away from coming back.
    # api/admin.py, when the platform owner creates a customer.
    # BACKGROUND VERIFICATION, and it is deliberately a PASS-THROUGH.
    #
    # Every other entry here is a template because the product writes the
    # words. This one is not: the recruitment team reviews and EDITS the
    # standard draft (`bgv_agent.deterministic_body`), and the whole point of
    # that review step is that their version is what the employer receives. A
    # template would silently rewrite it.
    #
    # It still routes through this module rather than around it, so the BGV
    # email inherits everything the delivery path already guarantees: the
    # verified-sender selection, the SES transport, the `email_log` row, the
    # permanent-versus-transient failure taxonomy and the retry policy.
    # The candidate asked for their own profile to be deleted and it has been
    # (feature 7, DPDP Act 2023). DELIBERATELY EMPTY OF CONTEXT: it carries no
    # name, no application, no verification and no count, because by the time
    # this is dispatched there is no record left to describe and describing one
    # would mean the erasure had kept a copy in order to write this letter.
    # The recipient address is the only personal datum involved, and it is
    # already the thing being written to.
    "account_deleted": (
        "Your Vivekium profile has been deleted",
        "Dear Sir or Madam,\n\n"
        "Your profile and all of the data held with it have been permanently "
        "deleted at your request. This cannot be undone.\n\n"
        "You are no longer visible to employer clients registered on the "
        "platform, and any application or assessment in progress has been "
        "cancelled.\n\n"
        "If you did not request this, please reply to this email "
        "immediately.\n\n"
        "Kind regards,\nVivekium",
    ),
    # Feature 8, the six-month renewal. THE ONE SLOT EACH OF THESE CARRIES IS
    # `renewal_url`, and it is the thing that makes their own instruction true.
    # They said "sign in and confirm" for the whole time there was nothing
    # anywhere to confirm with: `consent_renewed_at` was read in three places
    # and written in none, so a candidate who did exactly as asked still
    # advanced to the deletion stage.
    #
    # No name slot, and the original reason for that stands: the sweep that
    # sends these iterates every candidate, and a template with a name in it is
    # one a loop variable will eventually fill with the wrong person's. The
    # link is different in kind rather than an exception to the rule, because
    # it is minted for one candidate inside the same expression that reads
    # their address, and following somebody else's renewal link can only ever
    # keep a profile that asked to stay.
    "consent_renewal_reminder": (
        "Confirm you would like to stay on Vivekium",
        "Dear Sir or Madam,\n\n"
        "It has been six months since you joined or last confirmed your "
        "details, so we are checking that you would still like your profile "
        "kept on the platform.\n\n"
        "Confirm here to stay visible to employer clients registered on the "
        "platform:\n{{renewal_url}}\n\n"
        "You can also sign in and confirm from your profile. If we do not "
        "hear from you, we will write once more before removing your "
        "profile.\n\n"
        "Kind regards,\nVivekium",
    ),
    # THE SENTENCE THIS LETTER HAS TO EARN. It says deletion has not happened
    # yet, so the sweep opens a second window after sending it rather than
    # erasing in the same pass. See the ASSUMPTION in
    # services/consent_lifecycle: read literally the brief puts this letter and
    # the deletion at the same instant, which would warn somebody about
    # something already done.
    "consent_final_warning": (
        "Action needed to keep your Vivekium profile",
        "Dear Sir or Madam,\n\n"
        "We wrote recently asking you to confirm that you would like to stay "
        "on the platform, and we have not heard back.\n\n"
        "If you do not confirm, your profile will be permanently deleted. "
        "That removes your background verification record, which would have "
        "to be obtained again from the beginning, and takes you out of job "
        "matching entirely.\n\n"
        "Confirm here to keep your profile:\n{{renewal_url}}\n\n"
        "You can also sign in and confirm from your profile.\n\n"
        "Kind regards,\nVivekium",
    ),
    # Feature 8, the INACTIVITY rule, and this letter is the whole of change
    # 17. The dormancy path used to read one boolean and erase: no warning, no
    # window, no notice of any kind. A retention rule that deletes without
    # telling anybody is indistinguishable from data loss.
    #
    # It describes the ACT that clears the clock rather than a link, and that
    # is deliberate: the inactivity clock is reset by USING the platform, not
    # by confirming a consent, so a one-click link would be a button that
    # claimed to fix something it does not touch. Signing in is what resets it,
    # which is why that is what the letter asks for.
    "dormancy_deletion_warning": (
        "Your Vivekium profile will be removed unless you sign in",
        "Dear Sir or Madam,\n\n"
        "Your profile has been inactive for a long time, and profiles that "
        "are not being used are removed from the platform.\n\n"
        "Sign in to keep your profile. If you do not, it will be permanently "
        "deleted along with your assessment data and any background "
        "verification record, and that record would have to be obtained again "
        "from the beginning.\n\n"
        "Kind regards,\nVivekium",
    ),
    "bgv_verification": ("{{subject}}", "{{body}}"),
    # Vivekium feature 4, the three candidate-facing BGV letters. Email 2
    # deliberately shares NO verification detail with the candidate (the
    # brief's own rule); emails 3 and 4 carry the HR address PARTIALLY MASKED
    # ({{masked_hr_email}} is produced by bgv_form.masked_email and no route
    # ever passes the full address into a template context).
    "bgv_completed": (
        "Your employment verification is complete",
        "Dear {{candidate_name}},\n\n"
        "A previous employer has completed the employment verification we "
        "requested as part of your application. There is nothing you need "
        "to do.\n\n"
        "Kind regards,\nVivekium",
    ),
    "bgv_no_response": (
        "Awaiting response from your previous employer",
        "Dear {{candidate_name}},\n\n"
        "We asked your previous employer's HR team ({{masked_hr_email}}) to "
        "verify your employment three days ago and have not received a "
        "response.\n\n"
        "It may help to contact their HR team directly and ask them to "
        "complete the verification link we sent. A verification that is not "
        "completed can delay an offer.\n\n"
        "Kind regards,\nVivekium",
    ),
    "bgv_bounced": (
        "We could not reach your previous employer",
        "Dear {{candidate_name}},\n\n"
        "The verification email we sent to your previous employer's HR "
        "address ({{masked_hr_email}}) could not be delivered.\n\n"
        "Please sign in, open your employment history and correct the HR "
        "email address so that we can send the request again.\n\n"
        "Kind regards,\nVivekium",
    ),
    "client_invite": (
        "Your {{tenant_name}} workspace on Vivekium is ready",
        "Dear Sir or Madam,\n\n"
        "A Vivekium workspace has been created for {{tenant_name}}. Please "
        "accept your invitation and sign in here:\n{{invite_link}}\n\n"
        "Kind regards,\nVivekium",
    ),
    # api/companies.py seeds a tenant-EDITABLE row for this name on first use,
    # but a default belongs here too: the seeding and the send are separate
    # steps, and a missing row must degrade to generic copy rather than to a
    # silently lost invitation.
    "staff_invite": (
        "You have been invited to {{company_name}} on Vivekium",
        "Dear {{full_name}},\n\n"
        "{{invited_by}} has invited you to join {{company_name}} on Vivekium "
        "as a {{role_label}}.\n\n"
        "Please accept your invitation here:\n{{invite_link}}\n\n"
        "This link expires on {{expires_on}}.\n\n"
        "Kind regards,\n{{company_name}}",
    ),
    # workers/tasks.py `pickready.send_bgv_inquiry` (add-features spec
    # 2026-09-05, Candidate Verification). A FIXED template by design: the
    # inquiry states facts and asks for facts, no generation involved. The
    # reference line carries the reply token the inbound-email webhook
    # matches the employer's reply on (services/inbound_mail.py), so it must stay
    # in the body in the exact "Reference: BGV-<token>" form.
    "bgv_inquiry": (
        "Employment verification request regarding {{candidate_name}}",
        "Dear HR team at {{employer_name}},\n\n"
        "{{candidate_name}} has listed {{employer_name}} as a previous "
        "employer on their Vivekium candidate profile and has asked us to "
        "request a standard employment verification. Could you please reply "
        "to this email confirming the following, to the extent your policy "
        "allows:\n\n"
        "- Employment duration (dates of joining and exit)\n"
        "- Designation held\n"
        "- Reporting manager\n"
        "- Compensation last drawn\n"
        "- Whether exit formalities were completed\n"
        "- No-objection certificate status\n"
        "- Relieving method (resignation, termination, or contract end)\n\n"
        "Please keep the reference line below in your reply so it reaches "
        "the right record:\n\n"
        "Reference: BGV-{{reply_token}}\n\n"
        "This request was initiated by the candidate. If you are not the "
        "right contact, we would be grateful if you could forward it to the "
        "appropriate team.\n\n"
        "Kind regards,\nVivekium Verification",
    ),
    # ── In-product support (2026-09-10) ─────────────────────────────────────
    #
    # workers/tasks.py `pickready.notify_support_message`, both directions.
    #
    # NEITHER TEMPLATE CARRIES THE MESSAGE BODY, and that is deliberate rather
    # than an omission. The body is free text a human typed, it may quote
    # something a customer pasted out of the product, and an email is the one
    # copy of it this product cannot recall. The notification says a message
    # arrived and where to read it; the reader signs in for the rest. It is
    # also what keeps the candidate boundary structural: there is no
    # substitution here that could carry candidate material even if somebody
    # had pasted some into the thread.
    "support_reply_to_customer": (
        "Vivekium has replied about: {{subject_line}}",
        "Dear Sir or Madam,\n\n"
        "A member of the Vivekium team has replied to your support "
        "conversation, {{subject_line}}.\n\n"
        "You can read the reply and respond here:\n{{support_url}}\n\n"
        "Kind regards,\nVivekium Support",
    ),
    "support_message_for_staff": (
        "{{company_name}} is waiting on a reply: {{subject_line}}",
        "Dear Support Team,\n\n"
        "{{company_name}} has written in about {{subject_line}} and the "
        "conversation is waiting on a reply.\n\n"
        "Open it here:\n{{support_url}}\n\n"
        "Kind regards,\nVivekium",
    ),
}


#: Templates written in the company's voice and signed by it: their HTML header
#: shows the company and the footer says "Sent by Vivekium on behalf of" it.
#: Every other default is Vivekium writing in its own name.
COMPANY_VOICE_TEMPLATES: frozenset[str] = frozenset(
    {"interview_invite", "verification", "bgv_verification", "staff_invite"}
)


def substitute(template: str, context: dict[str, Any]) -> str:
    """Replace {{placeholder}} tokens; unknown placeholders render as ''."""
    return _PLACEHOLDER_RE.sub(
        lambda m: str(context.get(m.group(1), "")), template
    )


#: The email look (owner brief 2026-12-24, W-102): the Vivekium logo, ink
#: headings, violet links, pale violet accents on white. Inline styles only,
#: because mail clients drop stylesheets; the fonts fall back to Arial.
EMAIL_LOGO_URL = "https://vivekium.com/brand/vivekium-logo.png"
_INK = "#060E36"
_TEXT = "#434A68"
_VIOLET = "#7F43EC"
_PALE_VIOLET = "#F5F0FF"
_TEXT_FONT = "Figtree,Arial,sans-serif"
_HEADING_FONT = "Outfit,Arial,sans-serif"


def text_to_html(body: str, company_name: str | None = None) -> str:
    """The ONE HTML layout every email uses, from its approved plain-text body.

    Header: the Vivekium logo over the company name, or over "Vivekium" for a
    platform email. Body: the
    text's paragraphs, list lines as bullets, links as plain links. Footer:
    "Sent by Vivekium on behalf of <Company>", or "Sent by Vivekium", and
    nothing promotional. Every character of the body and the name is
    HTML-escaped first, so pasted markup can never reach an inbox unescaped.
    The text MIME alternative is sent unchanged beside it.
    """
    def inline(value: str) -> str:
        escaped = _html.escape(value)
        escaped = re.sub(r"\*\*(.+?)\*\*", rf'<strong style="font-weight:700;color:{_INK}">\1</strong>', escaped)
        return re.sub(
            r"(https?://[^\s<]+)",
            rf'<a href="\1" style="color:{_VIOLET};font-weight:600">\1</a>',
            escaped,
        )

    blocks: list[str] = []
    for paragraph in re.split(r"\n\s*\n", (body or "").strip()):
        lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
        if not lines:
            continue
        if all(line.startswith(("- ", "* ")) for line in lines):
            items = "".join(f"<li>{inline(line[2:])}</li>" for line in lines)
            blocks.append(f'<ul style="margin:0 0 16px;padding-left:20px">{items}</ul>')
            continue
        if len(lines) == 2 and lines[0] == f"{START_BUTTON}:" and re.fullmatch(r"https?://\S+", lines[1]):
            blocks.append(
                f'<p style="margin:0 0 16px"><a href="{_html.escape(lines[1])}" '
                f'style="display:inline-block;padding:12px 24px;border-radius:12px;background:{_VIOLET};'
                f'color:#FFFFFF;font-weight:700;text-decoration:none">{START_BUTTON}</a></p>'
            )
            continue
        content = "<br>".join(inline(line) for line in lines)
        blocks.append(f'<p style="margin:0 0 16px">{content}</p>')

    company = (company_name or "").strip()
    header = _html.escape(company or "Vivekium")
    footer = (
        f"Sent by Vivekium on behalf of {_html.escape(company)}"
        if company
        else "Sent by Vivekium"
    )
    return (
        f'<div style="max-width:600px;margin:0 auto;padding:24px 16px;background:#FFFFFF;'
        f'font-family:{_TEXT_FONT};font-size:15px;line-height:1.6;color:{_TEXT}">'
        f'<div style="padding-bottom:12px;margin-bottom:20px;border-bottom:2px solid {_PALE_VIOLET}">'
        f'<img src="{EMAIL_LOGO_URL}" alt="Vivekium" width="160" height="47" '
        'style="display:block;border:0;width:160px;height:auto;margin:0 0 12px">'
        f'<div style="font-family:{_HEADING_FONT};font-size:17px;font-weight:700;color:{_INK}">'
        f"{header}</div></div>"
        f'{"".join(blocks)}'
        f'<div style="margin-top:24px;padding:12px 16px;border-radius:12px;background:{_PALE_VIOLET};'
        f'font-size:12px;color:{_TEXT}">{footer}</div>'
        "</div>"
    )


async def render(
    session: AsyncSession,
    tenant_id: uuid.UUID | str | None,
    template_name: str,
    context: dict[str, Any],
) -> tuple[str, str]:
    """Render (subject, body) for a tenant's template by name.

    Uses the highest active version of the tenant's template; falls back to
    the minimal default when the tenant has none.

    ROOT-CAUSE FIX (2026-07-23): tenant_id may legitimately be None —
    platform-level emails (e.g. the Owner/super_admin OTP) have no tenant.
    This used to crash with ValueError('badly formed hexadecimal UUID string')
    from uuid.UUID(str(None)), which was the real reason "Resend key present
    but no email sent". None/unparseable tenant_id now skips the tenant
    template lookup and renders the built-in default instead of crashing.
    """
    parsed_tenant_id: uuid.UUID | None = None
    if tenant_id is not None:
        try:
            parsed_tenant_id = uuid.UUID(str(tenant_id))
        except (ValueError, AttributeError, TypeError):
            parsed_tenant_id = None  # invalid id → default template, no crash

    row = None
    if parsed_tenant_id is not None:
        row = (
            await session.execute(
                select(EmailTemplate)
                .where(
                    EmailTemplate.tenant_id == parsed_tenant_id,
                    EmailTemplate.name == template_name,
                    EmailTemplate.is_active.is_(True),
                )
                .order_by(EmailTemplate.version.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    if row is not None:
        subject_tmpl, body_tmpl = row.subject, row.body
    elif template_name in DEFAULT_TEMPLATES:
        subject_tmpl, body_tmpl = DEFAULT_TEMPLATES[template_name]
    else:
        raise ValueError(
            f"No template named {template_name!r} for tenant and no default exists"
        )
    return substitute(subject_tmpl, context), substitute(body_tmpl, context)


# ── .ics builder for interview invites (ESD §12) ────────────────────────────

def build_ics(
    uid: str,
    summary: str,
    starts_at: datetime,
    duration_minutes: int = 60,
    organizer_email: str | None = None,
    attendee_emails: list[str] | None = None,
    description: str = "",
    location: str = "",
) -> bytes:
    """Build an .ics calendar attachment (icalendar) for an interview invite.

    Sent only via the tenant's verified sending domain — never through a
    Google/Outlook Calendar API (explicit non-goal).
    """
    from icalendar import Calendar, Event, vCalAddress, vText

    cal = Calendar()
    cal.add("prodid", "-//Vivekium//Interview Scheduling//EN")
    cal.add("version", "2.0")
    cal.add("method", "REQUEST")

    event = Event()
    event.add("uid", uid)
    event.add("summary", summary)
    event.add("dtstart", starts_at)
    event.add("dtend", starts_at + timedelta(minutes=duration_minutes))
    event.add("dtstamp", datetime.now(starts_at.tzinfo) if starts_at.tzinfo else datetime.utcnow())
    if description:
        event.add("description", description)
    if location:
        event.add("location", location)
    if organizer_email:
        organizer = vCalAddress(f"MAILTO:{organizer_email}")
        event["organizer"] = organizer
    for email in attendee_emails or []:
        attendee = vCalAddress(f"MAILTO:{email}")
        attendee.params["ROLE"] = vText("REQ-PARTICIPANT")
        attendee.params["RSVP"] = vText("TRUE")
        event.add("attendee", attendee, encode=0)
    cal.add_component(event)
    return cal.to_ical()
