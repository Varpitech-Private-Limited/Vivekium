"use client";

import * as React from "react";
import Link from "next/link";
import { BellRing } from "lucide-react";

import { EmptyState } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { moment } from "@/lib/demo-sim/format";
import { act } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";
import { useCandidate } from "../../_components/use-candidate";

export default function UpdatesPage() {
  const { candidate, state } = useCandidate();
  const mine = state.notices.filter((notice) => notice.to === candidate.id);
  const unread = mine.some((notice) => !notice.read);

  return (
    <DemoPage
      title="Updates"
      description="Everything that has happened on your applications, in one place."
      actions={
        unread ? (
          <Button
            variant="outline"
            onClick={() =>
              void act((draft) => {
                draft.notices.forEach((notice) => {
                  if (notice.to === candidate.id) notice.read = true;
                });
              })
            }
          >
            Mark all as read
          </Button>
        ) : null
      }
    >
      {mine.length === 0 ? (
        <EmptyState icon={BellRing} title="Nothing yet" description="When you apply for a role, and every time something moves, it will appear here." />
      ) : (
        <ul className="space-y-3">
          {mine.map((notice) => (
            <li key={notice.id}>
              <Card>
                <CardContent className="space-y-2 pt-6">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                    <h2 className="flex items-baseline gap-2 text-subheading font-semibold">
                      {notice.read ? null : <span className="h-2 w-2 shrink-0 rounded-full bg-brand-600" aria-hidden="true" />}
                      {notice.title}
                      {notice.read ? null : <span className="sr-only"> (unread)</span>}
                    </h2>
                    <span className="text-xs">{moment(notice.at)}</span>
                  </div>
                  <p className="text-sm">{notice.body}</p>
                  {notice.href ? (
                    <Button asChild size="sm" variant="outline">
                      <Link
                        href={notice.href}
                        aria-label={`Open: ${notice.title}, ${notice.body}`}
                        onClick={() =>
                          void act((draft) => {
                            const row = draft.notices.find((item) => item.id === notice.id);
                            if (row) row.read = true;
                          })
                        }
                      >
                        Open
                      </Link>
                    </Button>
                  ) : null}
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </DemoPage>
  );
}
