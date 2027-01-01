import { AlertCircle } from "lucide-react";

import { PublicNotice } from "@/components/public-shell";

/** A shared link whose job is closed or unknown: the page's own words, with status 404. */
export default function JobNotFound() {
  return (
    <PublicNotice
      tone="error"
      icon={<AlertCircle className="h-7 w-7" aria-hidden="true" />}
      title="This job is not available"
      description="The link may be mistyped, or the role has been closed. Check the link with the employer who shared it."
    />
  );
}
