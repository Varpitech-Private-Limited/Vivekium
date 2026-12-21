import { Ear, Lightbulb, PencilRuler, Search, Sparkles } from "lucide-react";

import { Band, BandHeading } from "./band";
import { StepExplorer } from "./step-explorer";
import { Lineage } from "./visuals";

const LOOP = [
  {
    icon: <Ear />,
    label: "Listen",
    title: "Listen to the industry",
    body: "Understand the needs, experiences, challenges and expectations expressed by Industry, Business and HR Leaders.",
  },
  {
    icon: <Search />,
    label: "Understand",
    title: "Understand the market",
    body: "Examine available products, technologies and approaches to understand what is already addressed and where meaningful gaps remain.",
  },
  {
    icon: <Lightbulb />,
    label: "Identify",
    title: "Identify the actual problem",
    body: "Distil the challenges raised by the industry into a clear understanding of the problem, rather than starting with a technology looking for an application.",
  },
  {
    icon: <PencilRuler />,
    label: "Design",
    title: "Design around real needs",
    body: "Shape a solution in response to the needs and expectations expressed by the people and organisations experiencing the challenge.",
  },
  {
    icon: <Sparkles />,
    label: "Apply",
    title: "Apply AI where it creates value",
    body: "Use Applied AI, domain understanding and appropriate technology to address the identified problem, not simply add AI capabilities to create another generic product.",
  },
] as const;

/** /humalligence: the Lab, how it goes from a challenge to a solution, and what has come of it. */
export function HumalligenceSections() {
  return (
    <>
      <Band tone="canvas" labelledBy="humalligence-title">
        <BandHeading as="h1" id="humalligence-title" title="Humalligence">
          <p>
            A People & Business Solutions Lab grounded in industry understanding, real-world challenges and solutions
            designed through Applied AI.
          </p>
          <p>
            Humalligence is Varpitech&apos;s People & Business Solutions Lab. The right solution begins with
            understanding the actual needs of people and businesses.
          </p>
        </BandHeading>
        <div className="mt-8 grid gap-1 text-sm text-ink">
          <p>Varpitech · People & Business Solutions Lab</p>
          <p>Human Intelligence + Applied AI</p>
        </div>
      </Band>

      <Band tone="dark" labelledBy="humalligence-why-title">
        <BandHeading id="humalligence-why-title" title="Why Humalligence exists">
          <p>
            Humalligence was conceived by the founder to create a disciplined way of understanding the challenges faced
            by people and businesses before designing technology solutions. The Lab interacts with Industry, Business and
            HR Leaders to understand their perspectives, experiences, thoughts, challenges and expectations.
          </p>
          <p>
            It also studies the market and the products and approaches already available. By understanding what existing
            solutions address, and what they leave unresolved, the Lab seeks to identify the actual problems that need
            attention.
          </p>
        </BandHeading>
      </Band>

      <Band tone="canvas" labelledBy="loop-title">
        <BandHeading id="loop-title" title="From expressed challenges to relevant solutions" />
        <div className="mt-8">
          <StepExplorer caption="The Humalligence approach" steps={LOOP} layout="ring" />
        </div>
      </Band>

      <Band tone="surface" labelledBy="interactions-title">
        <BandHeading id="interactions-title" title="100+ interactions with Industry, Business and HR Leaders">
          <p>
            The founder&apos;s interactions with 100+ Industry, Business and HR Leaders provided perspectives and
            insights into real organisational challenges and expectations. These interactions informed the conception of
            Humalligence and the design direction of Vivekium. Their views and experiences informed the thinking; this
            does not imply formal co-development, endorsement or participation in product development.
          </p>
        </BandHeading>
      </Band>

      <Band tone="canvas" labelledBy="lineage-title">
        <BandHeading id="lineage-title" title="Humalligence and Vivekium">
          <p>
            Vivekium is the first major product to emerge from the Humalligence approach. Its conception and design
            direction were informed by insights gathered through the founder&apos;s interactions with Industry, Business
            and HR Leaders. Vivekium translates those industry-informed perspectives into a purpose-built Human
            Intelligence solution through Applied AI.
          </p>
        </BandHeading>
        <div className="mt-12">
          <Lineage current="/humalligence" />
        </div>
      </Band>

      <Band tone="dark" labelledBy="foundation-title">
        <BandHeading id="foundation-title" title="A continuing foundation for Varpitech">
          <p>
            Humalligence is not limited to Vivekium or to a single product. Varpitech intends to continue this process
            of listening, understanding, market exploration, problem discovery and solution design for future People and
            Business challenges.
          </p>
        </BandHeading>
      </Band>
    </>
  );
}
