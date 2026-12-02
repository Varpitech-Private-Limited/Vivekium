"use client";

/**
 * Ctrl or Cmd plus K: type a few letters, press Enter, be on that page. It
 * lists exactly the navigation the shell was given, so it can never offer a
 * screen this person's rail does not.
 */
import * as React from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import { Search } from "lucide-react";

import type { NavItem } from "@/components/app-shell";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";

export function QuickJump({
  nav,
  open,
  onOpenChange,
}: {
  nav: NavItem[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();

  React.useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "k") return;
      event.preventDefault();
      onOpenChange(true);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onOpenChange]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="top-[22%] max-w-lg translate-y-0 gap-0 overflow-hidden rounded-2xl p-0">
        <DialogTitle className="sr-only">Search pages</DialogTitle>
        <DialogDescription className="sr-only">
          Type a page name and press Enter to open it.
        </DialogDescription>
        <Command label="Search pages">
          <div className="flex items-center gap-3 border-b border-border px-4">
            <Search className="h-4 w-4 shrink-0" aria-hidden="true" />
            <Command.Input
              autoFocus
              placeholder="Where do you want to go?"
              className="h-14 w-full bg-transparent pr-8 text-base outline-none"
            />
          </div>
          <Command.List className="max-h-80 overflow-y-auto p-2">
            <Command.Empty className="px-3 py-6 text-center text-sm">
              No page by that name.
            </Command.Empty>
            {nav.map((item) => (
              <Command.Item
                key={item.href}
                value={item.label}
                onSelect={() => {
                  onOpenChange(false);
                  router.push(item.href);
                }}
                className="flex cursor-pointer items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium data-[selected=true]:bg-secondary"
              >
                {item.icon ? <item.icon className="h-4 w-4" aria-hidden="true" /> : null}
                {item.label}
              </Command.Item>
            ))}
          </Command.List>
        </Command>
      </DialogContent>
    </Dialog>
  );
}
