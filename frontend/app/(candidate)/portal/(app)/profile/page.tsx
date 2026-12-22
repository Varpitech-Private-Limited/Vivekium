// My Profile, the candidate's single, unified profile (client decision,
// 2026-07-27). It holds everything a candidate maintains about themselves:
//
//   * account details and, for password accounts, the password;
//   * their photo (owner 2026-12-21);
//   * the MAIN resume, uploadable and re-uploadable at any time;
//   * their employment history and, for an experienced candidate only, its
//     background verification (a fresher has no previous employer);
//   * the profile form, with "Autofill from resume" at its top and the facts
//     every application carries (pay, notice, joining date, documents held);
//   * keeping the profile, and deleting it;
//   * the appearance toggle (the only place it lives, claude.md rule 10).
//
// Consents and a copy of your data live on Privacy Consent (owner
// 2026-12-21). Role is deliberately not shown: a candidate has exactly one.
// The destructive card is last.

import { SettingsPage } from "@/components/settings-page";
import { BackgroundVerificationCard } from "@/components/background-verification-card";
import { CandidatePhotoCard } from "@/components/candidate-photo-card";
import { ConsentRenewalCard } from "@/components/consent-renewal-card";
import { EmploymentHistoryCard } from "@/components/employment-history-card";
import { CandidateProfileForm } from "@/components/candidate-profile-form";
import { DeleteProfileCard } from "@/components/delete-profile-card";
import { MainResumeCard } from "@/components/main-resume-card";
import { ProjectsSection } from "@/components/projects-section";

export const metadata = { title: "My Profile" };

export default function CandidateProfilePage() {
  return (
    <SettingsPage
      title="My Profile"
      description="Your details, your main resume, and the answers sent with every application."
      showRole={false}
    >
      <CandidatePhotoCard />
      <CandidateProfileForm />
      <MainResumeCard />
      <EmploymentHistoryCard />
      <BackgroundVerificationCard />
      {/* The assessment's project prompt links here. */}
      <div id="projects" className="scroll-mt-36 md:scroll-mt-24">
        <ProjectsSection />
      </div>
      <ConsentRenewalCard />
      {/* LAST, and that is the whole placement argument: a destructive
          control above the things it destroys invites a mis-click from
          somebody who came here to edit their resume. */}
      <DeleteProfileCard />
    </SettingsPage>
  );
}
