"use client";

import * as React from "react";

import { ComplianceDocumentsSection } from "@/components/compliance-documents-section";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { SAMPLE_DOCUMENT, documentSlots, fileDocument, removeDocument } from "@/lib/demo-sim/workspace";
import type { ComplianceDocumentType } from "@/lib/types";
import { CompanyPage, useRun, useWorkspace } from "../../_components/workspace";

export default function CompliancePage() {
  const { me, workspace, can } = useWorkspace();
  const { run } = useRun();
  const [busyType, setBusyType] = React.useState<ComplianceDocumentType | null>(null);
  if (!me) return null;
  const canEdit = can("manage_compliance_documents");

  const upload = async (type: ComplianceDocumentType) => {
    setBusyType(type);
    await run((draft) => fileDocument(draft, me.companyId, type, me.name), {
      title: "Document filed",
      description: "Your file was not opened. The demo filed its own sample page.",
    });
    setBusyType(null);
  };
  const remove = async (type: ComplianceDocumentType) => {
    setBusyType(type);
    await run((draft) => removeDocument(draft, me.companyId, type), { title: "Document removed" });
    setBusyType(null);
  };

  return (
    <CompanyPage
      title="Compliance and legal documents"
      needs={["view_compliance_documents"]}
      description="Your company's tax and commercial records. Any file you choose here is replaced by a sample page and never leaves your device."
    >
      <div className="space-y-6">
        <ReadOnlyNotice canEdit={canEdit} resource="your company's compliance documents" />
        <ComplianceDocumentsSection
          slots={documentSlots(workspace)}
          busyType={busyType}
          documentHref={() => SAMPLE_DOCUMENT}
          onUpload={canEdit ? upload : undefined}
          onRemove={canEdit ? remove : undefined}
        />
      </div>
    </CompanyPage>
  );
}
