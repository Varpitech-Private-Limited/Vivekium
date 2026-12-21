"use client";

// The requisition questions, shared by the Create Job form and the job page.

import * as React from "react";

import { REQUISITION_COST_FIELDS } from "@/lib/requisition";
import type { FormFieldSpec, FormValue, FormValues } from "@/lib/schema-form";
import { SchemaFields } from "./schema-fields";

export function RequisitionFields({
  fields,
  values,
  errors,
  onChange,
}: {
  fields: FormFieldSpec[];
  values: FormValues;
  errors: Record<string, string>;
  onChange: (key: string, value: FormValue) => void;
}) {
  const [open, setOpen] = React.useState(false);
  // An error nobody can see is not an error message.
  const costError = REQUISITION_COST_FIELDS.some((field) => errors[field.key]);
  const shared = { values, errors, onChange, idPrefix: "requisition" };
  return (
    <div className="space-y-4">
      <SchemaFields fields={fields.filter((field) => !REQUISITION_COST_FIELDS.includes(field))} {...shared} />
      <details open={open || costError} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary className="min-h-11 cursor-pointer py-2.5 text-sm font-medium">Planned costs, optional</summary>
        <div className="pt-2">
          <SchemaFields fields={REQUISITION_COST_FIELDS} {...shared} />
        </div>
      </details>
    </div>
  );
}
