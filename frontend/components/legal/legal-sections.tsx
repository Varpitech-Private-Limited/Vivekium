import * as React from "react";

import type { LegalDocument } from "@/lib/legal/documents";

const CONTACT_EMAIL = "contact@vivekium.com";

/** The text with the contact address as a link wherever it is named. */
function WithContact({ text }: { text: string }) {
  return text.split(CONTACT_EMAIL).map((part, index) => (
    <React.Fragment key={index}>
      {index > 0 ? (
        <a className="font-semibold text-violet-600 underline underline-offset-4" href={`mailto:${CONTACT_EMAIL}`}>
          {CONTACT_EMAIL}
        </a>
      ) : null}
      {part}
    </React.Fragment>
  ));
}

const sectionId = (index: number) => `section-${index + 1}`;

/** The full page's contents list: every section, linked. */
export function LegalContents({ document }: { document: LegalDocument }) {
  return (
    <nav aria-labelledby="contents-title" className="mt-10 border-y border-border py-6">
      <h2 id="contents-title" className="text-xl font-semibold">Contents</h2>
      <ul className="mt-3 gap-x-8 sm:columns-2">
        {document.sections.map(([title], index) => (
          <li key={title} className="break-inside-avoid">
            <a
              href={`#${sectionId(index)}`}
              className="block rounded-sm py-1.5 underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {title}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** The numbered sections of one legal document, for the full page and (with
 *  `inCard`, one heading level down and spaced by the card) the card. */
export function LegalSections({ document, inCard = false }: { document: LegalDocument; inCard?: boolean }) {
  const Heading = inCard ? "h3" : "h2";
  return (
    <>
      {document.sections.map(([title, body], index) => (
        // The ids belong to the page; `scroll-mt-24` clears the fixed header.
        <section key={title} id={inCard ? undefined : sectionId(index)} className={inCard ? undefined : "scroll-mt-24"}>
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
