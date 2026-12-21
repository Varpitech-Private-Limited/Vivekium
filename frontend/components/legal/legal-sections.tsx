import * as React from "react";

import type { LegalDocument } from "@/lib/legal/documents";

const CONTACT_EMAIL = "contact@vivekium.com";

/** The text with the contact address as a link wherever it is named. */
function WithContact({ text }: { text: string }) {
  return text.split(CONTACT_EMAIL).map((part, index) => (
    <React.Fragment key={index}>
      {index > 0 ? (
        <a className="font-semibold text-brand-600 underline underline-offset-4" href={`mailto:${CONTACT_EMAIL}`}>
          {CONTACT_EMAIL}
        </a>
      ) : null}
      {part}
    </React.Fragment>
  ));
}

/** The numbered sections of one legal document, for the full page and (with
 *  `inCard`, one heading level down and spaced by the card) the card. */
export function LegalSections({ document, inCard = false }: { document: LegalDocument; inCard?: boolean }) {
  const Heading = inCard ? "h3" : "h2";
  return (
    <>
      {document.sections.map(([title, body]) => (
        <section key={title}>
          <Heading className={inCard ? undefined : "text-xl font-semibold"}>{title}</Heading>
          {body.map((block) =>
            typeof block === "string" ? (
              <p key={block} className={inCard ? "[p+&]:mt-[0.75em]" : "mt-3 text-pretty leading-8"}>
                <WithContact text={block} />
              </p>
            ) : (
              <ul key={block[0]} className={inCard ? "my-[0.75em] list-disc" : "mt-3 list-disc space-y-2 pl-6 leading-8"}>
                {block.map((item) => (
                  <li key={item} className="text-pretty">{item}</li>
                ))}
              </ul>
            ),
          )}
        </section>
      ))}
    </>
  );
}
