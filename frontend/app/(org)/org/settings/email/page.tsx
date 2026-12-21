import * as React from "react";

import { PageHeader } from "@/components/app-shell";
import { MailboxConnectCard } from "@/components/mailbox-connect-card";
import { LoadingRows } from "@/components/page-primitives";

export const metadata = { title: "Your mailbox" };

export default function OrgCompanyEmailPage() {
  // useSearchParams (the OAuth callback result) needs a Suspense boundary.
  return (
    <>
      <PageHeader
        title="Your mailbox"
        description="Connect the Google or Microsoft mailbox you send candidate email from."
      />
      <React.Suspense fallback={<LoadingRows rows={2} label="Loading your mailbox" />}>
        <MailboxConnectCard />
      </React.Suspense>
    </>
  );
}
