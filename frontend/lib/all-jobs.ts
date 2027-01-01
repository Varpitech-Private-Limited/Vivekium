import { apiGet } from "@/lib/api";
import type { Job } from "@/lib/types";

/** The most jobs `GET /jobs` answers at once (`limit` in backend/app/api/jobs.py). */
const PAGE_SIZE = 200;

/**
 * Every job this person may see, newest first, the archived ones included.
 *
 * The server answers one page with no total, so pages are read until a short
 * one. A page that brings nothing new also ends it, so a server that ignores
 * `skip` is not asked for ever. Kept by id: a job created between two pages
 * moves the last one of a page onto the next.
 */
export async function fetchAllJobs(signal?: AbortSignal): Promise<Job[]> {
  const jobs = new Map<string, Job>();
  for (let skip = 0; ; skip += PAGE_SIZE) {
    const page = await apiGet<Job[]>(`/jobs?include_archived=true&limit=${PAGE_SIZE}&skip=${skip}`, signal);
    const before = jobs.size;
    for (const job of page) jobs.set(job.id, job);
    if (page.length < PAGE_SIZE || jobs.size === before) return [...jobs.values()];
  }
}
