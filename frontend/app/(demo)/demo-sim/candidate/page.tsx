"use client";

import * as React from "react";
import Link from "next/link";
import { Briefcase, CheckCircle2, MapPin, Search } from "lucide-react";

import { EmptyState } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { findCompany } from "@/lib/demo-sim/actions";
import { day } from "@/lib/demo-sim/format";
import { DemoPage } from "../_components/demo-shell";
import { useCandidate } from "../_components/use-candidate";

const ANY = "Any way of working";

export default function NewJobsPage() {
  const { candidate, state } = useCandidate();
  const [search, setSearch] = React.useState("");
  const [mode, setMode] = React.useState(ANY);

  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const jobs = state.jobs.filter((job) => {
    const text = [job.title, job.department, job.location, findCompany(state, job.companyId)?.name, ...job.jd.skills].join(" ").toLowerCase();
    return job.status === "Open" && (mode === ANY || job.mode === mode) && words.every((word) => text.includes(word));
  });

  return (
    <DemoPage title="New Jobs" description="Open roles you can read about and apply to.">
      <div className="mb-8 flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1 sm:max-w-md">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
          <Input type="search" className="pl-10" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Role, skill, company or city" aria-label="Search jobs" />
        </div>
        <Select value={mode} onValueChange={setMode}>
          <SelectTrigger className="sm:w-56" aria-label="Way of working">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {[ANY, "Office", "Hybrid", "Remote"].map((item) => (
              <SelectItem key={item} value={item}>{item}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {jobs.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No roles match that search"
          description="Try a shorter phrase, or clear the search to see every open role."
          action={
            <Button variant="outline" onClick={() => { setSearch(""); setMode(ANY); }}>
              Clear search
            </Button>
          }
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {jobs.map((job) => {
            const application = state.applications.find((a) => a.jobId === job.id && a.candidateId === candidate.id);
            return (
              <li key={job.id}>
                <Card className="flex h-full flex-col">
                  <CardContent className="flex flex-1 flex-col gap-4 p-6">
                    <div className="space-y-2">
                      <h2 className="text-subheading font-semibold">{job.title}</h2>
                      <p className="text-sm">{findCompany(state, job.companyId)?.name}, {job.department}</p>
                      <p className="flex items-center gap-1.5 text-sm">
                        <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" /> {job.location}, {job.mode.toLowerCase()}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {job.jd.skills.slice(0, 3).map((skill) => (
                        <Badge key={skill} variant="secondary">{skill}</Badge>
                      ))}
                    </div>
                    <p className="text-sm">Posted {day(job.postedAt)}</p>
                    {application ? (
                      <div className="mt-auto space-y-2">
                        <p className="flex items-center gap-1.5 text-sm font-medium">
                          <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> You have applied
                        </p>
                        <Button asChild variant="outline" className="w-full">
                          <Link href={`/demo-sim/candidate/applications?application=${application.id}`} aria-label={`View application for ${job.title}`}>View application</Link>
                        </Button>
                      </div>
                    ) : (
                      <Button asChild className="mt-auto w-full">
                        <Link href={`/demo-sim/candidate/jobs/${job.id}`} aria-label={`Read and apply for ${job.title}`}>Read and apply</Link>
                      </Button>
                    )}
                  </CardContent>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </DemoPage>
  );
}
