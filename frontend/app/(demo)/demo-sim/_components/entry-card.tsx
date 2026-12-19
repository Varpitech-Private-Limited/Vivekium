import { Logo } from "@/components/brand";
import { MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { Card, CardContent } from "@/components/ui/card";

/** The narrow page a signed-out person sees. */
export function EntryCard({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <>
      <SkipToContent />
      <main id={MAIN_CONTENT_ID} tabIndex={-1} className="mx-auto max-w-lg px-4 py-12 outline-none">
        <Logo height={34} href="/demo-sim" />
        <Card className="mt-8">
          <CardContent className="space-y-6 p-6 sm:p-8">
            <div>
              <h1 className="type-page-title">{title}</h1>
              <p className="mt-2 text-body">{description}</p>
            </div>
            {children}
          </CardContent>
        </Card>
      </main>
    </>
  );
}
