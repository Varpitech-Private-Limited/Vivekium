"use client";

// Applying from a shared job link (owner 2026-12-21).
//
// The public /apply/{job} page sends a signed-in candidate here, with the job
// in the address so it survives sign-in. A candidate whose profile is not
// complete completes it first (autofill from resume at the top, the rest by
// hand); only then does the application render, and it is one click plus the
// questions for this role.

import * as React from "react";
import { useParams } from "next/navigation";
import { Loader2 } from "lucide-react";

import { apiGet } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";
import { PageHeader } from "@/components/app-shell";
import { ApplyForm } from "@/components/apply-form";
import { CandidateProfileForm, type ProfileFormPayload } from "@/components/candidate-profile-form";
import { ErrorState, Section } from "@/components/page-primitives";

interface PortalJob {
  id: string;
  title: string;
  company_name?: string | null;
  department?: string | null;
}

export default function ApplyFromLinkPage() {
  const { job_uuid: jobId } = useParams<{ job_uuid: string }>();
  const [job, setJob] = React.useState<PortalJob | null>(null);
  const [complete, setComplete] = React.useState<boolean | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    Promise.all([
      apiGet<PortalJob>(`/portal/jobs/${jobId}`),
      apiGet<ProfileFormPayload>("/portal/me/profile-form"),
    ])
      .then(([loadedJob, profile]) => {
        if (!active) return;
        setJob(loadedJob);
        setComplete(profile.complete);
      })
      .catch((failure) => {
        if (active) setError(apiErrorMessage(failure));
      });
    return () => {
      active = false;
    };
  }, [jobId]);

  if (error) {
    return <ErrorState title="We could not open this application" description={error} />;
  }
  if (!job || complete === null) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        Opening your application
      </p>
    );
  }

  const where = [job.company_name, job.department].filter(Boolean).join(" · ");
  return (
    <div className="space-y-6">
      <PageHeader
        title={`Apply for ${job.title}`}
        description={where || undefined}
      />
      {complete ? (
        <Section
          title="Your application"
          description="Your profile goes with this application. Answer the question for this role and submit."
        >
          <ApplyForm
            jobId={job.id}
            jobTitle={job.title}
            companyName={job.company_name}
            source="external_link"
          />
        </Section>
      ) : (
        <>
          <Section
            title="Complete your profile first"
            description={`Employers read your profile with every application. Once it is complete you can submit your application for ${job.title}.`}
          >
            <ol className="list-decimal space-y-1 pl-5 text-sm">
              <li>Upload your resume to fill in what it covers.</li>
              <li>Complete the remaining fields and save.</li>
              <li>Submit your application.</li>
            </ol>
          </Section>
          <CandidateProfileForm onSaved={(saved) => setComplete(saved.complete)} />
        </>
      )}
    </div>
  );
}
