"use client";

import { ConfigurationView } from "@/components/intelligence/configuration";
import { ManageIntelligencePage } from "@/components/intelligence/manage-page";
import { configurationSource } from "@/lib/intelligence-api";

export default function ConfigurationPage() {
  return (
    <ManageIntelligencePage title="HR Configuration" description="Entered once and used by every result. End an item and add the next one when something changes.">
      <ConfigurationView source={configurationSource} />
    </ManageIntelligencePage>
  );
}
