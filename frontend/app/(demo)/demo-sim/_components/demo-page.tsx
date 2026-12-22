"use client";

import * as React from "react";

import { LoadingRows } from "@/components/page-primitives";
import { useLoaded } from "@/lib/demo-sim/store";

/** A titled page that shows its loading state first, like a page with a server. */
export function DemoPage({
  title,
  description,
  actions,
  children,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const loaded = useLoaded();
  return (
    <div>
      <div className="mb-8 flex flex-wrap items-start justify-between gap-4 border-b border-border pb-6">
        <div className="min-w-0">
          <h1 className="type-page-title text-balance">{title}</h1>
          {description ? <p className="mt-2.5 max-w-prose text-pretty text-body">{description}</p> : null}
        </div>
        {loaded && actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {loaded ? children : <LoadingRows rows={4} label={`Loading ${title}`} />}
    </div>
  );
}
