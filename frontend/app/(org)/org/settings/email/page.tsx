import * as React from "react";

import { PageHeader } from "@/components/app-shell";
import { MailboxConnectCard } from "@/components/mailbox-connect-card";
import { LoadingRows } from "@/components/page-primitives";

export const metadata = { title: "Company email" };

export default function OrgCompanyEmailPage() {
  // useSearchParams (the OAuth callback result) needs a Suspense boundary.
  return (
    <>
      <PageHeader
        title="Company email"
        description="Send candidate email from your own hiring address."
      />
      <React.Suspense fallback={<LoadingRows rows={2} label="Loading company email" />}>
        <MailboxConnectCard />
      </React.Suspense>
    </>
  );
}
