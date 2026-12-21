import { Handshake, MonitorPlay, Route } from "lucide-react";

import { Band, BandHeading, IconList } from "./band";
import { OrganisationsArt } from "./visuals";

const EXPLORE = [
  {
    icon: MonitorPlay,
    title: "Product demonstration",
    body: "See the Vivekium process and the V-HINT report experience.",
  },
  {
    icon: Handshake,
    title: "Use-case discussion",
    body: "Discuss organisational needs and the areas where Human Intelligence can add value.",
  },
  {
    icon: Route,
    title: "Pilot conversation",
    body: "Explore a suitable pilot scope, success measures and next steps.",
  },
] as const;

/** /clients: what an organisation can expect. It names no client and shows no logo. */
export function ClientsSections() {
  return (
    <>
      <Band tone="canvas" labelledBy="clients-title">
        <div className="grid gap-12 min-[1024px]:grid-cols-[minmax(0,1.25fr)_minmax(0,.75fr)] min-[1024px]:items-end min-[1024px]:gap-16">
          <BandHeading
            as="h1"
            id="clients-title"
            title="Building relationships with organisations that value Human Intelligence"
          >
            <p>
              Vivekium is opening conversations with organisations interested in a more considered approach to acquiring
              Human Intelligence. This page will grow as client relationships and approved stories are established.
            </p>
          </BandHeading>
          <OrganisationsArt className="max-w-[26rem]" />
        </div>
      </Band>

      <Band tone="surface" labelledBy="exploring-title">
        <BandHeading id="exploring-title" title="For organisations exploring Vivekium">
          <p>
            Organisations can explore the product, understand the V-HINT Analysis approach and discuss how Vivekium may
            address their Human Intelligence requirements. Client stories and case studies can be added as engagements
            are established and publication is authorised.
          </p>
        </BandHeading>
      </Band>

      <Band tone="canvas" labelledBy="explore-title">
        <IconList id="explore-title" title="What organisations can explore" items={EXPLORE} />
        <p className="mt-10 text-sm text-ink">
          Client names, logos and experiences are featured only with the relevant organisation&apos;s approval.
        </p>
      </Band>
    </>
  );
}
