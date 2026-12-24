"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { RotateCcw } from "lucide-react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { useToast } from "@/components/ui/toast";
import { resetDemo, storageWorks, useDemo } from "@/lib/demo-sim/store";
import { signOut } from "@/lib/demo-backend/session";

/** Fixed above every demo page: what this is, and how to start again. */
export function DemoBanner() {
  const { toast } = useToast();
  const router = useRouter();
  useDemo();
  return (
    <div className="sticky top-0 z-40 flex h-11 items-center justify-between gap-3 bg-violet-600 px-4 text-xs text-white sm:text-sm dark:bg-white dark:text-black">
      <p className="min-w-0 leading-tight" role="note">
        Sample data, nothing here is real
        {storageWorks() ? null : ". This browser is not saving changes"}
      </p>
      <AlertDialog>
        <AlertDialogTrigger className="inline-flex h-11 shrink-0 items-center gap-1.5 font-medium underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-current">
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Reset demo data
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Start the demo again?</AlertDialogTitle>
            <AlertDialogDescription>
              Everything you changed in this demo goes back to the sample data you started with.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep my changes</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                resetDemo();
                signOut();
                router.push("/");
                toast({ title: "Demo data reset" });
              }}
            >
              Reset demo data
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
