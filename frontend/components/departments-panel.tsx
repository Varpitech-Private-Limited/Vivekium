"use client";

/**
 * The company's departments, on the Departments and Staff page (W-55).
 *
 * Departments come first: a job is placed in one and a department head is
 * given one, so this is the only place they are added, renamed or removed. A
 * reader without `manage_departments` sees the list. The server refuses a
 * duplicate name and a department somebody still heads, in its own words.
 */
import * as React from "react";
import { Building2, Check, Pencil, Plus, Trash2, X } from "lucide-react";

import { apiDelete, apiGet, apiPost, apiPut } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import type { Department, StaffMember } from "@/lib/types";
import { usePermissions } from "@/lib/use-permissions";
import { ConfirmButton } from "@/components/confirm-button";
import { ErrorState, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const byName = (a: Department, b: Department) => a.name.localeCompare(b.name);
const said = (error: unknown) =>
  error instanceof Error ? error.message : "That did not work. Try again.";

export function DepartmentsPanel({
  staff,
  onRenamed,
}: {
  staff: StaffMember[];
  /** The team rows print the department's name, so they are read again. */
  onRenamed: () => void;
}) {
  const { can } = usePermissions();
  const canManage = can(CAP.manageDepartments);
  const [departments, setDepartments] = React.useState<Department[] | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [name, setName] = React.useState("");
  const [editing, setEditing] = React.useState<Department | null>(null);
  const [working, setWorking] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      setDepartments(await apiGet<Department[]>("/companies/departments"));
    } catch (failure) {
      setLoadError(said(failure));
    }
  }, []);
  React.useEffect(() => {
    void load();
  }, [load]);

  const run = async (work: () => Promise<void>) => {
    setWorking(true);
    setError(null);
    try {
      await work();
    } catch (failure) {
      setError(said(failure));
    } finally {
      setWorking(false);
    }
  };

  /** Put the server's row in the list, in place of the one it answers. */
  const keep = (row: Department) =>
    setDepartments((current) =>
      [...(current ?? []).filter((item) => item.id !== row.id), row].sort(byName)
    );

  const add = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    void run(async () => {
      keep(await apiPost<Department>("/companies/departments", { name: name.trim() }));
      setName("");
    });
  };

  const rename = (event: React.FormEvent) => {
    event.preventDefault();
    if (!editing?.name.trim()) return;
    void run(async () => {
      keep(
        await apiPut<Department>(`/companies/departments/${editing.id}`, {
          name: editing.name.trim(),
        })
      );
      setEditing(null);
      onRenamed();
    });
  };

  const remove = (department: Department) =>
    void run(async () => {
      await apiDelete(`/companies/departments/${department.id}`);
      setDepartments((current) =>
        (current ?? []).filter((item) => item.id !== department.id)
      );
    });

  const headsOf = (department: Department) =>
    staff
      .filter(
        (member) =>
          member.department_id === department.id &&
          member.status.toLowerCase() !== "disabled"
      )
      .map((member) => member.full_name || member.email)
      .join(", ");

  return (
    <Card className="mb-8">
      <CardHeader>
        <CardTitle>Departments</CardTitle>
        <CardDescription>
          Set these up first. Every job belongs to a department, and each
          department head writes for theirs.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {canManage ? (
          <form onSubmit={add} className="flex max-w-md gap-2">
            <Input
              aria-label="New department name"
              placeholder="Engineering"
              value={name}
              maxLength={255}
              onChange={(event) => setName(event.target.value)}
            />
            <Button type="submit" disabled={working || !name.trim()}>
              <Plus className="h-4 w-4" aria-hidden="true" /> Add department
            </Button>
          </form>
        ) : null}
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : null}
        {loadError ? (
          <ErrorState
            title="Could not load your departments"
            description={loadError}
            action={
              <Button variant="outline" onClick={() => void load()}>
                Try again
              </Button>
            }
          />
        ) : departments === null ? (
          <LoadingRows rows={2} label="Loading departments" />
        ) : departments.length === 0 ? (
          <p className="text-sm">No departments yet.</p>
        ) : (
          <ul className="divide-y divide-border rounded-xl border border-border">
            {departments.map((department) => (
              <li
                key={department.id}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-2"
              >
                {editing?.id === department.id ? (
                  <form onSubmit={rename} className="flex flex-1 gap-2">
                    <Input
                      autoFocus
                      aria-label={`New name for ${department.name}`}
                      value={editing.name}
                      maxLength={255}
                      onChange={(event) =>
                        setEditing({ ...editing, name: event.target.value })
                      }
                    />
                    <Button type="submit" size="sm" disabled={working || !editing.name.trim()}>
                      <Check className="h-3.5 w-3.5" aria-hidden="true" /> Save
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setEditing(null)}
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" /> Cancel
                    </Button>
                  </form>
                ) : (
                  <>
                    <div className="flex min-w-0 items-center gap-3">
                      <Building2 className="h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="font-medium">{department.name}</p>
                        <p className="text-xs">
                          {headsOf(department) || "No department head yet"}
                        </p>
                      </div>
                    </div>
                    {canManage ? (
                      <div className="flex gap-2">
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={working}
                          aria-label={`Rename ${department.name}`}
                          onClick={() => setEditing(department)}
                        >
                          <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Rename
                        </Button>
                        <ConfirmButton
                          variant="ghost"
                          size="sm"
                          disabled={working}
                          aria-label={`Remove ${department.name}`}
                          title={`Remove ${department.name}?`}
                          description="It leaves the lists you choose from. Jobs already in it keep it, and adding the name again brings it back."
                          confirmLabel="Remove"
                          onConfirm={() => remove(department)}
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" /> Remove
                        </ConfirmButton>
                      </div>
                    ) : null}
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
