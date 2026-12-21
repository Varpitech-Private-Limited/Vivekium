"use client";

import * as React from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { ExternalLink, X } from "lucide-react";

import { LegalCard } from "@/components/legal/legal-card";
import { LegalSections } from "@/components/legal/legal-sections";
import { Dialog, DialogClose, DialogOverlay, DialogPortal, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { PRIVACY_POLICY, TERMS_OF_SERVICE, type LegalDocument } from "@/lib/legal/documents";

/**
 * The document's name as a control that opens it over the page. Read only: it
 * has a close and no answer. `fullPage={false}` is for the demo, which never
 * leads out of itself.
 */
export function LegalDocumentLink({ document, fullPage = true }: { document: LegalDocument; fullPage?: boolean }) {
  return (
    <Dialog>
      <DialogTrigger
        type="button"
        className="rounded-sm font-medium underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
      >
        {document.name}
      </DialogTrigger>
      <DialogPortal>
        <DialogOverlay />
        {/* Not DialogContent: that primitive draws its own frame and its own close. */}
        <DialogPrimitive.Content
          aria-describedby={undefined}
          className="fixed left-1/2 top-1/2 z-50 w-[90%] max-w-[500px] -translate-x-1/2 -translate-y-1/2 duration-200 focus:outline-none data-[state=closed]:animate-out data-[state=open]:animate-in data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0"
        >
          <LegalCard
            title={document.name}
            heading={DialogTitle}
            className="max-h-[85dvh] min-[600px]:max-h-[min(400px,85dvh)]"
            close={
              <DialogClose className="grid size-10 shrink-0 place-items-center rounded-lg transition-colors duration-150 ease-in-out hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                <X className="size-6" aria-hidden="true" />
                <span className="sr-only">Close</span>
              </DialogClose>
            }
          >
            {document.heading === document.name ? null : <h3>{document.heading}</h3>}
            <p>{document.lead}</p>
            <p>{document.effective}</p>
            {fullPage ? (
              <p>
                <a
                  href={document.path}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold underline underline-offset-4"
                >
                  Open the full page
                  <ExternalLink className="size-4" aria-hidden="true" />
                  <span className="sr-only"> in a new tab</span>
                </a>
              </p>
            ) : null}
            <p>{document.preamble}</p>
            <LegalSections document={document} inCard />
          </LegalCard>
        </DialogPrimitive.Content>
      </DialogPortal>
    </Dialog>
  );
}

/** A sentence with each legal document it names turned into its control. */
export function WithLegalLinks({ text, fullPage }: { text: string; fullPage?: boolean }) {
  return text.split(/(Terms of Service|Privacy Policy)/).map((part, index) => {
    const document = [TERMS_OF_SERVICE, PRIVACY_POLICY].find(({ name }) => name === part);
    return document ? (
      <LegalDocumentLink key={index} document={document} fullPage={fullPage} />
    ) : (
      <React.Fragment key={index}>{part}</React.Fragment>
    );
  });
}
