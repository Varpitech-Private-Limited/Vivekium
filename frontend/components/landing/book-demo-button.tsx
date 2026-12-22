import Link from "next/link";

import { Button } from "@/components/ui/button";

/**
 * The one Book Demo action. The header, the hero and every closing band draw
 * this component, so label, look, states and destination cannot differ. It
 * takes no props on purpose.
 */
export function BookDemoButton() {
  return (
    <Button asChild size="lg" className="px-6 text-base">
      <Link href="/demo">Book Demo</Link>
    </Button>
  );
}
