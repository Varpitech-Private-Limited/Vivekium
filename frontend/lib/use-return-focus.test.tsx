// @vitest-environment jsdom
import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";

afterEach(cleanup);

const KINDS = {
  dialog: ({ open, close }: { open: boolean; close: () => void }) => (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent><DialogTitle>Panel</DialogTitle><DialogDescription>Words</DialogDescription></DialogContent>
    </Dialog>
  ),
  sheet: ({ open, close }: { open: boolean; close: () => void }) => (
    <Sheet open={open} onOpenChange={close}>
      <SheetContent><SheetTitle>Panel</SheetTitle><SheetDescription>Words</SheetDescription></SheetContent>
    </Sheet>
  ),
  "alert dialog": ({ open, close }: { open: boolean; close: () => void }) => (
    <AlertDialog open={open} onOpenChange={close}>
      <AlertDialogContent>
        <AlertDialogTitle>Panel</AlertDialogTitle><AlertDialogDescription>Words</AlertDialogDescription>
        <AlertDialogCancel>Close</AlertDialogCancel>
      </AlertDialogContent>
    </AlertDialog>
  ),
};

/** A page whose dialog opens from state, with no Radix trigger. */
function Page({ kind, keepsRow = true }: { kind: keyof typeof KINDS; keepsRow?: boolean }) {
  const [open, setOpen] = React.useState(false);
  const [row, setRow] = React.useState(true);
  const Kind = KINDS[kind];
  const close = () => {
    setOpen(false);
    setRow(keepsRow);
  };
  return (
    <main tabIndex={-1}>
      {row ? <button onClick={() => setOpen(true)}>Open</button> : null}
      <button id="more">More</button>
      <div role="menu" aria-labelledby="more">
        <div role="menuitem" tabIndex={-1} onClick={() => setOpen(true)}>Open from the menu</div>
      </div>
      <Kind open={open} close={close} />
    </main>
  );
}

async function openAndClose(opener: HTMLElement) {
  act(() => opener.focus());
  fireEvent.click(opener);
  await waitFor(() => expect(screen.getByText("Panel").parentElement!.parentElement!.contains(document.activeElement)).toBe(true));
  fireEvent.click(screen.getByRole("button", { name: "Close" }));
  await waitFor(() => expect(screen.queryByText("Panel")).toBeNull());
}

describe.each(Object.keys(KINDS) as (keyof typeof KINDS)[])("a %s opened from state", (kind) => {
  it("gives focus back to the button that opened it", async () => {
    render(<Page kind={kind} />);
    const opener = screen.getByRole("button", { name: "Open" });
    await openAndClose(opener);
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("gives focus to the menu's button when a menu item opened it", async () => {
    render(<Page kind={kind} />);
    await openAndClose(screen.getByRole("menuitem"));
    await waitFor(() => expect(document.activeElement?.id).toBe("more"));
  });

  it("gives focus to the page when its opener has gone", async () => {
    render(<Page kind={kind} keepsRow={false} />);
    await openAndClose(screen.getByRole("button", { name: "Open" }));
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("main")));
  });
});
