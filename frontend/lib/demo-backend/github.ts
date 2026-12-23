// A public GitHub repository, read from the visitor's own browser. This is the
// only file of the demo that sends a request to another site. It asks GitHub's
// two public addresses, and all that is in a request is the repository's
// address: no name, no cookie, no page address (no-network.test.ts).
//
// The product downloads one archive; GitHub does not let a page do that, so
// the same files are asked for one by one at one exact commit.
import { classify, isIgnored, LIMITS, readingOrder, SAYS } from "./project-files";
import type { Contents } from "./project-archive";

export interface RepositoryRef { owner: string; name: string; url: string }

/** Why it cannot be read; waiting will not change it. */
export class RepositoryRejected extends Error {}
/** GitHub did not answer, or its hourly limit is reached. May be tried again. */
export class RepositoryUnavailable extends Error {}

/** The same links and the same refusals as `repository.validate_repository_url`. */
export function repositoryOf(link: string): RepositoryRef {
  const refuse = (reason: string): never => {
    throw new RepositoryRejected(reason);
  };
  const url = URL.canParse(link.trim()) ? new URL(link.trim()) : null;
  if (url?.protocol !== "https:") return refuse("Repository links must start with https.");
  if (url.username || url.password) return refuse("Repository links must not contain credentials. Only public repositories are supported.");
  if (!["github.com", "www.github.com"].includes(url.hostname)) return refuse("That repository host is not supported yet. Supported: github.com.");
  const [owner, last] = url.pathname.split("/").filter(Boolean);
  if (!last) return refuse("The link must point at a repository, for example https://github.com/owner/project.");
  const name = last.replace(/\.git$/, "");
  if (!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner) || !/^[A-Za-z0-9_.-]{1,100}$/.test(name) || /^\.*$/.test(name)) {
    return refuse("The repository owner or name is not valid.");
  }
  return { owner, name, url: `https://${url.hostname}/${owner}/${name}` };
}

const TOGETHER = 10;

export interface Repository extends Contents {
  commit: string;
  fork: boolean;
  /** Compared with the candidate, then dropped: other people's names are never kept. */
  authors: { name: string; email: string }[];
}

interface Commit { sha: string; commit: { author: { name?: string; email?: string } | null } }
interface Tree { truncated: boolean; tree: { path: string; mode: string; type: string; size?: number }[] }

export async function readRepository({ owner, name }: RepositoryRef): Promise<Repository> {
  const signal = AbortSignal.timeout(LIMITS.repository_seconds * 1000);
  const ask = async <T>(url: string, take: (answer: Response) => Promise<T>): Promise<T> => {
    let status = 0;
    try {
      const answer = await fetch(url, { signal, credentials: "omit", referrerPolicy: "no-referrer" });
      if (answer.ok) return await take(answer);
      status = answer.status;
    } catch (error) {
      throw new RepositoryUnavailable(`GitHub did not answer: ${String(error)}`);
    }
    // 409 is GitHub's answer for a repository with no commit.
    if (status === 404 || status === 409) throw new RepositoryRejected(SAYS.not_public);
    throw new RepositoryUnavailable(`GitHub answered ${status}`);
  };
  const api = `https://api.github.com/repos/${owner}/${name}`;
  const json = <T>(url: string) => ask(url, (answer) => answer.json() as Promise<T>);

  const { fork } = await json<{ fork: boolean }>(api);
  const commits = await json<Commit[]>(`${api}/commits?per_page=100`);
  if (!commits.length) throw new RepositoryRejected(SAYS.not_public);
  const commit = commits[0].sha;
  const { tree, truncated } = await json<Tree>(`${api}/git/trees/${commit}?recursive=1`);
  if (truncated) throw new RepositoryRejected(SAYS.too_large);

  const found: Repository = {
    commit, fork, files: [], skipped: [],
    authors: commits.map((row) => ({ name: row.commit.author?.name ?? "", email: row.commit.author?.email ?? "" })),
  };
  const kept = tree.filter(({ path, mode, type, size = 0 }) => {
    if (type !== "blob" || isIgnored(path)) return false;
    const { reader, family, reason } = classify(path);
    const why = mode === "120000" ? SAYS.skip_link
      : !reader || family === "archive" ? (reason ?? "ZIP files inside a repository are not opened.")
      : size > LIMITS.repo_max_file_bytes ? SAYS.skip_too_large : null;
    if (why) found.skipped.push({ path, reason: why });
    return !why;
  }).sort((a, b) => readingOrder(a.path, b.path));
  found.skipped.push(...kept.splice(LIMITS.repo_max_files).map(({ path }) => ({ path, reason: SAYS.skip_over_limit })));
  if (kept.reduce((sum, { size = 0 }) => sum + size, 0) > LIMITS.repository_bytes) throw new RepositoryRejected(SAYS.too_large);

  // No partial success: a file that does not come is an outage, never a smaller project.
  const waiting = [...kept];
  await Promise.all(Array.from({ length: TOGETHER }, async () => {
    for (let next = waiting.shift(); next; next = waiting.shift()) {
      const { path } = next;
      const address = `https://raw.githubusercontent.com/${owner}/${name}/${commit}/${path.split("/").map(encodeURIComponent).join("/")}`;
      found.files.push({ path, data: new Uint8Array(await ask(address, (answer) => answer.arrayBuffer())) });
    }
  }));
  return found;
}
