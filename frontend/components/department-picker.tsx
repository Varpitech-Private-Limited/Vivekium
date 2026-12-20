"use client";

/**
 * The one department picker (the leadership release, 2026-09-29, spec 13).
 *
 * A department is a ROW now, not a string a person types: a Functional Head
 * is confined to one by its id, so a job typed "engineering " and a job typed
 * "Engineering" must land in the same department, and the way to make that
 * true is to pick from the company's list. Used by the Create Job form, the
 * job page's details editor and the Staff page's Functional Head invite.
 *
 * PICKED here, never added: departments are set up on the Departments and
 * Staff page, before the first job (W-55).
 */
import * as React from "react";

import { apiGet } from "@/lib/api";
import type { Department } from "@/lib/types";
import { FormField } from "@/components/ui/form";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export function DepartmentPicker({
  id,
  value,
  onChange,
  required = false,
  label = "Department",
  hint,
  error,
}: {
  id: string;
  /** The selected department's id, or "" for none. */
  value: string;
  onChange: (department: Department) => void;
  required?: boolean;
  label?: string;
  hint?: string;
  /** A validation message from the form that owns the value. */
  error?: string | null;
}) {
  const [departments, setDepartments] = React.useState<Department[] | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let live = true;
    apiGet<Department[]>("/companies/departments").then(
      (rows) => {
        if (live) setDepartments(rows);
      },
      (error) => {
        if (live) {
          setLoadError(
            error instanceof Error ? error.message : "Could not load departments."
          );
        }
      }
    );
    return () => {
      live = false;
    };
  }, []);

  return (
      <FormField
        label={label}
        htmlFor={id}
        required={required}
        hint={
          departments?.length === 0
            ? "Your company has no departments yet. Your Super Admin adds them on the Departments and Staff page."
            : hint
        }
        error={error ?? loadError ?? undefined}
      >
        <Select
          value={value}
          onValueChange={(selected) => {
            const department = departments?.find((row) => row.id === selected);
            if (department) onChange(department);
          }}
        >
          <SelectTrigger id={id}>
            <SelectValue
              placeholder={
                departments?.length !== 0 ? "Choose a department" : "No departments yet"
              }
            />
          </SelectTrigger>
          <SelectContent>
            {departments?.map((department) => (
              <SelectItem key={department.id} value={department.id}>
                {department.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </FormField>
  );
}
