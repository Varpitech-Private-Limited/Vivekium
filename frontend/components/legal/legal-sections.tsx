import type { LegalDocument } from "@/lib/legal/documents";

const CONTACT_EMAIL = "contact@vivekium.com";

/** The numbered or named sections of one legal document, for the full page and
 *  (with `inCard`, one heading level down and spaced by the card) the card. */
export function LegalSections({ document, inCard = false }: { document: LegalDocument; inCard?: boolean }) {
  const Heading = inCard ? "h3" : "h2";
  const heading = inCard ? undefined : "text-xl font-semibold";
  return (
    <>
      {document.sections.map(([title, body], index) => (
        <section key={title}>
          <Heading className={heading}>
            {document.numbered ? `${index + 1}. ` : null}
            {title}
          </Heading>
          <p className={inCard ? undefined : "mt-3 text-pretty leading-8"}>{body}</p>
        </section>
      ))}
      <section>
        <Heading className={heading}>{document.contact.title}</Heading>
        <p className={inCard ? undefined : "mt-3 leading-8"}>
          {document.contact.before}
          <a className="font-semibold text-brand-600 underline underline-offset-4" href={`mailto:${CONTACT_EMAIL}`}>
            {CONTACT_EMAIL}
          </a>
          {document.contact.after}
        </p>
      </section>
    </>
  );
}
