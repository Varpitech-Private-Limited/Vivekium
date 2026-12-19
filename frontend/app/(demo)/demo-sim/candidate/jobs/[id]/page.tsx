"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { CheckCircle2 } from "lucide-react";

import { CompanySummary, JobDescriptionSummary } from "@/components/job-description";
import { EmptyState, InlineError, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apply, findCandidate, findCompany, findJob } from "@/lib/demo-sim/actions";
import { act } from "@/lib/demo-sim/store";
import { DemoPage } from "../../../_components/demo-shell";
import { ResumeCard } from "../../../_components/resume-card";
import { useCandidate } from "../../../_components/use-candidate";

/** Read the job, check the resume, confirm two details, apply. */
export default function ApplyPage() {
  const { id } = useParams<{ id: string }>();
  const { candidate, state } = useCandidate();
  const router = useRouter();
  const { toast } = useToast();
  const { profile } = candidate;
  const [edits, setEdits] = React.useState<{ phone?: string; notice?: string }>({});
  const [agreed, setAgreed] = React.useState(false);
  const [checked, setChecked] = React.useState(false);
  const [busy, setBusy] = React.useState(false);

  const job = findJob(state, id);
  const company = findCompany(state, job?.companyId);
  if (!job || !company) {
    return (
      <DemoPage title="Job not found">
        <EmptyState
          title="This job is not in the demo"
          description="The link may be from before the demo data was reset."
          action={<Button asChild><Link href="/demo-sim/candidate">See open jobs</Link></Button>}
        />
      </DemoPage>
    );
  }

  if (job.status === "Draft") {
    return (
      <DemoPage title="Job not open">
        <EmptyState
          title="This job is not open"
          description="It has not been published, so there is nothing to read or apply to yet."
          action={<Button asChild><Link href="/demo-sim/candidate">See open jobs</Link></Button>}
        />
      </DemoPage>
    );
  }

  const phone = edits.phone ?? profile.phone;
  const notice = edits.notice ?? profile.preferences.noticePeriod;
  const application = state.applications.find((a) => a.jobId === job.id && a.candidateId === candidate.id);
  const missingConsent = state.consents.some((consent) => consent.required && !consent.given);
  const errors = {
    phone: phone.trim() ? null : "Enter a phone number.",
    notice: notice.trim() ? null : "Enter your notice period.",
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (errors.phone || errors.notice || !agreed || !profile.resume || missingConsent) return;
    setBusy(true);
    let applicationId = "";
    await act((draft) => {
      const person = findCandidate(draft, candidate.id);
      if (person) {
        person.profile.phone = phone.trim();
        person.profile.preferences.noticePeriod = notice.trim();
      }
      applicationId = apply(draft, candidate.id, job.id);
    });
    toast({ title: "Application submitted", description: `${company.name} has your application.` });
    router.push(`/demo-sim/candidate/applications?application=${applicationId}`);
  };

  return (
    <DemoPage title={job.title} description={`${company.name}, ${job.department}. ${job.location}, ${job.mode.toLowerCase()}.`}>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Section title="About the job">
          <JobDescriptionSummary jd={job.jd} />
          <div className="mt-8 border-t border-border pt-6">
            <CompanySummary
              job={{ company_name: company.name, company_about: company.about, company_industry: company.industry, company_culture: company.culture, company_benefits: company.benefits }}
            />
          </div>
        </Section>

        {application && !busy ? (
          <Section title="You have applied">
            <p className="flex items-center gap-2 text-sm">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" /> Your application is in the stage {application.stage}.
            </p>
            <Button asChild className="mt-5">
              <Link href={`/demo-sim/candidate/applications?application=${application.id}`}>View application</Link>
            </Button>
          </Section>
        ) : job.status !== "Open" ? (
          <Section title="Applications are closed">
            <p className="text-sm">{company.name} is not taking applications for this job.</p>
            <Button asChild className="mt-5"><Link href="/demo-sim/candidate">See open jobs</Link></Button>
          </Section>
        ) : (
          <div className="space-y-6">
            <ResumeCard candidate={candidate} />
            <Section title="Confirm and apply" description="These two answers go with your application.">
              <form onSubmit={submit} noValidate className="space-y-5">
                <FormField label="Phone" htmlFor="apply-phone" required error={checked ? errors.phone : null}>
                  <Input id="apply-phone" type="tel" value={phone} onChange={(event) => setEdits({ ...edits, phone: event.target.value })} />
                </FormField>
                <FormField label="Notice period" htmlFor="apply-notice" required error={checked ? errors.notice : null}>
                  <Input id="apply-notice" value={notice} onChange={(event) => setEdits({ ...edits, notice: event.target.value })} />
                </FormField>
                <label className="flex gap-3 text-sm leading-6">
                  <input type="checkbox" className="mt-1 h-4 w-4 shrink-0" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
                  <span>I agree that {company.name} may use my resume and profile to consider me for this role.</span>
                </label>
                {checked && !profile.resume ? <InlineError>Add your resume above before you apply.</InlineError> : null}
                {checked && !agreed ? <InlineError>Tick the box to share your profile with the company.</InlineError> : null}
                {missingConsent ? (
                  <InlineError>
                    You withdrew a consent that applying needs. <Link className="font-medium underline" href="/demo-sim/candidate/privacy">Review your consents</Link>.
                  </InlineError>
                ) : null}
                <Button type="submit" size="lg" disabled={busy}>{busy ? "Sending" : "Submit application"}</Button>
              </form>
            </Section>
          </div>
        )}
      </div>
    </DemoPage>
  );
}
