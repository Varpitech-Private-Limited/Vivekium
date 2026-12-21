import { Band, BandHeading } from "./band";
import { DemoBooking } from "./demo-booking";

/** Book Demo (/demo): what the demo is, then the booking calendar. */
export function DemoSection() {
  return (
    <Band id="demo" tone="canvas" labelledBy="demo-title">
      <BandHeading
        as="h1"
        id="demo-title"
        title="Experience a different approach to Human Intelligence Acquisition"
      >
        <p>
          Discover how Vivekium applies AI to help organisations understand people beyond profiles and conventional
          assessments.
        </p>
        <p>
          Request a personalised demonstration and explore V-HINT Analysis in the context of your organisation&apos;s
          requirements.
        </p>
      </BandHeading>
      <h2 className="mt-12 font-display text-title text-ink">Request a demo</h2>
      <p className="mt-2 text-ink">Please select both a preferred date and time.</p>
      <div className="mt-6">
        <DemoBooking />
      </div>
    </Band>
  );
}
