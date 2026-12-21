"use client";

import { ConfigurationView } from "@/components/intelligence/configuration";
import { demoConfiguration } from "@/lib/demo-sim/intelligence";
import { CompanyPage } from "../../../_components/workspace";

export default function ConfigurationPage() {
  return (
    <CompanyPage title="HR Configuration" needs={["manage_intelligence_configuration"]} description="Sample entries. End one and add the next to see how the history is kept.">
      <ConfigurationView source={demoConfiguration} />
    </CompanyPage>
  );
}
