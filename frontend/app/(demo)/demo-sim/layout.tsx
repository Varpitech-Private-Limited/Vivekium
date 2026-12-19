import type { Metadata } from "next";

import { DemoBanner } from "./_components/demo-banner";

export const metadata: Metadata = {
  title: { default: "Product demo", template: "%s | Vivekium demo" },
  description: "A simulation of Vivekium with sample data.",
  robots: { index: false, follow: false },
};

export default function DemoLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-canvas text-foreground">
      <DemoBanner />
      {children}
    </div>
  );
}
