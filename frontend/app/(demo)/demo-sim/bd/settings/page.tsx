"use client";

import { AccountSettings } from "../../_components/account-settings";

export default function BDSettingsPage() {
  return (
    <AccountSettings
      portal="bd"
      onSave={(draft, id, account) => {
        // The Provider's list of the team shows the same person.
        const member = draft.bdTeam.find((item) => item.id === id);
        if (member) Object.assign(member, account);
      }}
    />
  );
}
